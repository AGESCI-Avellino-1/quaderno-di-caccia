"""The capigruppo are told when where the families pay, or where the emails go out from,
changes."""

from unittest import mock

import pytest
from django.contrib import admin
from django.core import mail
from django.test import Client, RequestFactory

from apps.accounts.models import User
from apps.impostazioni.avvisi_capigruppo import CAMPI_PAGAMENTO, CAMPI_POSTA
from apps.impostazioni.models import EmailInCoda, Impostazioni
from apps.organizzazione.models import Gruppo, Incarico, RuoloIncarico
from tests import test_paypal_app as pp
from tests.conftest import INIZIO_ANNO, crea_capo
from tests.test_impostazioni import MAILERS_VERI, SMTP

pytestmark = pytest.mark.django_db
finto = pp.finto
PAGAMENTI = "/api/v1/quote/impostazioni"
POSTA = "/api/v1/impostazioni/smtp"
IBAN = "IT60X0542811101000000123456"
JSON = "application/json"


@pytest.fixture(autouse=True)
def notifiche(monkeypatch):
    finta = mock.Mock(return_value=0)
    monkeypatch.setattr("apps.notifiche.servizi.notifica", finta)
    return finta


@pytest.fixture
def altro_capogruppo(gruppo, coca):
    persona = crea_capo("Ada", "Seconda", "ada@example.invalid")
    Incarico.objects.create(
        persona=persona, ruolo=RuoloIncarico.CAPOGRUPPO, gruppo=gruppo, data_inizio=INIZIO_ANNO
    )
    return persona


@pytest.fixture
def tecnico(db) -> User:
    return User.objects.create_user(email="tecnico@example.invalid", amministratore_tecnico=True)


def _client(utente) -> Client:
    client = Client()
    client.force_login(utente)
    return client


def _paga(client, **cambi):
    dati = client.get(PAGAMENTI).json() | cambi
    risposta = client.put(PAGAMENTI, dati, content_type=JSON)
    assert risposta.status_code == 200, risposta.content


def test_l_iban_nuovo_a_tutti_anche_a_chi_lo_cambia(capogruppo, altro_capogruppo, notifiche):
    client = _client(capogruppo.utente)
    _paga(client, iban=IBAN, intestatario_conto="Gruppo", bonifico_attivo=True)
    tutti = {capogruppo.utente.email, altro_capogruppo.utente.email}
    assert {a for m in mail.outbox for a in m.to} == tutti and len(mail.outbox) == 2
    testo = mail.outbox[0].body
    assert "finisce con 3456" in testo and capogruppo.cognome in testo
    assert IBAN not in testo and IBAN not in mail.outbox[0].subject
    categoria, persone, titolo, percorso, _ = notifiche.call_args.args
    assert categoria == "sicurezza" and percorso == "/impostazioni"
    assert {p.pk for p in persone} == {capogruppo.pk, altro_capogruppo.pk}
    assert "3456" not in titolo

    mail.outbox.clear()
    _paga(client)  # saved again as it is
    assert mail.outbox == []


def test_un_avviso_che_non_parte_non_ferma_la_modifica(gruppo, capogruppo):
    with mock.patch("apps.impostazioni.email.invia", side_effect=ConnectionRefusedError):
        _paga(_client(capogruppo.utente), iban=IBAN)
    gruppo.refresh_from_db()
    assert gruppo.iban == IBAN
    assert EmailInCoda.objects.get().destinatari == [capogruppo.utente.email]


def test_paypal_collegato_e_scollegato(finto, gruppo, capogruppo, tecnico, settings):
    settings.FRONTEND_URL = "https://qdc.example.invalid"
    client = _client(tecnico)
    risposta = client.put(pp.COLLEGAMENTO, pp.CREDENZIALI, content_type=JSON)
    assert risposta.status_code == 200, risposta.content
    client.delete(pp.COLLEGAMENTO)
    client.delete(pp.COLLEGAMENTO)  # nothing linked any more
    collegato, scollegato = mail.outbox
    assert pp.CREDENZIALI["client_id"].strip()[-4:] in collegato.body
    assert pp.CREDENZIALI["segreto"] not in collegato.body
    assert "scollegato" in scollegato.body


# --- The mail server --------------------------------------------------------------------------


def test_la_posta_si_dice_anche_dal_server_di_prima(gruppo, capogruppo, tecnico, settings):
    settings.MAILERS = MAILERS_VERI
    imp = Impostazioni.carica()
    imp.smtp_host, imp.mittente = "vecchio.example.invalid", "Vecchio <vecchio@example.invalid>"
    imp.save()
    passate = []

    class Finto:
        def __init__(self, **opzioni):
            self.opzioni = opzioni

        def send_messages(self, messaggi):
            salvato = Impostazioni.objects.get().smtp_host
            passate.append((self.opzioni["host"], self.opzioni["timeout"], salvato, messaggi))
            return len(messaggi)

    nuovo = SMTP | {"host": "nuovo.example.invalid"}
    with mock.patch("apps.impostazioni.posta.SmtpBackend", Finto):
        risposta = _client(tecnico).put(POSTA, nuovo, content_type=JSON)
    assert risposta.json()["avviso_dal_server_di_prima"] is True
    prima, dopo = passate
    # The first before the change, without waiting long.
    assert prima[:3] == ("vecchio.example.invalid", 5, "vecchio.example.invalid")
    assert dopo[0] == dopo[2] == "nuovo.example.invalid"
    assert prima[3][0].from_email == "Vecchio <vecchio@example.invalid>"
    for _, _, _, [email] in passate:
        assert email.to == [capogruppo.utente.email]
        assert "nuovo.example.invalid" in email.body and SMTP["password"] not in email.body


def test_il_server_di_prima_spento_non_ferma(gruppo, capogruppo, tecnico, settings):
    settings.MAILERS = MAILERS_VERI
    imp = Impostazioni.carica()
    imp.smtp_host = "vecchio.example.invalid"
    imp.save()

    class Finto:
        def __init__(self, host, **opzioni):
            self.host = host

        def send_messages(self, messaggi):
            if self.host == "vecchio.example.invalid":
                raise TimeoutError
            mail.outbox.extend(messaggi)

    with mock.patch("apps.impostazioni.posta.SmtpBackend", Finto):
        risposta = _client(tecnico).put(POSTA, SMTP, content_type=JSON)
    assert risposta.json()["avviso_dal_server_di_prima"] is False
    assert Impostazioni.objects.get().smtp_host == SMTP["host"]
    [email] = mail.outbox
    assert "il server di prima non ha risposto" in email.body


def test_gmail_si_scollega_dopo_l_avviso(gruppo, capogruppo, tecnico, monkeypatch):
    from apps.impostazioni import avvisi_capigruppo, gmail, segreti

    imp = Impostazioni.carica()
    imp.modo_invio, imp.gmail_indirizzo = "GMAIL", "gruppo@example.invalid"
    imp.gmail_refresh_token = segreti.cifra("rinnovo")
    imp.save()
    passi = []

    class Finto:
        def __init__(self, imp, attesa=None):
            passi.append(("avviso", segreti.decifra(imp.gmail_refresh_token), attesa))

        def send_messages(self, messaggi):
            pass

    monkeypatch.setattr(gmail, "GmailBackend", Finto)
    monkeypatch.setattr(
        gmail, "revoca", lambda i: passi.append(("revoca", segreti.decifra(i.gmail_refresh_token)))
    )
    risposta = _client(tecnico).post("/api/v1/impostazioni/gmail/scollega")
    assert risposta.json()["avviso_dal_server_di_prima"] is True
    assert passi == [
        ("avviso", "rinnovo", avvisi_capigruppo.ATTESA_SECONDI),
        ("revoca", "rinnovo"),
    ]


def test_accendere_la_prova_delle_email_si_dice_prima(gruppo, capogruppo, tecnico, settings):
    settings.MAILERS = MAILERS_VERI
    settings.QDC_MAILPIT_CONSENTITO = True
    mail.outbox = []
    risposta = _client(tecnico).put(
        "/api/v1/impostazioni/email-di-prova", {"attiva": True}, content_type=JSON
    )
    assert risposta.status_code == 200
    # From the real server; the second one ends up in Mailpit, as everything from now on.
    [email] = mail.outbox
    assert email.to == [capogruppo.utente.email] and "modalità di prova" in email.body


# --- The Django admin -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("modello", "campi"), [(Gruppo, CAMPI_PAGAMENTO), (Impostazioni, CAMPI_POSTA)]
)
def test_nell_amministrazione_si_leggono_e_basta(gruppo, tecnico, modello, campi):
    richiesta = RequestFactory().get("/")
    richiesta.user = tecnico
    pagina = admin.site.get_model_admin(modello)
    aperti = pagina.get_form(richiesta, modello.objects.first()).base_fields
    assert not set(aperti) & set(campi)
