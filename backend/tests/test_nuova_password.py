"""Sending someone the link for a new password (DEC-535)."""

import re
from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret
from auditlog.models import LogEntry
from django.core import mail
from django.test import Client

from apps.accounts import senza_email
from apps.accounts.models import AzioneAccount
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy
from tests.conftest import INIZIO_ANNO, crea_capo

pytestmark = pytest.mark.django_db

ACCOUNT = "/api/v1/amministrazione/account"
NUOVA = "una-nuova-password-lunga"


@pytest.fixture
def tecnico(coca):
    persona = crea_capo("Tea", "Tecnica", "tecnica@example.invalid")
    persona.utente.amministratore_tecnico = True
    persona.utente.save()
    return persona


@pytest.fixture
def aiuto(coca, reparto):
    """Staff of the reparto, not its capo unità: may not invite."""
    persona = crea_capo("Aldo", "Aiuto", "aiuto@example.invalid")
    Incarico.objects.create(
        persona=persona, ruolo=RuoloIncarico.STAFF, unita=reparto, data_inizio=INIZIO_ANNO
    )
    return persona


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _manda(chi, persona):
    return _client(chi).post(f"/api/v1/persone/{persona.pk}/nuova-password")


def _link(chi, account, motivo="Non riceve le email"):
    return _client(chi).post(
        f"{ACCOUNT}/{account.pk}/link-password",
        {"motivo": motivo},
        content_type="application/json",
    )


def _usa(testo: str, password: str = NUOVA):
    """What the app does with the key in the link."""
    chiave = re.search(r"/account/reimposta-password/([\w-]+)", testo).group(1)
    return Client().post(
        "/_allauth/browser/v1/auth/password/reset",
        {"key": chiave, "password": password},
        content_type="application/json",
    )


def test_chi_puo_mandarla(
    tecnico, aiuto, capo, capogruppo, csq, ragazza, genitore, estraneo, genitrice_senza_account
):
    puo = policy.puo_mandare_nuova_password
    for chi in (aiuto, capo, capogruppo, tecnico):
        assert puo(chi.utente, ragazza) and puo(chi.utente, genitore)
        assert not puo(chi.utente, genitrice_senza_account)
    for chi in (capogruppo, tecnico):
        assert puo(chi.utente, estraneo) and puo(chi.utente, capo)
    for chi in (aiuto, capo):
        assert not puo(chi.utente, estraneo) and not puo(chi.utente, capogruppo)
    for chi in (csq, ragazza, genitore, estraneo):
        for persona in (ragazza, genitore, capo):
            assert not puo(chi.utente, persona)
            assert _manda(chi, persona).status_code == 404
    assert mail.outbox == []


def test_non_un_capo_in_attesa_ne_un_account_chiuso(aiuto, capo, ragazza, genitore):
    aiuto.codice_socio = "9000000001"
    aiuto.save()
    assert policy.e_capo_in_attesa(aiuto.utente)
    assert _manda(aiuto, ragazza).status_code == 404
    genitore.utente.is_active = False
    genitore.utente.save()
    assert _manda(capo, genitore).status_code == 404
    ragazza.utente.email = senza_email.nuovo_indirizzo()
    ragazza.utente.save()
    assert _manda(capo, ragazza).status_code == 404


def test_l_email_parte_e_il_link_funziona(aiuto, genitore):
    risposta = _manda(aiuto, genitore)
    assert risposta.status_code == 200
    # Who sends it never sees the link.
    assert risposta.json() == {"email": "genitore@example.invalid"}
    assert [m.to for m in mail.outbox] == [["genitore@example.invalid"]]
    testo = mail.outbox[0].body
    assert _usa(testo).status_code in (200, 401)
    genitore.utente.refresh_from_db()
    assert genitore.utente.check_password(NUOVA)
    assert _usa(testo, "un-altra-password-lunga").status_code == 400  # once only
    azione = AzioneAccount.objects.get()
    assert (azione.tipo, azione.fatta_da) == ("EMAIL_PASSWORD", aiuto.utente)


def test_chi_non_aveva_una_password(capo, genitore):
    genitore.utente.set_unusable_password()
    genitore.utente.save()
    _manda(capo, genitore)
    _usa(mail.outbox[0].body)
    genitore.utente.refresh_from_db()
    assert genitore.utente.check_password(NUOVA)


def test_il_secondo_fattore_resta(capo, genitore):
    EmailAddress.objects.update_or_create(
        user=genitore.utente,
        email=genitore.utente.email,
        defaults={"verified": True, "primary": True},
    )
    TOTP.activate(genitore.utente, generate_totp_secret())
    _manda(capo, genitore)
    client_risposta = _usa(mail.outbox[0].body)
    assert client_risposta.status_code == 401
    assert client_risposta.client.get("/api/v1/io").status_code == 401
    # The new password alone does not log in either.
    accesso = Client().post(
        "/_allauth/browser/v1/auth/login",
        {"email": genitore.utente.email, "password": NUOVA},
        content_type="application/json",
    )
    assert accesso.status_code == 401
    in_attesa = [f["id"] for f in accesso.json()["data"]["flows"] if f.get("is_pending")]
    assert in_attesa == ["mfa_authenticate"]


def test_non_due_volte_di_seguito(capo, capogruppo, genitore):
    assert _manda(capo, genitore).status_code == 200
    di_nuovo = _manda(capogruppo, genitore)
    assert di_nuovo.status_code == 409 and "già partita" in di_nuovo.json()["detail"]
    assert len(mail.outbox) == 1
    azione = AzioneAccount.objects.get()
    AzioneAccount.objects.update(creato_il=azione.creato_il - timedelta(minutes=11))
    assert _manda(capo, genitore).status_code == 200


def test_il_link_solo_all_amministratore_tecnico(
    tecnico, aiuto, capo, capogruppo, csq, ragazza, genitore, estraneo
):
    for chi in (aiuto, capo, capogruppo, csq, ragazza, genitore, estraneo):
        assert _link(chi, genitore.utente).status_code == 403
    assert _link(tecnico, genitore.utente, motivo=" ").status_code == 400
    assert not AzioneAccount.objects.exists() and mail.outbox == []

    risposta = _link(tecnico, genitore.utente)
    assert risposta.status_code == 200
    link = risposta.json()["link"]
    # The person is told, without the link; the link is written nowhere.
    # So are the capigruppo.
    assert [m.to for m in mail.outbox] == [["genitore@example.invalid"], ["cg@example.invalid"]]
    chiave = link.rsplit("/", 1)[1]
    assert not any(chiave in m.body for m in mail.outbox)
    azione = AzioneAccount.objects.get()
    assert (azione.tipo, azione.motivo) == ("LINK_PASSWORD", "Non riceve le email")
    assert chiave not in str([v.changes for v in LogEntry.objects.get_for_object(azione)])
    _usa(link)
    genitore.utente.refresh_from_db()
    assert genitore.utente.check_password(NUOVA)


def test_il_link_non_per_un_account_chiuso_o_senza_email(tecnico, ragazza, genitore):
    genitore.utente.is_active = False
    genitore.utente.save()
    assert _link(tecnico, genitore.utente).status_code == 400
    ragazza.utente.email = senza_email.nuovo_indirizzo()
    ragazza.utente.save()
    assert "link personale" in _link(tecnico, ragazza.utente).json()["detail"]
    # The general action never gives a link.
    risposta = _client(tecnico).post(
        f"{ACCOUNT}/{tecnico.utente.pk}",
        {"tipo": "LINK_PASSWORD", "motivo": "Prova"},
        content_type="application/json",
    )
    assert risposta.status_code == 400 and not AzioneAccount.objects.exists()


def test_l_amministratore_manda_l_email_dagli_account(tecnico, estraneo):
    risposta = _client(tecnico).post(
        f"{ACCOUNT}/{estraneo.utente.pk}",
        {"tipo": "EMAIL_PASSWORD", "motivo": "Chiesto al telefono"},
        content_type="application/json",
    )
    assert risposta.status_code == 200 and "reimposta-password" not in str(risposta.json())
    assert [m.to for m in mail.outbox] == [[estraneo.utente.email]]  # one email, no notice
    assert AzioneAccount.objects.get().motivo == "Chiesto al telefono"


def test_il_riquadro_per_lo_staff_che_non_invita(aiuto, tecnico, capo, ragazza, genitore, estraneo):
    stato = _client(aiuto).get(f"/api/v1/persone/{ragazza.pk}/account").json()
    assert stato["persona"]["puo_mandare_password"] and not stato["persona"]["puo_invitare"]
    for scheda in (stato["persona"], *stato["genitori"]):
        assert scheda["email"] is None and scheda["inviti"] == []
    assert _client(aiuto).get(f"/api/v1/persone/{estraneo.pk}/account").status_code == 404
    assert _client(tecnico).get(f"/api/v1/persone/{ragazza.pk}/account").status_code == 404


def test_non_mentre_si_usa_l_app_al_posto_di_un_altro(capogruppo, capo, genitore):
    client = _client(capogruppo)
    client.post(
        "/api/v1/impersonazione",
        {"persona_id": capo.pk, "motivo": "Prova di quello che vede"},
        content_type="application/json",
    )
    risposta = client.post(f"/api/v1/persone/{genitore.pk}/nuova-password")
    assert risposta.status_code == 403 and risposta.json()["codice"] == "impersonazione"
