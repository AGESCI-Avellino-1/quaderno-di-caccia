"""The complete Modello D (DEC-477): every section, the year before, the results, cash and
bank at the start and the end, as PDF/A and Excel."""

import io
from datetime import date
from decimal import Decimal

import pikepdf.pdfa
import pytest
from django.test import Client

from apps.cassa import catalogo as cat
from apps.cassa import servizi
from apps.cassa.models import Cassa, TipoCassa, TipoMovimento
from apps.cassa.rendiconto import pdf, rendiconto
from apps.core.anno import AnnoAssociativo
from tests.conftest import INIZIO_ANNO

pytestmark = pytest.mark.django_db

ANNO = AnnoAssociativo(2026)


@pytest.fixture
def conti(reparto, gruppo):
    banca = Cassa.objects.create(
        nome="Conto",
        tipo=TipoCassa.BANCA,
        saldo_iniziale=Decimal("1000"),
        data_saldo_iniziale=INIZIO_ANNO,
    )
    paypal = Cassa.objects.create(
        nome="PayPal", tipo=TipoCassa.PAYPAL, data_saldo_iniziale=INIZIO_ANNO
    )
    contanti = Cassa.objects.create(
        nome="Contanti",
        tipo=TipoCassa.CONTANTI,
        unita=reparto,
        saldo_iniziale=Decimal("50"),
        data_saldo_iniziale=INIZIO_ANNO,
    )
    return banca, paypal, contanti


def _movimento(cassa, tipo, importo, voce, giorno=date(2026, 1, 15), **altri):
    return servizi.registra(
        cassa=cassa,
        tipo=tipo,
        data=giorno,
        importo=Decimal(importo),
        descrizione="Prova",
        voce_id=voce,
        utente=None,
        **altri,
    )


def test_rendiconto_completo_quadra(conti, capo):
    banca, paypal, contanti = conti
    voci = cat.catalogo(ANNO)
    _movimento(paypal, TipoMovimento.ENTRATA, "120", voci.cerca("E", "A.2").id)
    _movimento(banca, TipoMovimento.USCITA, "300", voci.cerca("U", "A.1").id)
    _movimento(banca, TipoMovimento.USCITA, "500", voci.cerca("U", "F.1").id)  # investment
    _movimento(
        banca,
        TipoMovimento.GIROCONTO,
        "100",
        "",
        giorno=date(2026, 2, 1),
        cassa_destinazione=contanti,
    )
    servizi.verifica(
        contanti,
        data=date(2026, 3, 1),
        saldo_contato=Decimal("140"),
        motivo="Ammanco",
        utente=capo.utente,
    )
    dati = rendiconto(ANNO)
    assert dati["anno_bilancio"] == "2025-2026"
    assert dati["entrate_gestione"]["corrente"] == Decimal("120")
    assert dati["uscite_gestione"]["corrente"] == Decimal("310")  # 300 + the 10 shortfall
    assert dati["avanzo_gestione"]["corrente"] == Decimal("-190")
    assert dati["avanzo_investimenti"]["corrente"] == Decimal("-500")
    assert dati["avanzo_complessivo"]["corrente"] == Decimal("-690")
    assert dati["inizio"]["corrente"] == {
        "cassa": Decimal("50"),
        "depositi": Decimal("1000"),
        "totale": Decimal("1050"),
    }
    # PayPal with the bank: 1000 − 300 − 500 − 100 + 120.
    assert dati["fine"]["corrente"]["depositi"] == Decimal("220")
    assert dati["fine"]["corrente"]["cassa"] == Decimal("140")
    assert dati["quadra"]
    lettere = [s["lettera"] for s in dati["sezioni"] if s["lato"] == "U"]
    assert lettere == ["A", "B", "C", "D", "E", ""]


def test_anno_precedente_accanto(conti):
    banca, _, _ = conti
    voci = cat.catalogo(ANNO)
    _movimento(banca, TipoMovimento.USCITA, "40", voci.cerca("U", "A.1").id)
    dopo = rendiconto(AnnoAssociativo(2027))
    a1 = next(s for s in dopo["sezioni"] if s["lato"] == "U" and s["lettera"] == "A")["righe"][0]
    assert (a1["corrente"], a1["precedente"]) == (0, Decimal("40"))
    assert dopo["inizio"]["corrente"]["depositi"] == Decimal("960")


def test_pdf_a_e_excel(conti, capogruppo, ragazza):
    contenuto = pdf(rendiconto(ANNO))
    assert pikepdf.pdfa.validate_written(io.BytesIO(contenuto), "2b").passed
    client = Client()
    client.force_login(capogruppo.utente)
    risposta = client.get("/api/v1/modello-d.pdf?anno=2026")
    assert risposta.status_code == 200 and risposta.content[:4] == b"%PDF"
    assert "modello-d-2025-26.pdf" in risposta["Content-Disposition"]
    risposta = client.get("/api/v1/modello-d.xlsx?anno=2026")
    assert risposta.status_code == 200 and risposta.content[:2] == b"PK"
    assert client.get("/api/v1/modello-d/completo?anno=2026").json()["quadra"] is True
    client.force_login(ragazza.utente)
    assert client.get("/api/v1/modello-d.pdf?anno=2026").status_code == 403


def test_anno_precedente_scritto_a_mano(conti, capogruppo, capo):
    """DEC-478: the year before the cash book, copied from the AGESCI tool."""
    client = Client()
    corpo = {"righe": {"E:A.1": "2854.00", "U:A.2": "10525.02"}, "cassa": "50", "depositi": "1000"}
    url = "/api/v1/modello-d/anno-a-mano/2025"
    client.force_login(capo.utente)
    assert client.put(url, corpo, content_type="application/json").status_code == 403
    client.force_login(capogruppo.utente)
    risposta = client.put(url, corpo, content_type="application/json")
    assert risposta.status_code == 200, risposta.content
    dati = risposta.json()
    assert dati["precedente_a_mano"] is True and dati["inizio"]["precedente"] is None
    assert dati["entrate_gestione"]["precedente"] == "2854.00"
    assert dati["avanzo_gestione"]["precedente"] == "-7671.02"
    assert dati["fine"]["precedente"]["totale"] == "1050.00"
    # The cash book's start agrees with the end written by hand.
    assert dati["inizio"]["corrente"]["totale"] == "1050.00"
    # A year in the cash book is not written by hand.
    risposta = client.put(
        "/api/v1/modello-d/anno-a-mano/2026", corpo, content_type="application/json"
    )
    assert risposta.status_code == 400
    assert client.get("/api/v1/modello-d.xlsx?anno=2026").status_code == 200
    assert pdf(rendiconto(ANNO))[:4] == b"%PDF"
