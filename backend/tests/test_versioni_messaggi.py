"""Version of the app and of the devices (DEC-611) and the important messages (DEC-610)."""

from datetime import date, datetime, timedelta

import pytest
from auditlog.models import LogEntry
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.accounts.models import User
from apps.dispositivi.models import Dispositivo
from apps.impostazioni import messaggi, versione
from apps.impostazioni.models import Impostazioni, MessaggioLetto
from apps.impostazioni.versione import inferiore, versione_server
from tests.conftest import crea_persona

pytestmark = pytest.mark.django_db

VECCHIA = "È uscita una versione nuova dell'app."
CODICE = "conferma-capi-campo"


def _client(utente=None, versione_app="2.39.0") -> Client:
    headers = {} if versione_app is None else {"X-QdC-Versione": versione_app}
    client = Client(headers=headers)
    if utente is not None:
        client.force_login(utente)
    return client


def _sito(client):
    return client.get("/api/v1/sito").json()


@pytest.fixture
def amministratore(db):
    persona = crea_persona("Tecnico", "Admin", "admin@example.invalid")
    persona.utente.amministratore_tecnico = True
    persona.utente.save()
    return persona


# --- /sito ---------------------------------------------------------------------------------


def test_con_la_versione_il_sito_non_e_in_manutenzione(gruppo):
    sito = _sito(_client())
    assert sito["manutenzione"] is False and sito["messaggio_manutenzione"] == ""
    assert sito["da_aggiornare"] is False


@pytest.mark.parametrize("valore", [None, "", "2.39", "v2.39.0", "2.39.0-beta", "12345.0.0"])
def test_senza_versione_valida_la_pagina_invita_ad_aggiornare(gruppo, valore):
    sito = _sito(_client(versione_app=valore))
    assert sito["manutenzione"] is True
    assert sito["messaggio_manutenzione"].startswith(VECCHIA)
    assert sito["da_aggiornare"] is False


def test_senza_versione_il_resto_dell_app_risponde(capo):
    client = _client(capo.utente, versione_app=None)
    assert client.get("/api/v1/io").status_code == 200


def test_la_manutenzione_vera_tiene_il_suo_messaggio(gruppo):
    imp = Impostazioni.carica()
    imp.manutenzione = True
    imp.messaggio_manutenzione = "Torniamo alle 18."
    imp.save()
    for valore in (None, "2.39.0"):
        sito = _sito(_client(versione_app=valore))
        assert sito["manutenzione"] is True
        assert sito["messaggio_manutenzione"] == "Torniamo alle 18."


@pytest.mark.parametrize(
    ("valore", "atteso"),
    [("2.9.0", True), ("2.9.9", True), ("2.10.0", False), ("2.10.1", False), ("3.0.0", False)],
)
def test_da_aggiornare_sotto_la_versione_minima(gruppo, monkeypatch, valore, atteso):
    monkeypatch.setattr("apps.impostazioni.api.VERSIONE_MINIMA", "2.10.0")
    sito = _sito(_client(versione_app=valore))
    assert sito["da_aggiornare"] is atteso
    assert sito["manutenzione"] is False


def test_il_confronto_e_per_numero():
    assert inferiore("2.9.0", "2.10.0") and not inferiore("2.10.0", "2.9.0")
    assert not inferiore("2.10.0", "2.10.0")
    assert not inferiore("", "2.10.0") and not inferiore("2.9.0", "boh")
    assert versione.FORMATO.fullmatch(versione.VERSIONE_MINIMA)


def test_a_chi_non_ha_un_account_nessuna_versione(gruppo, capo):
    for valore in (None, "1.0.0", "2.39.0"):
        risposta = _client(versione_app=valore).get("/api/v1/sito")
        assert risposta.json()["versione"] == ""
        assert versione_server() not in risposta.content.decode()
        assert versione.VERSIONE_MINIMA not in risposta.content.decode()


# --- The version of each device -------------------------------------------------------------


def _aggiornamenti_dispositivo(client) -> list[str]:
    with CaptureQueriesContext(connection) as query:
        assert client.get("/api/v1/io").status_code == 200
    return [q["sql"] for q in query if q["sql"].startswith('UPDATE "dispositivi_dispositivo"')]


def test_la_versione_resta_sul_dispositivo(capo):
    client = _client(capo.utente, "2.39.0")
    client.get("/api/v1/io")
    dispositivo = Dispositivo.objects.get()
    assert dispositivo.versione_app == "2.39.0"

    assert _aggiornamenti_dispositivo(client) == []

    client.defaults["HTTP_X_QDC_VERSIONE"] = "2.40.0"
    assert len(_aggiornamenti_dispositivo(client)) == 1
    dispositivo.refresh_from_db()
    assert dispositivo.versione_app == "2.40.0"
    assert not any(
        "versione_app" in (voce.changes or {})
        for voce in LogEntry.objects.get_for_model(Dispositivo)
    )


@pytest.mark.parametrize("valore", ["", "nuova"])
def test_un_intestazione_mancante_o_sbagliata_non_cancella_la_versione(capo, valore):
    client = _client(capo.utente, "2.39.0")
    client.get("/api/v1/io")
    client.defaults["HTTP_X_QDC_VERSIONE"] = valore
    assert _aggiornamenti_dispositivo(client) == []
    assert Dispositivo.objects.get().versione_app == "2.39.0"


def test_la_versione_arriva_anche_registrando_il_dispositivo(capo):
    risposta = _client(capo.utente, "2.41.0").post(
        "/api/v1/dispositivi", {"nome": "Telefono"}, content_type="application/json"
    )
    assert risposta.status_code == 201
    assert Dispositivo.objects.get().versione_app == "2.41.0"


# --- The counts -----------------------------------------------------------------------------


def _dispositivo(utente, versione_app, **campi):
    return Dispositivo.objects.create(
        utente=utente, nome="Telefono", versione_app=versione_app, **campi
    )


def test_chi_legge_i_conteggi(capo, capogruppo, csq, ragazza, genitore, estraneo, amministratore):
    for chi in (capo, capogruppo, csq, ragazza, genitore, estraneo):
        risposta = _client(chi.utente).get("/api/v1/dispositivi/versioni")
        assert risposta.status_code == 403
        assert "amministratore tecnico" in risposta.json()["detail"]
    assert _client().get("/api/v1/dispositivi/versioni").status_code == 401
    assert _client(amministratore.utente).get("/api/v1/dispositivi/versioni").status_code == 200


def test_i_conteggi_per_versione(capo, amministratore):
    adesso = timezone.now()
    for versione_app in ("2.9.0", "2.10.0", "2.10.0", "", ""):
        _dispositivo(capo.utente, versione_app)
    _dispositivo(capo.utente, "2.8.0", revocato_il=adesso)
    _dispositivo(capo.utente, "2.7.0", ultimo_contatto=adesso - timedelta(days=31))
    # A browser with no PIN whose session is over: not in the list.
    _dispositivo(capo.utente, "2.6.0", solo_online=True)
    risposta = _client(amministratore.utente, versione_app=None).get("/api/v1/dispositivi/versioni")
    assert risposta.json() == {
        "giorni": 30,
        "versione_server": versione_server(),
        "voci": [
            {"versione": "2.10.0", "dispositivi": 2},
            {"versione": "2.9.0", "dispositivi": 1},
            {"versione": "", "dispositivi": 2},
        ],
    }


# --- Important messages ---------------------------------------------------------------------


@pytest.fixture
def da_prima():
    """Every account made so far was there before the messages."""

    def _fai():
        quando = timezone.make_aware(datetime(2026, 12, 1, 12, 0))
        User.objects.update(date_joined=quando)

    return _fai


def _messaggi(client):
    risposta = client.get("/api/v1/io/messaggi")
    assert risposta.status_code == 200
    return risposta.json()


def _letto(client, codice=CODICE):
    return client.post(f"/api/v1/io/messaggi/{codice}/letto")


def test_i_messaggi_per_ruolo(
    capo, capogruppo, csq, ragazza, genitore, estraneo, amministratore, da_prima
):
    da_prima()
    for chi in (capo, capogruppo):
        [messaggio] = _messaggi(_client(chi.utente))
        assert messaggio == {
            "codice": CODICE,
            "titolo": "Capi: confermate che partecipate",
            "testo": messaggi.MESSAGGI[0].testo,
            "link": "/eventi",
            "testo_link": "Vai agli eventi",
        }
    for chi in (csq, ragazza, genitore, estraneo, amministratore):
        assert _messaggi(_client(chi.utente)) == []
        assert _letto(_client(chi.utente)).status_code == 404
    assert not MessaggioLetto.objects.exists()


def test_un_capo_in_attesa_non_lo_riceve(capo, da_prima):
    da_prima()
    capo.codice_socio = "9000000031"
    capo.save()
    assert _messaggi(_client(capo.utente)) == []
    assert _letto(_client(capo.utente)).status_code == 404


def test_letto_vale_su_tutti_i_dispositivi(capo, capogruppo, da_prima):
    da_prima()
    telefono, computer = _client(capo.utente), _client(capo.utente)
    assert _letto(telefono).status_code == 204
    assert _letto(telefono).status_code == 204
    assert _messaggi(computer) == []
    assert MessaggioLetto.objects.count() == 1
    assert len(_messaggi(_client(capogruppo.utente))) == 1


def test_un_messaggio_sconosciuto(capo, da_prima):
    da_prima()
    assert _letto(_client(capo.utente), "altro").status_code == 404


@pytest.mark.parametrize("giorno", [date(2027, 1, 1), date(2027, 2, 1)])
def test_chi_entra_dopo_non_vede_i_vecchi(capo, giorno):
    quando = timezone.make_aware(datetime.combine(giorno, datetime.min.time()))
    User.objects.filter(pk=capo.utente.pk).update(date_joined=quando)
    assert _messaggi(_client(capo.utente)) == []
    assert _letto(_client(capo.utente)).status_code == 404


def test_i_piu_vecchi_prima(capo, da_prima, monkeypatch):
    da_prima()
    primo = messaggi.Messaggio("prima", date(2026, 12, 15), "Prima", "Testo", lambda u: True)
    monkeypatch.setattr(messaggi, "MESSAGGI", (*messaggi.MESSAGGI, primo))
    assert [m["codice"] for m in _messaggi(_client(capo.utente))] == ["prima", CODICE]


def test_al_posto_di_un_altro_niente_messaggi(capo, capogruppo, da_prima):
    da_prima()
    client = _client(capogruppo.utente)
    risposta = client.post(
        "/api/v1/impersonazione",
        {"persona_id": capo.pk, "motivo": "Prova"},
        content_type="application/json",
    )
    assert risposta.status_code == 201
    assert _messaggi(client) == []
    assert _letto(client).status_code == 403
    assert not MessaggioLetto.objects.exists()


def test_guardando_come_un_altro_niente_messaggi(capo, capogruppo, da_prima):
    da_prima()
    client = _client(capogruppo.utente)
    risposta = client.post(
        "/api/v1/visione", {"persona_id": capo.pk}, content_type="application/json"
    )
    assert risposta.status_code == 201
    assert _messaggi(client) == []
    assert _letto(client).status_code == 403
    assert not MessaggioLetto.objects.exists()
