"""Events on BuonaCaccia (DEC-158…DEC-164). Dates are relative to today: registrations
cannot be in the future and the deadlines count from them."""

import io
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.utils import timezone
from openpyxl import load_workbook

from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
from apps.buonacaccia import servizi
from apps.buonacaccia.avvisi import iscritto, promemoria
from apps.buonacaccia.models import (
    EventoBuonaCaccia,
    IscrizioneBuonaCaccia,
    StatoIscrizione,
    TipoCampoFormazione,
    TipologiaBuonaCaccia,
    tipologia_altro,
)
from apps.cassa.models import Movimento
from apps.core.anno import AnnoAssociativo
from apps.eventi.avvisi import _quando as quando_in_email
from apps.eventi.calendario import ics
from apps.eventi.models import Evento, Livello, Partecipazione, StatoPartecipazione, TipoEvento
from apps.organizzazione.models import Composizione, TipoUnita, Unita
from apps.permessi import policy
from apps.permessi.models import AccessoDatoSensibile, Categoria
from apps.quote.models import CategoriaQuota, Quota
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db

ROMA = ZoneInfo("Europe/Rome")
OGGI = date.today()
PDF = b"%PDF-1.4\n% prova\n"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _json(chi, metodo, url, dati=None):
    client = _client(chi)
    return getattr(client, metodo)(url, dati or {}, content_type="application/json")


def _quando(giorno: date, ora: int = 9) -> datetime:
    return datetime.combine(giorno, time(ora), ROMA)


@pytest.fixture
def altro_capo(coca):
    """A capo of the Co.Ca. who does not serve the reparto."""
    return crea_capo("Carlo", "Altro", "altro@example.invalid")


@pytest.fixture
def clan(gruppo):
    return Unita.objects.create(
        gruppo=gruppo, nome="Hirpinia", tipo=TipoUnita.CLAN_FUOCO, composizione=Composizione.MISTA
    )


@pytest.fixture
def rover(clan):
    persona = crea_persona("Piero", "Rover", "piero@example.invalid", data_nascita=nato_anni_fa(19))
    Appartenenza.objects.create(
        persona=persona, unita=clan, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    return persona


@pytest.fixture
def piccole_orme(capo):
    evento = Evento(
        titolo="Piccole Orme di cucina",
        tipo=TipoEvento.CAMPO,
        inizio=_quando(OGGI + timedelta(days=30)),
        fine=_quando(OGGI + timedelta(days=32), 17),
        luogo="Bracigliano",
    )
    return servizi.salva_evento(evento, EventoBuonaCaccia(), capo.utente)


def _iscrivi(capo, evento, persona, giorni_fa=1, **altri):
    return servizi.iscrivi(
        evento,
        persona,
        capo.utente,
        iscritto_il=OGGI - timedelta(days=giorni_fa),
        stato=StatoIscrizione.AMMESSO,
        **altri,
    )


# --- Policy -------------------------------------------------------------------------------


def test_chi_gestisce_e_chi_vede_l_iscrizione(
    capo, capogruppo, altro_capo, ragazza, genitore, csq, estraneo
):
    gestisce = policy.puo_gestire_iscrizione_buonacaccia
    vede = policy.puo_vedere_iscrizione_buonacaccia
    risponde = policy.puo_rispondere_scheda
    assert gestisce(capo.utente, ragazza) and gestisce(capogruppo.utente, ragazza)
    for nessuno in (altro_capo, genitore, ragazza, csq, estraneo):
        assert not gestisce(nessuno.utente, ragazza)
    for chi in (capo, capogruppo, altro_capo, genitore, ragazza):
        assert vede(chi.utente, ragazza)
    assert not vede(csq.utente, ragazza) and not vede(estraneo.utente, ragazza)
    assert risponde(genitore.utente, ragazza) and risponde(ragazza.utente, ragazza)
    for nessuno in (capo, altro_capo, csq, estraneo):
        assert not risponde(nessuno.utente, ragazza)
    scrive = policy.puo_scrivere_scheda
    for chi in (capo, capogruppo, genitore, ragazza):
        assert scrive(chi.utente, ragazza)
    for nessuno in (altro_capo, csq, estraneo):
        assert not scrive(nessuno.utente, ragazza)
    assert policy.vede_presentazione_buonacaccia(altro_capo.utente)
    assert not policy.vede_presentazione_buonacaccia(genitore.utente)


def test_chi_crea_eventi_e_segna_la_partecipazione(capo, rover, ragazza, genitore, estraneo):
    assert policy.puo_creare_evento_buonacaccia(capo.utente)
    assert policy.puo_creare_evento_buonacaccia(rover.utente)  # an adult member
    for nessuno in (ragazza, genitore, estraneo):
        assert not policy.puo_creare_evento_buonacaccia(nessuno.utente)
    assert policy.puo_segnare_partecipazione_esterna(rover.utente, rover)
    assert not policy.puo_segnare_partecipazione_esterna(ragazza.utente, ragazza)
    # A parent is an adult but not a member: nothing to record for themself.
    assert not policy.puo_segnare_partecipazione_esterna(genitore.utente, genitore)
    assert not policy.puo_creare_evento(capo.utente, Livello.ESTERNO)


def test_solo_i_capigruppo_vedono_la_formazione(capogruppo, capo, rover):
    assert policy.puo_vedere_formazione_capi(capogruppo.utente)
    assert not policy.puo_vedere_formazione_capi(capo.utente)
    assert not policy.puo_vedere_formazione_capi(rover.utente)


# --- Events ----------------------------------------------------------------------------------


def test_un_evento_solo_per_piu_soci(capo, rover, piccole_orme):
    """Before creating one, the event is searched (DEC-158)."""
    trovati = _client(rover).get("/api/v1/buonacaccia/eventi?cerca=cucina").json()
    assert [e["id"] for e in trovati] == [piccole_orme.pk]
    assert _client(rover).get("/api/v1/buonacaccia/eventi?cerca=nautica").json() == []


def _tipologia(codice: str) -> TipologiaBuonaCaccia:
    return TipologiaBuonaCaccia.objects.get(codice=codice)


def test_crea_evento_e_tipo_di_campo(capo):
    # The type is required; a capi module and camp follow from it (DEC-398).
    url = "/api/v1/buonacaccia/eventi"
    dati = {
        "titolo": "Modulo di formazione",
        "inizio": _quando(OGGI + timedelta(days=10)).isoformat(),
        "fine": _quando(OGGI + timedelta(days=11)).isoformat(),
    }
    assert _json(capo, "post", url, dati).status_code == 422
    modulo = _tipologia("4010304")  # MF - Tutela minori
    risposta = _json(capo, "post", url, {**dati, "tipologia_id": modulo.pk})
    assert risposta.status_code == 201
    assert risposta.json()["tipologia"] == "MF - Tutela minori"
    evento = Evento.objects.get(pk=risposta.json()["id"])
    assert evento.livello == Livello.ESTERNO and evento.creato_da == capo.utente
    assert evento.buonacaccia.formazione_capi
    assert evento.buonacaccia.tipo_campo_testo == "Modulo formativo: MF - Tutela minori"
    cfm = _tipologia("4000202")
    risposta = _json(capo, "post", url, {**dati, "tipologia_id": cfm.pk})
    dettagli = Evento.objects.get(pk=risposta.json()["id"]).buonacaccia
    assert dettagli.tipo_campo == "CFM" and not dettagli.piccole_orme


def test_gli_eventi_esterni_non_passano_dagli_eventi_del_gruppo(capogruppo):
    risposta = _json(
        capogruppo,
        "post",
        "/api/v1/eventi",
        {
            "titolo": "Finto",
            "tipo": "CAMPO",
            "livello": "ESTERNO",
            "inizio": _quando(OGGI).isoformat(),
            "fine": _quando(OGGI).isoformat(),
        },
    )
    assert risposta.status_code == 403


# --- Registrations ----------------------------------------------------------------------


def test_iscrizione_con_scadenze_quota_e_avviso(
    capo, ragazza, genitore, piccole_orme, django_capture_on_commit_callbacks
):
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _json(
            capo,
            "post",
            f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}/iscrizioni",
            {
                "persona_id": ragazza.pk,
                "iscritto_il": (OGGI - timedelta(days=1)).isoformat(),
                "link_gestione": "https://buonacaccia.net/gestione/abc",
                "importo": "45.00",
                "scadenza_quota": (OGGI + timedelta(days=20)).isoformat(),
            },
        )
    assert risposta.status_code == 201, risposta.content
    dati = risposta.json()
    assert dati["scadenza"] == (OGGI + timedelta(days=8)).isoformat()
    assert dati["scadenza_liberatoria"] == (OGGI + timedelta(days=6)).isoformat()
    assert dati["limite_cancellazione"] == (OGGI + timedelta(days=23)).isoformat()
    assert dati["link_gestione"] == "https://buonacaccia.net/gestione/abc"
    quota = Quota.objects.get(persona=ragazza)
    assert quota.tipo.categoria == CategoriaQuota.BUONACACCIA
    assert (quota.importo, quota.sconto) == (Decimal("45.00"), Decimal("0"))
    assert Partecipazione.objects.get(evento=piccole_orme, persona=ragazza).stato == (
        StatoPartecipazione.INVITATO
    )
    destinatari = {m.to[0] for m in mail.outbox}
    assert {"genitore@example.invalid", "giulia@example.invalid"} <= destinatari


def test_il_link_lo_vede_solo_chi_gestisce(capo, altro_capo, genitore, ragazza, piccole_orme):
    _iscrivi(capo, piccole_orme, ragazza, link_gestione="https://buonacaccia.net/x")
    url = f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}"
    for chi in (altro_capo, genitore, ragazza):
        (iscrizione,) = _client(chi).get(url).json()["iscrizioni"]
        assert iscrizione["link_gestione"] is None
    assert _client(capo).get(url).json()["iscrizioni"][0]["link_gestione"]


def test_solo_lo_staff_iscrive_e_i_maggiorenni_fanno_da_soli(
    capo, altro_capo, ragazza, rover, piccole_orme
):
    url = f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}/iscrizioni"
    dati = {"persona_id": ragazza.pk, "iscritto_il": OGGI.isoformat()}
    assert _json(altro_capo, "post", url, dati).status_code == 403
    risposta = _json(capo, "post", url, {**dati, "persona_id": rover.pk})
    assert risposta.status_code in (400, 403)
    # The adult records only their participation.
    risposta = _json(
        rover,
        "put",
        f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}/partecipanti",
        {"persona_id": rover.pk},
    )
    assert risposta.status_code == 200
    assert Partecipazione.objects.filter(evento=piccole_orme, persona=rover).exists()
    assert not IscrizioneBuonaCaccia.objects.exists()


def test_la_famiglia_non_cambia_la_partecipazione_di_un_minorenne(
    capo, genitore, ragazza, piccole_orme
):
    _iscrivi(capo, piccole_orme, ragazza)
    eventi = _client(genitore).get("/api/v1/eventi").json()
    (mia,) = next(e for e in eventi if e["id"] == piccole_orme.pk)["mie"]
    assert mia["puo_segnalare"] is False


def test_cancellata_entro_il_limite_la_quota_si_toglie(capo, ragazza, piccole_orme):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    servizi.imposta_quota(iscrizione, Decimal("30"), OGGI, capo.utente)
    url = f"/api/v1/buonacaccia/iscrizioni/{iscrizione.pk}"
    risposta = _json(capo, "post", f"{url}/chiudi", {"stato": "CANCELLATA", "il": OGGI.isoformat()})
    assert risposta.json()["puo_togliere_quota"] is True
    assert Partecipazione.objects.get(persona=ragazza).stato == StatoPartecipazione.NON_PARTECIPA
    risposta = _json(capo, "post", f"{url}/togli-quota")
    assert risposta.json()["quota"]["annullata"] is True


def test_cancellata_dopo_il_limite_la_quota_resta(capo, ragazza, piccole_orme):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    servizi.imposta_quota(iscrizione, Decimal("30"), OGGI, capo.utente)
    servizi.chiudi(iscrizione, StatoIscrizione.CANCELLATA, OGGI + timedelta(days=25), capo.utente)
    risposta = _json(capo, "post", f"/api/v1/buonacaccia/iscrizioni/{iscrizione.pk}/togli-quota")
    assert risposta.status_code == 400
    assert Quota.objects.valide().filter(persona=ragazza).exists()


def test_non_ammesso_la_quota_si_toglie(capo, ragazza, piccole_orme):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    servizi.imposta_quota(iscrizione, Decimal("30"), OGGI, capo.utente)
    servizi.chiudi(iscrizione, StatoIscrizione.NON_AMMESSO, OGGI, capo.utente)
    servizi.togli_quota(iscrizione, capo.utente)
    assert not Quota.objects.valide().filter(persona=ragazza).exists()


def test_le_quote_buonacaccia_non_vanno_a_tutti_ne_nei_promemoria(capo, ragazza, csq, piccole_orme):
    from apps.quote.servizi import emetti_tutte

    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    servizi.imposta_quota(iscrizione, Decimal("30"), OGGI + timedelta(days=3), capo.utente)
    emetti_tutte()
    assert list(Quota.objects.values_list("persona_id", flat=True)) == [ragazza.pk]
    mail.outbox.clear()
    call_command("promemoria_quote", stdout=io.StringIO())
    assert mail.outbox == []


# --- Release form (DEC-160) --------------------------------------------------------------


def test_liberatoria_passa_dall_app(
    capo, genitore, ragazza, piccole_orme, django_capture_on_commit_callbacks
):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    url = f"/api/v1/buonacaccia/iscrizioni/{iscrizione.pk}"
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _client(capo).post(
            f"{url}/liberatoria", {"file": SimpleUploadedFile("Rossi Giulia.pdf", PDF)}
        )
    assert risposta.status_code == 200 and risposta.json()["liberatoria_da_firmare"]
    assert any("liberatoria" in m.body for m in mail.outbox)
    iscrizione.refresh_from_db()
    assert "Giulia" not in iscrizione.liberatoria_da_firmare.name  # random name
    # The family downloads it (no access log), completes, signs and sends it back.
    assert _client(genitore).get(f"{url}/liberatoria").status_code == 200
    assert not AccessoDatoSensibile.objects.exists()
    risposta = _client(genitore).post(
        f"{url}/liberatoria-firmata", {"file": SimpleUploadedFile("firmata.pdf", PDF)}
    )
    assert risposta.json()["liberatoria_ricevuta_il"] == OGGI.isoformat()
    # The staff reads it: logged.
    assert _client(capo).get(f"{url}/liberatoria-firmata").status_code == 200
    assert AccessoDatoSensibile.objects.filter(persona=ragazza, categoria=Categoria.MODULI).exists()
    # Loaded on BuonaCaccia, then rejected with a reason: asked again of the family.
    _json(capo, "put", f"{url}/passi", {"liberatoria_caricata_il": OGGI.isoformat()})
    # Once on BuonaCaccia a new one would undo the work: refused until a rejection.
    risposta = _client(genitore).post(
        f"{url}/liberatoria-firmata", {"file": SimpleUploadedFile("altra.pdf", PDF)}
    )
    assert risposta.status_code == 400
    risposta = _json(capo, "post", f"{url}/esito-liberatoria", {"esito": "RIGETTATA"})
    assert risposta.status_code == 400
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _json(
            capo,
            "post",
            f"{url}/esito-liberatoria",
            {"esito": "RIGETTATA", "motivo": "Manca la firma"},
        )
    assert risposta.json()["liberatoria_ricevuta_il"] is None
    assert any("Manca la firma" in m.body for m in mail.outbox)
    risposta = _client(ragazza).post(
        f"{url}/liberatoria-firmata", {"file": SimpleUploadedFile("di nuovo.pdf", PDF)}
    )
    dati = risposta.json()
    assert dati["esito_liberatoria"] == "" and dati["liberatoria_caricata_il"] is None


def test_liberatoria_per_altri_canali_e_file_non_ammessi(capo, genitore, ragazza, piccole_orme):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza, modo_liberatoria="ALTRI_CANALI")
    url = f"/api/v1/buonacaccia/iscrizioni/{iscrizione.pk}"
    risposta = _client(genitore).post(
        f"{url}/liberatoria-firmata", {"file": SimpleUploadedFile("x.pdf", PDF)}
    )
    assert risposta.status_code == 400
    risposta = _json(capo, "put", f"{url}/passi", {"liberatoria_ricevuta_il": OGGI.isoformat()})
    assert risposta.json()["liberatoria_ricevuta_il"] == OGGI.isoformat()
    _json(capo, "put", url, {"modo_liberatoria": "APP"})
    risposta = _client(capo).post(
        f"{url}/liberatoria", {"file": SimpleUploadedFile("x.exe", b"MZ\x90\x00")}
    )
    assert risposta.status_code == 400


def test_estranei_e_altri_ragazzi_non_vedono_l_iscrizione(
    capo, csq, estraneo, ragazza, piccole_orme
):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    for chi in (csq, estraneo):
        assert (
            _client(chi).get(f"/api/v1/buonacaccia/iscrizioni/{iscrizione.pk}/foto").status_code
            == 404
        )
        assert _client(chi).get(f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}").status_code == 404


# --- Event forms and photo (DEC-161, DEC-162) ---------------------------------------------

DOMANDE = [
    {
        "tipo": "SCELTA_SINGOLA",
        "testo": "Taglia maglietta",
        "opzioni": ["S", "M"],
        "obbligatoria": True,
    },
    {"tipo": "LUNGA", "testo": "Perché vuoi partecipare?", "obbligatoria": True},
    {"tipo": "SI_NO", "testo": "Sai nuotare?"},
    {"tipo": "FOTO", "testo": "Una tua foto", "obbligatoria": True},
]


def _scheda(capo, evento) -> dict:
    scheda = _json(
        capo, "post", "/api/v1/buonacaccia/schede", {"nome": "Piccole Orme", "domande": DOMANDE}
    )
    assert scheda.status_code == 201, scheda.content
    scheda = scheda.json()
    _json(
        capo,
        "put",
        f"/api/v1/buonacaccia/eventi/{evento.pk}/scheda",
        {"versione_id": scheda["ultima"]["id"]},
    )
    return scheda


def test_le_schede_si_salvano_in_versioni(capo):
    scheda = _scheda(capo, _evento_finto(capo))
    url = f"/api/v1/buonacaccia/schede/{scheda['id']}"
    domande = scheda["ultima"]["domande"]
    # Unchanged: the same version.
    assert (
        _json(capo, "put", url, {"nome": "Piccole Orme", "domande": domande}).json()["versioni"]
        == 1
    )
    cambiate = [*domande[:3], {"tipo": "BREVE", "testo": "Allergie?"}]
    nuova = _json(capo, "put", url, {"nome": "Piccole Orme", "domande": cambiate}).json()
    assert nuova["versioni"] == 2
    # The kept questions keep their id: older answers still match.
    assert [d["id"] for d in nuova["ultima"]["domande"][:3]] == [d["id"] for d in domande[:3]]


def _evento_finto(capo):
    evento = Evento(
        titolo="Campetto", tipo=TipoEvento.CAMPO, inizio=_quando(OGGI), fine=_quando(OGGI)
    )
    return servizi.salva_evento(evento, EventoBuonaCaccia(), capo.utente)


def test_scheda_non_valida(capo):
    risposta = _json(
        capo,
        "post",
        "/api/v1/buonacaccia/schede",
        {
            "nome": "X",
            "domande": [{"tipo": "SCELTA_SINGOLA", "testo": "Una sola", "opzioni": ["A"]}],
        },
    )
    assert risposta.status_code == 400


def _foto_grande() -> SimpleUploadedFile:
    from PIL import Image

    immagine = Image.effect_noise((2400, 1800), 120).convert("RGB")
    buffer = io.BytesIO()
    immagine.save(buffer, "PNG")
    return SimpleUploadedFile("IMG_0001.png", buffer.getvalue())


def test_la_famiglia_risponde_e_lo_staff_ricopia(
    capo, altro_capo, genitore, ragazza, piccole_orme, django_capture_on_commit_callbacks
):
    scheda = _scheda(capo, piccole_orme)
    taglia, perche, nuoto, _foto = (d["id"] for d in scheda["ultima"]["domande"])
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    url = f"/api/v1/buonacaccia/iscrizioni/{iscrizione.pk}"
    assert (
        _json(genitore, "put", f"{url}/risposte", {"risposte": {taglia: "XL"}}).status_code == 400
    )
    risposta = _json(ragazza, "put", f"{url}/risposte", {"risposte": {taglia: "M", nuoto: True}})
    assert risposta.json()["risposte_mancanti"] == ["Perché vuoi partecipare?", "Una tua foto"]
    # Who manages the registration may write them too (a paper form); another capo not.
    assert _json(capo, "put", f"{url}/risposte", {"risposte": {taglia: "M"}}).status_code == 200
    assert _json(altro_capo, "put", f"{url}/risposte", {"risposte": {}}).status_code == 403
    # The photo becomes a JPEG of at most 1 MB.
    risposta = _client(genitore).post(f"{url}/foto", {"file": _foto_grande()})
    assert risposta.status_code == 200, risposta.content
    iscrizione.refresh_from_db()
    contenuto = iscrizione.foto.read()
    assert contenuto[:3] == b"\xff\xd8\xff" and len(contenuto) <= 1024 * 1024
    _json(
        genitore, "put", f"{url}/risposte", {"risposte": {taglia: "M", perche: "Mi piace cucinare"}}
    )
    # The presentation: capi only.
    _json(capo, "put", f"{url}/presentazione", {"testo": "Giulia è attenta e curiosa."})
    evento = _client(genitore).get(f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}").json()
    assert evento["iscrizioni"][0]["presentazione"] is None
    assert evento["iscrizioni"][0]["risposte_mancanti"] == []
    assert _client(genitore).get(f"{url}/riepilogo").status_code == 403
    riepilogo = _client(capo).get(f"{url}/riepilogo").json()
    assert [r["risposta"] for r in riepilogo["righe"]] == [
        "M",
        "Mi piace cucinare",
        "",
        "Foto pronta",
    ]
    assert riepilogo["presentazione"] == "Giulia è attenta e curiosa."
    # Filled in on BuonaCaccia: the answers are closed and the photo goes (DEC-584).
    iscrizione.refresh_from_db()
    deposito, nome = iscrizione.foto.storage, iscrizione.foto.name
    with django_capture_on_commit_callbacks(execute=True):
        _json(capo, "put", f"{url}/passi", {"scheda_inviata_il": OGGI.isoformat()})
    iscrizione.refresh_from_db()
    assert not iscrizione.foto and not deposito.exists(nome)
    assert servizi.risposte_mancanti(iscrizione) == []
    # Answers in the personal file of the year; the presentation for the capi only.
    anno = AnnoAssociativo.da_data(timezone.localdate(piccole_orme.inizio))
    for chi, vede in ((genitore, False), (capo, True)):
        testo = (
            _client(chi)
            .get(f"/api/v1/persone/{ragazza.pk}/fascicolo-anno?anno={anno.anno_fine}")
            .content.decode()
        )
        assert "Mi piace cucinare" in testo
        assert ("attenta e curiosa" in testo) == vede
    assert _json(genitore, "put", f"{url}/risposte", {"risposte": {taglia: "S"}}).status_code == 400


def test_la_scheda_in_pdf_prende_il_posto_delle_risposte(
    capo,
    altro_capo,
    genitore,
    estraneo,
    ragazza,
    piccole_orme,
    django_capture_on_commit_callbacks,
):
    scheda = _scheda(capo, piccole_orme)
    taglia = scheda["ultima"]["domande"][0]["id"]
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    url = f"/api/v1/buonacaccia/iscrizioni/{iscrizione.pk}"
    _json(genitore, "put", f"{url}/risposte", {"risposte": {taglia: "M"}})
    _json(capo, "put", f"{url}/presentazione", {"testo": "Attenta."})

    def carica(chi, contenuto=b"%PDF-1.7 scheda"):
        return _client(chi).post(
            f"{url}/scheda-pdf", {"file": SimpleUploadedFile("Giulia.pdf", contenuto)}
        )

    assert carica(genitore).status_code == 403
    assert carica(altro_capo).status_code == 403
    assert carica(capo, b"\x89PNG....").status_code == 400
    dopo = carica(capo).json()
    assert dopo["scheda_pdf"] and dopo["scheda_inviata_il"] == OGGI.isoformat()
    assert dopo["risposte"] == {} and dopo["risposte_mancanti"] == []
    assert dopo["presentazione"] == "Attenta."
    iscrizione.refresh_from_db()
    deposito, nome = iscrizione.scheda_pdf.storage, iscrizione.scheda_pdf.name
    assert "Giulia" not in nome
    # Every capo reads it, logged; never the family.
    letture = AccessoDatoSensibile.objects.filter(categoria=Categoria.BUONACACCIA)
    prima = letture.count()
    assert _client(altro_capo).get(f"{url}/scheda-pdf").status_code == 200
    assert letture.count() == prima + 1
    assert _client(genitore).get(f"{url}/scheda-pdf").status_code == 403
    assert _client(estraneo).get(f"{url}/scheda-pdf").status_code in (403, 404)
    della_famiglia = _client(genitore).get(f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}").json()
    assert della_famiglia["iscrizioni"][0]["vede_scheda_pdf"] is False
    # The step stays while the PDF is there; taken away, its file goes too.
    assert _json(capo, "put", f"{url}/passi", {"scheda_inviata_il": None}).status_code == 400
    with django_capture_on_commit_callbacks(execute=True):
        assert _client(capo).delete(f"{url}/scheda-pdf").json()["scheda_pdf"] is False
    assert not deposito.exists(nome)


# --- Reminders (DEC-158, DEC-160) --------------------------------------------------------


def test_promemoria_allo_staff_e_alla_famiglia_una_volta(capo, genitore, ragazza, piccole_orme):
    # Registered 7 days ago: the deadline is in 2 days, the release form's today.
    _iscrivi(capo, piccole_orme, ragazza, giorni_fa=7)
    mail.outbox.clear()
    assert promemoria(OGGI) > 0
    allo_staff = [m for m in mail.outbox if m.to == ["capo@example.invalid"]]
    assert allo_staff and "caricare la liberatoria" in allo_staff[0].body
    alla_famiglia = [m for m in mail.outbox if m.to == ["genitore@example.invalid"]]
    assert alla_famiglia and "liberatoria" in alla_famiglia[0].body
    mail.outbox.clear()
    assert promemoria(OGGI) == 0


def test_promemoria_dell_ultimo_giorno_per_cancellare(capo, ragazza, piccole_orme):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    iscrizione.liberatoria_ricevuta_il = OGGI
    iscrizione.save()
    mail.outbox.clear()
    promemoria(iscrizione.limite_cancellazione)
    assert any("ultimo giorno per cancellare" in m.body for m in mail.outbox)


# --- Adults and capi training (DEC-164) -------------------------------------------------


def test_formazione_capi_per_la_zona(capogruppo, capo, altro_capo):
    evento = Evento(
        titolo="CFM Campania",
        tipo=TipoEvento.CAMPO,
        inizio=_quando(OGGI + timedelta(days=5)),
        fine=_quando(OGGI + timedelta(days=11)),
        luogo="Sorrento",
    )
    servizi.salva_evento(
        evento,
        EventoBuonaCaccia(formazione_capi=True, tipo_campo=TipoCampoFormazione.CFM),
        altro_capo.utente,
    )
    risposta = _json(
        altro_capo,
        "put",
        f"/api/v1/buonacaccia/eventi/{evento.pk}/partecipanti",
        {"persona_id": altro_capo.pk, "quota_versata": "120.00"},
    )
    assert risposta.status_code == 200
    anno = AnnoAssociativo.da_data(OGGI + timedelta(days=5)).anno_fine
    assert _client(capo).get(f"/api/v1/buonacaccia/formazione?anno={anno}").status_code == 403
    (riga,) = _client(capogruppo).get(f"/api/v1/buonacaccia/formazione?anno={anno}").json()
    assert riga["tipo_campo"] == "Campo di Formazione Metodologica (CFM)"
    assert (riga["luogo"], riga["quota_versata"]) == ("Sorrento", "120.00")
    foglio = _client(capogruppo).get(f"/api/v1/buonacaccia/formazione.xlsx?anno={anno}")
    assert foglio.status_code == 200 and foglio.content[:2] == b"PK"
    # A text that looks like a formula stays a text.
    Evento.objects.filter(pk=evento.pk).update(luogo="=1+1\x0b")
    foglio = _client(capogruppo).get(f"/api/v1/buonacaccia/formazione.xlsx?anno={anno}")
    cella = load_workbook(io.BytesIO(foglio.content)).active["E2"]
    assert (cella.value, cella.data_type) == ("=1+1", "s")
    # In the capo's own calendar, whatever the view.
    from apps.eventi.calendario import eventi_del_calendario

    assert evento in eventi_del_calendario(altro_capo.utente, "unita")


def test_quota_di_formazione_pagata_dal_gruppo(capogruppo, altro_capo):
    """DEC-474: an outflow, only by who keeps the group's cash."""
    from apps.cassa.catalogo import voce_formazione
    from apps.cassa.models import Cassa, TipoCassa

    banca = Cassa.objects.create(
        nome="Conto", tipo=TipoCassa.BANCA, data_saldo_iniziale=INIZIO_ANNO
    )
    evento = Evento(
        titolo="CFT Campania",
        tipo=TipoEvento.CAMPO,
        inizio=_quando(OGGI + timedelta(days=5)),
        fine=_quando(OGGI + timedelta(days=8)),
        luogo="Salerno",
    )
    servizi.salva_evento(
        evento,
        EventoBuonaCaccia(formazione_capi=True, tipo_campo=TipoCampoFormazione.CFT),
        altro_capo.utente,
    )
    url = f"/api/v1/buonacaccia/eventi/{evento.pk}/partecipanti"
    corpo = {"persona_id": altro_capo.pk, "quota_versata": "90", "pagata_dal_gruppo": True}
    assert _json(altro_capo, "put", url, corpo).status_code == 403
    risposta = _json(capogruppo, "put", url, {**corpo, "cassa_id": banca.pk})
    assert risposta.status_code == 200, risposta.content
    uscita = Movimento.objects.get()
    assert (uscita.cassa, uscita.importo) == (banca, Decimal("90"))
    assert uscita.voce_id == voce_formazione(OGGI).id
    (adulto,) = risposta.json()["adulti"]
    assert adulto["pagata_dal_gruppo"] is True
    # The capo changes only the amount: reversed and recorded again, still the group's.
    _json(altro_capo, "put", url, {"persona_id": altro_capo.pk, "quota_versata": "100"})
    assert banca.saldo() == Decimal("-100")
    _json(capogruppo, "put", url, {**corpo, "pagata_dal_gruppo": False, "quota_versata": "100"})
    assert banca.saldo() == 0


def test_quota_versata_solo_per_la_formazione(capo, piccole_orme):
    risposta = _json(
        capo,
        "put",
        f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}/partecipanti",
        {"persona_id": capo.pk, "quota_versata": "10"},
    )
    assert risposta.status_code == 400


# --- Data subjects' rights (DEC-102) --------------------------------------------------------


def test_esportazione_e_cancellazione(capo, ragazza, piccole_orme):
    from apps.diritti.servizi import cancella, fascicolo

    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    iscrizione.presentazione = "Brava"
    iscrizione.save()
    (riga,) = fascicolo(ragazza)["eventi_buonacaccia"]
    assert riga["Presentazione dello staff"] == "Brava"
    cancella(ragazza)
    assert not IscrizioneBuonaCaccia.objects.exists()


def test_i_file_della_liberatoria_si_tolgono_appena_decisa(capo, genitore, ragazza, piccole_orme):
    """Kept only as long as needed (DEC-200): the signed file goes at the outcome, the
    blank form once validated; dates and outcome stay."""
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    url = f"/api/v1/buonacaccia/iscrizioni/{iscrizione.pk}"
    _client(capo).post(f"{url}/liberatoria", {"file": SimpleUploadedFile("a.pdf", PDF)})
    _client(genitore).post(f"{url}/liberatoria-firmata", {"file": SimpleUploadedFile("b.pdf", PDF)})
    _json(capo, "put", f"{url}/passi", {"liberatoria_caricata_il": OGGI.isoformat()})
    dati = _json(
        capo, "post", f"{url}/esito-liberatoria", {"esito": "RIGETTATA", "motivo": "Firma"}
    ).json()
    assert dati["liberatoria_firmata"] is False and dati["liberatoria_da_firmare"] is True
    _client(genitore).post(f"{url}/liberatoria-firmata", {"file": SimpleUploadedFile("c.pdf", PDF)})
    _json(capo, "put", f"{url}/passi", {"liberatoria_caricata_il": OGGI.isoformat()})
    dati = _json(capo, "post", f"{url}/esito-liberatoria", {"esito": "VALIDATA"}).json()
    assert dati["liberatoria_firmata"] is False and dati["liberatoria_da_firmare"] is False
    assert dati["esito_liberatoria"] == "VALIDATA" and dati["liberatoria_ricevuta_il"]


# --- What is missing, one count (DEC-394) ----------------------------------------------------


def test_senza_scheda_e_senza_quota_manca_solo_la_liberatoria(capo, ragazza, piccole_orme):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    assert servizi.mancanti(iscrizione) == ["liberatoria"]
    dati = _client(capo).get(f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}").json()
    assert dati["iscrizioni"][0]["mancanti"] == ["liberatoria"]


def test_con_la_quota_serve_il_pagamento(capo, ragazza, piccole_orme):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza, importo=Decimal("10"), scadenza_quota=OGGI)
    assert "pagamento" in servizi.mancanti(iscrizione)
    iscrizione.pagata_il = OGGI
    iscrizione.save()
    assert "pagamento" not in servizi.mancanti(iscrizione)


def test_promemoria_senza_quota_non_chiede_il_pagamento(capo, ragazza, piccole_orme):
    _iscrivi(capo, piccole_orme, ragazza, giorni_fa=7)
    mail.outbox.clear()
    promemoria(OGGI)
    allo_staff = [m for m in mail.outbox if m.to == ["capo@example.invalid"]]
    assert allo_staff and "pagare la quota" not in allo_staff[0].body


# --- The real date of each step (DEC-392) ------------------------------------------------------


def _passi(chi, iscrizione, **date_):
    return _json(chi, "put", f"/api/v1/buonacaccia/iscrizioni/{iscrizione.pk}/passi", date_)


def test_passo_con_la_data_reale_corretta_e_tolta(capo, ragazza, piccole_orme):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    passata = OGGI - timedelta(days=30)
    assert _passi(capo, iscrizione, pagata_il=str(passata)).status_code == 200
    iscrizione.refresh_from_db()
    assert iscrizione.pagata_il == passata
    assert _passi(capo, iscrizione, pagata_il=str(OGGI)).status_code == 200
    assert _passi(capo, iscrizione, pagata_il=None).status_code == 200
    iscrizione.refresh_from_db()
    assert iscrizione.pagata_il is None


def test_passo_mai_nel_futuro(capo, ragazza, piccole_orme):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    domani = OGGI + timedelta(days=1)
    risposta = _passi(capo, iscrizione, liberatoria_ricevuta_il=str(domani))
    assert risposta.status_code == 400
    assert "futuro" in risposta.json()["detail"]


def test_senza_quota_il_pagamento_non_crea_movimenti(capo, ragazza, piccole_orme):
    iscrizione = _iscrivi(capo, piccole_orme, ragazza)
    _passi(capo, iscrizione, pagata_il=str(OGGI))
    assert not Movimento.objects.exists()


def test_pagata_dal_gruppo_e_un_uscita(capo, ragazza, piccole_orme):
    """DEC-473: the group's money paid to BuonaCaccia, from PayPal by default."""
    from apps.cassa.catalogo import voce_attivita
    from apps.cassa.models import Cassa, TipoCassa

    Cassa.objects.create(nome="Conto", tipo=TipoCassa.BANCA, data_saldo_iniziale=INIZIO_ANNO)
    paypal = Cassa.objects.create(
        nome="PayPal", tipo=TipoCassa.PAYPAL, data_saldo_iniziale=INIZIO_ANNO
    )
    iscrizione = _iscrivi(
        capo, piccole_orme, ragazza, importo=Decimal("35"), scadenza_quota=OGGI + timedelta(days=9)
    )
    ieri = OGGI - timedelta(days=1)
    assert _passi(capo, iscrizione, pagata_il=str(ieri)).status_code == 200
    uscita = Movimento.objects.get()
    assert (uscita.cassa, uscita.importo, uscita.data) == (paypal, Decimal("35"), ieri)
    assert uscita.voce_id == voce_attivita(ieri).id and uscita.evento == piccole_orme
    # Another date: reversed and recorded again; taken away: reversed.
    assert _passi(capo, iscrizione, pagata_il=str(OGGI)).status_code == 200
    assert paypal.saldo() == Decimal("-35")
    assert _passi(capo, iscrizione, pagata_il=None).status_code == 200
    assert paypal.saldo() == 0


# --- Hours, changes, link (DEC-389, DEC-391) -----------------------------------------------


def _dati_evento(**altri) -> dict:
    giorno = OGGI + timedelta(days=30)
    return {
        "titolo": "Capi Squadriglia",
        "inizio": _quando(giorno).isoformat(),
        "fine": _quando(giorno + timedelta(days=2)).isoformat(),
        "luogo": "Salerno",
        "tipologia_id": tipologia_altro().pk,
        **altri,
    }


def test_evento_con_il_solo_giorno(capo):
    risposta = _json(
        capo,
        "post",
        "/api/v1/buonacaccia/eventi",
        _dati_evento(senza_ora_inizio=True, senza_ora_fine=True),
    )
    assert risposta.status_code == 201, risposta.content
    evento = Evento.objects.get(pk=risposta.json()["id"])
    inizio = timezone.localtime(evento.inizio)
    fine = timezone.localtime(evento.fine)
    assert (inizio.hour, inizio.minute) == (0, 0)
    assert (fine.hour, fine.minute) == (23, 59)
    # It stays under way for all of its last day.
    assert fine.date() == OGGI + timedelta(days=32)
    testo = ics([evento])
    assert f"DTSTART;VALUE=DATE:{inizio:%Y%m%d}" in testo
    assert f"DTEND;VALUE=DATE:{OGGI + timedelta(days=33):%Y%m%d}" in testo


def test_solo_l_ora_di_inizio(capo):
    risposta = _json(capo, "post", "/api/v1/buonacaccia/eventi", _dati_evento(senza_ora_fine=True))
    evento = Evento.objects.get(pk=risposta.json()["id"])
    assert timezone.localtime(evento.inizio).hour == 9
    assert not evento.senza_ora_inizio and evento.senza_ora_fine
    assert "DTSTART:" in ics([evento])
    assert "09:00" in quando_in_email(evento)
    assert "23:59" not in quando_in_email(evento)


def test_giorno_nelle_email_in_ora_italiana(capo, ragazza):
    # At midnight in Italy it is still the day before in UTC.
    giorno = OGGI + timedelta(days=30)
    risposta = _json(
        capo,
        "post",
        "/api/v1/buonacaccia/eventi",
        _dati_evento(senza_ora_inizio=True, inizio=_quando(giorno).isoformat()),
    )
    evento = Evento.objects.get(pk=risposta.json()["id"])
    mail.outbox.clear()
    iscrizione = _iscrivi(capo, evento, ragazza)
    mail.outbox.clear()
    iscritto(iscrizione)
    assert any(f"{giorno:%d/%m/%Y}" in m.body for m in mail.outbox)


def test_modifica_dell_evento_avvisa_gli_invitati(
    capo, ragazza, piccole_orme, genitore, django_capture_on_commit_callbacks
):
    _iscrivi(capo, piccole_orme, ragazza)
    mail.outbox.clear()
    dati = _dati_evento(titolo=piccole_orme.titolo, senza_ora_fine=True, luogo="Avellino")
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _json(capo, "put", f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}", dati)
    assert risposta.status_code == 200, risposta.content
    piccole_orme.refresh_from_db()
    assert piccole_orme.luogo == "Avellino" and piccole_orme.senza_ora_fine
    assert any(m.to == ["genitore@example.invalid"] for m in mail.outbox)


def test_link_dell_evento_solo_https_e_per_chi_vede_l_evento(capo, ragazza, piccole_orme, genitore):
    _iscrivi(capo, piccole_orme, ragazza)
    url = f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}"
    sbagliato = _dati_evento(titolo=piccole_orme.titolo, link="javascript:alert(1)")
    assert _json(capo, "put", url, sbagliato).status_code == 400
    giusto = _dati_evento(titolo=piccole_orme.titolo, link="https://buonacaccia.example/evento/1")
    assert _json(capo, "put", url, giusto).status_code == 200
    assert _client(genitore).get(url).json()["link"].endswith("/evento/1")
    assert _client(ragazza).get(url).json()["link"].endswith("/evento/1")


def test_registra_solo_per_chi_puo(capo, capogruppo, coca, piccole_orme):
    url = f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}"
    assert _client(capo).get(url).json()["puo_iscrivere"] is True
    assert _client(capogruppo).get(url).json()["puo_iscrivere"] is True
    senza_servizio = crea_capo("Senza", "Servizio", "senza@example.invalid")
    assert _client(senza_servizio).get(url).json()["puo_iscrivere"] is False


def test_eventi_gia_inseriti_a_mezzanotte_passano_a_senza_ora(capo, piccole_orme):
    from importlib import import_module

    from django.apps import apps

    mezzanotte = timezone.localtime(piccole_orme.inizio).replace(hour=0, minute=0)
    Evento.objects.filter(pk=piccole_orme.pk).update(
        inizio=mezzanotte, fine=mezzanotte + timedelta(days=2)
    )
    modulo = import_module("apps.eventi.migrations.0011_senza_ora")
    modulo.eventi_a_mezzanotte_senza_ora(apps, None)
    piccole_orme.refresh_from_db()
    assert piccole_orme.senza_ora_inizio and piccole_orme.senza_ora_fine
    assert timezone.localtime(piccole_orme.fine).hour == 23


# --- Several registrations at once (DEC-395, DEC-396) -----------------------------------------


def _insieme(chi, evento, persone, **altri):
    return _json(
        chi,
        "post",
        f"/api/v1/buonacaccia/eventi/{evento.pk}/iscrizioni-insieme",
        {"persone": [p.pk for p in persone], "iscritto_il": str(OGGI), **altri},
    )


def test_chi_si_puo_iscrivere_con_la_sua_unita(capo, ragazza, csq, piccole_orme, reparto):
    url = f"/api/v1/buonacaccia/eventi/{piccole_orme.pk}/iscrivibili"
    elenco = _client(capo).get(url).json()
    assert {p["id"] for p in elenco} == {ragazza.pk, csq.pk}
    assert all(p["unita"] == str(reparto) for p in elenco)
    _iscrivi(capo, piccole_orme, ragazza)
    assert {p["id"] for p in _client(capo).get(url).json()} == {csq.pk}
    senza_servizio = crea_capo("Senza", "Servizio", "senza@example.invalid")
    assert _client(senza_servizio).get(url).json() == []


def test_piu_iscrizioni_insieme_con_un_email_per_famiglia(capo, ragazza, csq, piccole_orme):
    mail.outbox.clear()
    risposta = _insieme(capo, piccole_orme, [ragazza, csq], stato="IN_ATTESA")
    assert risposta.status_code == 201, risposta.content
    assert {i["persona_id"] for i in risposta.json()} == {ragazza.pk, csq.pk}
    iscrizioni = IscrizioneBuonaCaccia.objects.filter(partecipazione__evento=piccole_orme)
    assert iscrizioni.count() == 2
    assert all(i.stato == StatoIscrizione.IN_ATTESA and not i.link_gestione for i in iscrizioni)


def test_insieme_tutte_o_nessuna(capo, ragazza, csq, piccole_orme):
    _iscrivi(capo, piccole_orme, ragazza)
    risposta = _insieme(capo, piccole_orme, [ragazza, csq])
    assert risposta.status_code == 400
    assert f"{ragazza.nome} {ragazza.cognome}" in risposta.json()["detail"]
    # Nothing saved for the other one either.
    assert not IscrizioneBuonaCaccia.objects.filter(partecipazione__persona=csq).exists()


def test_insieme_solo_chi_si_gestisce(capo, ragazza, piccole_orme, gruppo, coca):
    altro = crea_capo("Altro", "Staff", "altro@example.invalid")
    assert _insieme(altro, piccole_orme, [ragazza]).status_code == 403
    assert _insieme(capo, piccole_orme, []).status_code == 400


def test_unita_accanto_ai_nomi(capo, capogruppo, ragazza, reparto):
    persone = {p["id"]: p for p in _client(capogruppo).get("/api/v1/persone").json()}
    assert persone[ragazza.pk]["unita"] == str(reparto)
    capi = {p["id"]: p for p in _client(capogruppo).get("/api/v1/capi").json()}
    assert "Co.Ca." in capi[capo.pk]["unita"]
