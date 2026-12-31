import uuid

import pytest
from django.http import JsonResponse
from django.test import Client, RequestFactory
from django.utils import timezone

from apps.accounts.models import Invito
from apps.core.idempotenza import INTERROTTA_DOPO, IdempotenzaMiddleware
from apps.core.models import RichiestaIdempotente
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


# --- The key is taken before executing ---------------------------------------------------------


@pytest.fixture
def manda(capo):
    chiave = str(uuid.uuid4())

    def _manda(vista, percorso="/api/v1/movimenti"):
        richiesta = RequestFactory().post(percorso, headers={"Idempotency-Key": chiave})
        richiesta.user = capo.utente
        return IdempotenzaMiddleware(vista)(richiesta)

    return _manda


def _creato(richiesta):
    return JsonResponse({}, status=201)


def test_copia_arrivata_durante_la_prima(manda):
    copie = []

    def vista(richiesta):
        copie.append(manda(_creato))
        return _creato(richiesta)

    assert manda(vista).status_code == 201
    assert copie[0].status_code == 429 and copie[0]["Retry-After"]
    dopo = manda(vista)
    assert dopo.status_code == 201 and dopo["Idempotent-Replayed"] == "true"
    assert len(copie) == 1


def test_scrittura_fallita_libera_la_chiave(manda):
    def vista(richiesta):
        raise RuntimeError

    with pytest.raises(RuntimeError):
        manda(vista)
    assert manda(lambda r: JsonResponse({}, status=500)).status_code == 500
    assert not RichiestaIdempotente.objects.exists()
    assert "Idempotent-Replayed" not in manda(_creato)


def test_scrittura_rimasta_a_meta_si_riprende(manda, capo):
    """A process that dies leaves the key taken: only for a while, or the queue would stop."""

    def muore(richiesta):
        RichiestaIdempotente.objects.update(creato_il=timezone.now() - INTERROTTA_DOPO * 2)
        dopo = manda(_creato)
        assert dopo.status_code == 201 and "Idempotent-Replayed" not in dopo
        return JsonResponse({}, status=500)

    manda(muore)
    # The late end of the first does not touch the outcome of who took it over.
    assert manda(_creato)["Idempotent-Replayed"] == "true"
    assert manda(_creato, "/api/v1/altro").status_code == 422
