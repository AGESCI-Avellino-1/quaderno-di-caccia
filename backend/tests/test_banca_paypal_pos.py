"""PayPal's activity and Nexi's POS payments in the statement (DEC-494, DEC-495)."""

from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from apps.banca import nexi, paypal, servizi
from apps.banca.models import RigaBanca, TransazionePOS
from apps.cassa.catalogo import ENTRATA, QUOTA_PAYPAL, TRATTENUTA_PAYPAL, catalogo_del_giorno
from apps.cassa.models import Cassa, Movimento, TipoCassa, TipoMovimento
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.quote import servizi as quote
from apps.quote.models import (
    CategoriaQuota,
    Destinatari,
    MetodoPagamento,
    Pagamento,
    Quota,
    TipoQuota,
)
from tests.conftest import INIZIO_ANNO, crea_capo
from tests.estratto_sintetico import (
    costruisci_nexi,
    costruisci_paypal,
    costruisci_xlsx,
    movimento,
    movimento_paypal,
    pagamento_pos,
)

pytestmark = pytest.mark.django_db

GENNAIO = date(2026, 1, 15)
PAGAMENTO_DA_CELLULARE = "Pagamento da cellulare"


@pytest.fixture
def banca(gruppo):
    return Cassa.objects.create(
        nome="Conto bancario",
        tipo=TipoCassa.BANCA,
        saldo_iniziale=Decimal("1000"),
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def conto_paypal(gruppo):
    return Cassa.objects.create(
        nome="Conto PayPal",
        tipo=TipoCassa.PAYPAL,
        saldo_iniziale=Decimal("100"),
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def censimento(reparto, ragazza, genitore):
    tipo = TipoQuota.objects.create(
        nome="Censimento",
        categoria=CategoriaQuota.CENSIMENTO,
        anno=2026,
        importo=Decimal("50"),
        destinatari=Destinatari.TUTTI,
        scadenza=date(2025, 11, 30),
    )
    quote.emetti(tipo, oggi=GENNAIO)
    return Quota.objects.get(tipo=tipo, persona=ragazza)


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


# --- Reading PayPal -------------------------------------------------------------------------

RICEVUTO = movimento_paypal(
    GENNAIO, PAGAMENTO_DA_CELLULARE, "52", "1AA", nome="Mario Genitore", tariffa="-2.12"
)
SPESA = movimento_paypal(
    date(2026, 2, 1),
    "Pagamento Express Checkout",
    "-1612.51",
    "2BB",
    nome="Regione di prova",
    oggetto="Iscrizione all'evento di prova",
)
RICARICA = movimento_paypal(
    date(2026, 2, 1), "Bonifico bancario sul conto PayPal ", "1662.51", "3CC"
)


@pytest.mark.parametrize("al_contrario", [False, True])
def test_lettura_paypal(al_contrario):
    letto = paypal.leggi(
        costruisci_paypal("100", [RICEVUTO, SPESA, RICARICA], al_contrario=al_contrario)
    )
    assert (letto.saldo_iniziale, letto.saldo_finale) == (Decimal("100.00"), Decimal("199.88"))
    assert (letto.data_iniziale, letto.data_finale) == (GENNAIO, date(2026, 2, 1))
    primo = letto.movimenti[0]
    assert (primo.importo, primo.commissione) == (Decimal("52.00"), Decimal("-2.12"))
    assert primo.dettaglio.startswith("Nome: Mario Genitore")
    assert [m.importo for m in letto.movimenti[1:]] == [Decimal("-1612.51"), Decimal("1662.51")]


def test_paypal_che_non_torna_o_non_valido():
    with pytest.raises(ValidationError, match="non tornano"):
        paypal.leggi(costruisci_paypal("100", [RICEVUTO, SPESA, RICARICA], salta=1))
    dollari = movimento_paypal(GENNAIO, PAGAMENTO_DA_CELLULARE, "10", "9ZZ", valuta="USD")
    with pytest.raises(ValidationError, match="valuta"):
        paypal.leggi(costruisci_paypal("100", [dollari]))
    with pytest.raises(ValidationError, match="non riconosciuto"):
        servizi.formato(b"Data;Importo\n01/01/2026;10\n")


def test_ogni_file_sul_suo_conto(banca, conto_paypal):
    with pytest.raises(ValidationError, match="conto PayPal"):
        servizi.carica(banca, costruisci_paypal("100", [RICEVUTO]), None)
    with pytest.raises(ValidationError, match="conto bancario"):
        servizi.carica(conto_paypal, costruisci_xlsx("1000", []), None)
    nexi_file = costruisci_nexi([pagamento_pos(GENNAIO, "50", "0.85", "VISA ITALIA", "N1")])
    with pytest.raises(ValidationError, match="conto bancario"):
        servizi.carica_file(conto_paypal, nexi_file, None)


# --- PayPal lines in the cash book ------------------------------------------------------------


def test_pagamento_paypal_con_quota_aggiuntiva_e_trattenuta(conto_paypal, censimento, capogruppo):
    """52 paid for a fee of 50: 2 are the "Quota PayPal", 2.12 the "Trattenuta PayPal"."""
    servizi.carica(conto_paypal, costruisci_paypal("100", [RICEVUTO]), capogruppo.utente)
    riga = RigaBanca.objects.get()
    assert (riga.importo, riga.commissione, riga.lordo) == (
        Decimal("49.88"),
        Decimal("-2.12"),
        Decimal("52.00"),
    )
    assert servizi.ordinante(riga) == "Mario Genitore"
    servizi.paga_quote(riga, [quote.Riga(censimento, Decimal("50"))], "", capogruppo.utente)
    pagamento = Pagamento.objects.get()
    assert (pagamento.metodo, pagamento.versato_da) == (MetodoPagamento.PAYPAL, "Mario Genitore")
    voci = dict(Movimento.objects.exclude(voce_id="").values_list("voce_id", "importo"))
    assert voci[QUOTA_PAYPAL] == Decimal("2.00")
    assert voci[TRATTENUTA_PAYPAL] == Decimal("2.12")
    assert conto_paypal.saldo() == Decimal("149.88")
    assert servizi.verifica_saldo(conto_paypal)["differenza"] == 0


def test_pagamento_gia_registrato_prende_la_trattenuta(conto_paypal, censimento, capogruppo):
    """A payment checked without the amount credited (DEC-255): linking the line records
    what PayPal kept."""
    pagamento = quote.registra_pagamento(
        data=date(2026, 1, 14),
        metodo=MetodoPagamento.PAYPAL,
        versato_da="Mario Genitore",
        righe=[quote.Riga(censimento, Decimal("50"))],
        utente=capogruppo.utente,
    )
    from apps.quote.segnalazioni import movimenti_paypal

    movimenti_paypal(pagamento, Decimal("2"), None, capogruppo.utente)
    servizi.carica(conto_paypal, costruisci_paypal("100", [RICEVUTO]), capogruppo.utente)
    riga = RigaBanca.objects.get()
    [proposta] = servizi.movimenti_registrati(riga)
    servizi.collega(riga, proposta["movimenti"], capogruppo.utente)
    trattenuta = Movimento.objects.get(voce_id=TRATTENUTA_PAYPAL)
    assert trattenuta.importo == Decimal("2.12")
    assert conto_paypal.saldo() == Decimal("149.88")


def test_paypal_e_banca_si_passano_i_soldi(banca, conto_paypal, capogruppo):
    """PayPal takes from the bank what its balance lacks: a transfer, found again on the
    bank's statement (DEC-494)."""
    servizi.carica(conto_paypal, costruisci_paypal("100", [SPESA, RICARICA]), capogruppo.utente)
    ricarica = RigaBanca.objects.get(cassa=conto_paypal, importo__gt=0)
    assert servizi.proposta_entrata(ricarica)["cassa_origine"] == banca
    servizi.nuovo_movimento(ricarica, utente=capogruppo.utente, descrizione="", cassa_origine=banca)
    giroconto = ricarica.movimenti.get()
    assert (giroconto.tipo, giroconto.cassa, giroconto.cassa_destinazione) == (
        TipoMovimento.GIROCONTO,
        banca,
        conto_paypal,
    )
    addebito = movimento(
        date(2026, 2, 3),
        "ADDEBITO DIRETTO",
        "-1662.51",
        "COD DISP.: 0000000002 NOME: PayPal",
    )
    servizi.carica(banca, costruisci_xlsx("1000", [addebito]), capogruppo.utente)
    riga_banca = RigaBanca.objects.get(cassa=banca)
    assert servizi.proposta_uscita(riga_banca)["cassa_destinazione"] == conto_paypal
    [proposta] = servizi.movimenti_registrati(riga_banca)
    assert proposta["movimenti"] == [giroconto.pk]
    servizi.collega(riga_banca, proposta["movimenti"], capogruppo.utente)
    assert banca.saldo() == Decimal("-662.51")


def test_trasferimento_alla_banca(banca, conto_paypal, capogruppo):
    trasferimento = movimento_paypal(GENNAIO, "Trasferimento avviato dall'utente", "-60", "4DD")
    servizi.carica(conto_paypal, costruisci_paypal("100", [trasferimento]), capogruppo.utente)
    riga = RigaBanca.objects.get()
    proposta = servizi.proposta_uscita(riga)
    assert (proposta["tipo"], proposta["cassa_destinazione"]) == (TipoMovimento.GIROCONTO, banca)
    servizi.nuovo_movimento(
        riga, utente=capogruppo.utente, descrizione="", cassa_destinazione=banca
    )
    assert (conto_paypal.saldo(), banca.saldo()) == (Decimal("40.00"), Decimal("1060.00"))


def test_righe_paypal_caricate_una_volta_sola(conto_paypal, capogruppo):
    servizi.carica(conto_paypal, costruisci_paypal("100", [RICEVUTO]), capogruppo.utente)
    secondo = servizi.carica(
        conto_paypal, costruisci_paypal("100", [RICEVUTO, SPESA, RICARICA]), capogruppo.utente
    )
    assert (secondo.righe_nuove, secondo.righe_gia_presenti) == (2, 1)


# --- Nexi's POS payments ----------------------------------------------------------------------

LUNEDI = date(2026, 4, 27)
POS = [
    pagamento_pos(date(2026, 4, 24), "131", "2.23", "MASTERCARD ITALIA", "M1"),
    pagamento_pos(date(2026, 4, 24), "50", "0.85", "MASTERCARD ITALIA", "M2"),
    pagamento_pos(date(2026, 4, 24), "50", "0.85", "VISA ITALIA", "V1"),
    pagamento_pos(date(2026, 4, 25), "75", "1.28", "MAESTRO", "A1"),
    pagamento_pos(date(2026, 4, 25), "20", "0", "VISA ITALIA", "X1", stato="Annullata"),
]
ACCREDITI = [
    movimento(LUNEDI, "ACCREDITO POS AL NETTO ESENTE", "177.92", "ACCREDITO POS 1"),
    movimento(LUNEDI, "ACCREDITO POS AL NETTO A PAGAMENTO", "49.15", "ACCREDITO POS 2"),
    movimento(LUNEDI, "ACCREDITO POS AL NETTO ESENTE", "73.72", "ACCREDITO POS 3"),
]


def test_lettura_nexi():
    letti = nexi.leggi(costruisci_nexi(POS))
    assert len(letti) == 4  # the cancelled one is left out
    assert (letti[0].importo, letti[0].commissione, letti[0].netto) == (
        Decimal("131.00"),
        Decimal("2.23"),
        Decimal("128.77"),
    )
    with pytest.raises(ValidationError, match="Nexi"):
        nexi.leggi(costruisci_nexi([]))


@pytest.mark.parametrize("prima_la_banca", [False, True])
def test_accrediti_pos_trovano_i_loro_pagamenti(banca, capogruppo, prima_la_banca):
    """Nexi pays each circuit apart; whichever file comes first, each payout finds its
    payments and fee (DEC-495)."""
    file_banca, file_nexi = costruisci_xlsx("1000", ACCREDITI), costruisci_nexi(POS)
    for contenuto in (file_banca, file_nexi) if prima_la_banca else (file_nexi, file_banca):
        servizi.carica_file(banca, contenuto, capogruppo.utente)
    mastercard = RigaBanca.objects.get(importo=Decimal("177.92"))
    assert sorted(t.circuito for t in mastercard.transazioni_pos.all()) == ["MASTERCARD ITALIA"] * 2
    assert (mastercard.commissione, mastercard.lordo) == (Decimal("-3.08"), Decimal("181.00"))
    assert RigaBanca.objects.get(importo=Decimal("49.15")).transazioni_pos.get().circuito == (
        "VISA ITALIA"
    )
    assert not TransazionePOS.objects.filter(riga__isnull=True).exists()
    # Loading Nexi's file again changes nothing.
    esito = servizi.carica_file(banca, file_nexi, capogruppo.utente)
    assert (esito["righe_nuove"], esito["righe_gia_presenti"]) == (0, 4)


def test_accredito_pos_collega_i_pagamenti_con_carta(banca, censimento, ragazza, capogruppo):
    """Payments recorded by card are linked to the payout and the fee becomes an
    outflow of the bank charges."""
    for pagamento in POS[:2]:
        tipo = TipoQuota.objects.create(
            nome=f"Quota {pagamento['codice']}",
            categoria=CategoriaQuota.GRUPPO,
            anno=2026,
            importo=pagamento["importo"],
            destinatari=Destinatari.TUTTI,
            scadenza=date(2026, 5, 30),
        )
        quote.emetti(tipo, oggi=GENNAIO)
        quote.registra_pagamento(
            data=pagamento["giorno"],
            metodo=MetodoPagamento.CARTA,
            versato_da="Mario Genitore",
            righe=[quote.Riga(Quota.objects.get(tipo=tipo, persona=ragazza), pagamento["importo"])],
            utente=capogruppo.utente,
            cassa=banca,
        )
    servizi.carica_file(banca, costruisci_nexi(POS), capogruppo.utente)
    servizi.carica_file(banca, costruisci_xlsx("1000", ACCREDITI), capogruppo.utente)
    riga = RigaBanca.objects.get(importo=Decimal("177.92"))
    proposta = servizi.movimenti_registrati(riga)[0]
    assert proposta["descrizione"].startswith("Pagamenti con il POS")
    servizi.collega(riga, proposta["movimenti"], capogruppo.utente)
    commissione = riga.movimenti.get(tipo=TipoMovimento.USCITA)
    assert (commissione.importo, commissione.descrizione) == (
        Decimal("3.08"),
        "Commissioni del POS",
    )
    assert commissione.voce_id
    assert banca.saldo() == Decimal("1177.92")


def test_accredito_pos_paga_una_quota_con_carta(banca, censimento, capogruppo):
    """A card payment not recorded yet: paid from the payout, by card, the fee apart."""
    pagamenti = [pagamento_pos(date(2026, 1, 10), "50", "0.85", "VISA ITALIA", "V9")]
    accredito = movimento(date(2026, 1, 12), "ACCREDITO POS AL NETTO ESENTE", "49.15", "POS")
    servizi.carica_file(banca, costruisci_nexi(pagamenti), capogruppo.utente)
    servizi.carica_file(banca, costruisci_xlsx("1000", [accredito]), capogruppo.utente)
    riga = RigaBanca.objects.get()
    servizi.paga_quote(
        riga, [quote.Riga(censimento, Decimal("50"))], "Mario Genitore", capogruppo.utente
    )
    assert Pagamento.objects.get().metodo == MetodoPagamento.CARTA
    assert censimento.residuo == 0
    assert banca.saldo() == Decimal("1049.15")


# --- API ----------------------------------------------------------------------------------------


def test_api_caricamento_e_righe(conto_paypal, banca, coca, gruppo, estraneo, capo):
    tesoriere = crea_capo("Teresa", "Tesoriera", "tg@example.invalid")
    Incarico.objects.create(
        persona=tesoriere,
        ruolo=RuoloIncarico.TESORIERE_GRUPPO,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    url = f"/api/v1/banca/{conto_paypal.pk}/estratti"
    contenuto = costruisci_paypal("100", [RICEVUTO, SPESA, RICARICA])
    for chi in (capo, estraneo):
        risposta = _client(chi).post(url, {"file": SimpleUploadedFile("p.csv", contenuto)})
        assert risposta.status_code == 403
    risposta = _client(tesoriere).post(url, {"file": SimpleUploadedFile("p.csv", contenuto)})
    assert risposta.status_code == 201, risposta.content
    assert (risposta.json()["formato"], risposta.json()["righe_nuove"]) == ("paypal", 3)
    righe = _client(tesoriere).get(f"/api/v1/banca/{conto_paypal.pk}/righe").json()["righe"]
    ricevuto = next(r for r in righe if r["commissione"] != "0.00")
    assert (ricevuto["lordo"], ricevuto["ordinante"]) == ("52.00", "Mario Genitore")
    ricarica = next(r for r in righe if r["operazione"].startswith("Bonifico bancario"))
    assert ricarica["cassa_origine_id"] == banca.pk
    conferma = _client(tesoriere).post(
        f"/api/v1/banca/righe/{ricarica['id']}/conferma",
        {"azione": "giroconto", "cassa_origine_id": banca.pk},
        content_type="application/json",
    )
    assert conferma.status_code == 200, conferma.content
    risposta = _client(tesoriere).post(
        f"/api/v1/banca/{banca.pk}/estratti",
        {"file": SimpleUploadedFile("n.csv", costruisci_nexi(POS))},
    )
    assert risposta.status_code == 201 and risposta.json()["formato"] == "pos"


def test_abbinamento_pos_si_cambia_a_mano(banca, capogruppo):
    """The app's match is a proposal: the treasurer changes it until the line is confirmed,
    and the app does not match the line again by itself (DEC-495)."""
    servizi.carica_file(banca, costruisci_nexi(POS), capogruppo.utente)
    servizi.carica_file(banca, costruisci_xlsx("1000", ACCREDITI), capogruppo.utente)
    visa = RigaBanca.objects.get(importo=Decimal("49.15"))
    mastercard_50 = TransazionePOS.objects.get(circuito="MASTERCARD ITALIA", importo=50)
    visa_50 = visa.transazioni_pos.get()
    # A payment of another line is not free.
    with pytest.raises(ValidationError, match="altro accredito"):
        servizi.cambia_pos(visa, [mastercard_50.pk])
    # A wrong sum is refused.
    maestro = RigaBanca.objects.get(importo=Decimal("73.72"))
    maestro_75 = maestro.transazioni_pos.get()
    servizi.cambia_pos(maestro, [])
    with pytest.raises(ValidationError, match="somma"):
        servizi.cambia_pos(visa, [visa_50.pk, maestro_75.pk])
    # Cleared by hand: no fee, and a new load does not match it again.
    servizi.cambia_pos(visa, [])
    visa.refresh_from_db()
    assert (visa.commissione, visa.transazioni_pos.count()) == (Decimal("0.00"), 0)
    assert visa_50 in servizi.pos_liberi(visa)
    servizi.carica_file(banca, costruisci_nexi(POS), capogruppo.utente)
    assert not visa.transazioni_pos.exists()
    # Chosen again by hand.
    servizi.cambia_pos(visa, [visa_50.pk])
    visa.refresh_from_db()
    assert visa.commissione == Decimal("-0.85")
    # Once confirmed, it no longer changes.
    voce = catalogo_del_giorno(visa.data).cerca(ENTRATA, "A.10").id
    servizi.nuovo_movimento(visa, utente=capogruppo.utente, descrizione="Incassi", voce_id=voce)
    with pytest.raises(ValidationError, match="già in prima nota"):
        servizi.cambia_pos(visa, [])
