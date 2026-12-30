import uuid

import pytest
from django.test import Client

from apps.accounts.models import Invito
from tests.conftest import INIZIO_ANNO

pytestmark = pytest.mark.django_db


def _invita(client: Client, persona_id: int, chiave: str):
    return client.post(
        "/api/v1/inviti",
        {"persona_id": persona_id, "email": "x@example.invalid"},
        content_type="application/json",
        headers={"Idempotency-Key": chiave},
    )


def test_stessa_chiave_non_ripete_la_scrittura(capo, genitrice_senza_account):
    client = Client()
    client.force_login(capo.utente)
    chiave = str(uuid.uuid4())
    prima = _invita(client, genitrice_senza_account.pk, chiave)
    seconda = _invita(client, genitrice_senza_account.pk, chiave)
    assert prima.status_code == seconda.status_code == 201
    assert seconda["Idempotent-Replayed"] == "true"
    assert prima.json() and seconda.json() == {}  # the outcome only, never the data
    assert Invito.objects.count() == 1


def test_la_ripetizione_non_restituisce_dati(ragazza, capo):
    """A capo who lost the role replays an old write: no health data comes back, and none
    was ever stored."""
    from django.db import connection

    from apps.organizzazione.models import Incarico

    client = Client()
    client.force_login(capo.utente)
    chiave = str(uuid.uuid4())

    def scrive():
        return client.put(
            f"/api/v1/persone/{ragazza.pk}/sanitarie",
            {
                "nessuna_allergia": False,
                "nessun_farmaco": True,
                "allergie": [{"tipo": "ALLERGIA", "sostanza": "Arachidi", "gravita": "GRAVE"}],
                "farmaci": [],
            },
            content_type="application/json",
            headers={"Idempotency-Key": chiave},
        )

    prima = scrive()
    assert prima.status_code == 200 and "Arachidi" in prima.content.decode()
    with connection.cursor() as cursore:
        cursore.execute("SELECT * FROM core_richiestaidempotente")
        assert "Arachidi" not in str(cursore.fetchall())
    Incarico.objects.filter(persona=capo).update(data_fine=INIZIO_ANNO)
    seconda = scrive()
    assert seconda.status_code == 200 and seconda["Idempotent-Replayed"] == "true"
    assert seconda.json() == {}


def test_chiavi_diverse_scrivono_due_volte(capo, genitrice_senza_account):
    client = Client()
    client.force_login(capo.utente)
    _invita(client, genitrice_senza_account.pk, str(uuid.uuid4()))
    _invita(client, genitrice_senza_account.pk, str(uuid.uuid4()))
    assert Invito.objects.count() == 2


def test_chiave_non_uuid_rifiutata(capo, genitrice_senza_account):
    client = Client()
    client.force_login(capo.utente)
    assert _invita(client, genitrice_senza_account.pk, "non-un-uuid").status_code == 400


def test_chiave_riusata_su_altro_percorso(capo, genitrice_senza_account):
    client = Client()
    client.force_login(capo.utente)
    chiave = str(uuid.uuid4())
    _invita(client, genitrice_senza_account.pk, chiave)
    altra = client.post(
        "/api/v1/inviti/accetta",
        {"token": "x"},
        content_type="application/json",
        headers={"Idempotency-Key": chiave},
    )
    assert altra.status_code == 422


def test_errori_non_memorizzati(capo, estraneo):
    """A failed write (403 here) can be retried with the same key."""
    client = Client()
    client.force_login(capo.utente)
    chiave = str(uuid.uuid4())
    assert _invita(client, estraneo.pk, chiave).status_code == 403
    assert "Idempotent-Replayed" not in _invita(client, estraneo.pk, chiave)


def test_invito_non_valido_risponde_400(capo, ragazza):
    """Under-14 invitation without parental consent: a clear 400, not a 500."""
    ragazza.utente = None  # not yet invited
    ragazza.save()
    client = Client()
    client.force_login(capo.utente)
    risposta = _invita(client, ragazza.pk, str(uuid.uuid4()))
    assert risposta.status_code == 400
    assert "consenso" in risposta.json()["detail"]
