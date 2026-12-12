"""BuonaCaccia events open only to some members (DEC-520) and BuonaCaccia's registration
window with its reminders (DEC-521)."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.core import mail
from django.test import Client

from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
from apps.buonacaccia import servizi
from apps.buonacaccia.avvisi import promemoria_iscrizioni
from apps.buonacaccia.models import EventoBuonaCaccia, StatoIscrizione, TipologiaBuonaCaccia
from apps.eventi.models import Evento, TipoEvento
from apps.organizzazione.models import Incarico, RuoloIncarico, TipoUnita, Unita
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa

ROMA = ZoneInfo("Europe/Rome")
OGGI = date.today()
URL = "/api/v1/buonacaccia/eventi"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _json(chi, metodo, url, dati=None):
    return getattr(_client(chi), metodo)(url, dati or {}, content_type="application/json")


def _evento(capo, soci=None, **campi) -> Evento:
    giorno = OGGI + timedelta(days=30)
    evento = Evento(
        titolo="Campo di specialità",
        tipo=TipoEvento.CAMPO,
        inizio=datetime.combine(giorno, time(9), ROMA),
        fine=datetime.combine(giorno + timedelta(days=2), time(17), ROMA),
    )
    dettagli = EventoBuonaCaccia(tipologia=TipologiaBuonaCaccia.objects.get(nome="Altro"), **campi)
    return servizi.salva_evento(evento, dettagli, capo.utente, soci)


def _dati(**altri) -> dict:
    giorno = OGGI + timedelta(days=30)
    return {
        "titolo": "Campo di specialità",
        "inizio": datetime.combine(giorno, time(9), ROMA).isoformat(),
        "fine": datetime.combine(giorno, time(18), ROMA).isoformat(),
        "tipologia_id": TipologiaBuonaCaccia.objects.get(nome="Altro").pk,
        **altri,
    }


@pytest.fixture
def clan(gruppo) -> Unita:
    return Unita.objects.create(gruppo=gruppo, nome="Clan Prova", tipo=TipoUnita.CLAN_FUOCO)


@pytest.fixture
def rover(clan):
    persona = crea_persona("Luca", "Rover", "luca@example.invalid", data_nascita=nato_anni_fa(19))
    Appartenenza.objects.create(
        persona=persona, unita=clan, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    return persona


@pytest.fixture
def capo_clan(clan, coca):
    persona = crea_capo("Paola", "Clan", "paola@example.invalid")
    Incarico.objects.create(
        persona=persona, ruolo=RuoloIncarico.CAPO_UNITA, unita=clan, data_inizio=INIZIO_ANNO
    )
    return persona


# --- Members chosen one by one ---------------------------------------------------------------


def test_solo_i_soci_scelti_con_eta_e_livello(capo, ragazza, csq):
    evento = _evento(capo, soci=[ragazza], eta_minima=10)
    assert servizi.motivo_esclusione(evento, ragazza) is None
    assert servizi.motivo_esclusione(evento, csq) == "l'evento è solo per alcuni soci scelti."
    iscrivibili = _client(capo).get(f"{URL}/{evento.pk}/iscrivibili").json()
    assert [p["id"] for p in iscrivibili] == [ragazza.pk]
    risposta = _json(
        capo,
        "post",
        f"{URL}/{evento.pk}/iscrizioni",
        {"persona_id": csq.pk, "iscritto_il": OGGI.isoformat()},
    )
    assert risposta.status_code == 400
    assert "solo per alcuni soci scelti" in risposta.json()["detail"]
    # The age still counts for who is chosen.
    evento.buonacaccia.eta_minima = 14
    evento.buonacaccia.save()
    assert "il minimo è 14" in servizi.motivo_esclusione(evento, ragazza)


def test_soci_al_posto_delle_branche(capo, ragazza):
    risposta = _json(capo, "post", URL, _dati(branche=["EG"], soci=[ragazza.pk]))
    assert risposta.status_code == 400
    risposta = _json(capo, "post", URL, _dati(soci=[ragazza.pk]))
    assert risposta.status_code == 201
    evento_id = risposta.json()["id"]
    # Changed by someone who leaves the list as it is: still no branches with it.
    evento = Evento.objects.get(pk=evento_id)
    assert list(evento.buonacaccia.soci.all()) == [ragazza]
    risposta = _json(capo, "put", f"{URL}/{evento_id}", _dati(branche=["EG"]))
    assert risposta.status_code == 400
    # Back to the branches.
    risposta = _json(capo, "put", f"{URL}/{evento_id}", _dati(branche=["EG"], soci=[]))
    assert risposta.status_code == 200
    assert not evento.buonacaccia.soci.exists()


def test_tolto_dall_elenco_resta_iscritto(capo, ragazza, csq):
    evento = _evento(capo, soci=[ragazza, csq])
    servizi.iscrivi(
        evento,
        ragazza,
        capo.utente,
        iscritto_il=OGGI,
        stato=StatoIscrizione.AMMESSO,
    )
    risposta = _json(capo, "put", f"{URL}/{evento.pk}", _dati(soci=[csq.pk]))
    assert risposta.status_code == 200
    dettaglio = _client(capo).get(f"{URL}/{evento.pk}").json()
    assert [i["persona_id"] for i in dettaglio["iscrizioni"]] == [ragazza.pk]
    assert [s["id"] for s in dettaglio["soci"]] == [csq.pk]


def test_solo_soci_del_gruppo(capo, ragazza, estraneo):
    risposta = _json(capo, "post", URL, _dati(soci=[ragazza.pk, estraneo.pk]))
    assert risposta.status_code == 400


def test_chi_sceglie_e_vede_i_soci(capo, capogruppo, csq, ragazza, genitore, estraneo, rover):
    evento = _evento(capo, soci=[ragazza])
    for chi in (capo, capogruppo):
        assert _client(chi).get("/api/v1/buonacaccia/soci").status_code == 200
        dettaglio = _client(chi).get(f"{URL}/{evento.pk}").json()
        assert dettaglio["solo_soci_scelti"] and [s["id"] for s in dettaglio["soci"]] == [
            ragazza.pk
        ]
    nomi = {s["id"] for s in _client(capo).get("/api/v1/buonacaccia/soci").json()}
    assert {ragazza.pk, csq.pk, rover.pk, capo.pk} <= nomi and estraneo.pk not in nomi
    # A capo with a provisional code does not choose.
    in_attesa = crea_capo("Nuovo", "Entrato", "nuovo@example.invalid")
    in_attesa.codice_socio = "9000000031"
    in_attesa.save()
    for chi in (in_attesa, csq, ragazza, genitore, estraneo, rover):
        assert _client(chi).get("/api/v1/buonacaccia/soci").status_code == 403
    # An adult member creates an event, but chooses no names.
    assert _json(rover, "post", URL, _dati(soci=[rover.pk])).status_code == 403
    assert _json(rover, "post", URL, _dati()).status_code == 201
    # The family sees the event of the registered daughter, not the other names.
    servizi.iscrivi(evento, ragazza, capo.utente, iscritto_il=OGGI, stato=StatoIscrizione.AMMESSO)
    dettaglio = _client(genitore).get(f"{URL}/{evento.pk}").json()
    assert dettaglio["solo_soci_scelti"] and dettaglio["soci"] == []


# --- Registration window ---------------------------------------------------------------------


def test_date_delle_iscrizioni(capo, ragazza):
    risposta = _json(
        capo,
        "post",
        URL,
        _dati(
            apertura_iscrizioni=(OGGI + timedelta(days=5)).isoformat(),
            chiusura_iscrizioni=(OGGI + timedelta(days=1)).isoformat(),
        ),
    )
    assert risposta.status_code == 400
    risposta = _json(
        capo,
        "post",
        URL,
        _dati(
            apertura_iscrizioni=(OGGI + timedelta(days=1)).isoformat(),
            chiusura_iscrizioni=(OGGI + timedelta(days=5)).isoformat(),
        ),
    )
    assert risposta.status_code == 201
    evento = Evento.objects.get(pk=risposta.json()["id"])
    dettaglio = _client(capo).get(f"{URL}/{evento.pk}").json()
    assert "si aprono il" in dettaglio["fuori_dalle_iscrizioni"]
    # Only a warning: the registration goes through.
    servizi.iscrivi(evento, ragazza, capo.utente, iscritto_il=OGGI, stato=StatoIscrizione.AMMESSO)
    assert servizi.fuori_dalle_iscrizioni(evento, OGGI + timedelta(days=3)) is None
    assert "si sono chiuse" in servizi.fuori_dalle_iscrizioni(evento, OGGI + timedelta(days=6))


def _destinatari() -> dict[str, str]:
    return {m.to[0]: m.body for m in mail.outbox}


def test_promemoria_apertura_e_chiusura(capo, capo_clan, ragazza, rover, capogruppo):
    _evento(
        capo,
        apertura_iscrizioni=OGGI,
        chiusura_iscrizioni=OGGI + timedelta(days=4),
    )
    mail.outbox.clear()
    assert promemoria_iscrizioni(OGGI) > 0
    a = _destinatari()
    # The minor through her unit's staff; the rover directly and his staff; the capi directly.
    assert "Esploratrice Giulia" in a["capo@example.invalid"]
    assert "giulia@example.invalid" not in a
    assert "Puoi iscriverti anche tu" in a["luca@example.invalid"]
    assert "Rover Luca" in a["paola@example.invalid"]
    assert "Puoi iscriverti anche tu" in a["paola@example.invalid"]
    assert "si aprono oggi alle 09:00" in a["capo@example.invalid"]
    # Once only.
    mail.outbox.clear()
    assert promemoria_iscrizioni(OGGI) == 0
    # Two days before the closing, then on the morning, not in between.
    assert promemoria_iscrizioni(OGGI + timedelta(days=1)) == 0
    assert promemoria_iscrizioni(OGGI + timedelta(days=2)) > 0
    assert "si chiudono il" in _destinatari()["capo@example.invalid"]
    mail.outbox.clear()
    assert promemoria_iscrizioni(OGGI + timedelta(days=3)) == 0
    assert promemoria_iscrizioni(OGGI + timedelta(days=4)) > 0
    assert "si chiudono oggi alle 09:00" in _destinatari()["capo@example.invalid"]


def test_promemoria_solo_a_chi_puo_ancora_iscriversi(capo, capo_clan, ragazza, rover):
    _evento(capo, soci=[ragazza], chiusura_iscrizioni=OGGI)
    mail.outbox.clear()
    promemoria_iscrizioni(OGGI)
    a = _destinatari()
    assert set(a) == {"capo@example.invalid"}
    assert "Esploratrice Giulia" in a["capo@example.invalid"]
    assert "Puoi iscriverti" not in a["capo@example.invalid"]
    # Registered already: nobody left to remind.
    altro = _evento(capo, soci=[ragazza], chiusura_iscrizioni=OGGI + timedelta(days=2))
    servizi.iscrivi(altro, ragazza, capo.utente, iscritto_il=OGGI, stato=StatoIscrizione.AMMESSO)
    mail.outbox.clear()
    promemoria_iscrizioni(OGGI)
    assert mail.outbox == []
