"""Notice board (DEC-03, DEC-218…DEC-220, DEC-545)."""

from datetime import date, timedelta
from importlib import import_module
from io import BytesIO

import pytest
from django.core import mail
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.utils import timezone
from PIL import Image

from apps.anagrafica.models import Appartenenza, Persona, PreferenzeEmail, RelazioneTutela
from apps.bacheca import servizi, video
from apps.bacheca.models import Avviso, Destinatari, ImmagineAvviso
from apps.organizzazione.models import TipoUnita, Unita
from apps.organizzazione.servizi import collega
from tests.conftest import INIZIO_ANNO, crea_persona

pytestmark = pytest.mark.django_db

OGGI = date.today()


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _pubblica(chi, **campi):
    dati = {
        "titolo": "Uscita di sabato",
        "testo": "Appuntamento alle 9 in sede.",
        "destinatari": Destinatari.FAMIGLIE,
        "scade_il": str(OGGI + timedelta(days=7)),
        **campi,
    }
    return _client(chi).post("/api/v1/avvisi", dati, content_type="application/json")


def _titoli(chi, **parametri) -> list[str]:
    risposta = _client(chi).get("/api/v1/avvisi", parametri).json()
    return [a["titolo"] for a in risposta["avvisi"]]


@pytest.fixture
def altro_reparto(gruppo) -> Unita:
    return Unita.objects.create(gruppo=gruppo, tipo=TipoUnita.REPARTO, nome="Altro")


def test_chi_pubblica(capo, capogruppo, csq, ragazza, genitore, estraneo, reparto, altro_reparto):
    # The staff for their unit only; the capigruppo for the group and every unit.
    assert _pubblica(capo, unita_id=reparto.pk).status_code == 201
    assert _pubblica(capo, unita_id=altro_reparto.pk).status_code == 403
    assert _pubblica(capo).status_code == 403  # families of the whole group
    assert _pubblica(capogruppo).status_code == 201
    assert _pubblica(capogruppo, unita_id=altro_reparto.pk).status_code == 201
    for chi in (csq, ragazza, genitore, estraneo):
        assert _pubblica(chi, unita_id=reparto.pk).status_code == 403
    pubblica_in = _client(capo).get("/api/v1/avvisi").json()["pubblica_in"]
    assert [d["unita_id"] for d in pubblica_in] == [None, reparto.pk]


@pytest.mark.parametrize("chiusa", [{"attiva": False}, {"archiviata_il": OGGI}])
def test_unita_chiuse_fuori(chiusa, capo, capogruppo, reparto, altro_reparto):
    _pubblica(capogruppo, unita_id=altro_reparto.pk, titolo="Vecchio")
    collega(reparto, altro_reparto)
    Unita.objects.filter(pk=altro_reparto.pk).update(**chiusa)
    for chi in (capo, capogruppo):
        dati = _client(chi).get("/api/v1/avvisi").json()
        assert [d["unita_id"] for d in dati["pubblica_in"]] == [None, reparto.pk]
        assert dati["coppie"] == []
        assert _pubblica(chi, unita_id=altro_reparto.pk).status_code == 403
        assert _pubblica(chi, unita_id=reparto.pk, con_collegata=True).status_code == 403
    # What was already out stays, and may still be corrected.
    vecchio = Avviso.objects.get(titolo="Vecchio")
    dati = {**_corpo(vecchio), "titolo": "Corretto"}
    assert _metti_dati(capogruppo, vecchio.pk, dati).status_code == 200


@pytest.fixture
def ragazzo_collegato(altro_reparto, genitore) -> Persona:
    """In the other reparto, child of the same parent as `ragazza`."""
    persona = crea_persona("Luca", "Esploratore", "luca@example.invalid", email="l@example.invalid")
    Appartenenza.objects.create(
        persona=persona, unita=altro_reparto, ruolo="RAGAZZO", data_inizio=INIZIO_ANNO
    )
    RelazioneTutela.objects.create(tutore=genitore, minore=persona, tipo="GENITORE")
    return persona


def test_due_unita_collegate(
    capo, capogruppo, csq, ragazza, genitore, estraneo, ragazzo_collegato, reparto, altro_reparto
):
    # Not linked: no pair to choose.
    assert _client(capo).get("/api/v1/avvisi").json()["coppie"] == []
    assert _pubblica(capo, unita_id=reparto.pk, con_collegata=True).status_code == 400
    collega(reparto, altro_reparto)
    for chi in (capo, capogruppo):
        [coppia] = _client(chi).get("/api/v1/avvisi").json()["coppie"]
        assert coppia["unita_id"] in (reparto.pk, altro_reparto.pk)
        assert str(reparto) in coppia["nome"] and str(altro_reparto) in coppia["nome"]
        assert "CAPI" not in coppia["destinatari"]
    for chi in (csq, ragazza, genitore, estraneo):
        assert _client(chi).get("/api/v1/avvisi").json()["coppie"] == []
        assert _pubblica(chi, unita_id=reparto.pk, con_collegata=True).status_code == 403

    # One alone reaches only its own, linked or not.
    _pubblica(capo, unita_id=reparto.pk, titolo="Uno")
    assert _titoli(ragazza) == ["Uno"] and _titoli(ragazzo_collegato) == []
    mail.outbox.clear()
    nato = _pubblica(
        capo, unita_id=reparto.pk, con_collegata=True, titolo="Due", invia_email=True
    ).json()
    assert nato["con_collegata"] and nato["dove"] == f"{reparto} e {altro_reparto}"
    assert "Due" in _titoli(ragazza) and _titoli(ragazzo_collegato) == ["Due"]
    # A parent with a child in each: one notice, one email.
    assert _titoli(genitore).count("Due") == 1 and _titoli(estraneo) == []
    destinatari = [m.to[0] for m in mail.outbox]
    assert len(destinatari) == len(set(destinatari))
    assert {"l@example.invalid", ragazza.email, genitore.utente.email} <= set(destinatari)

    # The link undone: who read it still does, and it may be corrected.
    collega(reparto, None)
    assert _titoli(ragazzo_collegato) == ["Due"]
    avviso = Avviso.objects.get(titolo="Due")
    risposta = _metti_dati(capo, avviso.pk, {**_corpo(avviso), "titolo": "Due bis"})
    assert risposta.status_code == 200 and risposta.json()["con_collegata"]
    # Back to one alone.
    dati = {**_corpo(avviso), "con_collegata": False}
    assert _metti_dati(capo, avviso.pk, dati).json()["dove"] == str(reparto)
    assert _titoli(ragazzo_collegato) == []


def test_tutti_capi_compresi(
    capo, capogruppo, csq, ragazza, genitore, estraneo, ragazzo_collegato, reparto, altro_reparto
):
    def a_chi(chi, **campi) -> list[str]:
        mail.outbox.clear()
        risposta = _pubblica(chi, destinatari="TUTTI", invia_email=True, **campi)
        assert risposta.status_code == 201
        return sorted(m.to[0] for m in mail.outbox)

    for chi in (csq, ragazza, genitore, estraneo):
        assert _pubblica(chi, destinatari="TUTTI", unita_id=reparto.pk).status_code == 403
    assert _pubblica(capo, destinatari="TUTTI").status_code == 403
    capo_, cg = capo.utente.email, capogruppo.utente.email

    # A unit: its staff, not the other capi; nobody from the other unit.
    della_unita = a_chi(capo, unita_id=reparto.pk, titolo="Unità")
    assert capo_ in della_unita and cg not in della_unita
    assert {ragazza.email, genitore.utente.email} <= set(della_unita)
    assert "l@example.invalid" not in della_unita
    assert _titoli(ragazza) == _titoli(genitore) == ["Unità"]
    assert _titoli(estraneo) == _titoli(ragazzo_collegato) == []

    # The group: every capo; one who is also a parent gets one email.
    RelazioneTutela.objects.create(tutore=capogruppo, minore=ragazza, tipo="GENITORE")
    del_gruppo = a_chi(capogruppo, titolo="Gruppo")
    assert {capo_, cg, ragazza.email, "l@example.invalid"} <= set(del_gruppo)
    assert len(del_gruppo) == len(set(del_gruppo))
    assert "Gruppo" in _titoli(ragazza) and "Gruppo" in _titoli(ragazzo_collegato)

    # Two linked units have one staff.
    collega(reparto, altro_reparto)
    assert capo_ in a_chi(capogruppo, unita_id=altro_reparto.pk, titolo="Collegata")
    insieme = a_chi(capo, unita_id=reparto.pk, con_collegata=True, titolo="Insieme")
    assert insieme.count(capo_) == 1 and "l@example.invalid" in insieme


def test_invia_solo_ad_alcuni(capo, capogruppo, reparto):
    _pubblica(capo, unita_id=reparto.pk)
    servizi.invia(Avviso.objects.get(), [capogruppo])
    assert [m.to for m in mail.outbox] == [[capogruppo.utente.email]]


def test_pianificato_per_due_unita(capo, ragazzo_collegato, reparto, altro_reparto):
    collega(reparto, altro_reparto)
    dati = {"unita_id": reparto.pk, "con_collegata": True, "pubblica_il": _tra(hours=1)}
    _pubblica(capo, titolo="Esce", **dati)
    Avviso.objects.update(pubblica_il=timezone.now())
    assert servizi.pubblica_pianificati() == 1 and _titoli(ragazzo_collegato) == ["Esce"]
    # The link undone before the hour: the capo of one no longer writes to the other.
    _pubblica(capo, titolo="Non esce", **dati)
    Avviso.objects.filter(titolo="Non esce").update(pubblica_il=timezone.now())
    collega(reparto, None)
    assert servizi.pubblica_pianificati() == 0
    assert Avviso.objects.get(titolo="Non esce").stato == "BOZZA"


def _corpo(avviso: Avviso) -> dict:
    return {
        "titolo": avviso.titolo,
        "testo": avviso.testo,
        "unita_id": avviso.unita_id,
        "con_collegata": avviso.altra_unita_id is not None,
        "destinatari": avviso.destinatari,
        "scade_il": str(avviso.scade_il),
    }


def _metti_dati(chi, avviso_id: int, dati: dict):
    return _client(chi).put(f"/api/v1/avvisi/{avviso_id}", dati, content_type="application/json")


def test_chi_legge(capo, capogruppo, csq, ragazza, genitore, estraneo, reparto, altro_reparto):
    _pubblica(capo, unita_id=reparto.pk, titolo="Reparto, famiglie")
    _pubblica(capo, unita_id=reparto.pk, titolo="Reparto, genitori", destinatari="GENITORI")
    _pubblica(capo, unita_id=reparto.pk, titolo="Reparto, ragazzi", destinatari="RAGAZZI")
    _pubblica(capogruppo, unita_id=altro_reparto.pk, titolo="Altro reparto")
    _pubblica(capogruppo, titolo="Gruppo")
    _pubblica(capogruppo, titolo="Co.Ca.", destinatari="CAPI")
    assert set(_titoli(ragazza)) == {"Reparto, famiglie", "Reparto, ragazzi", "Gruppo"}
    assert set(_titoli(csq)) == {"Reparto, famiglie", "Reparto, ragazzi", "Gruppo"}
    assert set(_titoli(genitore)) == {"Reparto, famiglie", "Reparto, genitori", "Gruppo"}
    assert _titoli(estraneo) == []
    assert len(_titoli(capo)) == 6
    # A notice the reader may not see is not found.
    coca = Avviso.objects.get(titolo="Co.Ca.")
    assert (
        _client(ragazza)
        .put(
            f"/api/v1/avvisi/{coca.pk}",
            {"titolo": "x", "testo": "x", "destinatari": "CAPI", "scade_il": str(OGGI)},
            content_type="application/json",
        )
        .status_code
        == 404
    )


def test_scaduti_solo_ai_capi(capo, ragazza, reparto):
    _pubblica(capo, unita_id=reparto.pk, titolo="Vecchio")
    Avviso.objects.update(scade_il=OGGI - timedelta(days=1))
    assert _titoli(ragazza) == []
    assert _titoli(capo) == []
    assert _titoli(capo, scaduti=True) == ["Vecchio"]
    assert _titoli(ragazza, scaduti=True) == []


def test_capi_solo_per_tutto_il_gruppo(capogruppo, reparto):
    assert _pubblica(capogruppo, unita_id=reparto.pk, destinatari="CAPI").status_code == 403
    assert _pubblica(capogruppo, scade_il=str(OGGI - timedelta(days=1))).status_code == 400


def test_modifica_autore_e_capogruppo(capo, capogruppo, reparto, coca):
    from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
    from apps.organizzazione.models import Incarico, RuoloIncarico
    from tests.conftest import INIZIO_ANNO, crea_persona

    altro = crea_persona("Carla", "Staff", "staff2@example.invalid")
    Appartenenza.objects.create(
        persona=altro, unita=coca, ruolo=RuoloAppartenenza.CAPO, data_inizio=INIZIO_ANNO
    )
    Incarico.objects.create(
        persona=altro, ruolo=RuoloIncarico.STAFF, unita=reparto, data_inizio=INIZIO_ANNO
    )
    avviso = _pubblica(capo, unita_id=reparto.pk).json()
    url = f"/api/v1/avvisi/{avviso['id']}"
    nuovo = {**avviso, "titolo": "Cambiato", "scade_il": avviso["scade_il"]}
    assert _client(altro).put(url, nuovo, content_type="application/json").status_code == 403
    assert _client(capogruppo).put(url, nuovo, content_type="application/json").status_code == 200
    assert _client(capo).delete(url).status_code == 204


def test_chi_non_e_piu_capo_non_cambia_i_propri_avvisi(capo, ragazza, reparto):
    """Who left the Co.Ca. but is a parent of a member still reads the notice they wrote
    (DEC-20): reading is all that is left."""
    from datetime import date

    from apps.anagrafica.models import Appartenenza, RelazioneTutela

    avviso = _pubblica(capo, unita_id=reparto.pk).json()
    RelazioneTutela.objects.create(tutore=capo, minore=ragazza, tipo="GENITORE")
    Appartenenza.objects.filter(persona=capo).update(data_fine=date.today())
    url = f"/api/v1/avvisi/{avviso['id']}"
    assert _titoli(capo) == [avviso["titolo"]]
    nuovo = {**avviso, "titolo": "Cambiato"}
    assert _client(capo).put(url, nuovo, content_type="application/json").status_code == 403
    assert _client(capo).delete(url).status_code == 403


def test_email_facoltativa(capo, ragazza, genitore, genitrice_senza_account, reparto):
    _pubblica(capo, unita_id=reparto.pk)
    assert mail.outbox == []
    PreferenzeEmail.objects.create(persona=genitrice_senza_account, avvisi=False)
    _pubblica(capo, unita_id=reparto.pk, invia_email=True, destinatari="GENITORI")
    destinatari = {m.to[0] for m in mail.outbox}
    assert destinatari == {"genitore@example.invalid"}
    assert "Appuntamento alle 9" in mail.outbox[0].body


def test_allegati(capo, ragazza, estraneo, reparto, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    avviso = _pubblica(capo, unita_id=reparto.pk).json()
    pdf = SimpleUploadedFile("programma Giulia.pdf", b"%PDF-1.4 prova")
    risposta = _client(capo).post(
        f"/api/v1/avvisi/{avviso['id']}/allegati", {"titolo": "Programma", "file": pdf}
    )
    assert risposta.status_code == 201
    allegato = risposta.json()["allegati"][0]
    assert allegato["titolo"] == "Programma"
    url = f"/api/v1/allegati-avviso/{allegato['id']}"
    letto = _client(ragazza).get(url)
    assert letto.status_code == 200 and letto.content.startswith(b"%PDF")
    assert "Giulia" not in letto["Content-Disposition"]
    assert _client(estraneo).get(url).status_code == 404
    finto = SimpleUploadedFile("x.pdf", b"MZ non un pdf")
    assert (
        _client(capo)
        .post(f"/api/v1/avvisi/{avviso['id']}/allegati", {"titolo": "x", "file": finto})
        .status_code
        == 400
    )
    assert _client(ragazza).delete(url).status_code == 403
    assert _client(capo).delete(url).status_code == 200


def test_avvisi_per_i_capi_da_ogni_capo(capo, csq, genitore, reparto):
    """Any capo publishes for the Co.Ca.; not for families outside their unit (DEC-218)."""
    assert _pubblica(capo, destinatari="CAPI").status_code == 201
    assert _pubblica(capo, destinatari="FAMIGLIE").status_code == 403
    for chi in (csq, genitore):
        assert _pubblica(chi, destinatari="CAPI").status_code == 403
    pubblica_in = _client(capo).get("/api/v1/avvisi").json()["pubblica_in"]
    assert pubblica_in[0] == {"unita_id": None, "nome": "Tutto il gruppo", "destinatari": ["CAPI"]}
    assert "CAPI" not in pubblica_in[1]["destinatari"]


# --- Drafts, scheduling, images and video (DEC-545) --------------------------------------------


def _foto(nome="foto.jpg", lato=300, **opzioni) -> SimpleUploadedFile:
    buffer = BytesIO()
    Image.new("RGB", (lato, lato // 2), "navy").save(buffer, "JPEG", **opzioni)
    return SimpleUploadedFile(nome, buffer.getvalue(), content_type="image/jpeg")


def _metti(chi, avviso: dict, **campi):
    dati = {k: avviso[k] for k in ("titolo", "testo", "video", "unita_id", "destinatari")}
    dati |= {"scade_il": avviso["scade_il"], "invia_email": avviso["invia_email"], **campi}
    return _client(chi).put(f"/api/v1/avvisi/{avviso['id']}", dati, content_type="application/json")


def _tra(**quanto) -> str:
    return (timezone.now() + timedelta(**quanto)).isoformat()


def _con_foto(chi, avviso: dict) -> str:
    risposta = _client(chi).post(f"/api/v1/avvisi/{avviso['id']}/immagini", {"file": _foto()})
    assert risposta.status_code == 201, risposta.content
    return risposta.json()["url"]


def test_bozza_solo_ai_capi(
    capo, capogruppo, csq, ragazza, genitore, estraneo, reparto, settings, tmp_path
):
    settings.MEDIA_ROOT = tmp_path
    bozza = _pubblica(capo, unita_id=reparto.pk, bozza=True, invia_email=True).json()
    assert (bozza["stato"], bozza["pubblicato_il"], bozza["invia_email"]) == ("BOZZA", None, True)
    pianificata = _pubblica(
        capo, unita_id=reparto.pk, titolo="Domani", pubblica_il=_tra(days=1)
    ).json()
    assert pianificata["stato"] == "PIANIFICATO"
    foto = _con_foto(capo, bozza)
    pdf = SimpleUploadedFile("p.pdf", b"%PDF-1.4 prova")
    allegato = _client(capo).post(
        f"/api/v1/avvisi/{bozza['id']}/allegati", {"titolo": "Programma", "file": pdf}
    )
    allegato = f"/api/v1/allegati-avviso/{allegato.json()['allegati'][0]['id']}"
    assert mail.outbox == []
    for chi in (capo, capogruppo):
        assert len(_titoli(chi)) == 2
        assert _client(chi).get(foto).status_code == 200
    for chi in (csq, ragazza, genitore, estraneo):
        assert _titoli(chi) == []
        assert _client(chi).get(foto).status_code == 404
        assert _client(chi).get(allegato).status_code == 404
        assert _metti(chi, bozza).status_code == 404
        url = f"/api/v1/avvisi/{bozza['id']}"
        assert _client(chi).post(f"{url}/pubblica").status_code == 404
        assert _client(chi).post(f"{url}/immagini", {"file": _foto()}).status_code == 404


def test_bozza_di_un_altro_la_modificano_i_capigruppo(capo, capogruppo, coca, reparto):
    from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
    from tests.conftest import INIZIO_ANNO, crea_persona

    altro = crea_persona("Carla", "Capo", "capo2@example.invalid")
    Appartenenza.objects.create(
        persona=altro, unita=coca, ruolo=RuoloAppartenenza.CAPO, data_inizio=INIZIO_ANNO
    )
    bozza = _pubblica(capo, unita_id=reparto.pk, bozza=True).json()
    assert _titoli(altro) == ["Uscita di sabato"]
    url = f"/api/v1/avvisi/{bozza['id']}"
    assert _metti(altro, bozza).status_code == 403
    assert _client(altro).post(f"{url}/pubblica").status_code == 403
    assert _client(altro).post(f"{url}/immagini", {"file": _foto()}).status_code == 403
    assert _metti(capogruppo, bozza, titolo="Rivisto").json()["titolo"] == "Rivisto"
    assert _client(capogruppo).post(f"{url}/pubblica").status_code == 200


def test_dalla_bozza_alla_pubblicazione(capo, ragazza, reparto):
    bozza = _pubblica(capo, unita_id=reparto.pk, bozza=True, titolo="", testo="").json()
    url = f"/api/v1/avvisi/{bozza['id']}/pubblica"
    assert _client(capo).post(url).status_code == 400  # nothing written yet
    assert _metti(capo, bozza, titolo="Campo", testo="<p>Si <b>parte</b></p>").status_code == 200
    assert Avviso.objects.get().stato == "BOZZA"
    assert _client(capo).post(url).json()["stato"] == "PUBBLICATO"
    assert _titoli(ragazza) == ["Campo"]
    assert _client(capo).post(url).status_code == 400
    # A change to a published notice neither hides it nor schedules it.
    dopo = _metti(capo, bozza, titolo="Campo!", testo="x", pubblica_il=_tra(days=1)).json()
    assert (dopo["stato"], dopo["pubblica_il"]) == ("PUBBLICATO", None)


def test_pianificato_esce_all_ora_scelta(capo, ragazza, genitore, reparto):
    prima = str(OGGI)
    assert _pubblica(capo, unita_id=reparto.pk, pubblica_il=_tra(hours=-1)).status_code == 400
    lontano = _pubblica(capo, unita_id=reparto.pk, pubblica_il=_tra(days=3), scade_il=prima)
    assert lontano.status_code == 400
    vuoto = _pubblica(capo, unita_id=reparto.pk, pubblica_il=_tra(hours=1), testo="")
    assert vuoto.status_code == 400
    assert not Avviso.objects.exists()
    risposta = _pubblica(capo, unita_id=reparto.pk, pubblica_il=_tra(hours=1), invia_email=True)
    assert risposta.status_code == 201
    assert servizi.pubblica_pianificati() == 0 and mail.outbox == []
    Avviso.objects.update(pubblica_il=timezone.now() - timedelta(seconds=5))
    call_command("invia_email_in_coda")
    avviso = Avviso.objects.get()
    assert avviso.stato == "PUBBLICATO" and avviso.pubblica_il is None
    assert _titoli(ragazza) == ["Uscita di sabato"]
    assert "genitore@example.invalid" in {m.to[0] for m in mail.outbox}
    inviate = len(mail.outbox)
    assert servizi.pubblica_pianificati() == 0 and len(mail.outbox) == inviate


def test_pianificato_di_chi_non_puo_piu(capo, ragazza, reparto):
    from apps.organizzazione.models import Incarico

    _pubblica(capo, unita_id=reparto.pk, pubblica_il=_tra(hours=1), invia_email=True)
    Avviso.objects.update(pubblica_il=timezone.now())
    Incarico.objects.filter(persona=capo).delete()
    assert servizi.pubblica_pianificati() == 0
    assert Avviso.objects.get().stato == "BOZZA" and _titoli(ragazza) == []
    assert [m.to for m in mail.outbox] == [[capo.utente.email]]
    assert "non puoi più pubblicare" in mail.outbox[0].body


def test_pianificato_che_fallisce_non_ferma_gli_altri(capo, reparto, monkeypatch):
    for titolo in ("Rotto", "Buono"):
        _pubblica(capo, unita_id=reparto.pk, titolo=titolo, pubblica_il=_tra(hours=1))
    Avviso.objects.update(pubblica_il=timezone.now())
    vera = servizi.pubblica

    def pubblica(avviso, adesso=None):
        if avviso.titolo == "Rotto":
            raise OSError("file")
        vera(avviso, adesso)

    monkeypatch.setattr(servizi, "pubblica", pubblica)
    assert servizi.pubblica_pianificati() == 1
    assert Avviso.objects.get(titolo="Rotto").stato == "BOZZA"
    assert Avviso.objects.get(titolo="Buono").stato == "PUBBLICATO"
    assert "Rotto" in mail.outbox[0].subject


def test_immagini_nel_testo_e_nell_email(
    capo,
    ragazza,
    estraneo,
    genitore,
    reparto,
    settings,
    tmp_path,
    django_capture_on_commit_callbacks,
):
    settings.MEDIA_ROOT = tmp_path
    bozza = _pubblica(capo, unita_id=reparto.pk, bozza=True, destinatari="GENITORI").json()
    foto, scartata = _con_foto(capo, bozza), _con_foto(capo, bozza)
    testo = (
        f'<p>Prima</p><p><img src="{foto}" width="240" onerror="alert(1)"></p><p>Dopo</p>'
        '<img src="https://example.invalid/spia.png"><img src="/api/v1/immagini/0123456789abcdef0123456789abcdef.png">'
        '<img src="/api/v1/immagini-avviso/fedcba9876543210fedcba9876543210.jpg"><script>x</script>'
    )
    with django_capture_on_commit_callbacks(execute=True):
        salvato = _metti(capo, bozza, testo=testo, invia_email=True).json()
    assert salvato["testo"].count("<img") == 1 and foto in salvato["testo"]
    assert "onerror" not in salvato["testo"] and "script" not in salvato["testo"]
    # The one left out of the text is gone, its file too.
    assert _client(capo).get(scartata).status_code == 404
    file, scartato = (f"bacheca-immagini/{u.rsplit('/', 1)[-1]}" for u in (foto, scartata))
    assert default_storage.exists(file) and not default_storage.exists(scartato)
    assert _client(capo).post(f"/api/v1/avvisi/{bozza['id']}/pubblica").status_code == 200
    assert _client(genitore).get(foto).status_code == 200
    # For the parents only: not for the ragazzi, nor without logging in.
    assert _client(ragazza).get(foto).status_code == 404
    assert _client(estraneo).get(foto).status_code == 404
    assert Client().get(foto).status_code == 401
    messaggio = next(m for m in mail.outbox if m.to == ["genitore@example.invalid"])
    parti = {p.get_content_type(): p for p in messaggio.message().walk()}
    html = parti["text/html"].get_content()
    nome = foto.rsplit("/", 1)[-1]
    assert html.index("Prima") < html.index(f"cid:{nome}") < html.index("Dopo")
    assert "/api/v1/immagini-avviso/" not in html
    assert parti["image/jpeg"]["Content-ID"] == f"<{nome}>"
    with django_capture_on_commit_callbacks(execute=True):
        assert _client(capo).delete(f"/api/v1/avvisi/{bozza['id']}").status_code == 204
    assert not default_storage.exists(file)


def test_foto_dritta_e_senza_metadati(capo, reparto, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    bozza = _pubblica(capo, unita_id=reparto.pk, bozza=True).json()
    exif = Image.Exif()
    exif[0x0112] = 6  # taken with the phone upright
    exif[0x010F] = "Marca"
    foto = _foto(lato=2000, exif=exif)
    url = _client(capo).post(f"/api/v1/avvisi/{bozza['id']}/immagini", {"file": foto}).json()["url"]
    letta = Image.open(BytesIO(b"".join(_client(capo).get(url).streaming_content)))
    assert letta.size == (600, 1200)
    assert not letta.getexif()
    finta = SimpleUploadedFile("x.jpg", b"MZ")
    assert (
        _client(capo).post(f"/api/v1/avvisi/{bozza['id']}/immagini", {"file": finta}).status_code
        == 400
    )


def test_limite_delle_immagini(capo, reparto, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    bozza = _pubblica(capo, unita_id=reparto.pk, bozza=True).json()
    foto = [_con_foto(capo, bozza) for _ in range(2)]
    ImmagineAvviso.objects.update(peso=3 * 1024 * 1024)
    testo = "".join(f'<p><img src="{f}"></p>' for f in foto)
    risposta = _metti(capo, bozza, testo=testo)
    assert risposta.status_code == 400 and "5 MB" in risposta.json()["detail"]
    assert ImmagineAvviso.objects.count() == 2
    assert _metti(capo, bozza, testo=f'<p><img src="{foto[0]}"></p>').status_code == 200


VIDEO = "https://drive.google.com/file/d/1aBcDeFgHiJkLmNoP/view"


@pytest.mark.parametrize(
    ("link", "atteso"),
    [
        (f"{VIDEO}?usp=sharing", VIDEO),
        ("https://drive.google.com/file/u/1/d/1aBcDeFgHiJkLmNoP/preview", VIDEO),
        ("https://drive.google.com/open?id=1aBcDeFgHiJkLmNoP", VIDEO),
        (f"{VIDEO}?resourcekey=0-abcdefghij&usp=x", f"{VIDEO}?resourcekey=0-abcdefghij"),
        ("  ", ""),
    ],
)
def test_link_del_video(link, atteso):
    assert video.indirizzo(link) == atteso


@pytest.mark.parametrize(
    "link",
    [
        "https://example.invalid/file/d/1aBcDeFgHiJkLmNoP/view",
        "http://drive.google.com/file/d/1aBcDeFgHiJkLmNoP/view",
        "https://drive.google.com.example.invalid/file/d/1aBcDeFgHiJkLmNoP/view",
        "https://x@drive.google.com/file/d/1aBcDeFgHiJkLmNoP/view",
        "https://drive.google.com/drive/folders/1aBcDeFgHiJkLmNoP",
        'https://drive.google.com/file/d/1aBc"onload="x/view',
        "javascript:alert(1)",
        "https://[",
    ],
)
def test_video_solo_da_drive(link, capo, reparto):
    risposta = _pubblica(capo, unita_id=reparto.pk, video=link)
    assert risposta.status_code == 400 and "Google Drive" in risposta.json()["detail"]


def test_video_nell_avviso_e_nell_email(capo, genitore, reparto):
    avviso = _pubblica(
        capo, unita_id=reparto.pk, video=f"{VIDEO}?usp=sharing", testo="", invia_email=True
    ).json()
    assert avviso["video"] == VIDEO
    assert avviso["video_riquadro"] == VIDEO.replace("/view", "/preview")
    assert VIDEO in mail.outbox[0].body


def test_anteprima_non_salva(capo, ragazza):
    dati = {"testo": "<p onclick='x'>Ciao</p>", "video": f"{VIDEO}?usp=sharing"}
    url = "/api/v1/avvisi/anteprima"
    risposta = _client(capo).post(url, dati, content_type="application/json")
    assert risposta.json()["testo"] == "<p>Ciao</p>" and risposta.json()["video"] == VIDEO
    assert not Avviso.objects.exists()
    assert _client(ragazza).post(url, dati, content_type="application/json").status_code == 403


def test_testo_semplice_e_segnaposto(capo, genitore, reparto):
    """Plain text (an app not updated yet) keeps its lines; brackets in a notice are text."""
    avviso = _pubblica(
        capo, unita_id=reparto.pk, testo="Uno\ndue\n\ntre & [Link]", invia_email=True
    ).json()
    assert avviso["testo"] == "<p>Uno<br>due</p><p>tre &amp; [Link]</p>"
    assert "Uno\ndue\n\ntre & [Link]" in mail.outbox[0].body


def test_migrazione_dei_testi():
    in_html = import_module("apps.bacheca.migrations.0004_avvisi_esistenti").in_html
    assert in_html("Ciao\r\na <tutti>\n\nFine") == "<p>Ciao<br>a &lt;tutti&gt;</p><p>Fine</p>"
