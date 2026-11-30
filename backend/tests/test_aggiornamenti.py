"""Updating the server from the administration (DEC-446): technical administrators only, the
latest release only with «Controlla ora», a recent authentication, the files shared with the
host and the email with the outcome."""

import json
import time
from unittest import mock

import pytest
from django.core import mail
from django.test import Client

from apps.accounts.models import User
from apps.aggiornamenti import servizi
from apps.aggiornamenti.models import RichiestaAggiornamento, StatoRichiesta, UltimaRelease
from apps.permessi import policy

pytestmark = pytest.mark.django_db

URL = "/api/v1/aggiornamenti"


@pytest.fixture(autouse=True)
def cartella(settings, tmp_path):
    settings.QDC_AGGIORNAMENTI_DIR = str(tmp_path / "aggiornamenti")
    return tmp_path / "aggiornamenti"


@pytest.fixture(autouse=True)
def installata(monkeypatch):
    monkeypatch.setattr("apps.aggiornamenti.servizi.versione_server", lambda: "1.56.0")
    monkeypatch.setattr("apps.aggiornamenti.api.versione_server", lambda: "1.56.0")


@pytest.fixture
def tecnico():
    return User.objects.create_user(email="tecnico@example.invalid", amministratore_tecnico=True)


def _client(utente, recente: bool = True) -> Client:
    client = Client()
    client.force_login(utente)
    if recente:
        # What allauth records at login or after a reauthentication.
        sessione = client.session
        sessione["account_authentication_methods"] = [{"method": "password", "at": time.time()}]
        sessione.save()
    return client


def _github(tag="v1.57.0", status=200):
    risposta = mock.Mock(status_code=status)
    risposta.json.return_value = {
        "tag_name": tag,
        "name": f"Quaderno di Caccia {tag[1:]}",
        "body": "### Novità\n\nTante cose.",
        "published_at": "2026-12-01T10:00:00Z",
        "html_url": f"https://github.com/x/y/releases/tag/{tag}",
    }
    return mock.patch("requests.get", return_value=risposta)


def test_solo_l_amministratore_tecnico(capo, capogruppo, ragazza, genitore, tecnico):
    for chi in (capo, capogruppo, ragazza, genitore):
        assert not policy.puo_aggiornare_server(chi.utente)
        assert _client(chi.utente).get(URL).status_code == 403
    assert policy.puo_aggiornare_server(tecnico)
    assert _client(tecnico).get(URL).json()["ultima"] is None


def test_controlla_ora_legge_l_ultima_release(tecnico):
    client = _client(tecnico)
    with _github() as get:
        stato = client.post(f"{URL}/controlla").json()
    assert "AGESCI-Avellino-1/quaderno-di-caccia/releases/latest" in get.call_args.args[0]
    assert stato["ultima"]["versione"] == "v1.57.0" and stato["disponibile"] is True
    assert stato["installata"] == "1.56.0"
    with _github("v1.56.0"):
        assert client.post(f"{URL}/controlla").json()["disponibile"] is False
    with _github(status=503):
        stato = client.post(f"{URL}/controlla").json()
    assert stato["ultima"]["errore"] == "GitHub ha risposto 503."


def test_richiesta_con_conferma_dell_identita(tecnico, cartella):
    with _github():
        _client(tecnico).post(f"{URL}/controlla")
    # Not confirmed recently: the ways allauth offers.
    vecchio = _client(tecnico, recente=False)
    risposta = vecchio.post(f"{URL}/richiesta", {"versione": "v1.57.0"}, "application/json")
    assert risposta.status_code == 401 and risposta.json()["riautenticazione_richiesta"]
    assert not RichiestaAggiornamento.objects.exists()

    client = _client(tecnico)
    for sbagliata in ("v1.56.0", "v1.58.0", "1.57.0", "latest"):
        risposta = client.post(f"{URL}/richiesta", {"versione": sbagliata}, "application/json")
        assert risposta.status_code == 400, sbagliata
    risposta = client.post(f"{URL}/richiesta", {"versione": "v1.57.0"}, "application/json")
    assert risposta.status_code == 201, risposta.content
    assert risposta.json()["annullabile"] is True
    scritta = json.loads((cartella / "richiesta.json").read_text())
    assert scritta["versione"] == "v1.57.0" and scritta["id"] == risposta.json()["id"]
    assert (
        client.post(f"{URL}/richiesta", {"versione": "v1.57.0"}, "application/json").status_code
        == 409
    )


def test_annullare_prima_che_il_server_la_prenda(tecnico, cartella):
    with _github():
        _client(tecnico).post(f"{URL}/controlla")
    client = _client(tecnico)
    client.post(f"{URL}/richiesta", {"versione": "v1.57.0"}, "application/json")
    (cartella / "richiesta.json").rename(cartella / "in-corso.json")  # taken by the host
    assert client.post(f"{URL}/richiesta/annulla").status_code == 409
    assert client.get(URL).json()["richiesta"]["stato"] == "IN_CORSO"
    (cartella / "in-corso.json").rename(cartella / "richiesta.json")
    RichiestaAggiornamento.objects.update(stato=StatoRichiesta.IN_ATTESA)
    stato = client.post(f"{URL}/richiesta/annulla").json()
    assert stato["richiesta"] is None and stato["storico"][0]["stato"] == "ANNULLATO"
    assert not (cartella / "richiesta.json").exists()


def test_cartella_non_pronta(tecnico, settings, tmp_path):
    (tmp_path / "file").write_text("non è una cartella")
    settings.QDC_AGGIORNAMENTI_DIR = str(tmp_path / "file" / "aggiornamenti")
    with _github():
        _client(tecnico).post(f"{URL}/controlla")
    risposta = _client(tecnico).post(
        f"{URL}/richiesta", {"versione": "v1.57.0"}, "application/json"
    )
    assert risposta.status_code == 503 and "guida di installazione" in risposta.json()["detail"]
    assert not RichiestaAggiornamento.objects.exists()


def test_avanzamento_esito_ed_email_una_volta(tecnico, cartella, capogruppo):
    with _github():
        _client(tecnico).post(f"{URL}/controlla")
    client = _client(tecnico)
    id_ = client.post(f"{URL}/richiesta", {"versione": "v1.57.0"}, "application/json").json()["id"]
    stato = {
        "id": id_,
        "fase": "build",
        "messaggio": "Costruzione",
        "percentuale": 45,
        "log": ["a"],
    }
    (cartella / "stato.json").write_text(json.dumps(stato))
    richiesta = client.get(URL).json()["richiesta"]
    assert richiesta["stato"] == "IN_CORSO" and richiesta["percentuale"] == 45
    assert not mail.outbox
    stato |= {
        "esito": "riuscito",
        "messaggio": "L'app è alla versione v1.57.0.",
        "percentuale": 100,
    }
    (cartella / "stato.json").write_text(json.dumps(stato))
    assert client.get(URL).json()["storico"][0]["stato"] == "RIUSCITO"
    client.get(URL)
    servizi.sincronizza()
    assert [m.to for m in mail.outbox] == [
        ["tecnico@example.invalid"]
    ]  # once, not to the capigruppo
    assert "v1.57.0" in mail.outbox[0].subject and "riuscito" in mail.outbox[0].subject


def test_l_ultima_release_si_legge_solo_a_richiesta(tecnico):
    with mock.patch("requests.get") as get:
        _client(tecnico).get(URL)
    get.assert_not_called()
    assert not UltimaRelease.objects.exists()


def test_richiesta_rifiutata_dal_server_si_chiude(tecnico, cartella):
    """A request the server could not read ends with an outcome without id: the request it
    had taken is closed, not left running forever."""
    with _github():
        _client(tecnico).post(f"{URL}/controlla")
    client = _client(tecnico)
    client.post(f"{URL}/richiesta", {"versione": "v1.57.0"}, "application/json")
    (cartella / "richiesta.json").rename(cartella / "in-corso.json")
    assert client.get(URL).json()["richiesta"]["stato"] == "IN_CORSO"
    (cartella / "in-corso.json").unlink()
    stato = {"id": None, "esito": "non_riuscito", "messaggio": "Richiesta non valida: ignorata."}
    (cartella / "stato.json").write_text(json.dumps(stato))
    richiesta = client.get(URL).json()["storico"][0]
    assert richiesta["stato"] == "NON_RIUSCITO" and "non valida" in richiesta["messaggio"]
    assert len(mail.outbox) == 1
