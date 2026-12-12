"""Accounts without an email for L/C and E/G, from the personal link (DEC-530)."""

import pytest
from django.core import mail
from django.core.mail import EmailMessage
from django.test import Client

from apps.accounts import senza_email
from apps.accounts.models import Invito, LinkAttivazione
from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
from apps.organizzazione.models import Composizione, TipoUnita, Unita
from apps.permessi import policy
from tests.conftest import INIZIO_ANNO, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db

PASSWORD = "Una-password-lunga-42"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


@pytest.fixture
def guida(reparto):
    """A 15-year-old guida of the reparto, no account, no email."""
    persona = crea_persona("Ada", "Guida", codice_socio="7654321", data_nascita=nato_anni_fa(15))
    Appartenenza.objects.create(
        persona=persona, unita=reparto, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    return persona


@pytest.fixture
def clan(gruppo):
    return Unita.objects.create(
        gruppo=gruppo, nome="Clan", tipo=TipoUnita.CLAN_FUOCO, composizione=Composizione.MISTA
    )


def _link(chi, persona) -> tuple[str, str]:
    link = _client(chi).post(f"/api/v1/persone/{persona.pk}/link-attivazione").json()["link"]
    codice, segreto = link.rstrip("/").split("/")[-2:]
    return codice, segreto


def _attiva_senza_email(client, codice, segreto, persona):
    return client.post(
        "/api/v1/attivazione",
        {
            "codice_socio": codice,
            "segreto": segreto,
            "data_nascita": str(persona.data_nascita),
            "senza_email": True,
        },
        content_type="application/json",
    )


def _entra(client, codice, password=PASSWORD):
    indirizzo = client.post(
        "/api/v1/accesso/codice", {"codice_socio": codice}, content_type="application/json"
    ).json()["email"]
    return client.post(
        "/_allauth/browser/v1/auth/login",
        {"email": indirizzo, "password": password},
        content_type="application/json",
    )


def test_dal_link_all_accesso_con_codice_socio(capo, guida):
    # A made-up address the guida had written before: it stops working.
    finto = Invito.objects.create(email="finto@example.invalid", persona=guida)
    codice, segreto = _link(capo, guida)
    ragazza = Client()
    aperto = ragazza.get(f"/api/v1/attivazione/{codice}/{segreto}").json()
    assert aperto["senza_email"] is True and aperto["nuova_password"] is False
    mail.outbox.clear()
    risposta = _attiva_senza_email(ragazza, codice, segreto, guida).json()
    assert risposta["email"] == "" and "/invito/" in risposta["link"]
    assert mail.outbox == []  # nothing sent anywhere
    finto.refresh_from_db()
    assert not finto.valido
    # The invitation, then the sign-up as with every invitation.
    token = risposta["link"].rstrip("/").split("/")[-1]
    invito = ragazza.post(
        "/api/v1/inviti/accetta", {"token": token}, content_type="application/json"
    ).json()
    assert invito["senza_email"] is True and invito["codice_socio"] == "7654321"
    registrata = ragazza.post(
        "/_allauth/browser/v1/auth/signup",
        {"email": invito["email"], "password": PASSWORD},
        content_type="application/json",
    )
    assert registrata.status_code == 200, registrata.content
    guida.refresh_from_db()
    assert senza_email.e_interno(guida.utente.email)
    assert LinkAttivazione.objects.get().usato_il is not None
    io = ragazza.get("/api/v1/io").json()
    assert io["senza_email"] is True and io["codice_socio"] == "7654321"
    # Logging in again with the codice socio and the password.
    altra = Client()
    assert _entra(altra, "7654321").status_code == 200
    assert altra.get("/api/v1/io").json()["persona"]["id"] == guida.pk
    assert _entra(Client(), "7654321", "sbagliata").status_code == 400


def test_un_codice_sconosciuto_non_si_distingue(guida):
    risposta = (
        Client()
        .post(
            "/api/v1/accesso/codice", {"codice_socio": "0000000"}, content_type="application/json"
        )
        .json()
    )
    assert senza_email.e_interno(risposta["email"])
    assert _entra(Client(), "0000000").status_code == 400


def test_in_rs_serve_l_email(capo, capogruppo, guida, clan):
    rover = crea_persona("Rino", "Rover", codice_socio="1112223", data_nascita=nato_anni_fa(17))
    Appartenenza.objects.create(
        persona=rover, unita=clan, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    codice, segreto = _link(capogruppo, rover)
    assert Client().get(f"/api/v1/attivazione/{codice}/{segreto}").json()["senza_email"] is False
    risposta = _attiva_senza_email(Client(), codice, segreto, rover)
    assert risposta.status_code == 400


def test_nuovo_link_nuova_password(capo, guida):
    codice, segreto = _link(capo, guida)
    ragazza = Client()
    link = _attiva_senza_email(ragazza, codice, segreto, guida).json()["link"]
    token = link.rstrip("/").split("/")[-1]
    email = ragazza.post(
        "/api/v1/inviti/accetta", {"token": token}, content_type="application/json"
    ).json()["email"]
    ragazza.post(
        "/_allauth/browser/v1/auth/signup",
        {"email": email, "password": PASSWORD},
        content_type="application/json",
    )
    guida.refresh_from_db()
    # Forgotten password: a capo gives a new link to the same account.
    assert policy.puo_generare_link_attivazione(capo.utente, guida)
    codice, segreto = _link(capo, guida)
    aperto = Client().get(f"/api/v1/attivazione/{codice}/{segreto}").json()
    assert aperto["nuova_password"] is True
    dati = {"codice_socio": codice, "segreto": segreto, "password": "Nuova-password-lunga-7"}
    sbagliata = Client().post(
        "/api/v1/attivazione/password",
        {**dati, "data_nascita": "2000-01-01"},
        content_type="application/json",
    )
    assert sbagliata.status_code == 400
    assert LinkAttivazione.objects.filter(date_sbagliate=1).exists()
    assert (
        Client()
        .post(
            "/api/v1/attivazione/password",
            {**dati, "data_nascita": str(guida.data_nascita)},
            content_type="application/json",
        )
        .status_code
        == 200
    )
    assert _entra(Client(), "7654321", "Nuova-password-lunga-7").status_code == 200
    # The link is spent; a creating link is refused to who already has the account.
    assert Client().get(f"/api/v1/attivazione/{codice}/{segreto}").status_code == 400


def test_le_email_agli_indirizzi_interni_non_partono(guida, settings):
    from django.core.mail import mailers

    from tests.test_impostazioni import MAILERS_VERI

    settings.MAILERS = MAILERS_VERI
    interno = senza_email.nuovo_indirizzo()
    mail.outbox = []
    # Always-sent types too (login codes, invitations): nobody receives these addresses.
    for tipo in ("", "invito"):
        for destinatari in ([interno], [interno, "vera@example.invalid"]):
            messaggio = EmailMessage("Prova", "Testo", to=destinatari)
            if tipo:
                messaggio.extra_headers["X-QdC-Tipo"] = tipo
            mailers["default"].send_messages([messaggio])
    assert [m.to for m in mail.outbox] == [["vera@example.invalid"]] * 2


def test_passato_in_rs_l_app_chiede_l_email(capo, capogruppo, guida, clan, reparto):
    from django.utils import timezone

    codice, segreto = _link(capo, guida)
    ragazza = Client()
    link = _attiva_senza_email(ragazza, codice, segreto, guida).json()["link"]
    token = link.rstrip("/").split("/")[-1]
    email = ragazza.post(
        "/api/v1/inviti/accetta", {"token": token}, content_type="application/json"
    ).json()["email"]
    ragazza.post(
        "/_allauth/browser/v1/auth/signup",
        {"email": email, "password": PASSWORD},
        content_type="application/json",
    )
    assert ragazza.get("/api/v1/io").json()["email_da_aggiungere"] is False
    Appartenenza.objects.filter(persona=guida).update(data_fine=timezone.localdate())
    Appartenenza.objects.create(
        persona=guida,
        unita=clan,
        ruolo=RuoloAppartenenza.RAGAZZO,
        data_inizio=timezone.localdate(),
    )
    assert ragazza.get("/api/v1/io").json()["email_da_aggiungere"] is True
    guida.refresh_from_db()
    # The capi see it in the account panel.
    scheda = _client(capogruppo).get(f"/api/v1/persone/{guida.pk}/account").json()["persona"]
    assert scheda["senza_email"] is True and scheda["email_da_aggiungere"] is True


def test_aggiunge_la_sua_email_e_prende_il_posto_di_quella_interna(capo, guida):
    import re

    codice, segreto = _link(capo, guida)
    ragazza = Client()
    link = _attiva_senza_email(ragazza, codice, segreto, guida).json()["link"]
    token = link.rstrip("/").split("/")[-1]
    email = ragazza.post(
        "/api/v1/inviti/accetta", {"token": token}, content_type="application/json"
    ).json()["email"]
    ragazza.post(
        "/_allauth/browser/v1/auth/signup",
        {"email": email, "password": PASSWORD},
        content_type="application/json",
    )
    mail.outbox.clear()
    risposta = ragazza.post(
        "/api/v1/io/email-propria",
        {"email": "ada@example.invalid"},
        content_type="application/json",
    )
    assert risposta.status_code == 200, risposta.content
    assert mail.outbox[-1].to == ["ada@example.invalid"]
    from urllib.parse import unquote

    chiave = unquote(re.search(r"verifica-email/([^\s\"'<]+)", mail.outbox[-1].body).group(1))
    verificata = Client().post(
        "/_allauth/browser/v1/auth/email/verify",
        {"key": chiave},
        content_type="application/json",
    )
    assert verificata.status_code in (200, 401), verificata.content
    guida.refresh_from_db()
    assert guida.utente.email == "ada@example.invalid"
    assert ragazza.get("/api/v1/io").json()["senza_email"] is False
    # A normal account: no second time.
    assert (
        ragazza.post(
            "/api/v1/io/email-propria",
            {"email": "x@example.invalid"},
            content_type="application/json",
        ).status_code
        == 400
    )
