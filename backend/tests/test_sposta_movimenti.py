"""Moving movements to the right cash box or unit, the card as a way to pay, the cash of a
group event in the group's cash box (DEC-462)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from auditlog.models import LogEntry
from django.core.exceptions import ValidationError
from django.test import Client
from django.utils import timezone

from apps.cassa import servizi
from apps.cassa.catalogo import catalogo
from apps.cassa.models import Cassa, Movimento, TipoCassa, TipoMovimento, VerificaCassa
from apps.eventi import servizi as eventi
from apps.eventi.models import Evento, Livello, TipoEvento
from apps.organizzazione.models import AnnoChiuso, Incarico, RuoloIncarico
from apps.permessi import policy
from apps.quote import servizi as quote
from apps.quote.models import CategoriaQuota, Destinatari, MetodoPagamento, Quota, TipoQuota
from apps.quote.ricevute import pdf
from tests.conftest import INIZIO_ANNO, crea_capo

pytestmark = pytest.mark.django_db

GENNAIO = date(2026, 1, 15)
SPESA = catalogo().cerca("U", "A.1").id
URL = "/api/v1/movimenti/sposta"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _sposta(chi, **corpo):
    return _client(chi).post(URL, corpo, content_type="application/json")


@pytest.fixture
def banca(gruppo):
    return Cassa.objects.create(
        nome="Conto bancario", tipo=TipoCassa.BANCA, data_saldo_iniziale=INIZIO_ANNO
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
def contanti_gruppo(gruppo):
    return Cassa.objects.create(
        nome="Contanti del gruppo", tipo=TipoCassa.CONTANTI, data_saldo_iniziale=INIZIO_ANNO
    )


@pytest.fixture
def tesoriere_gruppo(gruppo, coca):
    persona = crea_capo("Gino", "Tesoriere", "gino-sposta@example.invalid")
    Incarico.objects.create(
        persona=persona,
        ruolo=RuoloIncarico.TESORIERE_GRUPPO,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    return persona


@pytest.fixture
def tesoriere_reparto(reparto, coca):
    persona = crea_capo("Tea", "Tesoriera", "tea-sposta@example.invalid")
    Incarico.objects.create(
        persona=persona, ruolo=RuoloIncarico.TESORIERE_UNITA, unita=reparto, data_inizio=INIZIO_ANNO
    )
    return persona


@pytest.fixture
def censimento(ragazza):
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


def _paga(quota, metodo, utente, importo="40", data=GENNAIO, **campi):
    return quote.registra_pagamento(
        data=data,
        metodo=metodo,
        versato_da="Mario Genitore",
        righe=[quote.Riga(quota, Decimal(importo))],
        utente=utente,
        **campi,
    )


def _uscita(cassa, data=GENNAIO, **campi):
    return servizi.registra(
        cassa=cassa,
        tipo=TipoMovimento.USCITA,
        data=data,
        importo=Decimal("20"),
        descrizione="Cancelleria",
        voce_id=SPESA,
        utente=None,
        **campi,
    )


# --- The service -------------------------------------------------------------------------------


def test_incasso_in_contanti_spostato_in_banca_cambia_solo_la_cassa(
    censimento, contanti, banca, capogruppo, reparto
):
    pagamento = _paga(censimento, MetodoPagamento.CONTANTI, capogruppo.utente)
    movimento = pagamento.movimenti.get()
    assert movimento.cassa == contanti
    servizi.sposta([movimento], banca, "Il conto non c'era ancora", metodo=MetodoPagamento.BONIFICO)
    movimento.refresh_from_db()
    pagamento.refresh_from_db()
    assert movimento.cassa == banca and movimento.unita == reparto  # the one it had
    assert (movimento.importo, movimento.data) == (Decimal("40"), GENNAIO)
    assert movimento.motivo_spostamento == "Il conto non c'era ancora"
    assert pagamento.metodo == MetodoPagamento.BONIFICO
    assert contanti.saldo() == Decimal("50") and banca.saldo() == Decimal("40")
    assert Movimento.objects.count() == 1  # no reversal, no new movement
    registro = LogEntry.objects.get_for_object(movimento).order_by("-timestamp").first()
    assert "cassa" in registro.changes_dict
    assert registro.changes_dict["motivo_spostamento"][1] == "Il conto non c'era ancora"


def test_in_una_cassa_contanti_il_movimento_e_della_sua_unita(
    contanti, contanti_gruppo, capogruppo
):
    movimento = _uscita(contanti)
    servizi.sposta([movimento], contanti_gruppo, "Spesa del gruppo")
    movimento.refresh_from_db()
    assert movimento.cassa == contanti_gruppo and movimento.unita is None


def test_unita_scelta_o_proposta_dall_evento(banca, contanti, capogruppo, reparto, capo):
    inizio = timezone.now() - timedelta(days=3)
    festa = eventi.crea(
        Evento(
            titolo="Festa di gruppo",
            tipo=TipoEvento.USCITA,
            livello=Livello.GRUPPO,
            inizio=inizio,
            fine=inizio + timedelta(hours=5),
        ),
        [],
        capogruppo.utente,
    )
    oggi = date.today()
    del_reparto = _uscita(contanti, data=oggi, evento=festa)
    senza_evento = _uscita(contanti, data=oggi)
    servizi.sposta([del_reparto, senza_evento], banca, "Pagate con il conto")
    del_reparto.refresh_from_db()
    senza_evento.refresh_from_db()
    assert del_reparto.unita is None  # a group event: the group
    assert senza_evento.unita == reparto  # the one it had
    servizi.sposta([senza_evento], banca, "È del gruppo", unita=None)
    senza_evento.refresh_from_db()
    assert senza_evento.cassa == banca and senza_evento.unita is None


def test_solo_l_unita_nella_stessa_cassa(banca, reparto):
    movimento = _uscita(banca, unita=reparto)
    servizi.sposta([movimento], banca, "Era del gruppo", unita=None)
    movimento.refresh_from_db()
    assert movimento.cassa == banca and movimento.unita is None
    with pytest.raises(ValidationError, match="è già in"):
        servizi.sposta([movimento], banca, "Di nuovo", unita=None)


def test_contanti_nella_stessa_cassa_rifiutato(contanti):
    with pytest.raises(ValidationError, match="è già in"):
        servizi.sposta([_uscita(contanti)], contanti, "Niente")


def test_movimenti_dello_stesso_pagamento_insieme(censimento, paypal, banca, capogruppo):
    from apps.quote.segnalazioni import movimenti_paypal

    pagamento = _paga(censimento, MetodoPagamento.PAYPAL, capogruppo.utente)
    movimenti_paypal(pagamento, Decimal("2"), Decimal("41"), capogruppo.utente)
    assert pagamento.movimenti.count() == 3  # fee, "Quota PayPal", "Trattenuta PayPal"
    primo = pagamento.movimenti.order_by("pk").first()
    spostati = servizi.sposta([primo], banca, "Era un bonifico", metodo=MetodoPagamento.BONIFICO)
    assert len(spostati) == 3
    assert set(pagamento.movimenti.values_list("cassa_id", flat=True)) == {banca.pk}


def test_tutti_o_nessuno(contanti, banca, capogruppo):
    buono = _uscita(contanti)
    giroconto = servizi.registra(
        cassa=contanti,
        tipo=TipoMovimento.GIROCONTO,
        data=GENNAIO,
        importo=Decimal("5"),
        descrizione="Versamento",
        cassa_destinazione=banca,
        utente=None,
    )
    with pytest.raises(ValidationError, match="solo entrate e uscite"):
        servizi.sposta([buono, giroconto], banca, "Insieme")
    buono.refresh_from_db()
    assert buono.cassa == contanti


def test_storni_e_stornati_restano(contanti, banca, capogruppo):
    movimento = _uscita(contanti)
    storno = servizi.storna(movimento, capogruppo.utente, "Doppio")
    for quale in (movimento, storno):
        with pytest.raises(ValidationError, match="solo entrate e uscite"):
            servizi.sposta([Movimento.objects.get(pk=quale.pk)], banca, "No")


def test_bloccato_da_una_verifica_dopo_il_movimento(contanti, banca, capogruppo):
    movimento = _uscita(contanti)
    VerificaCassa.objects.create(
        cassa=contanti, data=GENNAIO, saldo_contato=Decimal("30"), saldo_app=Decimal("30")
    )
    with pytest.raises(ValidationError, match="«Contanti reparto» ha una verifica di cassa"):
        servizi.sposta([movimento], banca, "Tardi")
    prima = _uscita(contanti, data=GENNAIO - timedelta(days=30))
    VerificaCassa.objects.all().delete()
    VerificaCassa.objects.create(
        cassa=banca, data=GENNAIO, saldo_contato=Decimal("0"), saldo_app=Decimal("0")
    )
    with pytest.raises(ValidationError, match="«Conto bancario» ha una verifica di cassa"):
        servizi.sposta([prima], banca, "Anche la cassa d'arrivo")


def test_bloccato_prima_del_saldo_iniziale_e_ad_anno_chiuso(contanti, gruppo):
    tardiva = Cassa.objects.create(
        nome="Conto nuovo", tipo=TipoCassa.BANCA, data_saldo_iniziale=date(2026, 3, 1)
    )
    movimento = _uscita(contanti)
    with pytest.raises(ValidationError, match="precedente al saldo iniziale"):
        servizi.sposta([movimento], tardiva, "Prima")
    AnnoChiuso.objects.create(anno=2026, chiuso_il=timezone.now())
    banca = Cassa.objects.create(
        nome="Banca", tipo=TipoCassa.BANCA, data_saldo_iniziale=INIZIO_ANNO
    )
    with pytest.raises(ValidationError, match="è chiuso"):
        servizi.sposta([movimento], banca, "Chiuso")


def test_motivo_obbligatorio(contanti, banca):
    with pytest.raises(ValidationError, match="motivo"):
        servizi.sposta([_uscita(contanti)], banca, "  ")


def test_ricevuta_riscaricata_con_il_modo_giusto(censimento, contanti, banca, capogruppo):
    pagamento = _paga(censimento, MetodoPagamento.CONTANTI, capogruppo.utente)
    numero = pagamento.numero
    servizi.sposta(list(pagamento.movimenti.all()), banca, "Carta", metodo=MetodoPagamento.CARTA)
    pagamento.refresh_from_db()
    assert pagamento.numero == numero and pagamento.get_metodo_display() == "Carta"
    assert pdf(pagamento)[:4] == b"%PDF"


# --- Ways to pay, default boxes ---------------------------------------------------------------


def test_carta_nel_conto_bancario(censimento, contanti, banca, capogruppo):
    pagamento = _paga(censimento, MetodoPagamento.CARTA, capogruppo.utente)
    assert pagamento.movimenti.get().cassa == banca


def test_contanti_di_un_evento_di_gruppo_nella_cassa_del_gruppo(
    ragazza, contanti, contanti_gruppo, capogruppo
):
    inizio = timezone.now() + timedelta(days=10)
    festa = eventi.crea(
        Evento(
            titolo="Festa di gruppo",
            tipo=TipoEvento.USCITA,
            livello=Livello.GRUPPO,
            inizio=inizio,
            fine=inizio + timedelta(hours=5),
        ),
        [],
        capogruppo.utente,
    )
    tipo = TipoQuota.objects.create(
        nome="Festa",
        categoria=CategoriaQuota.EVENTO,
        anno=2026,
        importo=Decimal("10"),
        destinatari=Destinatari.TUTTI,
        evento=festa,
        rate=[{"descrizione": "", "importo": "10", "scadenza": "2026-07-01"}],
    )
    quota = Quota.objects.create(
        tipo=tipo,
        persona=ragazza,
        importo=Decimal("10"),
        periodo=INIZIO_ANNO,
        scadenza=date(2026, 7, 1),
    )
    pagamento = _paga(
        quota, MetodoPagamento.CONTANTI, capogruppo.utente, importo="10", data=date.today()
    )
    movimento = pagamento.movimenti.get()
    assert movimento.cassa == contanti_gruppo and movimento.unita is None


def test_bonifico_di_un_evento_di_gruppo_e_del_gruppo(ragazza, banca, capogruppo):
    inizio = timezone.now() + timedelta(days=10)
    festa = eventi.crea(
        Evento(
            titolo="Festa di gruppo",
            tipo=TipoEvento.USCITA,
            livello=Livello.GRUPPO,
            inizio=inizio,
            fine=inizio + timedelta(hours=5),
        ),
        [],
        capogruppo.utente,
    )
    tipo = TipoQuota.objects.create(
        nome="Festa",
        categoria=CategoriaQuota.EVENTO,
        anno=2026,
        importo=Decimal("10"),
        destinatari=Destinatari.TUTTI,
        evento=festa,
        rate=[{"descrizione": "", "importo": "10", "scadenza": "2026-07-01"}],
    )
    quota = Quota.objects.create(
        tipo=tipo,
        persona=ragazza,
        importo=Decimal("10"),
        periodo=INIZIO_ANNO,
        scadenza=date(2026, 7, 1),
    )
    for metodo in (MetodoPagamento.BONIFICO, MetodoPagamento.CARTA):
        pagamento = _paga(quota, metodo, capogruppo.utente, importo="5", data=date.today())
        movimento = pagamento.movimenti.get()
        assert movimento.cassa == banca and movimento.unita is None


def test_bonifico_di_una_quota_dell_unita_resta_dell_unita(censimento, banca, capogruppo, reparto):
    movimento = _paga(censimento, MetodoPagamento.BONIFICO, capogruppo.utente).movimenti.get()
    assert movimento.unita == reparto


def test_contanti_di_un_evento_di_gruppo_senza_cassa_del_gruppo(censimento, contanti, capogruppo):
    # No group cash box: as before, the member's unit.
    assert _paga(censimento, MetodoPagamento.CONTANTI, capogruppo.utente).movimenti.get().cassa == (
        contanti
    )


# --- Who, through the API ---------------------------------------------------------------------


def test_chi_sposta(capogruppo, tesoriere_gruppo, tesoriere_reparto, capo, ragazza, estraneo):
    assert policy.puo_spostare_movimenti(capogruppo.utente)
    assert policy.puo_spostare_movimenti(tesoriere_gruppo.utente)
    for altro in (tesoriere_reparto, capo):
        assert not policy.puo_spostare_movimenti(altro.utente)


def test_api_sposta(contanti, banca, tesoriere_gruppo, tesoriere_reparto, capo, reparto):
    movimento = _uscita(contanti)
    corpo = {"movimenti": [movimento.pk], "cassa_id": banca.pk, "motivo": "Pagata con carta"}
    for vietato in (tesoriere_reparto, capo):
        assert _sposta(vietato, **corpo).status_code == 403
    risposta = _sposta(tesoriere_gruppo, **corpo)
    assert risposta.status_code == 200, risposta.content
    dati = risposta.json()
    assert dati["spostati"] == 1
    assert dati["movimenti"][0]["cassa_id"] == banca.pk
    assert dati["movimenti"][0]["unita_id"] == reparto.pk
    assert dati["movimenti"][0]["motivo_spostamento"] == "Pagata con carta"
    al_gruppo = _sposta(
        tesoriere_gruppo, **{**corpo, "motivo": "Del gruppo", "unita_proposta": False}
    )
    assert al_gruppo.json()["movimenti"][0]["unita_id"] is None


def test_api_errore_leggibile(contanti, banca, capogruppo):
    movimento = _uscita(contanti)
    VerificaCassa.objects.create(
        cassa=contanti, data=GENNAIO, saldo_contato=Decimal("30"), saldo_app=Decimal("30")
    )
    risposta = _sposta(capogruppo, movimenti=[movimento.pk], cassa_id=banca.pk, motivo="Spostala")
    assert risposta.status_code == 400
    assert "verifica di cassa del 15/01/2026" in risposta.json()["detail"]


def test_api_prima_nota_con_modo_e_ricevuta(
    censimento, contanti, capogruppo, tesoriere_reparto, ragazza
):
    pagamento = _paga(censimento, MetodoPagamento.CONTANTI, capogruppo.utente)
    url = f"/api/v1/movimenti?cassa={contanti.pk}&anno=2026"
    riga = _client(capogruppo).get(url).json()[0]
    assert riga["ricevuta"] == pagamento.numero and riga["metodo_nome"] == "Contanti"
    assert riga["puo_vedere_pagamento"] and riga["spostabile"]
    dettaglio = _client(capogruppo).get(f"/api/v1/pagamenti/{pagamento.pk}").json()
    assert dettaglio["versato_da"] == "Mario Genitore"
    assert dettaglio["righe"][0]["persona"] == f"{ragazza.nome} {ragazza.cognome}"
    del_tesoriere = _client(tesoriere_reparto).get(url).json()[0]
    assert not del_tesoriere["spostabile"]


def test_api_dettaglio_ricevuta_negato_a_chi_non_vede_le_quote(
    censimento, contanti, capogruppo, estraneo
):
    pagamento = _paga(censimento, MetodoPagamento.CONTANTI, capogruppo.utente)
    assert _client(estraneo).get(f"/api/v1/pagamenti/{pagamento.pk}").status_code == 404
