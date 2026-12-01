"""«A chi rivolgersi» (DEC-457, AGESCI policy «Crescere protetti» 2026)."""

import pytest
from django.test import Client

from apps.documenti.models import Documento
from apps.organizzazione import tutela
from apps.permessi import policy

pytestmark = pytest.mark.django_db
URL = "/api/v1/a-chi-rivolgersi"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


@pytest.fixture
def documento_policy(capogruppo):
    return Documento.objects.create(
        titolo="Crescere protetti",
        descrizione="La policy AGESCI per la tutela dei minori.",
        file="documenti/crescere-protetti.pdf",
        nome_file="crescere-protetti.pdf",
        tipo_file="application/pdf",
        dimensione=1000,
        durata="SEMPRE",
        per_genitori=True,
    )


def test_i_riferimenti_per_ogni_ruolo(capo, capogruppo, csq, ragazza, genitore, estraneo):
    capo.cellulare = "3331234567"
    capo.save()

    def ruoli(chi):
        return [(r["nome"], r["ruolo"]) for r in _client(chi).get(URL).json()["riferimenti"]]

    # The parent and the ragazza: the capo unità of the reparto, then the capigruppo.
    for chi in (genitore, ragazza, csq, capo):
        assert ruoli(chi) == [("Anna", "Capo unità"), ("Bruno", "Capogruppo")]
    # Someone of no unit: the capigruppo only.
    assert ruoli(estraneo) == [("Bruno", "Capogruppo")]
    riferimento = _client(genitore).get(URL).json()["riferimenti"][0]
    assert riferimento["email"] == "capo@example.invalid"
    assert riferimento["cellulare"] == "3331234567"
    risposta = _client(genitore).get(URL).json()
    assert risposta["indirizzo_nazionale"] == "crescereprotetti@agesci.it"
    assert risposta["testo"] == tutela.TESTO_BASE
    assert risposta["documento"] is None
    assert Client().get(URL).status_code == 401


def test_testo_e_policy_dai_capigruppo(
    capo, capogruppo, ragazza, genitore, estraneo, documento_policy
):
    url = "/api/v1/impostazioni/tutela"
    corpo = {"testo": "Zona Irpinia: i responsabili sono…", "documento": documento_policy.pk}
    for chi in (capo, ragazza, genitore, estraneo):
        assert not policy.puo_modificare_tutela(chi.utente)
        assert _client(chi).put(url, corpo, "application/json").status_code == 403
    risposta = _client(capogruppo).put(url, corpo, "application/json").json()
    assert risposta["documento_tutela"] == documento_policy.pk
    assert risposta["testo_tutela"].startswith("Zona Irpinia")
    # The parent reads the group's text and the link to the policy, addressed to the parents.
    letto = _client(genitore).get(URL).json()
    assert letto["testo"].startswith("Zona Irpinia")
    assert letto["documento"] == {"id": documento_policy.pk, "titolo": "Crescere protetti"}
    # Who may not read that document gets no link.
    assert _client(estraneo).get(URL).json()["documento"] is None
    assert (
        _client(capogruppo)
        .put(url, {"testo": "", "documento": 99999}, "application/json")
        .status_code
        == 400
    )
