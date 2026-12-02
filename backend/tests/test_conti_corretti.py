"""Corrections to the accounts (DEC-465…DEC-468): reversals on the original's date,
transfers into the bank matched with the statement, categories by balance year, payments
left outside the cash book."""

import json
from datetime import date
from decimal import Decimal

import pytest
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import Client

from apps.banca import servizi as banca_servizi
from apps.banca.models import RigaBanca
from apps.cassa import catalogo as cat
from apps.cassa import servizi
from apps.cassa.models import Cassa, Movimento, TipoCassa, TipoMovimento
from apps.core.anno import AnnoAssociativo
from apps.organizzazione.models import AnnoChiuso, Incarico, RuoloIncarico
from apps.quote import servizi as quote
from apps.quote.models import CategoriaQuota, Destinatari, MetodoPagamento, Quota, TipoQuota
from tests.conftest import INIZIO_ANNO, crea_capo
from tests.estratto_sintetico import costruisci_xlsx, movimento

pytestmark = pytest.mark.django_db

GENNAIO = date(2026, 1, 15)
SPESA = cat.catalogo().cerca("U", "A.1").id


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
        saldo_iniziale=Decimal("300"),
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def paypal(gruppo):
    return Cassa.objects.create(
        nome="PayPal", tipo=TipoCassa.PAYPAL, data_saldo_iniziale=INIZIO_ANNO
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


def _uscita(cassa, data=GENNAIO, importo="20"):
    return servizi.registra(
        cassa=cassa,
        tipo=TipoMovimento.USCITA,
        data=data,
        importo=Decimal(importo),
        descrizione="Cancelleria",
        voce_id=SPESA,
        utente=None,
    )


# --- Reversals on the original's date (DEC-466) --------------------------------------------


def test_storno_con_la_data_dell_originale(contanti, capogruppo):
    sbagliata = _uscita(contanti)
    storno = servizi.storna(sbagliata, capogruppo.utente, "Importo sbagliato")
    assert storno.data == GENNAIO
    totali = servizi.modello_d(AnnoAssociativo(2026))
    assert totali["uscite"] == 0  # both in the same balance year


def test_storno_in_un_anno_chiuso_no(contanti, capogruppo):
    sbagliata = _uscita(contanti)
    AnnoChiuso.objects.create(anno=2026, chiuso_il="2026-11-01T00:00Z")
    with pytest.raises(ValidationError):
        servizi.storna(sbagliata, capogruppo.utente, "Troppo tardi")
    assert not Movimento.objects.filter(storno_di=sbagliata).exists()


def test_annullare_un_pagamento_storna_alla_sua_data(banca, censimento, capogruppo):
    pagamento = quote.registra_pagamento(
        data=date(2026, 9, 20),
        metodo=MetodoPagamento.BONIFICO,
        versato_da="Mario Genitore",
        righe=[quote.Riga(censimento, Decimal("40"))],
        utente=capogruppo.utente,
    )
    quote.annulla_pagamento(pagamento, capogruppo.utente, "Mai arrivato")
    storno = Movimento.objects.get(storno_di__isnull=False)
    assert storno.data == date(2026, 9, 20)


# --- Categories by balance year (DEC-467) ---------------------------------------------------


def test_catalogo_scelto_per_anno(tmp_path, monkeypatch):
    for nome, etichetta in (("2024_2025", "2024-2025"), ("2025_2026", "2025-2026")):
        (tmp_path / f"modello_d_{nome}.json").write_text(
            json.dumps({"anno_bilancio": etichetta, "entrate": [], "uscite": []}),
            encoding="utf-8",
        )
    monkeypatch.setattr(cat, "CATALOGHI", tmp_path)
    assert cat.catalogo(2024).anno_bilancio == "2024-2025"  # before every file: the oldest
    assert cat.catalogo(2025).anno_bilancio == "2024-2025"
    assert cat.catalogo(2026).anno_bilancio == "2025-2026"
    assert cat.catalogo(2030).anno_bilancio == "2025-2026"
    assert cat.catalogo_del_giorno(date(2025, 9, 30)).anno_bilancio == "2024-2025"
    assert cat.catalogo_del_giorno(date(2025, 10, 1)).anno_bilancio == "2025-2026"


def test_voci_dell_api_per_anno(banca, capogruppo):
    client = Client()
    client.force_login(capogruppo.utente)
    voci = client.get("/api/v1/voci-modello-d?anno=2026").json()
    assert {v["id"] for v in voci} == {v.id for v in cat.catalogo(2026).voci if v.a_mano}
    rendiconto = client.get("/api/v1/modello-d?anno=2026").json()
    assert rendiconto["anno_bilancio"] == cat.catalogo(2026).anno_bilancio


# --- Transfers into the bank and the statement (DEC-465) ------------------------------------

VERSAMENTO = movimento(GENNAIO, "VERSAMENTO CONTANTI", "200", "VERSAMENTO DEL REPARTO")


def _riga(banca, capogruppo, *movimenti):
    banca_servizi.carica(banca, costruisci_xlsx("1000", list(movimenti)), capogruppo.utente)
    return RigaBanca.objects.get()


def test_versamento_registrato_dalla_cassa_si_collega(banca, contanti, capogruppo):
    giroconto = servizi.registra(
        cassa=contanti,
        tipo=TipoMovimento.GIROCONTO,
        data=date(2026, 1, 14),
        importo=Decimal("200"),
        descrizione="Versamento in banca",
        cassa_destinazione=banca,
        utente=capogruppo.utente,
    )
    riga = _riga(banca, capogruppo, VERSAMENTO)
    proposte = banca_servizi.movimenti_registrati(riga)
    assert [p["movimenti"] for p in proposte] == [[giroconto.pk]]
    banca_servizi.collega(riga, [giroconto.pk], capogruppo.utente)
    assert Movimento.objects.count() == 1  # counted once
    assert banca.saldo() == Decimal("1200.00")
    assert contanti.saldo() == Decimal("100.00")
    assert banca_servizi.verifica_saldo(banca)["differenza"] == 0
    assert not banca_servizi.da_abbinare(banca).exists()


def test_giroconto_creato_dall_estratto(banca, contanti, paypal, capogruppo):
    riga = _riga(banca, capogruppo, VERSAMENTO)
    banca_servizi.nuovo_movimento(
        riga, utente=capogruppo.utente, descrizione="", cassa_origine=contanti
    )
    giroconto = riga.movimenti.get()
    assert (giroconto.tipo, giroconto.cassa, giroconto.cassa_destinazione) == (
        TipoMovimento.GIROCONTO,
        contanti,
        banca,
    )
    assert giroconto.data == GENNAIO
    assert banca.saldo() == Decimal("1200.00") and contanti.saldo() == Decimal("100.00")
    totali = servizi.modello_d(AnnoAssociativo(2026))
    assert totali["entrate"] == 0  # not an income (DEC-88)


def test_giroconto_da_un_altra_cassa_solo_per_un_accredito(banca, contanti, capogruppo):
    canone = movimento(GENNAIO, "CANONE MENSILE", "-5", "CANONE")
    riga = _riga(banca, capogruppo, canone)
    with pytest.raises(ValidationError, match="accredito"):
        banca_servizi.nuovo_movimento(
            riga, utente=capogruppo.utente, descrizione="", cassa_origine=contanti
        )


def test_giroconto_da_paypal_dall_api(banca, paypal, tesoriere_gruppo, capogruppo):
    riga = _riga(banca, capogruppo, movimento(GENNAIO, "BONIFICO DA PAYPAL", "80", "PAYPAL"))
    client = Client()
    client.force_login(tesoriere_gruppo.utente)
    risposta = client.post(
        f"/api/v1/banca/righe/{riga.pk}/conferma",
        {"azione": "giroconto", "cassa_origine_id": paypal.pk},
        content_type="application/json",
    )
    assert risposta.status_code == 200, risposta.content
    giroconto = riga.movimenti.get()
    assert giroconto.cassa == paypal and giroconto.descrizione == "Trasferimento da PayPal"


# --- Payments left outside the cash book (DEC-468) ------------------------------------------


def test_pagamento_paypal_senza_cassa_avvisa(
    banca, censimento, tesoriere_gruppo, capogruppo, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        pagamento = quote.registra_pagamento(
            data=GENNAIO,
            metodo=MetodoPagamento.PAYPAL,
            versato_da="Mario Genitore",
            righe=[quote.Riga(censimento, Decimal("40"))],
            utente=capogruppo.utente,
        )
    assert not pagamento.movimenti.exists()
    assert list(servizi.pagamenti_fuori_prima_nota()) == [pagamento]
    avvisi = [m for m in mail.outbox if "non è in prima nota" in m.subject]
    assert [m.to for m in avvisi] == [[tesoriere_gruppo.utente.email]]


def test_senza_nessuna_cassa_nessun_avviso(
    censimento, capogruppo, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        quote.registra_pagamento(
            data=GENNAIO,
            metodo=MetodoPagamento.CONTANTI,
            versato_da="Mario Genitore",
            righe=[quote.Riga(censimento, Decimal("40"))],
            utente=capogruppo.utente,
        )
    assert not [m for m in mail.outbox if "non è in prima nota" in m.subject]
