"""The flame of the reparto and the symbols by the names (DEC-525, DEC-526)."""

from datetime import date

import pytest
from django.test import Client

from apps.anagrafica.models import (
    Appartenenza,
    AppartenenzaSquadriglia,
    RelazioneTutela,
    RuoloAppartenenza,
)
from apps.organizzazione import servizi
from apps.organizzazione.models import (
    Composizione,
    Incarico,
    RuoloIncarico,
    Squadriglia,
    TipoUnita,
    Unita,
)
from apps.permessi import policy
from tests.conftest import INIZIO_ANNO, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _fiamma(chi, unita, persona_id):
    return _client(chi).put(
        f"/api/v1/unita/{unita.pk}/fiamma",
        {"persona_id": persona_id},
        content_type="application/json",
    )


def _eg(nome, reparto, squadriglia=None, login=None):
    persona = crea_persona(nome, "Eg", login, data_nascita=nato_anni_fa(13))
    Appartenenza.objects.create(
        persona=persona, unita=reparto, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    if squadriglia is not None:
        AppartenenzaSquadriglia.objects.create(
            persona=persona, squadriglia=squadriglia, data_inizio=INIZIO_ANNO
        )
    return persona


@pytest.fixture
def secondo(gruppo, reparto) -> Unita:
    """A reparto linked to the first one (DEC-279)."""
    altro = Unita.objects.create(
        gruppo=gruppo, nome="Reparto Due", tipo=TipoUnita.REPARTO, composizione=Composizione.MISTA
    )
    servizi.collega(reparto, altro)
    reparto.refresh_from_db()
    altro.refresh_from_db()
    return altro


def test_chi_nomina_la_fiamma(capo, capogruppo, csq, ragazza, estraneo, reparto):
    """The reparto staff and the capigruppo; not the ragazzi, the CSQ, the parents or
    others (DEC-525)."""
    genitore = crea_persona("Lia", "Genitore", "lia@example.invalid")
    RelazioneTutela.objects.create(tutore=genitore, minore=ragazza, tipo="GENITORE")
    assert policy.puo_nominare_fiamma(capo.utente, reparto)
    assert policy.puo_nominare_fiamma(capogruppo.utente, reparto)
    for chi in (csq, ragazza, estraneo, genitore):
        assert not policy.puo_nominare_fiamma(chi.utente, reparto)
        assert _fiamma(chi, reparto, ragazza.pk).status_code == 403
    assert _fiamma(capogruppo, reparto, ragazza.pk).status_code == 200
    reparto.refresh_from_db()
    assert reparto.fiamma == ragazza


def test_una_fiamma_per_reparto_tra_i_suoi_ragazzi(capo, ragazza, csq, reparto, gruppo):
    dati = _fiamma(capo, reparto, ragazza.pk).json()
    assert dati["fiamme"] == [
        {"reparto_id": reparto.pk, "reparto": str(reparto), "persona_id": ragazza.pk}
    ]
    assert dati["puo_nominare_fiamma"]
    assert dati["simboli"][str(ragazza.pk)] == ["fiamma"]
    # A new one replaces the previous.
    dati = _fiamma(capo, reparto, csq.pk).json()
    assert dati["simboli"] == {str(csq.pk): ["fiamma", "csq"]}
    # Nobody.
    assert _fiamma(capo, reparto, None).json()["fiamme"][0]["persona_id"] is None
    # Only an E/G of the reparto, and only for a reparto.
    capo_altro = crea_persona("Pio", "Capo", data_nascita=date(1980, 1, 1))
    assert _fiamma(capo, reparto, capo_altro.pk).status_code == 400
    branco = Unita.objects.create(
        gruppo=gruppo, nome="Branco", tipo=TipoUnita.BRANCO, composizione=Composizione.MISTA
    )
    Incarico.objects.create(
        persona=capo, ruolo=RuoloIncarico.STAFF, unita=branco, data_inizio=INIZIO_ANNO
    )
    assert _fiamma(capo, branco, None).status_code == 400


def test_reparti_collegati_una_o_due_fiamme(capo, ragazza, reparto, secondo):
    """One on a single reparto is the flame of both; one each is allowed (DEC-525)."""
    altra = _eg("Bea", secondo)
    # The staff of the linked reparto counts as one staff.
    assert policy.puo_nominare_fiamma(capo.utente, secondo)
    dati = _fiamma(capo, secondo, ragazza.pk).json()
    assert {f["reparto_id"]: f["persona_id"] for f in dati["fiamme"]} == {
        secondo.pk: ragazza.pk,
        reparto.pk: None,
    }
    secondo.refresh_from_db()
    assert secondo.fiamma == ragazza
    _fiamma(capo, reparto, altra.pk)
    reparto.refresh_from_db()
    secondo.refresh_from_db()
    assert (reparto.fiamma, secondo.fiamma) == (altra, ragazza)
    assert servizi.simboli_reparto(reparto) == {
        str(altra.pk): ["fiamma"],
        str(ragazza.pk): ["fiamma"],
    }
    # The same E/G does not carry both flames.
    _fiamma(capo, reparto, ragazza.pk)
    reparto.refresh_from_db()
    secondo.refresh_from_db()
    assert (reparto.fiamma, secondo.fiamma) == (ragazza, None)


def test_la_fiamma_finisce_uscendo_dal_reparto(capo, ragazza, reparto):
    servizi.nomina_fiamma(reparto, ragazza)
    chiusi = servizi.esci_dal_reparto(ragazza, reparto, date.today())
    reparto.refresh_from_db()
    assert reparto.fiamma is None
    assert any("fiamma" in c for c in chiusi)


def test_simboli_nelle_pagine_del_reparto(capo, csq, ragazza, reparto, squadriglia):
    """CSQ, VCSQ and flame on the reparto's pages, for who already sees them (DEC-526)."""
    Incarico.objects.create(
        persona=ragazza, ruolo=RuoloIncarico.VCSQ, squadriglia=squadriglia, data_inizio=INIZIO_ANNO
    )
    servizi.nomina_fiamma(reparto, ragazza)
    attesi = {str(csq.pk): ["csq"], str(ragazza.pk): ["fiamma", "vcsq"]}
    assert _client(capo).get(f"/api/v1/unita/{reparto.pk}").json()["simboli"] == attesi
    assert _client(capo).get(f"/api/v1/unita/{reparto.pk}/progressione").json()["simboli"] == (
        attesi
    )
    assert _client(capo).get(f"/api/v1/unita/{reparto.pk}/imprese").json()["simboli"] == attesi
    mia = _client(csq).get("/api/v1/mia-squadriglia").json()
    assert mia[0]["simboli"] == attesi
    # Another reparto shows nothing of this one.
    altro = Unita.objects.create(
        gruppo=reparto.gruppo, nome="Altro", tipo=TipoUnita.REPARTO, composizione=Composizione.MISTA
    )
    Squadriglia.objects.create(unita=altro, nome="Lupi", sesso="F")
    assert servizi.simboli_reparto(altro) == {}
