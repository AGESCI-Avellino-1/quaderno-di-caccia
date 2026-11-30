"""The capi of the staff present at an event and the participants' table (DEC-452).

Events are dated in the past year 2025/26: the fixtures' memberships start on
1 October 2025.
"""

from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.test import Client

from apps.eventi import servizi
from apps.eventi.models import Evento, Livello, Presenza, StatoPresenza, TipoEvento
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy
from apps.quote.models import Quota
from tests.conftest import INIZIO_ANNO, crea_capo

pytestmark = pytest.mark.django_db

ROMA = ZoneInfo("Europe/Rome")
RATE = [
    {"descrizione": "Acconto", "importo": "50.00", "scadenza": "2026-06-15"},
    {"descrizione": "Saldo", "importo": "100.00", "scadenza": "2026-07-15"},
]


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _segna(chi, evento, segni: dict) -> int:
    corpo = {"segni": [{"persona_id": p.pk, "stato": s} for p, s in segni.items()]}
    risposta = _client(chi).put(
        f"/api/v1/eventi/{evento.pk}/presenze", corpo, content_type="application/json"
    )
    return risposta.status_code


@pytest.fixture
def staff(reparto, coca):
    persona = crea_capo("Elena", "Staff", "staff@example.invalid")
    Incarico.objects.create(
        persona=persona, ruolo=RuoloIncarico.STAFF, unita=reparto, data_inizio=INIZIO_ANNO
    )
    return persona


@pytest.fixture
def aiuto(coca):
    """A capo of the Co.Ca. with no service in the reparto, who comes to help."""
    return crea_capo("Aldo", "Aiuto", "aiuto@example.invalid")


@pytest.fixture
def campo(reparto, ragazza, csq, staff, capo):
    evento = Evento(
        titolo="Campo estivo",
        tipo=TipoEvento.CAMPO,
        livello=Livello.UNITA,
        inizio=datetime.combine(date(2026, 7, 20), time(9), ROMA),
        fine=datetime.combine(date(2026, 7, 30), time(17), ROMA),
    )
    return servizi.crea(evento, [reparto], staff.utente)


def test_staff_proposto_e_altri_capi(campo, staff, capo, aiuto, ragazza):
    dettaglio = _client(staff).get(f"/api/v1/eventi/{campo.pk}").json()
    assert [(c["nome"], c["proposto"], c["presenza"]) for c in dettaglio["staff"]] == [
        ("Anna", True, None),  # the capo unità
        ("Elena", True, None),
    ]
    assert [c["nome"] for c in dettaglio["altri_capi"]] == ["Aldo"]
    assert dettaglio["puo_tabella"]
    # A ragazzo sees neither the staff nor the other capi.
    da_ragazzo = _client(ragazza).get(f"/api/v1/eventi/{campo.pk}").json()
    assert da_ragazzo["staff"] == [] and da_ragazzo["altri_capi"] == []


def test_capi_segnati_aggiunti_e_tolti(campo, staff, capo, aiuto, ragazza, estraneo):
    assert _segna(staff, campo, {staff: "PRESENTE", capo: "ASSENTE", aiuto: "PRESENTE"}) == 200
    dettaglio = _client(staff).get(f"/api/v1/eventi/{campo.pk}").json()
    assert [(c["nome"], c["proposto"], c["presenza"]) for c in dettaglio["staff"]] == [
        ("Aldo", False, "PRESENTE"),
        ("Anna", True, "ASSENTE"),
        ("Elena", True, "PRESENTE"),
    ]
    # Added by mistake: no state takes the mark away.
    assert _segna(staff, campo, {aiuto: None}) == 200
    assert not Presenza.objects.filter(persona=aiuto).exists()
    # Only participants and capi.
    assert _segna(staff, campo, {estraneo: "PRESENTE"}) == 400


def test_budget_conta_lo_staff_presente(campo, staff, capo, aiuto):
    servizi.fissa_budget(
        campo, quota=Decimal("150"), contributo=Decimal("0"), quota_staff=Decimal("50")
    )
    assert servizi.budget(campo)["staff"] == 2  # before: the staff of the units
    servizi.segna_presenze(
        campo,
        {staff.pk: StatoPresenza.PRESENTE, capo.pk: StatoPresenza.ASSENTE},
        staff.utente,
    )
    assert servizi.budget(campo)["staff"] == 1
    servizi.segna_presenze(campo, {aiuto.pk: StatoPresenza.PRESENTE}, staff.utente)
    assert servizi.budget(campo)["staff"] == 2
    assert servizi.budget(campo)["totale"] == Decimal("400")  # 150×2 ragazzi + 50×2 capi


def test_quota_dei_capi_a_chi_e_presente(campo, staff, capo, aiuto, csq):
    risposta = _client(staff).put(
        f"/api/v1/eventi/{campo.pk}/quota",
        {"nome": "Campo estivo", "rate": RATE, "importo_capi": "30.00"},
        content_type="application/json",
    )
    assert risposta.status_code == 200, risposta.content
    assert not Quota.objects.filter(persona__in=[staff, capo, aiuto]).exists()
    campo.refresh_from_db()  # the fee was created by another request
    servizi.segna_presenze(
        campo, {staff.pk: StatoPresenza.PRESENTE, aiuto.pk: StatoPresenza.PRESENTE}, staff.utente
    )
    (quota,) = Quota.objects.valide().filter(persona=aiuto)
    assert (quota.periodo, quota.importo) == (date(2026, 7, 15), 30)
    assert Quota.objects.valide().filter(persona=staff).count() == 1
    assert not Quota.objects.filter(persona=capo).exists()
    # No longer present, or taken away: the unpaid fee is withdrawn; back, it returns.
    servizi.segna_presenze(campo, {staff.pk: StatoPresenza.ASSENTE}, staff.utente)
    servizi.segna_presenze(campo, {aiuto.pk: None}, staff.utente)
    assert not Quota.objects.valide().filter(persona__in=[staff, aiuto]).exists()
    servizi.segna_presenze(campo, {aiuto.pk: StatoPresenza.PRESENTE}, staff.utente)
    assert Quota.objects.valide().filter(persona=aiuto).count() == 1
    # The ragazzi's fees are untouched.
    assert Quota.objects.valide().filter(persona=csq).count() == 2


def test_presenze_dei_capi_nei_totali_annui(campo, staff, aiuto):
    from apps.eventi.models import PresenzeAnnue

    servizi.segna_presenze(campo, {aiuto.pk: StatoPresenza.PRESENTE}, staff.utente)
    servizi.riassumi_presenze(oggi=date(2028, 10, 1))
    assert PresenzeAnnue.objects.get(persona=aiuto, anno=2026).presenti == 1


def test_tabella_previsione_poi_presenti(campo, staff, capo, aiuto, ragazza, csq):
    url = f"/api/v1/eventi/{campo.pk}/tabella-partecipanti"
    tabella = _client(staff).get(url).json()
    assert tabella["previsione"] and not tabella["con_quota"]
    assert (tabella["soci"], tabella["capi"]) == (2, 2)
    assert tabella["pagano"] is None
    assert [r["capo"] for r in tabella["righe"]] == [False, False, True, True]  # soci first
    # The reparto next to everyone: the ragazzi's unit, the capi's unit of service.
    assert len({r["unita"] for r in tabella["righe"]}) == 1
    assert all(r["unita"] for r in tabella["righe"])
    _client(staff).put(
        f"/api/v1/eventi/{campo.pk}/quota",
        {"nome": "Campo estivo", "rate": RATE},
        content_type="application/json",
    )
    servizi.segna_presenze(
        campo,
        {
            ragazza.pk: StatoPresenza.PRESENTE,
            csq.pk: StatoPresenza.ASSENTE,
            staff.pk: StatoPresenza.PRESENTE,
            capo.pk: StatoPresenza.ASSENTE,
            aiuto.pk: StatoPresenza.PRESENTE,
        },
        staff.utente,
    )
    tabella = _client(staff).get(url).json()
    assert not tabella["previsione"] and tabella["con_quota"]
    assert [(r["nome"], r["capo"], r["quota"]) for r in tabella["righe"]] == [
        ("Giulia", False, "DA_PAGARE"),
        ("Aldo", True, "NON_PAGA"),  # the capi have no fee here
        ("Elena", True, "NON_PAGA"),
    ]
    assert (tabella["soci"], tabella["capi"], tabella["pagano"], tabella["non_pagano"]) == (
        1,
        2,
        1,
        2,
    )
    aldo = next(r for r in tabella["righe"] if r["nome"] == "Aldo")
    assert aldo["unita"] is None  # no unit of service


def test_chi_vede_la_tabella(campo, staff, capo, capogruppo, csq, ragazza, genitore, estraneo):
    from apps.organizzazione.models import Unita

    altro = crea_capo("Ugo", "Altrove", "ugo@example.invalid")
    lupetti = Unita.objects.create(gruppo=campo.unita.first().gruppo, nome="Seeonee", tipo="BRANCO")
    Incarico.objects.create(
        persona=altro, ruolo=RuoloIncarico.CAPO_UNITA, unita=lupetti, data_inizio=INIZIO_ANNO
    )
    url = f"/api/v1/eventi/{campo.pk}/tabella-partecipanti"
    for chi in (staff, capo, capogruppo):
        assert policy.puo_vedere_tabella_partecipanti(chi.utente, campo)
        assert _client(chi).get(url).status_code == 200
    for chi in (altro, csq, ragazza, genitore, estraneo):
        assert not policy.puo_vedere_tabella_partecipanti(chi.utente, campo)
        assert _client(chi).get(url).status_code in (403, 404)


def test_nelle_riunioni_niente_staff_ne_tabella(reparto, staff, capo, aiuto, ragazza, csq):
    """Events only: a unit's meeting keeps its attendance as before (maintainer, 30/11)."""
    riunione = servizi.crea(
        Evento(
            titolo="Riunione di reparto",
            tipo=TipoEvento.RIUNIONE,
            livello=Livello.UNITA,
            inizio=datetime.combine(date(2026, 3, 7), time(16), ROMA),
            fine=datetime.combine(date(2026, 3, 7), time(18), ROMA),
        ),
        [reparto],
        staff.utente,
    )
    dettaglio = _client(staff).get(f"/api/v1/eventi/{riunione.pk}").json()
    assert dettaglio["staff"] == [] and dettaglio["altri_capi"] == []
    assert not dettaglio["puo_tabella"]
    url = f"/api/v1/eventi/{riunione.pk}/tabella-partecipanti"
    assert _client(capo).get(url).status_code == 403
    assert _segna(staff, riunione, {aiuto: "PRESENTE"}) == 400
    assert _segna(staff, riunione, {ragazza: "PRESENTE"}) == 200
