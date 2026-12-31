"""New movements of the cash book (DEC-469…DEC-472): cash differences in the totals, the
ScoutShop categories, expenses for an event, fees given back to the family."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import Client

from apps.cassa import catalogo as cat
from apps.cassa import servizi
from apps.cassa.models import Cassa, Movimento, SpesaAnticipata, TipoCassa, TipoMovimento
from apps.core.anno import AnnoAssociativo
from apps.eventi.models import Evento
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.quote import servizi as quote
from apps.quote.models import CategoriaQuota, Destinatari, MetodoPagamento, Quota, TipoQuota
from tests.conftest import INIZIO_ANNO, crea_capo

pytestmark = pytest.mark.django_db

ANNO = AnnoAssociativo(2026)
GENNAIO = date(2026, 1, 15)


@pytest.fixture
def banca(gruppo):
    return Cassa.objects.create(
        nome="Conto bancario",
        tipo=TipoCassa.BANCA,
        saldo_iniziale=Decimal("1000"),
        data_saldo_iniziale=INIZIO_ANNO,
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
def tesoriere_gruppo(coca, gruppo):
    persona = crea_capo("Teresa", "Tesoriera", "tg@example.invalid")
    Incarico.objects.create(
        persona=persona,
        ruolo=RuoloIncarico.TESORIERE_GRUPPO,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    return persona


@pytest.fixture
def censimento(reparto, ragazza, genitore):
    tipo = TipoQuota.objects.create(
        nome="Censimento",
        categoria=CategoriaQuota.CENSIMENTO,
        anno=2026,
        importo=Decimal("40"),
        destinatari=Destinatari.TUTTI,
        scadenza=date(2025, 11, 30),
    )
    quote.emetti(tipo, oggi=GENNAIO)
    return Quota.objects.get(tipo=tipo, persona=ragazza)


def _paga(quota, capogruppo, importo="40"):
    return quote.registra_pagamento(
        data=GENNAIO,
        metodo=MetodoPagamento.BONIFICO,
        versato_da="Mario Genitore",
        righe=[quote.Riga(quota, Decimal(importo))],
        utente=capogruppo.utente,
    )


# --- Cash differences (DEC-469) -------------------------------------------------------------


def test_differenze_di_cassa_nei_totali(contanti, capo):
    servizi.verifica(
        contanti, data=GENNAIO, saldo_contato=Decimal("45"), motivo="Ammanco", utente=capo.utente
    )
    servizi.verifica(
        contanti,
        data=date(2026, 2, 1),
        saldo_contato=Decimal("47"),
        motivo="Trovati",
        utente=capo.utente,
    )
    ammanco, eccedenza = Movimento.objects.filter(tipo=TipoMovimento.RETTIFICA).order_by("data")
    assert (ammanco.voce_id, eccedenza.voce_id) == (cat.AMMANCO, cat.ECCEDENZA)
    totali = servizi.modello_d(ANNO)
    righe = {(r["lato"], r["riga"]): r["totale"] for r in totali["righe"]}
    assert righe[("U", "A.5")] == Decimal("5") and righe[("E", "A.10")] == Decimal("2")
    # Initial balance + incomes − outflows = final balance.
    assert Decimal("50") + totali["entrate"] - totali["uscite"] == contanti.saldo()


def test_voci_dell_app(capogruppo, banca):
    voci = {v.id: v for v in cat.catalogo().voci}
    assert voci[cat.ACQUISTI_SCOUTSHOP].riga == "A.1"
    assert voci[cat.RIMBORSO_SCOUTSHOP].riga == "A.3"
    client = Client()
    client.force_login(capogruppo.utente)
    scelte = {v["id"] for v in client.get("/api/v1/voci-modello-d").json()}
    assert cat.ACQUISTI_SCOUTSHOP in scelte and cat.AMMANCO not in scelte


# --- Expenses for an event (DEC-471) --------------------------------------------------------


def test_rimborso_di_una_spesa_nel_rendiconto_dell_evento(banca, capo, capogruppo, reparto):
    from apps.eventi.servizi import rendiconto

    evento = Evento.objects.create(
        titolo="Uscita",
        inizio=datetime(2026, 1, 10, tzinfo=UTC),
        fine=datetime(2026, 1, 11, tzinfo=UTC),
        livello="UNITA",
    )
    client = Client()
    client.force_login(capo.utente)
    risposta = client.post(
        "/api/v1/spese-anticipate",
        {
            "data": "2026-01-11",
            "importo": "12.50",
            "descrizione": "Corde",
            "unita_id": reparto.pk,
            "evento_id": evento.pk,
        },
        content_type="application/json",
    )
    assert risposta.status_code == 201, risposta.content
    assert risposta.json()["evento"] == "Uscita"
    spesa = SpesaAnticipata.objects.get()
    servizi.rimborsa(spesa, banca, capogruppo.utente, data=GENNAIO)
    assert rendiconto(evento)["uscite"] == Decimal("12.50")


# --- Fees given back (DEC-472) --------------------------------------------------------------


def test_restituire_una_quota(
    banca, censimento, capogruppo, genitore, django_capture_on_commit_callbacks
):
    pagamento = _paga(censimento, capogruppo)
    riga = pagamento.righe.get()
    with django_capture_on_commit_callbacks(execute=True):
        quote.restituisci(
            riga,
            importo=Decimal("15"),
            data=date(2026, 10, 5),  # the next year
            motivo="Trasferito",
            utente=capogruppo.utente,
        )
    assert censimento.residuo == Decimal("15")
    movimento = Movimento.objects.get(restituzione__isnull=False)
    assert movimento.importo == Decimal("-15") and movimento.cassa == banca
    assert movimento.voce_id == cat.voce_quota("CENSIMENTO").id
    assert banca.saldo() == Decimal("1025")
    # In the year the money went out.
    assert servizi.modello_d(ANNO)["entrate"] == Decimal("40")
    assert servizi.modello_d(AnnoAssociativo(2027))["entrate"] == Decimal("-15")
    assert [m.subject for m in mail.outbox if m.subject == "Quota restituita"]
    with pytest.raises(ValidationError, match="al massimo"):
        quote.restituisci(
            riga, importo=Decimal("30"), data=GENNAIO, motivo="x", utente=capogruppo.utente
        )
    with pytest.raises(ValidationError, match="restituita"):
        quote.annulla_pagamento(pagamento, capogruppo.utente, "Errore")
    with pytest.raises(ValidationError, match="non si storna"):
        servizi.storna(movimento, capogruppo.utente, "No")


def test_restituzione_dall_api(banca, censimento, capogruppo, tesoriere_gruppo, capo):
    pagamento = _paga(censimento, capogruppo)
    corpo = {"quota_id": censimento.pk, "importo": "40", "data": "2026-01-20", "motivo": "Doppio"}
    url = f"/api/v1/pagamenti/{pagamento.pk}/restituzioni"
    client = Client()
    client.force_login(capo.utente)
    assert client.post(url, corpo, content_type="application/json").status_code == 403
    client.force_login(tesoriere_gruppo.utente)
    risposta = client.post(url, corpo, content_type="application/json")
    assert risposta.status_code == 201, risposta.content
    dati = risposta.json()
    assert dati["righe"][0]["restituito"] == "40.00"
    assert dati["puo_annullare"] is False
    assert censimento.residuo == Decimal("40")


# --- Census fees sent to the levels (DEC-475) -------------------------------------------------


def test_censimenti_versati(banca, censimento, capogruppo, tesoriere_gruppo, capo):
    _paga(censimento, capogruppo)
    client = Client()
    client.force_login(capo.utente)
    assert client.get("/api/v1/censimenti?anno=2026").status_code == 403
    client.force_login(tesoriere_gruppo.utente)
    dati = client.get("/api/v1/censimenti?anno=2026").json()
    assert (dati["incassato"], dati["proposta"]) == ("40.00", "40.00")
    risposta = client.post(
        "/api/v1/censimenti/versamenti",
        {"livello": "nazionale", "importo": "30", "data": "2026-02-01", "cassa_id": banca.pk},
        content_type="application/json",
    )
    assert risposta.status_code == 201, risposta.content
    dati = risposta.json()
    assert Decimal(dati["versati"]["nazionale"]) == 30 and Decimal(dati["proposta"]) == 10
    uscita = Movimento.objects.get(tipo=TipoMovimento.USCITA)
    assert uscita.voce_id == cat.voce_censimenti(date(2026, 2, 1), "nazionale").id
    totali = servizi.modello_d(ANNO)
    assert {(r["lato"], r["riga"]): r["totale"] for r in totali["righe"]}[("U", "A.5")] == 30
