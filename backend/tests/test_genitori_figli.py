"""Parents with active children (DEC-448): the invitations, the children next to the name."""

import pytest
from django.test import Client

from apps.anagrafica.models import RelazioneTutela
from tests.conftest import crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


@pytest.fixture
def genitore_di_un_uscito(db):
    """A parent without account of a boy who left: no active membership."""
    uscito = crea_persona("Piero", "Andato", data_nascita=nato_anni_fa(13))
    uscito.codice_socio = "1112223"
    uscito.save()
    padre = crea_persona("Paolo", "Andato", email="paolo.andato@example.invalid")
    RelazioneTutela.objects.create(tutore=padre, minore=uscito, tipo="GENITORE")
    return padre


def test_inviti_solo_ai_genitori_di_figli_attivi(
    capogruppo, ragazza, genitrice_senza_account, genitore_di_un_uscito
):
    url = "/api/v1/inviti/candidati?tipo=genitori"
    tutti = {c["id"] for c in _client(capogruppo).get(url).json()}
    assert {genitrice_senza_account.pk, genitore_di_un_uscito.pk} <= tutti
    attivi = _client(capogruppo).get(f"{url}&solo_attivi=true").json()
    assert [c["id"] for c in attivi] == [genitrice_senza_account.pk]
    assert attivi[0]["figli"] == ["Giulia"]


def test_figli_accanto_al_genitore(capo, ragazza, genitore, genitore_di_un_uscito):
    elenco = _client(capo).get("/api/v1/persone?tipo=genitori").json()
    figli = {p["id"]: p["figli"] for p in elenco}
    assert figli[genitore.pk] == ["Giulia"]
    assert figli.get(genitore_di_un_uscito.pk, []) == []  # no active child
    assert _client(capo).get(f"/api/v1/persone/{genitore.pk}").json()["figli"] == ["Giulia"]
    # The parent's own page: no parentheses for who is not a capo.
    assert _client(genitore).get(f"/api/v1/persone/{genitore.pk}").json()["figli"] == []


def test_genitori_inattivi_fuori_dall_elenco(
    capo, ragazza, reparto, genitore, genitore_di_un_uscito
):
    """DEC-449: a parent with no child in a unit today is out of the list, unless asked;
    with a unit chosen, only its members' parents."""
    elenco = "/api/v1/persone?tipo=genitori"
    attivi = {p["id"] for p in _client(capo).get(elenco).json()}
    assert genitore.pk in attivi and genitore_di_un_uscito.pk not in attivi
    tutti = {p["id"] for p in _client(capo).get(f"{elenco}&inattivi=true").json()}
    assert genitore_di_un_uscito.pk in tutti
    unita = {
        p["id"] for p in _client(capo).get(f"{elenco}&unita={reparto.pk}&inattivi=true").json()
    }
    assert unita == {genitore.pk}
    scheda = _client(capo).get(f"/api/v1/persone/{genitore_di_un_uscito.pk}").json()
    assert scheda["genitore_inattivo"] is True
    assert _client(capo).get(f"/api/v1/persone/{genitore.pk}").json()["genitore_inattivo"] is False


def test_account_e_inviti_dei_genitori(capo, ragazza, genitore, genitrice_senza_account):
    """DEC-450: active account, valid invitation, expired one, never invited."""
    from datetime import timedelta

    from django.utils import timezone

    from apps.accounts.models import Invito

    padre = crea_persona("Pio", "Senza", data_nascita=nato_anni_fa(45))  # no email
    RelazioneTutela.objects.create(tutore=padre, minore=ragazza, tipo="GENITORE")
    url = "/api/v1/persone?tipo=genitori"

    def stati():
        return {p["id"]: p for p in _client(capo).get(url).json()}

    assert stati()[genitore.pk]["accesso"] == "ACCOUNT"
    assert stati()[genitrice_senza_account.pk]["accesso"] == "MAI"
    assert stati()[padre.pk]["senza_email"] is True
    invito = Invito.objects.create(email="lucia@example.invalid", persona=genitrice_senza_account)
    riga = stati()[genitrice_senza_account.pk]
    assert riga["accesso"] == "INVITATO" and riga["invito_valido_fino_al"]
    invito.scadenza = timezone.now() - timedelta(days=1)
    invito.save()
    assert stati()[genitrice_senza_account.pk]["accesso"] == "SCADUTO"
    # Not for who is not a capo.
    assert _client(genitore).get(url).json()[0]["accesso"] is None
