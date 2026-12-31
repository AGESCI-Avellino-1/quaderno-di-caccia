import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.contrib.sessions.models import Session
from django.db import connection
from django.test import Client
from django.utils import timezone

from apps.dispositivi.middleware import CODICE_REVOCATO, INTESTAZIONE_SCADENZA
from apps.dispositivi.models import Dispositivo

pytestmark = pytest.mark.django_db


def _client(persona) -> Client:
    client = Client()
    client.force_login(persona.utente)
    return client


def _registra(client: Client, **dati):
    return client.post(
        "/api/v1/dispositivi", {"nome": "Telefono", **dati}, content_type="application/json"
    )


def test_registrazione_lega_il_dispositivo_alla_sessione(capo):
    client = _client(capo)
    risposta = _registra(client)
    assert risposta.status_code == 201
    assert risposta.json()["corrente"] is True
    # Every later response renews the offline window (DEC-97).
    assert INTESTAZIONE_SCADENZA in client.get("/api/v1/io")


def test_senza_dispositivo_nessuna_scadenza(capo):
    assert INTESTAZIONE_SCADENZA not in _client(capo).get("/api/v1/io")


def test_revoca_dal_proprietario_scollega_la_sessione(capo):
    client = _client(capo)
    id_dispositivo = _registra(client).json()["id"]
    assert client.post(f"/api/v1/dispositivi/{id_dispositivo}/revoca").status_code == 200
    # The session was deleted at revocation: the next call is anonymous.
    assert client.get("/api/v1/io").status_code == 401


def test_revoca_da_capogruppo_e_codice_per_il_client(capo, capogruppo):
    telefono = _client(capo)
    id_dispositivo = _registra(telefono).json()["id"]
    # Simulate a session the revocation could not delete (e.g. key rotated meanwhile).
    Dispositivo.objects.filter(pk=id_dispositivo).update(chiave_sessione="")

    cg = _client(capogruppo)
    assert any(d["id"] == id_dispositivo for d in cg.get("/api/v1/dispositivi?tutti=true").json())
    assert cg.post(f"/api/v1/dispositivi/{id_dispositivo}/revoca").status_code == 200

    risposta = telefono.get("/api/v1/io")
    assert risposta.status_code == 401
    assert risposta.json()["codice"] == CODICE_REVOCATO
    assert telefono.get("/api/v1/io").status_code == 401  # logged out for good


def test_altri_non_vedono_ne_revocano(capo, estraneo):
    id_dispositivo = _registra(_client(capo)).json()["id"]
    altro = _client(estraneo)
    assert altro.get("/api/v1/dispositivi?tutti=true").status_code == 403
    assert altro.get("/api/v1/dispositivi").json() == []
    assert altro.post(f"/api/v1/dispositivi/{id_dispositivo}/revoca").status_code == 404


def test_dispositivo_revocato_non_si_riattiva(capo):
    client = _client(capo)
    id_dispositivo = _registra(client).json()["id"]
    Dispositivo.objects.filter(pk=id_dispositivo).update(revocato_il="2026-10-01T00:00Z")
    nuovo = _client(capo)
    assert _registra(nuovo, id=id_dispositivo).status_code == 403
    # A fresh registration after a new login is allowed: it is a new device.
    assert _registra(nuovo).status_code == 201


def test_stesso_dispositivo_dopo_nuovo_accesso(capo):
    id_dispositivo = _registra(_client(capo)).json()["id"]
    di_nuovo = _registra(_client(capo), id=id_dispositivo)
    assert di_nuovo.json()["id"] == id_dispositivo
    assert Dispositivo.objects.count() == 1


def test_id_di_un_altro_utente_ignorato(capo, genitore):
    id_altrui = _registra(_client(capo)).json()["id"]
    mio = _registra(_client(genitore), id=id_altrui).json()["id"]
    assert mio != id_altrui
    assert uuid.UUID(mio)


def test_stato_senza_accesso_dopo_la_revoca(capo):
    """The lost phone has no session any more: it asks with its id alone."""
    client = _client(capo)
    id_dispositivo = _registra(client).json()["id"]
    anonimo = Client()
    assert anonimo.get(f"/api/v1/dispositivi/{id_dispositivo}/stato").json() == {"revocato": False}
    client.post(f"/api/v1/dispositivi/{id_dispositivo}/revoca")
    assert anonimo.get(f"/api/v1/dispositivi/{id_dispositivo}/stato").json() == {"revocato": True}
    assert anonimo.get(f"/api/v1/dispositivi/{uuid.uuid4()}/stato").json() == {"revocato": True}


# --- Browsers with no PIN -----------------------------------------------------------------------

IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X) AppleWebKit/605.1.15"


def _elenco(client: Client, tutti: bool = False) -> list[dict]:
    return client.get(f"/api/v1/dispositivi{'?tutti=true' if tutti else ''}").json()


def test_un_browser_senza_pin_e_in_elenco_e_si_scollega(capo, capogruppo):
    telefono, cg = _client(capo), _client(capogruppo)
    io = telefono.get("/api/v1/io", headers={"User-Agent": IPHONE})
    assert io.json()["dispositivo_protetto"] is False
    assert INTESTAZIONE_SCADENZA not in io  # keeps nothing: no offline window
    telefono.get("/api/v1/io")

    [suo] = [d for d in _elenco(cg, tutti=True) if d["utente"] == capo.utente.email]
    assert (suo["nome"], suo["solo_online"]) == ("iPhone", True)
    assert cg.post(f"/api/v1/dispositivi/{suo['id']}/revoca").status_code == 200
    assert telefono.get("/api/v1/io").status_code == 401


def test_con_il_pin_resta_un_solo_dispositivo(capo):
    client = _client(capo)
    client.get("/api/v1/io")
    protetto = _registra(client).json()
    assert protetto["solo_online"] is False
    assert client.get("/api/v1/io").json()["dispositivo_protetto"] is True
    # Back to keeping nothing: the same one, that may not hold offline data any more.
    di_nuovo = _registra(client, solo_online=True).json()
    assert (di_nuovo["id"], di_nuovo["solo_online"]) == (protetto["id"], True)
    assert client.get("/api/v1/io").json()["dispositivo_protetto"] is False
    assert Dispositivo.objects.count() == 1


def test_riprendendo_il_dispositivo_di_prima_non_ne_restano_due(capo):
    vecchio = _registra(_client(capo)).json()["id"]
    client = _client(capo)
    client.get("/api/v1/io")
    assert _registra(client, id=vecchio).json()["id"] == vecchio
    assert [d["id"] for d in _elenco(client)] == [vecchio]
    assert client.get("/api/v1/io").status_code == 200


def test_senza_pin_niente_dati_per_il_campo(capo, reparto):
    client = _client(capo)
    client.get("/api/v1/io")
    assert client.get(f"/api/v1/campo/{reparto.pk}").status_code == 403
    _registra(client)
    assert client.get(f"/api/v1/campo/{reparto.pk}").status_code == 200


def test_finita_la_sessione_un_browser_senza_pin_esce_dall_elenco(capo):
    chiuso, scaduto, qui = _client(capo), _client(capo), _client(capo)
    for client in (chiuso, scaduto, qui):
        client.get("/api/v1/io")
    assert len(_elenco(qui)) == 3
    chiave = scaduto.session.session_key
    chiuso.logout()
    Session.objects.filter(pk=chiave).update(expire_date=timezone.now() - timedelta(days=1))
    assert [d["corrente"] for d in _elenco(qui)] == [True]
    # Leaving everywhere else does not bring them back as disconnected.
    assert len(qui.post("/api/v1/dispositivi/esci-dagli-altri").json()) == 1


@pytest.mark.skipif(connection.vendor != "postgresql", reason="serve PostgreSQL")
@pytest.mark.django_db(transaction=True)
def test_richieste_insieme_registrano_il_browser_una_volta(capo):
    cookie = _client(capo).cookies

    def avvia(_):
        client = Client()
        client.cookies = cookie
        try:
            return client.get("/api/v1/io").status_code
        finally:
            connection.close()

    with ThreadPoolExecutor(6) as insieme:
        assert set(insieme.map(avvia, range(6))) == {200}
    assert Dispositivo.objects.count() == 1
