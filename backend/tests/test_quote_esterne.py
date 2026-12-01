"""Fees of an event from people not in the registry, recorded after it (DEC-461)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.utils import timezone

from apps.anagrafica.models import Persona
from apps.cassa import servizi as cassa
from apps.cassa.catalogo import voce_quota
from apps.cassa.models import Cassa, Movimento, TipoCassa, TipoMovimento
from apps.eventi import servizi
from apps.eventi.models import Evento, Livello, TipoEvento
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy
from apps.quote import servizi as quote
from apps.quote.models import MetodoPagamento, Pagamento
from tests.conftest import INIZIO_ANNO, crea_capo

pytestmark = pytest.mark.django_db

OGGI = date.today()


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


@pytest.fixture
def tesoriere_gruppo(gruppo, coca):
    persona = crea_capo("Gino", "Tesoriere", "gino-esterne@example.invalid")
    Incarico.objects.create(
        persona=persona,
        ruolo=RuoloIncarico.TESORIERE_GRUPPO,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    return persona


@pytest.fixture
def contanti(reparto):
    return Cassa.objects.create(
        nome="Contanti reparto",
        tipo=TipoCassa.CONTANTI,
        unita=reparto,
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def uscita(reparto, capo, ragazza, csq) -> Evento:
    """Over two days ago, with the reparto invited (two ragazzi)."""
    inizio = timezone.now() - timedelta(days=3)
    return servizi.crea(
        Evento(
            titolo="Uscita di reparto",
            tipo=TipoEvento.USCITA,
            livello=Livello.UNITA,
            inizio=inizio,
            fine=inizio + timedelta(days=1),
        ),
        [reparto],
        capo.utente,
    )


def _url(evento) -> str:
    return f"/api/v1/eventi/{evento.pk}/quote-esterne"


def _aggiungi(chi, evento, **altri):
    corpo = {
        "nome": "Paolo Esterno",
        "importo": "25.00",
        "data": OGGI.isoformat(),
        "metodo": "CONTANTI",
        **altri,
    }
    return _client(chi).post(_url(evento), corpo, content_type="application/json")


def test_conta_tra_quote_partecipanti_e_prima_nota(capogruppo, contanti, reparto, uscita):
    servizi.fissa_budget(uscita, quota=Decimal("20"), contributo=Decimal("0"))
    assert servizi.budget(uscita)["partecipanti"] == 2
    risposta = _aggiungi(capogruppo, uscita)
    assert risposta.status_code == 201, risposta.content
    dati = risposta.json()
    assert dati["versato_da"] == "Paolo Esterno"
    assert dati["righe"] == []
    pagamento = Pagamento.objects.get(pk=dati["id"])
    # Nobody enters the registry.
    assert not Persona.objects.filter(cognome="Esterno").exists()
    # The cash book: the unit's cash box, the event fees' line, linked to the event.
    movimento = Movimento.objects.get(pagamento=pagamento)
    assert movimento.cassa == contanti
    assert movimento.tipo == TipoMovimento.ENTRATA
    assert movimento.evento == uscita
    assert movimento.unita == reparto
    assert movimento.voce_id == voce_quota("EVENTO").id
    assert "Esterno" not in movimento.descrizione
    conti = servizi.rendiconto(uscita)
    assert conti["entrate"] == Decimal("25")
    assert conti["quote_incassate"] == conti["quote_dovute"] == Decimal("25")
    assert conti["esterni"] == 1
    assert servizi.budget(uscita)["partecipanti"] == 3


def test_numerazione_condivisa_e_annullamento(capogruppo, contanti, uscita):
    primo = Pagamento.objects.get(pk=_aggiungi(capogruppo, uscita).json()["id"])
    secondo = Pagamento.objects.get(
        pk=_aggiungi(capogruppo, uscita, nome="Anna Ospite").json()["id"]
    )
    assert secondo.numero_ricevuta == primo.numero_ricevuta + 1
    risposta = _client(capogruppo).post(
        f"/api/v1/pagamenti/{primo.pk}/annulla",
        {"motivo": "Doppio"},
        content_type="application/json",
    )
    assert risposta.status_code == 200, risposta.content
    conti = servizi.rendiconto(uscita)
    assert conti["entrate"] == Decimal("25")
    assert conti["quote_incassate"] == Decimal("25")
    assert conti["esterni"] == 1
    assert servizi.numero_partecipanti(uscita) == 3
    # The list keeps the cancelled one, marked.
    elenco = _client(capogruppo).get(_url(uscita)).json()["quote"]
    assert [q["annullato"] for q in elenco] == [True, False]


def test_chi_le_gestisce(
    capogruppo, tesoriere_gruppo, capo, csq, ragazza, genitore, estraneo, contanti, uscita
):
    for chi in (capogruppo, tesoriere_gruppo):
        assert policy.puo_gestire_quote_esterne(chi.utente)
        assert _client(chi).get(_url(uscita)).status_code == 200
    assert _aggiungi(tesoriere_gruppo, uscita).status_code == 201
    # Not the staff nor the other capi, nor ragazzi, parents and strangers.
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert not policy.puo_gestire_quote_esterne(chi.utente), chi
        assert _client(chi).get(_url(uscita)).status_code == 403, chi
        assert _aggiungi(chi, uscita).status_code == 403, chi


def test_ricevuta_solo_a_chi_le_gestisce(capogruppo, capo, genitore, estraneo, contanti, uscita):
    pagamento = _aggiungi(capogruppo, uscita).json()
    url = f"/api/v1/pagamenti/{pagamento['id']}/ricevuta.pdf"
    risposta = _client(capogruppo).get(url)
    assert risposta.status_code == 200
    assert risposta["Content-Type"] == "application/pdf"
    for chi in (capo, genitore, estraneo):
        assert _client(chi).get(url).status_code == 404, chi
    # No address: who recorded it forwards it.
    invia = _client(capogruppo).post(f"/api/v1/pagamenti/{pagamento['id']}/invia")
    assert invia.status_code == 400


def test_ricevuta_col_nome_e_l_evento(capogruppo, contanti, uscita, monkeypatch):
    from apps.quote import ricevute

    testi = []
    monkeypatch.setattr(ricevute, "in_pdfa", lambda dati: dati)
    originale = ricevute.Paragraph

    def paragrafo(testo, *args, **kwargs):
        testi.append(testo)
        return originale(testo, *args, **kwargs)

    monkeypatch.setattr(ricevute, "Paragraph", paragrafo)
    pagamento = Pagamento.objects.get(pk=_aggiungi(capogruppo, uscita).json()["id"])
    ricevute.pdf(pagamento)
    assert any("Paolo Esterno" in t for t in testi)
    assert any("Uscita di reparto" in t for t in testi)


def test_dati_rifiutati(capogruppo, contanti, reparto, uscita):
    assert _aggiungi(capogruppo, uscita, nome="  ").status_code == 400
    assert _aggiungi(capogruppo, uscita, importo="0").status_code == 400
    domani = (OGGI + timedelta(days=1)).isoformat()
    assert _aggiungi(capogruppo, uscita, data=domani).status_code == 400
    riunione = Evento.objects.create(
        titolo="Riunione",
        tipo=TipoEvento.RIUNIONE,
        livello=Livello.UNITA,
        inizio=uscita.inizio,
        fine=uscita.fine,
    )
    riunione.unita.set([reparto])
    assert _aggiungi(capogruppo, riunione).status_code == 400
    assert not Pagamento.objects.exists()


def test_senza_casse_poi_riportata(capogruppo, reparto, uscita):
    pagamento = Pagamento.objects.get(pk=_aggiungi(capogruppo, uscita).json()["id"])
    assert not pagamento.movimenti.exists()
    banca = Cassa.objects.create(
        nome="Banca", tipo=TipoCassa.BANCA, data_saldo_iniziale=INIZIO_ANNO
    )
    assert cassa.riporta_in_prima_nota(capogruppo.utente, banca) == 1
    movimento = pagamento.movimenti.get()
    assert movimento.evento == uscita
    assert movimento.importo == Decimal("25")


def test_rendiconto_api(capogruppo, capo, contanti, uscita):
    _aggiungi(capogruppo, uscita)
    url = f"/api/v1/eventi/{uscita.pk}/rendiconto"
    dati = _client(capogruppo).get(url).json()
    assert dati["esterni"] == 1 and dati["puo_quote_esterne"] is True
    assert _client(capo).get(url).json()["puo_quote_esterne"] is False


def test_metodo_bancario_va_in_banca(capogruppo, reparto, uscita):
    banca = Cassa.objects.create(
        nome="Banca", tipo=TipoCassa.BANCA, data_saldo_iniziale=INIZIO_ANNO
    )
    risposta = _aggiungi(capogruppo, uscita, metodo=MetodoPagamento.BONIFICO)
    assert risposta.status_code == 201, risposta.content
    pagamento = Pagamento.objects.get(pk=risposta.json()["id"])
    assert pagamento.movimenti.get().cassa == banca
    quote.annulla_pagamento(pagamento, capogruppo.utente, "Prova")
    assert servizi.rendiconto(uscita)["entrate"] == Decimal("0")
