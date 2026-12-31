"""What the app offers of allauth, and what the person is told when their ways in change."""

import json
import re
from pathlib import Path

import pytest
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.socialaccount.models import SocialAccount
from auditlog.models import LogEntry
from django.core import mail
from django.test import Client
from django.utils import timezone

from apps.accounts.adapters import AVVISI, AccountAdapter
from apps.accounts.models import User
from apps.accounts.porte import APERTE
from apps.diritti import servizi as diritti
from apps.impostazioni.models import EmailInCoda
from tests.conftest import crea_persona

pytestmark = pytest.mark.django_db
BASE = "/_allauth/browser/v1"
JSON = "application/json"
PASSWORD = "una-password-lunga"
CLIENT_PWA = Path(__file__).parents[2] / "frontend/src/api/allauth.ts"


@pytest.fixture
def utente(db) -> User:
    utente = User.objects.create_user(email="mario@example.invalid", password=PASSWORD)
    EmailAddress.objects.create(user=utente, email=utente.email, verified=True, primary=True)
    return utente


@pytest.fixture
def entrato(utente) -> Client:
    client = Client()
    dati = {"email": utente.email, "password": PASSWORD}
    assert client.post(f"{BASE}/auth/login", dati, JSON).status_code == 200
    return client


def test_ogni_chiamata_dell_app_e_aperta():
    testo = CLIENT_PWA.read_text()
    chiamate = set(re.findall(r"chiamata\(\s*'/([^'?]+)'", testo))
    chiamate |= set(re.findall(r"\$\{BASE\}/([a-z0-9/]+)", testo))
    assert len(chiamate) > 10
    assert chiamate <= set(APERTE)


@pytest.mark.parametrize(
    "percorso",
    [
        "account/email",
        "account/password/change",
        "account/phone",
        "account/providers",
        "account/authenticators/totp",
        "account/authenticators/recovery-codes",
        "auth/provider/token",
        "auth/provider/signup",
    ],
)
def test_cio_che_l_app_non_offre_non_risponde(entrato, utente, percorso):
    prima = utente.password
    for metodo in ("get", "post", "put", "patch", "delete"):
        dati = {"email": "altra@example.invalid", "current_password": PASSWORD}
        dati |= {"new_password": "un-altra-password"}
        risposta = getattr(entrato, metodo)(f"{BASE}/{percorso}", dati, content_type=JSON)
        assert risposta.status_code == 404
    utente.refresh_from_db()
    assert utente.password == prima
    assert list(EmailAddress.objects.values_list("email", flat=True)) == [utente.email]
    assert entrato.get(f"{BASE}/auth/session").status_code == 200


def test_google_e_apple_servono_solo_a_entrare(rf, utente):
    from types import SimpleNamespace

    from allauth.core.exceptions import ImmediateHttpResponse

    from apps.accounts.adapters import SocialAccountAdapter

    adattatore = SocialAccountAdapter()
    adattatore.pre_social_login(rf.get("/"), SimpleNamespace(state={"process": "login"}))
    with pytest.raises(ImmediateHttpResponse):
        adattatore.pre_social_login(rf.get("/"), SimpleNamespace(state={"process": "connect"}))


# --- What the person is told ------------------------------------------------------------------


def _reimposta(utente, nuova="un-altra-password"):
    client = Client()
    client.post(f"{BASE}/auth/password/request", {"email": utente.email}, JSON)
    chiave = re.search(r"reimposta-password/([\w-]+)", mail.outbox[-1].body).group(1)
    mail.outbox.clear()
    return client.post(f"{BASE}/auth/password/reset", {"key": chiave, "password": nuova}, JSON)


def test_una_nuova_password_si_dice_a_chi_ha_l_account(utente):
    _reimposta(utente)
    utente.refresh_from_db()
    assert utente.check_password("un-altra-password")
    [avviso] = mail.outbox
    assert avviso.to == [utente.email]
    assert "scelta una nuova password" in avviso.body and "scrivi ai capi" in avviso.body


def test_l_avviso_che_non_parte_non_ferma_e_resta_in_coda(utente, monkeypatch):
    from apps.impostazioni import email

    vero = email.invia

    def rotto(chiave, *args, **kwargs):
        if chiave == "avviso_account":
            raise ConnectionRefusedError
        return vero(chiave, *args, **kwargs)

    monkeypatch.setattr(email, "invia", rotto)
    _reimposta(utente)
    utente.refresh_from_db()
    assert utente.check_password("un-altra-password")
    voce = EmailInCoda.objects.get()
    assert voce.destinatari == [utente.email] and voce.tipo == "avviso_account"


def test_togliere_una_passkey_si_dice(entrato, utente):
    passkey = Authenticator.objects.create(
        user=utente, type=Authenticator.Type.WEBAUTHN, data={"name": "Mac", "credential": {}}
    )
    entrato.post(f"{BASE}/auth/reauthenticate", {"password": PASSWORD}, JSON)
    tolta = entrato.delete(
        f"{BASE}/account/authenticators/webauthn", {"authenticators": [passkey.pk]}, JSON
    )
    assert tolta.status_code == 200, tolta.content
    [avviso] = mail.outbox
    assert avviso.to == [utente.email] and "tolta una passkey" in avviso.body


@pytest.mark.parametrize("prefisso", AVVISI)
def test_ogni_avviso_e_completo(utente, prefisso):
    class Provider:
        name = "Google"

    AccountAdapter().send_mail(
        prefisso,
        utente.email,
        {
            "timestamp": timezone.now(),
            "provider": Provider,
            "to_email": "nuova@example.invalid",
            "deleted_email": "vecchia@example.invalid",
        },
    )
    [avviso] = mail.outbox
    assert "[" not in avviso.body and "{" not in avviso.body and "  " not in avviso.body


def test_i_codici_nati_con_la_passkey_non_fanno_una_seconda_email(utente):
    AccountAdapter().send_mail("mfa/email/recovery_codes_generated", utente.email, {})
    assert mail.outbox == []


def test_nessuna_email_a_chi_non_ha_un_account(utente):
    risposte = []
    for indirizzo in (utente.email, "nessuno@example.invalid"):
        mail.outbox.clear()
        for percorso in ("auth/code/request", "auth/password/request"):
            client = Client()
            risposta = client.post(f"{BASE}/{percorso}", {"email": indirizzo}, JSON)
            risposte.append((indirizzo, percorso, risposta.status_code, risposta.json()))
        assert len(mail.outbox) == (2 if indirizzo == utente.email else 0)
    assert [r[2:] for r in risposte[:2]] == [r[2:] for r in risposte[2:]]


# --- The audit log ----------------------------------------------------------------------------


def _modi_di_entrare(utente):
    EmailAddress.objects.create(user=utente, email="seconda@example.invalid")
    Authenticator.objects.create(
        user=utente, type=Authenticator.Type.TOTP, data={"secret": "SEGRETO-TOTP"}
    )
    SocialAccount.objects.create(
        user=utente, provider="google", uid="UID-12345", extra_data={"name": "Mario Dal Provider"}
    )


def _voci():
    modelli = (EmailAddress, Authenticator, SocialAccount)
    return [v for m in modelli for v in LogEntry.objects.get_for_model(m)]


def test_lo_storico_dice_chi_cambia_i_modi_di_entrare_mai_i_segreti(utente):
    _modi_di_entrare(utente)
    voci = _voci()
    assert len(voci) == 4
    tutto = json.dumps([v.changes for v in voci])
    assert "seconda@example.invalid" in tutto
    for segreto in ("SEGRETO-TOTP", "UID-12345", "Mario Dal Provider"):
        assert segreto not in tutto


def test_cancellata_la_persona_non_resta_niente(utente):
    persona = crea_persona("Mario", "Rosselli", email=utente.email)
    persona.utente = utente
    persona.save()
    _modi_di_entrare(utente)
    EmailAddress.objects.filter(email="seconda@example.invalid").delete()
    assert _voci()
    diritti.cancella(persona)
    assert _voci() == []
