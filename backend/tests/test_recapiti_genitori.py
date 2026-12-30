"""Two parents: each sees and changes only their own contacts, of the other the name
(DEC-580). The capi keep seeing everything."""

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.anagrafica.models import Appartenenza, RelazioneTutela, RuoloAppartenenza
from apps.permessi import policy
from tests.conftest import INIZIO_ANNO, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db

SUO = "3471234567"
ALTRO = "3489999999"
ALTRO_FISSO = "0825999999"


def _client(persona) -> Client:
    client = Client()
    client.force_login(persona.utente)
    return client


def _put(persona, url, dati):
    return _client(persona).put(url, dati, content_type="application/json")


@pytest.fixture
def padre(genitore):
    genitore.cellulare = SUO
    genitore.save()
    return genitore


@pytest.fixture
def madre(genitrice_senza_account):
    madre = genitrice_senza_account
    madre.cellulare = ALTRO
    madre.telefono_fisso = ALTRO_FISSO
    madre.indirizzo = "Via dell'Altra Casa"
    madre.utente = User.objects.create_user(
        email="lucia@example.invalid", password="x"
    )  # noqa: S106
    madre.save()
    return madre


@pytest.fixture
def senza_cellulare(ragazza):
    ragazza.cellulare = ""
    ragazza.save()
    return ragazza


def _fratello(genitori, eta=10, **campi):
    persona = crea_persona("Leo", "Esploratore", data_nascita=nato_anni_fa(eta), **campi)
    for genitore in genitori:
        RelazioneTutela.objects.create(tutore=genitore, minore=persona, tipo="GENITORE")
    return persona


@pytest.fixture
def scritto(monkeypatch):
    """What the two PDFs write, read before it becomes compressed streams."""
    from apps.privacy import precompila
    from apps.sanitaria import stampa

    righe: list[str] = []
    paragrafo, scrivi = stampa.Paragraph, precompila._scrivi

    def nel_modulo(testo, *args, **kwargs):
        righe.append(testo)
        return paragrafo(testo, *args, **kwargs)

    def nella_privacy(foglio, testo, campo):
        righe.append(testo)
        scrivi(foglio, testo, campo)

    monkeypatch.setattr(stampa, "Paragraph", nel_modulo)
    monkeypatch.setattr(precompila, "_scrivi", nella_privacy)

    def leggi(chi, url) -> str:
        righe.clear()
        assert _client(chi).get(url).content.startswith(b"%PDF-")
        return " ".join(righe)

    return leggi


def test_scheda_medica(ragazza, padre, madre, capo):
    url = f"/api/v1/persone/{ragazza.pk}/sanitarie"
    righe = {g["id"]: g for g in _client(padre).get(url).json()["genitori"]}
    assert righe[padre.pk]["cellulare"] == SUO and righe[padre.pk]["puo_modificare"]
    assert righe[madre.pk] == {
        "id": madre.pk,
        "nome": "Lucia Genitore",
        "cellulare": "",
        "telefono_fisso": "",
        "puo_modificare": False,
        "vede_recapiti": False,
    }
    dal_capo = {g["id"]: g for g in _client(capo).get(url).json()["genitori"]}
    assert dal_capo[madre.pk]["cellulare"] == ALTRO and dal_capo[madre.pk]["puo_modificare"]


def test_telefono_fisso_dell_altro_genitore(ragazza, padre, madre, capo, capogruppo, csq, estraneo):
    url = f"/api/v1/persone/{madre.pk}/telefono-fisso"
    for chi in (padre, csq, estraneo, ragazza):
        assert _put(chi, url, {"telefono": "0"}).status_code == 404, chi
    for chi in (madre, capo, capogruppo):
        assert _put(chi, url, {"telefono": ALTRO_FISSO}).status_code == 200, chi
    assert _put(capogruppo, f"/api/v1/persone/{estraneo.pk}/telefono-fisso", {}).status_code == 404


def test_i_pdf_non_dicono_i_numeri_dell_altro(ragazza, padre, madre, capo, scritto):
    ragazza.codice_socio = "9000001"
    ragazza.save()
    for percorso in ("sanitarie/modulo.pdf", "privacy/modulo"):
        url = f"/api/v1/persone/{ragazza.pk}/{percorso}"
        visto = scritto(padre, url)
        assert SUO in visto and "Lucia" in visto, percorso
        assert ALTRO not in visto and ALTRO_FISSO not in visto, percorso
        assert "Altra Casa" not in visto and "lucia@" not in visto, percorso
        assert ALTRO in scritto(capo, url), percorso


def test_fascicolo_dell_anno(rf, ragazza, padre, madre, capo):
    from apps.core.anno import AnnoAssociativo
    from apps.fascicolo.servizi import fascicolo_anno

    def letto(chi) -> str:
        richiesta = rf.get("/")
        richiesta.auth = richiesta.user = chi.utente
        return str(fascicolo_anno(richiesta, ragazza, AnnoAssociativo.corrente()))

    visto = letto(padre)
    assert SUO in visto and "Lucia Genitore" in visto
    assert ALTRO not in visto and "lucia@" not in visto
    assert ALTRO in letto(capo)


def test_telefono_in_squadriglia_solo_il_proprio(senza_cellulare, padre, madre, capo):
    url = f"/api/v1/persone/{senza_cellulare.pk}/telefono-squadriglia"
    visti = _client(padre).get(url).json()["genitori"]
    assert [g["valore"] for g in visti] == [str(padre.pk)]
    assert _put(padre, url, {"genitore_id": madre.pk}).status_code == 403
    senza_cellulare.refresh_from_db()
    assert senza_cellulare.telefono_squadriglia_da is None

    # The staff chooses either; what is in force stays, by name only, and may be taken away.
    assert _put(capo, url, {"genitore_id": madre.pk}).status_code == 200
    risposta = _client(padre).get(url)
    assert ALTRO not in risposta.content.decode()
    [altro] = [g for g in risposta.json()["genitori"] if g["scelto_da_altri"]]
    assert altro["etichetta"] == "Lucia Genitore"
    nascosto = _put(padre, url, {"genitore_id": madre.pk, "nascosto": True}).json()
    assert (nascosto["genitore_id"], nascosto["nascosto"]) == (madre.pk, True)
    assert _put(padre, url, {"genitore_id": padre.pk}).json()["genitore_id"] == padre.pk


def test_numero_di_famiglia_dell_altro_resta(senza_cellulare, padre, madre):
    url = f"/api/v1/persone/{senza_cellulare.pk}/telefono-squadriglia"
    _put(madre, url, {"genitore_id": madre.pk, "per_tutti_i_figli": True})
    dati = {"genitore_id": madre.pk, "per_tutti_i_figli": True, "nascosto": True}
    visto = _put(padre, url, dati).json()
    assert (visto["famiglia_id"], visto["genitore_id"]) == (madre.pk, None)
    assert visto["nascosto"]


def test_per_tutti_i_figli_solo_quelli_che_si_gestiscono(senza_cellulare, padre, madre, capo):
    """The staff of the reparto does not decide for the brother in another unit, nor a parent
    for a child of the other parent only."""
    fratello = _fratello([padre, madre])
    fratellastro = _fratello([madre])
    url = f"/api/v1/persone/{senza_cellulare.pk}/telefono-squadriglia"
    _put(capo, url, {"genitore_id": padre.pk, "per_tutti_i_figli": True})
    for p in (padre, senza_cellulare, fratello):
        p.refresh_from_db()
    assert not padre.telefono_per_i_figli
    assert senza_cellulare.telefono_squadriglia_da == padre
    assert fratello.telefono_squadriglia_da is None

    # Lucia's number is the family's, for all her children.
    _put(madre, url, {"genitore_id": madre.pk, "per_tutti_i_figli": True})
    madre.refresh_from_db()
    assert madre.telefono_per_i_figli
    # Mario takes over for the two children they have together, not for hers.
    _put(padre, url, {"genitore_id": padre.pk, "per_tutti_i_figli": True})
    for p in (padre, madre, senza_cellulare, fratello, fratellastro):
        p.refresh_from_db()
    assert madre.telefono_per_i_figli and not padre.telefono_per_i_figli
    assert senza_cellulare.telefono_squadriglia_da == padre
    assert fratello.telefono_squadriglia_da == padre
    assert fratellastro.telefono_squadriglia_da is None


def test_per_tutti_i_figli_quando_si_gestiscono_tutti(senza_cellulare, padre, madre):
    fratello = _fratello([padre, madre])
    url = f"/api/v1/persone/{senza_cellulare.pk}/telefono-squadriglia"
    _put(madre, url, {"genitore_id": madre.pk, "per_tutti_i_figli": True})
    visto = _put(padre, url, {"genitore_id": padre.pk, "per_tutti_i_figli": True}).json()
    assert visto["famiglia_id"] == padre.pk and visto["genitore_id"] is None
    madre.refresh_from_db()
    fratello.refresh_from_db()
    assert not madre.telefono_per_i_figli
    assert fratello.telefono_squadriglia_da is None  # the family number applies


def test_un_figlio_adulto_vede_i_genitori_non_viceversa(ragazza, padre, madre, reparto):
    ragazza.data_nascita = nato_anni_fa(18)
    ragazza.save()
    assert policy.vede_recapiti_del_genitore(ragazza.utente, madre, ragazza)
    assert not policy.vede_recapiti_del_genitore(padre.utente, madre, ragazza)


def test_un_capo_in_attesa_genitore_vede_come_genitore(ragazza, padre, madre, coca):
    padre.codice_socio = "9000000001"  # provisional
    padre.save()
    Appartenenza.objects.create(
        persona=padre, unita=coca, ruolo=RuoloAppartenenza.CAPO, data_inizio=INIZIO_ANNO
    )
    assert policy.e_capo_in_attesa(padre.utente)
    assert not policy.vede_recapiti_del_genitore(padre.utente, madre, ragazza)
    assert policy.vede_recapiti_del_genitore(padre.utente, padre, ragazza)


# --- What the lists and the refusals say -----------------------------------------------------


def test_elenco_senza_codice_socio_dove_la_scheda_non_c_e(ragazza, csq, genitore, capo):
    ragazza.codice_socio = "9000001"
    ragazza.save()

    def riga(chi):
        righe = _client(chi).get("/api/v1/persone").json()
        return next(r for r in righe if r["id"] == ragazza.pk)

    assert riga(csq)["codice_socio"] is None and riga(csq)["unita"]
    assert riga(genitore)["codice_socio"] == riga(capo)["codice_socio"] == "9000001"
    ragazza.data_nascita = nato_anni_fa(19)  # never chose: the parents see the fees only
    ragazza.save()
    assert riga(genitore)["codice_socio"] is None and riga(genitore)["unita"] == ""


def test_chi_non_vede_la_persona_non_sa_che_esiste(ragazza, estraneo, genitore, capo):
    from django.core.files.uploadedfile import SimpleUploadedFile

    base = f"/api/v1/persone/{ragazza.pk}"
    chiamate = {
        f"{base}/foto": {"file": SimpleUploadedFile("x.jpg", b"x")},
        f"{base}/censito": None,
        f"{base}/uscita": '{"data": "2026-01-01"}',
        f"{base}/uscita/annulla": "{}",
    }
    for url, corpo in chiamate.items():
        extra = {} if isinstance(corpo, dict) else {"content_type": "application/json"}
        risposta = _client(estraneo).post(url, corpo or {}, **extra)
        assert risposta.status_code == 404, url
        assert risposta.json()["detail"] == "Persona non trovata.", url
    # Whoever sees the person is still told who may.
    uscita = _client(genitore).post(
        f"{base}/uscita", {"data": "2026-01-01"}, content_type="application/json"
    )
    assert uscita.status_code == 403


def test_capo_in_attesa_non_vede_consensi_privacy_e_accessi(ragazza, genitore, coca, capo):
    nuovo = crea_persona(
        "Ivo", "Nuovo", "ivo@example.invalid", codice_socio="9000000002", data_nascita="1990-01-01"
    )
    Appartenenza.objects.create(
        persona=nuovo, unita=coca, ruolo=RuoloAppartenenza.CAPO, data_inizio=INIZIO_ANNO
    )
    ragazza.codice_socio = "9000001"
    ragazza.consenso_foto = False
    ragazza.save()
    url = f"/api/v1/persone/{ragazza.pk}"
    visto = _client(nuovo).get(url).json()
    assert visto["consenso_foto"] is None and visto["privacy"] is None
    assert visto["data_nascita"] is None  # organisation and names only (DEC-123)
    proprio = _client(nuovo).get(f"/api/v1/persone/{nuovo.pk}").json()
    assert proprio["privacy"] is not None
    pieno = _client(capo).get(url).json()
    assert pieno["consenso_foto"] is False and pieno["privacy"] is not None
    assert pieno["data_nascita"] == ragazza.data_nascita.isoformat()

    genitori = "/api/v1/persone?tipo=genitori"
    assert _client(nuovo).get(genitori).json()[0]["accesso"] is None
    assert _client(capo).get(genitori).json()[0]["accesso"] == "ACCOUNT"
