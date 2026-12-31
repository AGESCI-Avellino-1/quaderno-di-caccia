"""The way into the administration panel: from the app only, after confirming who you are."""

import re
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from django.core import mail
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from apps.accounts import conferma
from apps.accounts.models import User
from tests.conftest import conferma_identita

pytestmark = pytest.mark.django_db
CONFERMA = "/api/v1/amministrazione/conferma"
BASE = "/_allauth/browser/v1"
JSON = "application/json"
PASSWORD = "Prova-amministrazione-1"


@pytest.fixture(autouse=True)
def limiti_da_zero():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def tecnico(db) -> User:
    utente = User.objects.create_user(email="tecnico@example.invalid", password=PASSWORD)
    utente.amministratore_tecnico = True
    utente.save()
    EmailAddress.objects.create(user=utente, email=utente.email, primary=True, verified=True)
    return utente


def _entrato_da_tempo(utente) -> Client:
    client = Client()
    client.force_login(utente)
    return client


def _aperto(client) -> bool:
    return client.get("/admin/").status_code == 200


def _invecchia(client, secondi, *campi):
    sessione = client.session
    segno = sessione[conferma.CHIAVE_PANNELLO]
    sessione[conferma.CHIAVE_PANNELLO] = {
        k: v - (secondi if k in campi else 0) for k, v in segno.items()
    }
    sessione["account_authentication_methods"] = []
    sessione.save()


def test_nessuna_pagina_di_accesso_propria(tecnico, settings):
    settings.FRONTEND_URL = "https://qdc.example.invalid"
    client = Client()
    prima = client.get("/admin/organizzazione/unita/?q=x", follow=False)
    pagina = client.get(prima["Location"])
    meta = urlsplit(pagina["Location"])
    assert f"{meta.scheme}://{meta.netloc}" == settings.FRONTEND_URL
    assert meta.path == "/amministrazione/pannello"
    assert parse_qs(meta.query) == {"prossima": ["/admin/organizzazione/unita/?q=x"]}
    dati = {"username": tecnico.email, "password": PASSWORD}
    assert client.post("/admin/login/", dati).status_code == 302
    assert "_auth_user_id" not in client.session


@pytest.mark.parametrize(
    "altrove", ["https://altro.example.invalid/", "//altro.example.invalid", "/mailpit/", ""]
)
def test_si_torna_solo_nel_pannello(tecnico, altrove):
    client = _entrato_da_tempo(tecnico)
    risposta = client.get("/admin/login/", {"next": altrove})
    assert parse_qs(urlsplit(risposta["Location"]).query) == {"prossima": ["/admin/"]}
    conferma_identita(client)
    assert client.get("/admin/login/", {"next": altrove})["Location"] == "/admin/"


def test_chi_e_dentro_da_tempo_conferma_e_poi_lavora(tecnico):
    client = _entrato_da_tempo(tecnico)
    assert not _aperto(client)
    stato = client.get(CONFERMA).json()
    assert stato["confermata"] is False and stato["codice_via_email"] is True
    assert {"id": "reauthenticate"} in stato["flussi"]

    assert client.post(f"{BASE}/auth/reauthenticate", {"password": "no"}, JSON).status_code == 400
    assert not _aperto(client)
    client.post(f"{BASE}/auth/reauthenticate", {"password": PASSWORD}, JSON)
    assert client.get(CONFERMA).json()["confermata"] is True
    # Past the five minutes it stays open while it is used…
    _invecchia(client, conferma.INATTIVITA - 60, "uso", "dal")
    assert _aperto(client)
    _invecchia(client, conferma.INATTIVITA - 60, "uso", "dal")
    assert _aperto(client)
    # …not after an hour without touching it, nor past the longest time.
    _invecchia(client, conferma.INATTIVITA + 1, "uso")
    assert not _aperto(client) and client.get(CONFERMA).json()["confermata"] is False


def test_oltre_la_durata_massima_si_conferma_di_nuovo(tecnico):
    client = _entrato_da_tempo(tecnico)
    conferma_identita(client)
    assert _aperto(client)
    _invecchia(client, conferma.DURATA_MASSIMA + 1, "dal")
    assert not _aperto(client)


def test_appena_entrati_non_si_chiede_niente(tecnico):
    client = Client()
    client.post(f"{BASE}/auth/login", {"email": tecnico.email, "password": PASSWORD}, JSON)
    assert _aperto(client)


def _codice() -> str:
    return re.search(r"\b[A-Z0-9]{4}-[A-Z0-9]{4}\b", mail.outbox[-1].body).group(0)


def test_chi_entra_solo_con_il_codice_non_deve_uscire(tecnico):
    tecnico.set_unusable_password()
    tecnico.save()
    client = _entrato_da_tempo(tecnico)
    stato = client.get(CONFERMA).json()
    assert stato["flussi"] == [] and stato["codice_via_email"] is True
    assert client.post(f"{CONFERMA}/codice").status_code == 204
    [email] = mail.outbox
    assert email.to == [tecnico.email]
    assert client.post(CONFERMA, {"codice": "ZZZZ-ZZZZ"}, JSON).status_code == 400
    assert not _aperto(client)
    codice = _codice()
    usato = client.post(CONFERMA, {"codice": codice.lower().replace("-", "")}, JSON)
    assert usato.json()["confermata"] is True and _aperto(client)
    # Only once.
    assert client.post(CONFERMA, {"codice": codice}, JSON).status_code == 400


def test_il_codice_vale_poco_e_per_pochi_tentativi(tecnico, monkeypatch):
    client = _entrato_da_tempo(tecnico)
    client.post(f"{CONFERMA}/codice")
    for _ in range(conferma.TENTATIVI):
        assert client.post(CONFERMA, {"codice": "ZZZZ-ZZZZ"}, JSON).status_code == 400
    assert client.post(CONFERMA, {"codice": _codice()}, JSON).status_code == 400

    client.post(f"{CONFERMA}/codice")
    codice = _codice()
    altro = _entrato_da_tempo(tecnico)  # another session of the same account
    assert altro.post(CONFERMA, {"codice": codice}, JSON).status_code == 400
    poi = (timezone.now() + timedelta(seconds=conferma.DURATA_CODICE + 1)).timestamp()
    monkeypatch.setattr(conferma.time, "time", lambda: poi)
    assert client.post(CONFERMA, {"codice": codice}, JSON).status_code == 400
    assert not _aperto(client)


def test_con_l_app_di_autenticazione_l_email_non_basta(tecnico):
    Authenticator.objects.create(user=tecnico, type=Authenticator.Type.TOTP, data={})
    client = _entrato_da_tempo(tecnico)
    stato = client.get(CONFERMA).json()
    assert stato["codice_via_email"] is False
    assert any("totp" in f.get("types", []) for f in stato["flussi"])
    assert client.post(f"{CONFERMA}/codice").status_code == 400
    assert mail.outbox == []


def test_la_conferma_e_solo_per_chi_apre_il_pannello(capo, capogruppo, genitore, estraneo):
    for chi in (capo, capogruppo, genitore, estraneo):
        client = _entrato_da_tempo(chi.utente)
        assert client.get(CONFERMA).status_code == 403
        assert client.post(f"{CONFERMA}/codice").status_code == 403
        assert client.post(CONFERMA, {"codice": "x"}, JSON).status_code == 403
        conferma_identita(client)
        assert not _aperto(client)
    assert Client().get(CONFERMA).status_code == 401


def test_la_password_non_si_cambia_dal_pannello(tecnico):
    client = _entrato_da_tempo(tecnico)
    conferma_identita(client)
    dati = {"old_password": PASSWORD, "new_password1": "Altra-prova-22"}
    risposta = client.post(
        "/admin/password_change/", dati | {"new_password2": dati["new_password1"]}
    )
    assert risposta["Location"].endswith("/account/reimposta-password")
    tecnico.refresh_from_db()
    assert tecnico.check_password(PASSWORD)


def test_i_tentativi_si_contano_per_account_comunque_scritto(tecnico, settings):
    from axes.models import AccessAttempt

    from apps.impostazioni import blocchi

    settings.AXES_ENABLED = True
    for i, scritta in enumerate(("Tecnico@example.invalid", "TECNICO@EXAMPLE.INVALID") * 3):
        client = Client(REMOTE_ADDR=f"203.0.113.{i + 1}", HTTP_USER_AGENT="Prova")
        client.post(f"{BASE}/auth/login", {"email": scritta, "password": "sbagliata"}, JSON)
    assert set(AccessAttempt.objects.values_list("username", flat=True)) == {tecnico.email}
    [blocco] = blocchi.in_corso()
    assert blocco["tipo"] == blocchi.ACCOUNT and blocco["valore"] == tecnico.email
    blocchi.sblocca(blocchi.ACCOUNT, "Tecnico@example.invalid")
    assert blocchi.in_corso() == []
