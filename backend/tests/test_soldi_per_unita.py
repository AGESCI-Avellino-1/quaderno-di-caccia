"""Each unit's money in the group's accounts plus its cash box, the warning below zero
(DEC-463)."""

from datetime import date
from decimal import Decimal

import pytest
from django.test import Client

from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
from apps.cassa import servizi
from apps.cassa.catalogo import catalogo
from apps.cassa.models import Cassa, SpesaAnticipata, TipoCassa, TipoMovimento
from apps.organizzazione.models import Composizione, Incarico, RuoloIncarico, TipoUnita, Unita
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db

PRIMA = date(2026, 9, 15)  # before the units start counting: the group's
NOVEMBRE = date(2026, 11, 15)
SPESA = catalogo().cerca("U", "A.1").id
ENTRATA = catalogo().cerca("E", "A.1").id
URL = "/api/v1/soldi-per-unita"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


@pytest.fixture
def banca(gruppo):
    return Cassa.objects.create(
        nome="Conto bancario",
        tipo=TipoCassa.BANCA,
        saldo_iniziale=Decimal("1000"),
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def paypal(gruppo):
    return Cassa.objects.create(
        nome="Conto PayPal", tipo=TipoCassa.PAYPAL, data_saldo_iniziale=INIZIO_ANNO
    )


@pytest.fixture
def contanti(reparto):
    return Cassa.objects.create(
        nome="Contanti reparto",
        tipo=TipoCassa.CONTANTI,
        unita=reparto,
        saldo_iniziale=Decimal("50"),
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def clan(gruppo):
    return Unita.objects.create(
        gruppo=gruppo, nome="Hirpinia", tipo=TipoUnita.CLAN_FUOCO, composizione=Composizione.MISTA
    )


@pytest.fixture
def tesoriere_rs(clan):
    persona = crea_persona(
        "Rita", "Rover", "rita-soldi@example.invalid", data_nascita=nato_anni_fa(19)
    )
    Appartenenza.objects.create(
        persona=persona, unita=clan, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    Incarico.objects.create(
        persona=persona, ruolo=RuoloIncarico.TESORIERE_UNITA, unita=clan, data_inizio=INIZIO_ANNO
    )
    return persona


def _movimento(cassa, tipo, importo, data=NOVEMBRE, **campi):
    voce = {TipoMovimento.USCITA: SPESA, TipoMovimento.ENTRATA: ENTRATA}.get(tipo, "")
    return servizi.registra(
        cassa=cassa,
        tipo=tipo,
        data=data,
        importo=Decimal(importo),
        descrizione="Prova",
        voce_id=voce,
        utente=None,
        **campi,
    )


def _righe():
    return {tuple(r["unita_ids"]): r for r in servizi.soldi_per_unita()}


def test_conto_dal_primo_ottobre_piu_la_cassa(banca, paypal, contanti, reparto):
    _movimento(banca, TipoMovimento.USCITA, "30", data=PRIMA, unita=reparto)  # the group's
    _movimento(banca, TipoMovimento.ENTRATA, "100", unita=reparto)
    _movimento(banca, TipoMovimento.USCITA, "20", unita=reparto)
    _movimento(paypal, TipoMovimento.ENTRATA, "7", unita=reparto)
    _movimento(contanti, TipoMovimento.USCITA, "10")
    # A withdrawal with the reparto's card: its total does not change.
    _movimento(banca, TipoMovimento.GIROCONTO, "25", unita=reparto, cassa_destinazione=contanti)
    righe = _righe()
    del_reparto = righe[(reparto.pk,)]
    assert (del_reparto["conto"], del_reparto["paypal"], del_reparto["cassa"]) == (
        Decimal("55"),
        Decimal("7"),
        Decimal("65"),
    )
    assert del_reparto["totale"] == Decimal("127") and not del_reparto["sotto_zero"]
    gruppo = righe[()]
    assert gruppo["conto"] == Decimal("970")  # initial balance and what came before
    # The rows add up to the balance of every box.
    assert sum(r["totale"] for r in righe.values()) == sum(c.saldo() for c in Cassa.objects.all())


def test_conto_configurato_dopo_il_primo_ottobre(gruppo, reparto):
    banca = Cassa.objects.create(
        nome="Conto",
        tipo=TipoCassa.BANCA,
        saldo_iniziale=Decimal("400"),
        data_saldo_iniziale=date(2026, 11, 1),
    )
    _movimento(banca, TipoMovimento.USCITA, "50", unita=reparto)
    righe = _righe()
    assert righe[()]["conto"] == Decimal("400")
    assert righe[(reparto.pk,)]["totale"] == Decimal("-50")
    assert righe[(reparto.pk,)]["sotto_zero"]
    assert sum(r["totale"] for r in righe.values()) == banca.saldo()


def test_due_unita_con_la_cassa_unita_sono_una_riga(gruppo, reparto, banca, contanti):
    altro = Unita.objects.create(
        gruppo=gruppo,
        nome="Altair",
        tipo=TipoUnita.REPARTO,
        composizione=Composizione.MISTA,
        collegata_a=reparto,
        cassa_comune_dal=INIZIO_ANNO,
    )
    reparto.collegata_a = altro
    reparto.cassa_comune_dal = INIZIO_ANNO
    reparto.save()
    _movimento(banca, TipoMovimento.ENTRATA, "40", unita=altro)
    righe = _righe()
    coppia = righe[tuple(sorted((reparto.pk, altro.pk)))]
    assert coppia["conto"] == Decimal("40") and coppia["cassa"] == Decimal("50")
    assert (reparto.pk,) not in righe and (altro.pk,) not in righe


def test_coca_solo_con_soldi_suoi(banca, coca):
    assert (coca.pk,) not in _righe()
    _movimento(banca, TipoMovimento.USCITA, "15", unita=coca)
    assert _righe()[(coca.pk,)]["totale"] == Decimal("-15")


# --- Through the API -------------------------------------------------------------------------


def test_chi_vede(banca, contanti, reparto, clan, capo, tesoriere_rs, estraneo, ragazza):
    _movimento(banca, TipoMovimento.ENTRATA, "30", unita=clan)
    tutto = _client(capo).get(URL).json()
    assert tutto["dal"] == "2026-10-01"
    assert {tuple(r["unita_ids"]) for r in tutto["righe"]} >= {(), (reparto.pk,), (clan.pk,)}
    del_clan = _client(tesoriere_rs).get(URL).json()["righe"]
    assert [r["unita_ids"] for r in del_clan] == [[clan.pk]]  # not the group, not the others
    assert del_clan[0]["conto"] == "30.00"
    for nessuno in (estraneo, ragazza):
        assert _client(nessuno).get(URL).status_code == 403


def test_avviso_registrando_un_uscita_mai_un_blocco(banca, contanti, reparto, capogruppo):
    corpo = {
        "cassa_id": banca.pk,
        "tipo": "USCITA",
        "data": NOVEMBRE.isoformat(),
        "importo": "30.00",
        "descrizione": "Tende",
        "voce_id": SPESA,
        "unita_id": reparto.pk,
    }
    entro = _client(capogruppo).post("/api/v1/movimenti", corpo, content_type="application/json")
    assert entro.status_code == 201 and entro.json()["avviso"] is None  # 50 in cash
    oltre = _client(capogruppo).post(
        "/api/v1/movimenti", {**corpo, "importo": "40.00"}, content_type="application/json"
    )
    assert oltre.status_code == 201  # recorded all the same
    avviso = oltre.json()["avviso"]
    assert "spende più di quanto ha" in avviso and "-20,00" in avviso


def test_avviso_al_rimborso(banca, reparto, capogruppo):
    spesa = SpesaAnticipata.objects.create(
        capo=crea_capo("Paga", "Tutto", "paga-soldi@example.invalid"),
        data=NOVEMBRE,
        importo=Decimal("12.50"),
        descrizione="Corde",
        unita=reparto,
    )
    risposta = _client(capogruppo).post(
        f"/api/v1/spese-anticipate/{spesa.pk}/rimborsa",
        {"cassa_id": banca.pk, "data": NOVEMBRE.isoformat()},
        content_type="application/json",
    )
    assert risposta.status_code == 200, risposta.content
    assert "spende più di quanto ha" in risposta.json()["avviso"]


# --- Parts of the account given to a unit -----------------------------------------------------


def test_assegnare_una_parte_del_conto(banca, contanti, reparto, capogruppo):
    assegnazione, avviso = servizi.assegna(
        conto=banca,
        unita=reparto,
        importo=Decimal("200"),
        data=NOVEMBRE,
        al_unita=True,
        motivo="Fondo per il campo estivo",
        utente=capogruppo.utente,
    )
    assert avviso is None
    righe = _righe()
    assert righe[(reparto.pk,)]["conto"] == Decimal("200")
    assert righe[()]["conto"] == Decimal("800")
    assert banca.saldo() == Decimal("1000")  # no money moved
    servizi.assegna(
        conto=banca,
        unita=reparto,
        importo=Decimal("50"),
        data=NOVEMBRE,
        al_unita=False,
        motivo="Restituiti",
        utente=capogruppo.utente,
    )
    righe = _righe()
    assert righe[(reparto.pk,)]["conto"] == Decimal("150")
    assert sum(r["totale"] for r in righe.values()) == sum(c.saldo() for c in Cassa.objects.all())


def test_assegnazione_oltre_quanto_ha_il_gruppo_avvisa(banca, reparto, capogruppo):
    _, avviso = servizi.assegna(
        conto=banca,
        unita=reparto,
        importo=Decimal("1200"),
        data=NOVEMBRE,
        al_unita=True,
        motivo="Troppo",
        utente=capogruppo.utente,
    )
    assert "il gruppo va sotto zero" in avviso


def test_assegnazione_rifiutata(banca, contanti, reparto, capogruppo):
    from django.core.exceptions import ValidationError

    comuni = {"unita": reparto, "importo": Decimal("10"), "al_unita": True, "utente": None}
    with pytest.raises(ValidationError, match="conto bancario o di PayPal"):
        servizi.assegna(conto=contanti, data=NOVEMBRE, motivo="x", **comuni)
    with pytest.raises(ValidationError, match="dal 01/10/2026"):
        servizi.assegna(conto=banca, data=PRIMA, motivo="x", **comuni)
    with pytest.raises(ValidationError, match="motivo"):
        servizi.assegna(conto=banca, data=NOVEMBRE, motivo=" ", **comuni)


def test_api_assegnazioni(banca, reparto, clan, capogruppo, capo, tesoriere_rs):
    corpo = {
        "conto_id": banca.pk,
        "unita_id": clan.pk,
        "importo": "100.00",
        "data": NOVEMBRE.isoformat(),
        "motivo": "Route",
    }
    url = "/api/v1/assegnazioni-conto"
    for vietato in (capo, tesoriere_rs):
        assert _client(vietato).post(url, corpo, content_type="application/json").status_code == 403
    fatta = _client(capogruppo).post(url, corpo, content_type="application/json")
    assert fatta.status_code == 201, fatta.content
    assert fatta.json()["avviso"] is None
    servizi.assegna(
        conto=banca,
        unita=reparto,
        importo=Decimal("5"),
        data=NOVEMBRE,
        al_unita=True,
        motivo="Altro",
        utente=None,
    )
    del_clan = _client(tesoriere_rs).get(URL).json()
    assert [a["motivo"] for a in del_clan["assegnazioni"]] == ["Route"]
    assert not del_clan["puo_assegnare"]
    tutto = _client(capogruppo).get(URL).json()
    assert len(tutto["assegnazioni"]) == 2 and tutto["puo_assegnare"]
