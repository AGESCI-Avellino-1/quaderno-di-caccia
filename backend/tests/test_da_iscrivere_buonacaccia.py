"""Who is to be registered on BuonaCaccia (DEC-565): who prepares it, the capo unità, the
outcomes, the list and its PDF, the reminders, the data subject's rights."""

import importlib
import io
import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pikepdf
import pytest
from auditlog.models import LogEntry
from django.apps import apps
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import Client

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.buonacaccia import archivio, da_iscrivere, servizi, stampa_da_iscrivere
from apps.buonacaccia.avvisi import promemoria_iscrizioni
from apps.buonacaccia.models import (
    DaIscrivere,
    EventoBuonaCaccia,
    IscrizioneBuonaCaccia,
    QuotaFormazione,
    StatoIscrizione,
    TipologiaBuonaCaccia,
)
from apps.diritti.servizi import cancella, fascicolo
from apps.eventi.calendario import eventi_del_calendario
from apps.eventi.models import Evento, StatoPartecipazione, TipoEvento
from apps.impostazioni.models import EmailInCoda
from apps.organizzazione.models import Incarico, RuoloIncarico, TipoUnita, Unita
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db

ROMA = ZoneInfo("Europe/Rome")
OGGI = date.today()
BC = "/api/v1/buonacaccia"
LINK = "https://buonacaccia.example/evento?id=1&tipo=2"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _json(chi, metodo, url, dati=None):
    return getattr(_client(chi), metodo)(url, dati or {}, content_type="application/json")


def _evento(capo, soci=None, titolo="Campo di specialità", tra=30, **campi) -> Evento:
    giorno = OGGI + timedelta(days=tra)
    evento = Evento(
        titolo=titolo,
        tipo=TipoEvento.CAMPO,
        inizio=datetime.combine(giorno, time(9), ROMA),
        fine=datetime.combine(giorno + timedelta(days=2), time(17), ROMA),
        luogo="Base di prova",
    )
    dettagli = EventoBuonaCaccia(tipologia=TipologiaBuonaCaccia.objects.get(nome="Altro"), **campi)
    return servizi.salva_evento(evento, dettagli, capo.utente, soci)


def _aggiungi(evento, capo, *scelte) -> None:
    """Each choice: a person, or a person with their capo unità."""
    coppie = [s if isinstance(s, tuple) else (s, None) for s in scelte]
    da_iscrivere.aggiungi(evento, [(p.pk, c.pk if c else None) for p, c in coppie], capo.utente)


def _voce(evento, persona) -> DaIscrivere:
    return DaIscrivere.objects.get(evento=evento, persona=persona)


def _esito(chi, voce, esito, **dati):
    return _json(chi, "post", f"{BC}/da-iscrivere/{voce.pk}/esito", {"esito": esito, **dati})


def _codice(persona, codice) -> None:
    persona.codice_socio = codice
    persona.save()


def _partecipa(evento, persona) -> bool:
    return evento.partecipazioni.filter(
        persona=persona, stato=StatoPartecipazione.INVITATO
    ).exists()


def _membro(nome, cognome, unita, anni, login=None) -> Persona:
    persona = crea_persona(nome, cognome, login, data_nascita=nato_anni_fa(anni))
    Appartenenza.objects.create(
        persona=persona, unita=unita, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    return persona


def _nomina(persona, unita, ruolo=RuoloIncarico.CAPO_UNITA) -> Incarico:
    return Incarico.objects.create(
        persona=persona, ruolo=ruolo, unita=unita, data_inizio=INIZIO_ANNO
    )


@pytest.fixture
def clan(gruppo) -> Unita:
    return Unita.objects.create(gruppo=gruppo, nome="Clan Prova", tipo=TipoUnita.CLAN_FUOCO)


@pytest.fixture
def rover(clan):
    return _membro("Luca", "Rover", clan, 19, "luca@example.invalid")


@pytest.fixture
def capo_clan(clan, coca):
    persona = crea_capo("Paola", "Clan", "paola@example.invalid")
    _nomina(persona, clan)
    return persona


@pytest.fixture
def capo_in_attesa(coca):
    persona = crea_capo("Nuovo", "Entrato", "nuovo@example.invalid")
    _codice(persona, "9000000031")
    return persona


# --- Who may ---------------------------------------------------------------------------------


def test_ogni_capo_fa_tutto_gli_altri_niente(
    capo, capo_clan, capogruppo, capo_in_attesa, csq, ragazza, genitore, estraneo, rover
):
    evento = _evento(capo)
    _aggiungi(evento, capo, (csq, capo))
    voce = _voce(evento, csq)
    chiamate = [
        ("get", f"{BC}/da-iscrivere", None),
        ("get", f"{BC}/da-iscrivere.pdf", None),
        ("get", f"{BC}/eventi/{evento.pk}/da-iscrivere/candidati", None),
        ("get", f"{BC}/eventi/{evento.pk}/da-iscrivere/esclusi", None),
        ("put", f"{BC}/eventi/{evento.pk}/destinatari-promemoria", {"persone": [capo.pk]}),
        (
            "post",
            f"{BC}/eventi/{evento.pk}/da-iscrivere",
            {"persone": [{"persona_id": ragazza.pk, "capo_unita_id": capo.pk}]},
        ),
        ("put", f"{BC}/da-iscrivere/{voce.pk}", {"capo_unita_id": capo.pk}),
        ("post", f"{BC}/da-iscrivere/{voce.pk}/esito", {"esito": "NON_AMMESSO"}),
        ("delete", f"{BC}/da-iscrivere/{voce.pk}", None),
    ]
    for chi in (capo_in_attesa, csq, ragazza, genitore, estraneo, rover):
        for metodo, url, dati in chiamate:
            assert _json(chi, metodo, url, dati).status_code == 403, (chi, metodo, url)
        assert _client(chi).get("/api/v1/io").json()["da_iscrivere_buonacaccia"] is False
    assert DaIscrivere.objects.count() == 1
    # The capo of another unit and a capogruppo, for a ragazza who is not theirs.
    for chi in (capo_clan, capogruppo):
        for metodo, url, dati in chiamate[:6]:
            assert _json(chi, metodo, url, dati).status_code in (200, 201), (chi, url)
        sua = _voce(evento, ragazza)
        base = f"{BC}/da-iscrivere/{sua.pk}"
        assert _json(chi, "put", base, {"capo_unita_id": capo.pk}).status_code == 200
        assert _json(chi, "delete", base).status_code == 204
        assert _client(chi).get("/api/v1/io").json()["da_iscrivere_buonacaccia"] is True
    assert _esito(capo_clan, voce, "AMMESSO").status_code == 200


def test_senza_accesso_401(client):
    assert client.get(f"{BC}/da-iscrivere").status_code == 401


def test_nel_dettaglio_solo_per_i_capi(capo, capo_in_attesa, ragazza, genitore, rover):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo))
    da_iscrivere.imposta_destinatari(evento, [capo.pk])
    dettaglio = _client(capo).get(f"{BC}/eventi/{evento.pk}").json()
    assert [v["persona"] for v in dettaglio["da_iscrivere"]] == ["Esploratrice Giulia"]
    assert [p["id"] for p in dettaglio["destinatari_promemoria"]] == [capo.pk]
    assert dettaglio["puo_gestire_da_iscrivere"] is True
    # An adult member and a capo not yet in BuonaStrada open the event, without the list.
    for chi in (rover, capo_in_attesa):
        dettaglio = _client(chi).get(f"{BC}/eventi/{evento.pk}").json()
        assert dettaglio["da_iscrivere"] == dettaglio["destinatari_promemoria"] == []
        assert dettaglio["puo_gestire_da_iscrivere"] is False
    assert _client(genitore).get(f"{BC}/eventi/{evento.pk}").status_code == 404


def test_il_link_di_gestione_resta_riservato(capo, capo_clan, ragazza):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo))
    risposta = _esito(capo_clan, _voce(evento, ragazza), "AMMESSO").json()
    iscrizione = risposta["iscrizioni"][0]
    assert iscrizione["link_gestione"] is None and iscrizione["puo_gestire"] is False
    url = f"{BC}/iscrizioni/{iscrizione['id']}"
    assert _json(capo_clan, "put", url, {"link_gestione": LINK}).status_code == 403
    assert _json(capo, "put", url, {"link_gestione": LINK}).status_code == 200


# --- The capo unità --------------------------------------------------------------------------


def test_capo_unita_solo_tra_quelli_in_carica_della_sua_unita(
    capo, capo_clan, ragazza, reparto, gruppo, coca
):
    staff = crea_capo("Sandro", "Staff", "staff@example.invalid")
    _nomina(staff, reparto, RuoloIncarico.STAFF)
    gemello = Unita.objects.create(gruppo=gruppo, nome="Reparto Due", tipo=TipoUnita.REPARTO)
    collegato = crea_capo("Carla", "Collegata", "carla@example.invalid")
    _nomina(collegato, gemello)
    reparto.collegata_a, gemello.collegata_a = gemello, reparto
    reparto.save()
    gemello.save()
    passato = crea_capo("Piero", "Passato", "piero@example.invalid")
    vecchio = _nomina(passato, reparto)
    vecchio.data_fine = OGGI - timedelta(days=1)
    vecchio.save()
    evento = _evento(capo)
    candidati = _client(capo).get(f"{BC}/eventi/{evento.pk}/da-iscrivere/candidati").json()
    sua = next(c for c in candidati if c["id"] == ragazza.pk)
    assert sua["capi_unita"] == [{"id": capo.pk, "nome": "Capo Anna"}] and not sua["e_capo"]
    with pytest.raises(ValidationError, match="scegli il capo unità"):
        _aggiungi(evento, capo, ragazza)
    for altro in (staff, collegato, passato, capo_clan):
        with pytest.raises(ValidationError, match="in carica della sua unità"):
            _aggiungi(evento, capo, (ragazza, altro))
    _aggiungi(evento, capo, (ragazza, capo))
    voce = _voce(evento, ragazza)
    risposta = _json(capo, "put", f"{BC}/da-iscrivere/{voce.pk}", {"capo_unita_id": staff.pk})
    assert risposta.status_code == 400
    secondo = crea_capo("Dina", "Diarchia")
    _nomina(secondo, reparto)
    risposta = _json(capo, "put", f"{BC}/da-iscrivere/{voce.pk}", {"capo_unita_id": secondo.pk})
    assert risposta.json()["da_iscrivere"][0]["capo_unita"] == "Diarchia Dina"


def test_unita_senza_capi_unita_e_capi_senza_capo_unita(capo, rover, clan):
    evento = _evento(capo)
    with pytest.raises(ValidationError, match="non ha capi unità in carica"):
        _aggiungi(evento, capo, (rover, capo))
    _aggiungi(evento, capo, (capo, capo))
    voce = _voce(evento, capo)
    assert voce.capo_unita is None
    risposta = _json(capo, "put", f"{BC}/da-iscrivere/{voce.pk}", {"capo_unita_id": capo.pk})
    assert risposta.status_code == 400


# --- Adding ----------------------------------------------------------------------------------


def test_si_aggiungono_tutte_o_nessuna(capo, ragazza, csq, estraneo):
    evento = _evento(capo, eta_minima=14)
    with pytest.raises(ValidationError, match="Esploratrice Giulia: .*il minimo è 14"):
        _aggiungi(evento, capo, (csq, capo), (ragazza, capo))
    assert not DaIscrivere.objects.exists()
    with pytest.raises(ValidationError, match="non è un socio"):
        _aggiungi(_evento(capo), capo, (estraneo, capo))
    with pytest.raises(ValidationError, match="due volte"):
        _aggiungi(evento, capo, (csq, capo), (csq, capo))
    with pytest.raises(ValidationError, match="almeno una"):
        _aggiungi(evento, capo)
    _aggiungi(evento, capo, (csq, capo), capo)
    assert DaIscrivere.objects.count() == 2
    with pytest.raises(ValidationError, match="già tra le persone da iscrivere"):
        _aggiungi(evento, capo, (csq, capo))
    candidati = _client(capo).get(f"{BC}/eventi/{evento.pk}/da-iscrivere/candidati").json()
    assert {c["id"] for c in candidati}.isdisjoint({csq.pk, capo.pk, ragazza.pk})


def test_chi_non_si_puo_aggiungere_ha_il_motivo(capo, ragazza, capo_clan):
    evento = _evento(capo)
    url = f"{BC}/eventi/{evento.pk}/da-iscrivere"
    dettagli = evento.buonacaccia
    dettagli.livello_minimo = 2
    dettagli.save()
    Persona.objects.filter(pk=capo.pk).update(livello_formazione=1)
    Persona.objects.filter(pk=capo_clan.pk).update(livello_formazione=2)
    _aggiungi(evento, capo, (ragazza, capo))
    motivi = {e["id"]: e["motivo"] for e in _client(capo).get(f"{url}/esclusi").json()}
    assert motivi[capo.pk] == "ha il livello di formazione 1, il minimo è 2."
    assert motivi[ragazza.pk] == "è già tra le persone da iscrivere."
    candidati = {c["id"] for c in _client(capo).get(f"{url}/candidati").json()}
    assert capo_clan.pk in candidati
    # Every member is in one of the two lists, never in both.
    assert candidati.isdisjoint(motivi)
    assert candidati | set(motivi) == set(servizi.soci_del_gruppo().values_list("pk", flat=True))
    evento.annullato_il = datetime.now(ROMA)
    evento.save()
    assert _client(capo).get(f"{url}/esclusi").json() == []


def test_non_si_aggiunge_a_un_evento_annullato_o_finito(capo, ragazza):
    finito = _evento(capo, tra=-10)
    annullato = _evento(capo)
    annullato.annullato_il = datetime.now(ROMA)
    annullato.save()
    for evento, motivo in ((finito, "finito"), (annullato, "annullato")):
        with pytest.raises(ValidationError, match=motivo):
            _aggiungi(evento, capo, (ragazza, capo))
        url = f"{BC}/eventi/{evento.pk}/da-iscrivere/candidati"
        assert _client(capo).get(url).json() == []


def test_chi_non_e_piu_iscritto_si_riaggiunge(capo, ragazza, capo_clan):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo), capo_clan)
    voce = _voce(evento, ragazza)
    _esito(capo, voce, "AMMESSO")
    with pytest.raises(ValidationError, match="già iscritto"):
        _aggiungi(evento, capo, (ragazza, capo))
    iscrizione = IscrizioneBuonaCaccia.objects.get()
    servizi.chiudi(iscrizione, StatoIscrizione.CANCELLATA, OGGI, capo.utente)
    _aggiungi(evento, capo, (ragazza, capo))
    voce.refresh_from_db()
    assert (voce.esito, voce.esito_il, voce.esito_di) == ("", None, None)
    # Open again it is in the event's page, though the cancelled registration is there too.
    dettaglio = _client(capo).get(f"{BC}/eventi/{evento.pk}").json()
    assert [v["persona_id"] for v in dettaglio["da_iscrivere"]] == [capo_clan.pk, ragazza.pk]
    assert dettaglio["iscrizioni"][0]["stato"] == "CANCELLATA"
    # A capo on the waiting list is not added again; one refused is.
    adulto = _voce(evento, capo_clan)
    _esito(capo, adulto, "IN_ATTESA")
    with pytest.raises(ValidationError, match="lista d'attesa"):
        _aggiungi(evento, capo, capo_clan)
    _esito(capo, adulto, "NON_AMMESSO")
    _aggiungi(evento, capo, capo_clan)
    adulto.refresh_from_db()
    assert adulto.esito == ""


def test_si_toglie_e_si_cambia_solo_senza_esito(capo, ragazza):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo), capo)
    voce = _voce(evento, ragazza)
    _esito(capo, voce, "NON_AMMESSO")
    url = f"{BC}/da-iscrivere/{voce.pk}"
    assert _json(capo, "delete", url).status_code == 400
    assert _json(capo, "put", url, {"capo_unita_id": capo.pk}).status_code == 400
    url = f"{BC}/da-iscrivere/{_voce(evento, capo).pk}"
    assert _json(capo, "delete", url).status_code == 204
    assert _json(capo, "delete", url).status_code == 404


# --- Outcomes --------------------------------------------------------------------------------


@pytest.mark.parametrize("esito", ["AMMESSO", "IN_ATTESA"])
def test_minorenne_iscritto(
    capo, capo_clan, ragazza, genitore, esito, django_capture_on_commit_callbacks
):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo))
    voce = _voce(evento, ragazza)
    assert mail.outbox == []  # the family is told only once registered
    ieri = OGGI - timedelta(days=1)
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _esito(capo_clan, voce, esito, il=ieri.isoformat())
    assert risposta.status_code == 200
    iscrizione = IscrizioneBuonaCaccia.objects.get()
    assert (iscrizione.stato, iscrizione.iscritto_il) == (esito, ieri)
    voce.refresh_from_db()
    assert (voce.esito, voce.esito_il, voce.esito_di) == (esito, ieri, capo_clan.utente)
    assert sorted(m.to[0] for m in mail.outbox) == [
        "genitore@example.invalid",
        "giulia@example.invalid",
    ]
    # From here on the registration tells how things are, not the entry.
    assert risposta.json()["da_iscrivere"] == []
    assert [i["stato"] for i in risposta.json()["iscrizioni"]] == [esito]
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _esito(capo, voce, "NON_AMMESSO")
    assert risposta.status_code == 400 and "nella sua scheda" in risposta.json()["detail"]
    assert len(mail.outbox) == 2 and IscrizioneBuonaCaccia.objects.count() == 1


def test_minorenne_non_ammesso(capo, ragazza, genitore, django_capture_on_commit_callbacks):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo))
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _esito(capo, _voce(evento, ragazza), "NON_AMMESSO")
    voce = risposta.json()["da_iscrivere"][0]
    assert (voce["esito"], voce["esito_il"]) == ("NON_AMMESSO", OGGI.isoformat())
    assert not IscrizioneBuonaCaccia.objects.exists() and mail.outbox == []
    assert not evento.partecipazioni.exists()


def test_data_futura_e_evento_annullato(capo, ragazza):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo), capo)
    domani = (OGGI + timedelta(days=1)).isoformat()
    for persona in (ragazza, capo):
        for esito in ("AMMESSO", "IN_ATTESA", "NON_AMMESSO"):
            risposta = _esito(capo, _voce(evento, persona), esito, il=domani)
            assert risposta.status_code == 400 and "futuro" in risposta.json()["detail"]
    evento.annullato_il = datetime.now(ROMA)
    evento.save()
    assert _esito(capo, _voce(evento, capo), "AMMESSO").status_code == 400
    assert not DaIscrivere.objects.exclude(esito="").exists()


def test_conta_l_eta_del_giorno_dell_iscrizione(capo, reparto):
    """Eighteen since yesterday, registered three days ago: the staff's registration."""
    appena = _membro("Nino", "Diciotto", reparto, 17)
    oggi = OGGI if (OGGI.month, OGGI.day) != (3, 1) else OGGI + timedelta(days=1)
    appena.data_nascita = (oggi - timedelta(days=1)).replace(year=oggi.year - 18)
    appena.save()
    evento = _evento(capo)
    _aggiungi(evento, capo, (appena, capo))
    tre_giorni_fa = (OGGI - timedelta(days=3)).isoformat()
    assert _esito(capo, _voce(evento, appena), "AMMESSO", il=tre_giorni_fa).status_code == 200
    assert IscrizioneBuonaCaccia.objects.get().partecipazione.persona == appena


def test_adulto_dall_attesa_ad_ammesso_e_ritorno(
    capo, capo_clan, rover, django_capture_on_commit_callbacks
):
    evento = _evento(capo)
    _aggiungi(evento, capo, (rover, capo_clan), capo)
    for persona in (rover, capo):
        voce = _voce(evento, persona)
        for esito, partecipa in (
            ("IN_ATTESA", False),
            ("AMMESSO", True),
            ("AMMESSO", True),
            ("NON_AMMESSO", False),
            ("AMMESSO", True),
            ("IN_ATTESA", False),
        ):
            with django_capture_on_commit_callbacks(execute=True):
                risposta = _esito(capo, voce, esito)
            assert risposta.status_code == 200
            assert _partecipa(evento, persona) is partecipa
            mostrate = {v["persona_id"]: v["esito"] for v in risposta.json()["da_iscrivere"]}
            assert mostrate[persona.pk] == esito
    assert mail.outbox == [] and not IscrizioneBuonaCaccia.objects.exists()


def test_la_quota_di_formazione_non_si_perde(capo, capogruppo):
    evento = _evento(capo, formazione_capi=True, tipo_campo="CFM")
    _aggiungi(evento, capo, capo)
    voce = _voce(evento, capo)
    _esito(capo, voce, "AMMESSO")
    url = f"{BC}/eventi/{evento.pk}/partecipanti"
    quota = {"persona_id": capo.pk, "quota_versata": "80.00"}
    assert _json(capo, "put", url, quota).status_code == 200
    # Admitted again (another date): the fee stays.
    assert _esito(capo, voce, "AMMESSO", il=OGGI.isoformat()).status_code == 200
    assert QuotaFormazione.objects.get().importo == Decimal("80.00")
    for esito in ("IN_ATTESA", "NON_AMMESSO"):
        risposta = _esito(capo, voce, esito)
        assert risposta.status_code == 400 and "prima togli la quota" in risposta.json()["detail"]
    assert _partecipa(evento, capo)
    assert _json(capo, "put", url, {"persona_id": capo.pk}).status_code == 200
    assert _esito(capo, voce, "NON_AMMESSO").status_code == 200
    assert not _partecipa(evento, capo)


def test_le_vie_di_sempre_chiudono_la_voce(capo, capogruppo, capo_clan, ragazza, csq):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo), (csq, capo), capo_clan)
    dati = {"iscritto_il": OGGI.isoformat(), "stato": "IN_ATTESA"}
    url = f"{BC}/eventi/{evento.pk}"
    assert (
        _json(capo, "post", f"{url}/iscrizioni", {"persona_id": ragazza.pk, **dati}).status_code
        == 201
    )
    risposta = _json(capo, "post", f"{url}/iscrizioni-insieme", {"persone": [csq.pk], **dati})
    assert risposta.status_code == 201
    assert _voce(evento, ragazza).esito == _voce(evento, csq).esito == "IN_ATTESA"
    partecipa = {"persona_id": capo_clan.pk}
    assert _json(capo_clan, "put", f"{url}/partecipanti", partecipa).status_code == 200
    assert _voce(evento, capo_clan).esito == "AMMESSO"
    assert _client(capo).get(f"{BC}/da-iscrivere").json() == []
    # No longer taking part: the entry goes too, and they may be added again.
    partecipa["partecipa"] = False
    assert _json(capo_clan, "put", f"{url}/partecipanti", partecipa).status_code == 200
    assert not DaIscrivere.objects.filter(persona=capo_clan).exists()
    _aggiungi(evento, capo, capo_clan)


def test_chi_dice_che_non_partecipa(capo, capo_clan):
    evento = _evento(capo)
    _aggiungi(evento, capo, capo_clan)
    _esito(capo, _voce(evento, capo_clan), "AMMESSO")
    url = f"/api/v1/eventi/{evento.pk}/partecipanti/{capo_clan.pk}/partecipa"
    assert _json(capo_clan, "post", url, {"partecipa": False}).status_code == 200
    assert not DaIscrivere.objects.exists()
    _aggiungi(evento, capo, capo_clan)
    assert _json(capo_clan, "post", url, {"partecipa": True}).status_code == 200
    assert _voce(evento, capo_clan).esito == "AMMESSO"


# --- The list and the PDF --------------------------------------------------------------------


def _testo(contenuto: bytes) -> tuple[list[str], list[str]]:
    """The text of each page and the addresses of the links."""
    pagine, link = [], []
    with pikepdf.open(io.BytesIO(contenuto)) as documento:
        for pagina in documento.pages:
            pagina.contents_coalesce()
            grezzo = pagina.Contents.read_bytes()
            pezzi = re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj", grezzo)
            uniti = b" ".join(re.sub(rb"\\([()\\])", rb"\1", p) for p in pezzi)
            uniti = re.sub(rb"\\(\d{3})", lambda m: bytes([int(m[1], 8)]), uniti)
            pagine.append(uniti.decode("cp1252"))
            link += [str(a.A.URI) for a in pagina.get("/Annots", []) if "/A" in a]
    return pagine, link


def test_ordine_e_avvisi_dell_elenco(capo, capo_clan, ragazza, csq, rover, reparto):
    _codice(capo, "1000001")
    _codice(csq, "9000000077")
    _codice(rover, "1000003")
    _codice(capo_clan, "9000000078")
    senza_data = _evento(capo, titolo="Senza data", tra=5)
    dopo = _evento(capo, titolo="Dopo", tra=20, apertura_iscrizioni=OGGI + timedelta(days=9))
    prima = _evento(
        capo, titolo="Prima", tra=40, apertura_iscrizioni=OGGI + timedelta(days=2), link=LINK
    )
    presto = _evento(capo, titolo="Presto", tra=10, apertura_iscrizioni=OGGI + timedelta(days=9))
    _evento(capo, titolo="Senza nessuno")
    annullato = _evento(capo, titolo="Annullato")
    for evento in (senza_data, dopo, prima, presto, annullato):
        _aggiungi(evento, capo, (ragazza, capo), (csq, capo))
    _aggiungi(prima, capo, (rover, capo_clan), capo)
    annullato.annullato_il = datetime.now(ROMA)
    annullato.save()
    _esito(capo, _voce(dopo, csq), "NON_AMMESSO")
    elenco = _client(capo).get(f"{BC}/da-iscrivere").json()
    assert [e["titolo"] for e in elenco] == ["Prima", "Presto", "Dopo", "Senza data"]
    assert elenco[0]["link"] == LINK and elenco[0]["avvisi"] == []
    assert elenco[1]["avvisi"] == ["Manca il link alla pagina su BuonaCaccia."]
    assert [p["persona"] for p in elenco[2]["persone"]] == ["Esploratrice Giulia"]
    persone = {p["persona"]: p for p in elenco[0]["persone"]}
    assert list(persone) == ["Capo Anna", "Csq Sara", "Esploratrice Giulia", "Rover Luca"]
    assert persone["Capo Anna"]["e_capo"] and persone["Capo Anna"]["avvisi"] == []
    assert persone["Esploratrice Giulia"]["avvisi"] == [
        "Manca il codice socio di Esploratrice Giulia."
    ]
    assert persone["Esploratrice Giulia"]["capo_unita_codice"] == "1000001"
    assert "di Csq Sara è provvisorio" in persone["Csq Sara"]["avvisi"][0]
    assert "del capo unità Clan Paola è provvisorio" in persone["Rover Luca"]["avvisi"][0]
    # The capo unità leaves the role: told, until another one is chosen.
    Incarico.objects.filter(persona=capo).update(data_fine=OGGI)
    persone = {
        p["persona"]: p for p in _client(capo).get(f"{BC}/da-iscrivere").json()[0]["persone"]
    }
    assert any("non è più capo unità" in a for a in persone["Csq Sara"]["avvisi"])
    DaIscrivere.objects.filter(persona=csq).update(capo_unita=None)
    persone = {
        p["persona"]: p for p in _client(capo).get(f"{BC}/da-iscrivere").json()[0]["persone"]
    }
    assert any("Manca il capo unità" in a for a in persone["Csq Sara"]["avvisi"])


def test_pdf(capo, ragazza, csq):
    _codice(capo, "1000001")
    _codice(ragazza, "1000002")
    _codice(csq, "9000000077")
    evento = _evento(
        capo,
        titolo="Fuoco & <Fiamme>",
        apertura_iscrizioni=OGGI,
        chiusura_iscrizioni=OGGI + timedelta(days=4),
        link=LINK,
    )
    altro = _evento(capo, titolo="Senza pagina")
    _aggiungi(evento, capo, (ragazza, capo), (csq, capo))
    _aggiungi(altro, capo, capo)
    risposta = _client(capo).get(f"{BC}/da-iscrivere.pdf")
    assert risposta.status_code == 200
    assert risposta["Content-Type"] == "application/pdf"
    assert risposta["Cache-Control"] == "no-store"
    pagine, link = _testo(risposta.content)
    testo = " ".join(pagine)
    assert "AGESCI Gruppo Prova 1" in testo
    for atteso in (
        "Fuoco & <Fiamme>",
        LINK,
        f"si aprono il {OGGI:%d/%m/%Y} alle 09:00",
        "Esploratrice Giulia",
        "1000002",
        "Capo Anna",
        "1000001",
        "Senza pagina",
        "Manca il link",
        "NUOVO CENSITO",
    ):
        # reportlab writes «<» on its own: the spaces are the test's.
        assert atteso.replace(" ", "") in testo.replace(" ", ""), atteso
    assert "9000000077" not in testo  # a provisional code is never printed (DEC-315)
    assert link == [LINK]
    # Only one event; one without anybody; one that is not there.
    testo = " ".join(
        _testo(_client(capo).get(f"{BC}/da-iscrivere.pdf?evento={altro.pk}").content)[0]
    )
    assert "Senza pagina" in testo and "Fuoco" not in testo
    vuoto = _evento(capo, titolo="Vuoto")
    risposta = _client(capo).get(f"{BC}/da-iscrivere.pdf?evento={vuoto.pk}")
    assert "Nessuna persona da iscrivere" in " ".join(_testo(risposta.content)[0])
    assert _client(capo).get(f"{BC}/da-iscrivere.pdf?evento=999999").status_code == 404


def _riga(n: int, **altro) -> dict:
    return {
        "persona": f"Cognome{n} Nome",
        "unita": "Reparto Prova",
        "e_capo": False,
        "codice_socio": f"{1000 + n}",
        "capo_unita": "Capo Anna",
        "capo_unita_codice": "1000001",
        "nota": "",
        "avvisi": [],
        **altro,
    }


def _evento_da_stampare(titolo: str, persone: list[dict], link: str = LINK) -> dict:
    return {
        "titolo": titolo,
        "inizio": datetime(2027, 1, 10, 9, tzinfo=ROMA),
        "fine": datetime(2027, 1, 12, 17, tzinfo=ROMA),
        "luogo": "Base di prova",
        "tipologia": "Altro",
        "link": link,
        "apertura_iscrizioni": None,
        "chiusura_iscrizioni": None,
        "avvisi": [],
        "persone": persone,
    }


def test_pdf_di_piu_pagine_con_un_link_lunghissimo(gruppo):
    lungo = "https://buonacaccia.example/" + "a" * 460
    pagine, link = _testo(
        stampa_da_iscrivere.pdf(
            [_evento_da_stampare("Lungo", [_riga(n) for n in range(90)], lungo)]
        )
    )
    assert len(pagine) > 2
    assert set(link) == {lungo}
    assert "a" * 460 in "".join(pagine).replace(" ", "")
    # The header of the table on every page, everyone once.
    assert all("Codice socio" in p for p in pagine)
    assert all(" ".join(pagine).split().count(f"Cognome{n}") == 1 for n in range(90))


@pytest.mark.parametrize("prima", range(20, 45, 2))
def test_il_titolo_di_un_evento_mai_da_solo_in_fondo(gruppo, prima):
    pagine, _ = _testo(
        stampa_da_iscrivere.pdf(
            [
                _evento_da_stampare("Primo evento", [_riga(n) for n in range(prima)]),
                _evento_da_stampare("Secondo evento", [_riga(999), _riga(998)]),
            ]
        )
    )
    pagina = next(p for p in pagine if "Secondo evento" in p)
    assert "Cognome999" in pagina


# --- Reminders -------------------------------------------------------------------------------


def _messaggi() -> dict[str, str]:
    assert len({m.to[0].lower() for m in mail.outbox}) == len(mail.outbox), "un'email a testa"
    return {m.to[0]: m.body for m in mail.outbox}


def _nomi(corpo: str) -> str:
    return re.search(r"Da iscrivere: (.*?)\. https?://", corpo)[1]


def test_promemoria_a_chi_e_con_quali_nomi(
    capo, capo_clan, capogruppo, ragazza, genitore, csq, rover, coca
):
    da_solo = crea_capo("Teo", "Solo", "teo@example.invalid")
    crea_capo("Ivo", "Altro", "ivo@example.invalid")
    evento = _evento(capo, apertura_iscrizioni=OGGI, chiusura_iscrizioni=OGGI + timedelta(days=4))
    _aggiungi(evento, capo, (ragazza, capo), (csq, capo), (rover, capo_clan), da_solo)
    da_iscrivere.imposta_destinatari(evento, [capogruppo.pk, capo_clan.pk])
    assert promemoria_iscrizioni(OGGI) == 5
    a = _messaggi()
    tutti = "Csq Sara, Esploratrice Giulia, Rover Luca, Solo Teo"
    assert {chi: _nomi(corpo) for chi, corpo in a.items()} == {
        "cg@example.invalid": tutti,
        "paola@example.invalid": tutti,  # chosen, and the rover's capo unità: once
        "capo@example.invalid": "Csq Sara, Esploratrice Giulia",
        "luca@example.invalid": "Rover Luca",
        "teo@example.invalid": "Solo Teo",
    }
    assert all("si aprono oggi alle 09:00" in corpo for corpo in a.values())
    assert "/buonacaccia/da-iscrivere" in a["teo@example.invalid"]
    # The rover may not open the capi's page.
    assert "/buonacaccia/da-iscrivere" not in a["luca@example.invalid"]
    # Once only, then with the same steps as ever.
    mail.outbox.clear()
    assert promemoria_iscrizioni(OGGI) == 0
    assert promemoria_iscrizioni(OGGI + timedelta(days=1)) == 0
    _esito(capo, _voce(evento, rover), "AMMESSO")
    assert promemoria_iscrizioni(OGGI + timedelta(days=2)) == 4
    a = _messaggi()
    assert "luca@example.invalid" not in a and "Rover" not in a["cg@example.invalid"]
    mail.outbox.clear()
    assert promemoria_iscrizioni(OGGI + timedelta(days=3)) == 0
    assert promemoria_iscrizioni(OGGI + timedelta(days=4)) == 4


def test_promemoria_senza_doppioni_sullo_stesso_indirizzo(capo, capogruppo, ragazza, csq):
    capo.email = "Casa@example.invalid"
    capo.save()
    capogruppo.email = "casa@example.invalid"
    capogruppo.save()
    evento = _evento(capo, apertura_iscrizioni=OGGI)
    _aggiungi(evento, capo, (ragazza, capo), (csq, capo))
    da_iscrivere.imposta_destinatari(evento, [capogruppo.pk])
    assert promemoria_iscrizioni(OGGI) == 1
    assert _nomi(mail.outbox[0].body) == "Csq Sara, Esploratrice Giulia"


def test_eventi_con_e_senza_persone_da_iscrivere_insieme(capo, ragazza, csq):
    con = _evento(capo, titolo="Preparato", soci=[ragazza, csq], apertura_iscrizioni=OGGI)
    _evento(capo, titolo="Da preparare", soci=[ragazza], apertura_iscrizioni=OGGI)
    _aggiungi(con, capo, (csq, capo))
    assert promemoria_iscrizioni(OGGI) == 2
    per_oggetto = {m.subject: m.body for m in mail.outbox}
    preparato = per_oggetto["Da iscrivere su BuonaCaccia"]
    assert "Csq Sara" in preparato and "Da preparare" not in preparato
    assert "Esploratrice" not in preparato
    solito = per_oggetto["Iscrizioni su BuonaCaccia"]
    assert "Possono iscriversi: Esploratrice Giulia" in solito and "Preparato" not in solito


def test_con_tutti_gli_esiti_nessun_promemoria(capo, ragazza, csq):
    evento = _evento(capo, chiusura_iscrizioni=OGGI + timedelta(days=2))
    _aggiungi(evento, capo, (ragazza, capo))
    _esito(capo, _voce(evento, ragazza), "NON_AMMESSO")
    mail.outbox.clear()
    assert promemoria_iscrizioni(OGGI) == 0 and mail.outbox == []
    # Somebody added the day after is still in time for the reminder.
    _aggiungi(evento, capo, (csq, capo))
    assert promemoria_iscrizioni(OGGI + timedelta(days=1)) == 1


def test_capo_unita_che_non_puo_piu_agire(capo, capogruppo, ragazza, reparto, coca):
    evento = _evento(capo, apertura_iscrizioni=OGGI, chiusura_iscrizioni=OGGI + timedelta(days=2))
    _aggiungi(evento, capo, (ragazza, capo))
    da_iscrivere.imposta_destinatari(evento, [capo.pk])
    capo.utente.is_active = False
    capo.utente.save()
    # Nobody else in the staff: the capigruppo.
    promemoria_iscrizioni(OGGI)
    assert set(_messaggi()) == {"cg@example.invalid"}
    staff = crea_capo("Sandro", "Staff", "staff@example.invalid")
    _nomina(staff, reparto, RuoloIncarico.STAFF)
    mail.outbox.clear()
    promemoria_iscrizioni(OGGI + timedelta(days=2))
    assert set(_messaggi()) == {"staff@example.invalid"}


def test_destinatari_solo_capi_del_gruppo(capo, capogruppo, csq, estraneo):
    evento = _evento(capo)
    url = f"{BC}/eventi/{evento.pk}/destinatari-promemoria"
    for altro in (csq, estraneo):
        assert _json(capo, "put", url, {"persone": [capo.pk, altro.pk]}).status_code == 400
    risposta = _json(capo, "put", url, {"persone": [capo.pk, capogruppo.pk]}).json()
    assert [p["cognome"] for p in risposta["destinatari_promemoria"]] == ["Capo", "Gruppo"]
    assert _json(capo, "put", url, {"persone": []}).json()["destinatari_promemoria"] == []


def test_il_promemoria_non_aspetta_la_coda(capo, capogruppo, ragazza, csq, settings):
    from apps.impostazioni.models import Impostazioni
    from tests.test_impostazioni import MAILERS_VERI

    settings.MAILERS = MAILERS_VERI
    settings.QDC_EMAIL_IN_CODA = True
    imp = Impostazioni.carica()
    imp.email_capi = True
    imp.save()
    con = _evento(capo, soci=[ragazza], apertura_iscrizioni=OGGI)
    _evento(capo, titolo="Da preparare", soci=[csq], apertura_iscrizioni=OGGI)
    _aggiungi(con, capo, (ragazza, capo))
    promemoria_iscrizioni(OGGI)
    assert [m.subject for m in mail.outbox] == ["Da iscrivere su BuonaCaccia"]
    # The usual one still waits.
    assert [e.tipo for e in EmailInCoda.objects.all()] == ["buonacaccia_iscrizioni"]


def test_notifica_senza_nomi(capo, capo_clan, rover, monkeypatch):
    chiamate = []
    monkeypatch.setattr(
        "apps.buonacaccia.avvisi.notifica",
        lambda categoria, persone, titolo, percorso: chiamate.append(
            (categoria, sorted(p.cognome for p in persone), titolo, percorso)
        ),
    )
    evento = _evento(capo, apertura_iscrizioni=OGGI)
    _aggiungi(evento, capo, (rover, capo_clan))
    promemoria_iscrizioni(OGGI)
    assert [c for c in chiamate if c[1]] == [
        ("eventi", ["Clan"], "Da iscrivere su BuonaCaccia", "/buonacaccia/da-iscrivere"),
        ("eventi", ["Rover"], "Da iscrivere su BuonaCaccia", "/buonacaccia"),
    ]


# --- Rights ----------------------------------------------------------------------------------


def test_esportazione_e_cancellazione(capo, capo_clan, capogruppo, ragazza, rover):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo), (rover, capo_clan))
    da_iscrivere.imposta_destinatari(evento, [capo.pk, capogruppo.pk])
    _esito(capo, _voce(evento, ragazza), "NON_AMMESSO")
    voci = fascicolo(ragazza)["da_iscrivere_su_buonacaccia"]
    assert [(v["Evento"], v["Esito"]) for v in voci] == [("Campo di specialità", "Non ammesso")]
    del_capo = fascicolo(capo)
    assert del_capo["capo_unita_indicato_su_buonacaccia"] == ["Campo di specialità"]
    assert del_capo["promemoria_buonacaccia"] == ["Campo di specialità"]
    voce = _voce(evento, ragazza)
    assert LogEntry.objects.get_for_object(voce).exists()

    cancella(ragazza)
    assert not DaIscrivere.objects.filter(persona=ragazza).exists()
    assert not LogEntry.objects.get_for_model(DaIscrivere).filter(object_id=voce.pk).exists()

    # The capo unità goes, the rover's entry stays, waiting for another one.
    sua = _voce(evento, rover)
    cancella(capo_clan)
    sua.refresh_from_db()
    assert sua.capo_unita is None

    # Taken off the reminders before asking: the history of the list named them all the same.
    da_iscrivere.imposta_destinatari(evento, [capogruppo.pk])

    def nella_storia(nome: str) -> bool:
        righe = LogEntry.objects.get_for_model(EventoBuonaCaccia)
        return any(nome in str((r.changes or {}).get("destinatari_promemoria")) for r in righe)

    assert nella_storia("Capo Anna")
    cancella(capo)
    assert not nella_storia("Capo Anna")
    cancella(capogruppo)
    assert not evento.buonacaccia.destinatari_promemoria.exists()


# --- Events nobody goes to (DEC-567) and problems with the registration (DEC-568) ---------------

NOTA = "Il sito non riconosce il codice socio: abbiamo scritto alla segreteria."


def _archiviato(evento) -> bool:
    return EventoBuonaCaccia.objects.get(evento=evento).archiviato_il is not None


def _problema(chi, voce, nota=NOTA):
    return _json(
        chi, "post", f"{BC}/da-iscrivere/{voce.pk}/esito", {"esito": "PROBLEMI", "nota": nota}
    )


def test_si_archivia_solo_quando_nessuno_e_ammesso(capo, ragazza, csq, capo_clan):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo), (csq, capo), capo_clan)
    _esito(capo, _voce(evento, ragazza), "NON_AMMESSO")
    assert not _archiviato(evento)  # two are still to be registered
    _esito(capo, _voce(evento, capo_clan), "IN_ATTESA")
    _esito(capo, _voce(evento, csq), "NON_AMMESSO")
    assert not _archiviato(evento)  # one is on the waiting list
    risposta = _esito(capo, _voce(evento, capo_clan), "NON_AMMESSO")
    assert risposta.json()["archiviato"] is True and _archiviato(evento)
    # Admitted in the end: back by itself.
    _esito(capo, _voce(evento, capo_clan), "AMMESSO")
    assert not _archiviato(evento)


def test_togliere_l_ultimo_da_iscrivere_archivia_e_aggiungere_riporta(capo, ragazza, csq):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo), (csq, capo))
    _esito(capo, _voce(evento, ragazza), "NON_AMMESSO")
    da_iscrivere.togli(_voce(evento, csq))
    assert _archiviato(evento)
    _aggiungi(evento, capo, (csq, capo))
    assert not _archiviato(evento)


def test_la_lista_d_attesa_che_finisce_male_archivia(capo, ragazza):
    evento = _evento(capo)
    _aggiungi(evento, capo, (ragazza, capo))
    _esito(capo, _voce(evento, ragazza), "IN_ATTESA")
    iscrizione = IscrizioneBuonaCaccia.objects.get()
    servizi.chiudi(iscrizione, StatoIscrizione.NON_AMMESSO, OGGI, capo.utente)
    assert _archiviato(evento)
    # Registered again without passing from the list.
    servizi.iscrivi(evento, ragazza, capo.utente, iscritto_il=OGGI, stato="AMMESSO")
    assert not _archiviato(evento)


def test_chi_era_ammesso_e_rinuncia_si_archivia_a_mano(capo, ragazza, capo_in_attesa, genitore):
    evento = _evento(capo)
    url = f"{BC}/eventi/{evento.pk}"
    _aggiungi(evento, capo, (ragazza, capo))
    _esito(capo, _voce(evento, ragazza), "AMMESSO")
    assert _client(capo).get(url).json()["puo_archiviare"] is False
    rifiuto = _json(capo, "post", f"{url}/archivia")
    assert rifiuto.status_code == 400 and "C'è ancora qualcuno" in rifiuto.json()["detail"]
    servizi.chiudi(
        IscrizioneBuonaCaccia.objects.get(), StatoIscrizione.CANCELLATA, OGGI, capo.utente
    )
    assert not _archiviato(evento)
    assert _client(capo).get(url).json()["puo_archiviare"] is True
    for chi in (capo_in_attesa, genitore):
        for azione in ("archivia", "rimetti"):
            assert _json(chi, "post", f"{url}/{azione}").status_code == 403
    assert _json(capo, "post", f"{url}/archivia").json()["archiviato"] is True
    assert _json(capo, "post", f"{url}/rimetti").json()["archiviato"] is False


def test_un_evento_annullato_non_si_archivia(capo):
    from apps.eventi.servizi import annulla

    evento = _evento(capo)
    annulla(evento, "Non si fa più")
    with pytest.raises(ValidationError, match="annullato"):
        archivio.archivia(evento)


def test_archiviato_sparisce_da_elenchi_calendario_e_promemoria(
    capo, capogruppo, ragazza, genitore
):
    evento = _evento(capo, chiusura_iscrizioni=OGGI, titolo="Campo archiviato")
    altro = _evento(capo, titolo="Campo che resta")
    _aggiungi(evento, capo, (ragazza, capo))
    _esito(capo, _voce(evento, ragazza), "IN_ATTESA")
    servizi.chiudi(
        IscrizioneBuonaCaccia.objects.get(), StatoIscrizione.NON_AMMESSO, OGGI, capo.utente
    )
    client = _client(capogruppo)
    for url in ("/api/v1/eventi", "/api/v1/calendario/eventi?vista=gruppo"):
        separa = "&" if "?" in url else "?"
        assert [e["id"] for e in client.get(url).json()] == [altro.pk], url
        tutti = {
            e["id"]: e["archiviato"] for e in client.get(f"{url}{separa}archiviati=true").json()
        }
        assert tutti == {evento.pk: True, altro.pk: False}, url
    assert list(eventi_del_calendario(capogruppo.utente, "gruppo")) == [altro]
    ics = client.get("/api/v1/calendario.ics?vista=gruppo").content.decode()
    assert "Campo che resta" in ics and "Campo archiviato" not in ics
    # Still found before adding it a second time.
    trovati = {e["id"]: e["archiviato"] for e in client.get(f"{BC}/eventi?cerca=campo").json()}
    assert trovati[evento.pk] is True and trovati[altro.pk] is False
    # The family sees it as before, without knowing of the archive.
    della_famiglia = _client(genitore).get("/api/v1/eventi").json()
    assert [(e["id"], e["archiviato"]) for e in della_famiglia] == [(evento.pk, False)]
    mail.outbox.clear()
    assert promemoria_iscrizioni(OGGI) == 0 and mail.outbox == []
    archivio.rimetti(evento)
    assert evento.pk in [e["id"] for e in client.get("/api/v1/eventi").json()]


def test_l_aggiornamento_archivia_quelli_gia_tutti_non_ammessi(capo, ragazza, csq, capo_clan):
    solo_rifiuti, con_attesa, con_ammesso, vuoto = (
        _evento(capo, titolo=t) for t in ("Rifiuti", "Attesa", "Ammesso", "Vuoto")
    )
    for evento, esiti in (
        (solo_rifiuti, ("NON_AMMESSO", "NON_AMMESSO")),
        (con_attesa, ("NON_AMMESSO", "IN_ATTESA")),
        (con_ammesso, ("NON_AMMESSO", "AMMESSO")),
    ):
        _aggiungi(evento, capo, (ragazza, capo), capo_clan)
        for persona, esito in zip((ragazza, capo_clan), esiti, strict=True):
            _esito(capo, _voce(evento, persona), esito)
    EventoBuonaCaccia.objects.update(archiviato_il=None)
    modulo = importlib.import_module("apps.buonacaccia.migrations.0012_archivia_senza_ammessi")
    modulo.archivia(apps, None)
    assert _archiviato(solo_rifiuti)
    assert not any(_archiviato(e) for e in (con_attesa, con_ammesso, vuoto))


def test_i_problemi_vogliono_la_nota_e_la_persona_resta_da_iscrivere(capo, ragazza, csq, clan):
    evento = _evento(capo, apertura_iscrizioni=OGGI + timedelta(days=1))
    _aggiungi(evento, capo, (ragazza, capo), (csq, capo))
    voce = _voce(evento, ragazza)
    for vuota in ("", "   "):
        risposta = _problema(capo, voce, vuota)
        assert risposta.status_code == 400 and "Scrivi il problema" in risposta.json()["detail"]
    mail.outbox.clear()
    risposta = _problema(capo, voce, f"  {NOTA} ")
    assert risposta.status_code == 200, risposta.content
    mostrata = next(v for v in risposta.json()["da_iscrivere"] if v["persona_id"] == ragazza.pk)
    assert (mostrata["esito"], mostrata["nota"]) == ("PROBLEMI", NOTA)
    assert mostrata["esito_nome"] == "Problemi con l'iscrizione"
    # Nobody is told, no registration is born, and the event stays even if the others are out.
    assert mail.outbox == [] and not IscrizioneBuonaCaccia.objects.exists()
    _esito(capo, _voce(evento, csq), "NON_AMMESSO")
    assert not _archiviato(evento)
    # Still in the page and on paper, with the note, and not to be added twice.
    elenco = da_iscrivere.elenco()
    assert [p["persona_id"] for p in elenco[0]["persone"]] == [ragazza.pk]
    pagine, _ = _testo(stampa_da_iscrivere.pdf(elenco))
    assert "segreteria" in " ".join(pagine)
    with pytest.raises(ValidationError, match="già tra le persone da iscrivere"):
        _aggiungi(evento, capo, (ragazza, capo))
    # Reminded as who is still to be registered.
    promemoria_iscrizioni(OGGI + timedelta(days=1))
    assert any("Esploratrice Giulia" in m.body for m in mail.outbox)
    # The note is in the person's own export and out of the audit log.
    assert fascicolo(ragazza)["da_iscrivere_su_buonacaccia"][0]["Nota"] == NOTA
    storico = LogEntry.objects.get_for_object(voce)
    assert storico.exists() and not any("segreteria" in str(r.changes) for r in storico)
    # Solved: the note goes with the problem.
    _esito(capo, voce, "NON_AMMESSO")
    voce.refresh_from_db()
    assert (voce.esito, voce.nota) == ("NON_AMMESSO", "") and _archiviato(evento)


def test_i_problemi_di_un_maggiorenne_e_la_nota_solo_con_i_problemi(capo, capo_clan):
    evento = _evento(capo)
    _aggiungi(evento, capo, capo_clan)
    voce = _voce(evento, capo_clan)
    assert _problema(capo, voce).status_code == 200
    assert not evento.partecipazioni.filter(persona=capo_clan).exists()
    # Going there anyway, marked from the event's page.
    servizi.segna_partecipazione(evento, capo_clan, capo.utente)
    voce.refresh_from_db()
    assert (voce.esito, voce.nota) == ("AMMESSO", "")
    _json(
        capo, "post", f"{BC}/da-iscrivere/{voce.pk}/esito", {"esito": "NON_AMMESSO", "nota": NOTA}
    )
    voce.refresh_from_db()
    assert voce.nota == ""
