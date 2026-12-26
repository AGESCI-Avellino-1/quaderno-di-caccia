"""Who paid an event's fee, in PDF on the group's letterhead (DEC-550)."""

import io
from datetime import date, timedelta
from decimal import Decimal

import pikepdf
import pytest
from django.test import Client
from django.utils import timezone

from apps.anagrafica.models import Persona
from apps.buonacaccia.models import EventoBuonaCaccia, StatoIscrizione
from apps.buonacaccia.servizi import iscrivi, salva_evento
from apps.cassa.models import Cassa, TipoCassa
from apps.eventi import servizi
from apps.eventi.models import Evento, Livello, TipoEvento
from apps.eventi.riepilogo_quote import _conteggio, pdf, riepilogo
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy
from apps.quote import segnalazioni
from apps.quote import servizi as quote
from apps.quote.models import Agevolazione, MetodoPagamento, Quota
from tests.conftest import INIZIO_ANNO, crea_capo

pytestmark = pytest.mark.django_db

OGGI = date.today()
IERI = OGGI - timedelta(days=1)


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


@pytest.fixture
def uscita(reparto, capo, ragazza, csq) -> Evento:
    inizio = timezone.now() + timedelta(days=30)
    return servizi.crea(
        Evento(
            titolo="Uscita di reparto",
            tipo=TipoEvento.USCITA,
            livello=Livello.UNITA,
            inizio=inizio,
            fine=inizio + timedelta(days=1),
            luogo="Bracigliano",
        ),
        [reparto],
        capo.utente,
    )


def _fissa(capo, evento, *rate, **altri):
    risposta = _client(capo).put(
        f"/api/v1/eventi/{evento.pk}/quota",
        {
            "nome": "Uscita",
            "sconto_famiglia": "0",
            "importo_capi": None,
            "rate": [
                {
                    "descrizione": nome,
                    "importo": "20.00",
                    "scadenza": (OGGI + timedelta(days=5 + n)).isoformat(),
                }
                for n, nome in enumerate(rate)
            ],
            **altri,
        },
        content_type="application/json",
    )
    assert risposta.status_code == 200, risposta.content
    evento.refresh_from_db()


def _paga(capo, quota, importo="20.00", metodo=MetodoPagamento.CONTANTI, giorno=OGGI):
    return quote.registra_pagamento(
        data=giorno,
        metodo=metodo,
        versato_da="Chi paga",
        righe=[quote.Riga(quota, Decimal(importo))],
        utente=capo.utente,
    )


def _righe(evento) -> dict[str, list]:
    return {
        r.nome: [c and ([m for _, m in c.versamenti], c.nota) for c in r.caselle]
        for r in riepilogo(evento).righe
    }


def _nome(persona) -> str:
    return f"{persona.cognome} {persona.nome}"


def _pagine(contenuto: bytes):
    with pikepdf.open(io.BytesIO(contenuto)) as documento:
        return [tuple(float(x) for x in p.mediabox) for p in documento.pages]


def test_quota_unica_pagata_e_no(capo, ragazza, csq, uscita):
    _fissa(capo, uscita, "")
    _paga(capo, Quota.objects.get(persona=ragazza), metodo=MetodoPagamento.PAYPAL, giorno=IERI)
    dati = riepilogo(uscita)
    assert dati.rate == []
    assert _righe(uscita) == {
        _nome(ragazza): [(["PayPal"], "")],
        _nome(csq): [([], "Non pagato")],
    }
    assert [r.nome for r in dati.righe] == sorted(r.nome for r in dati.righe)
    assert next(r for r in dati.righe if r.caselle[0].pagata).caselle[0].versamenti[0][0] == IERI
    assert _conteggio(dati) == ["Soci: hanno pagato 1, da pagare 1."]


def test_una_colonna_per_rata(capo, ragazza, csq, uscita):
    _fissa(capo, uscita, "Acconto", "", "Saldo")
    _paga(capo, Quota.objects.filter(persona=ragazza).order_by("periodo")[0])
    dati = riepilogo(uscita)
    assert dati.rate == ["Acconto", "Rata 2", "Saldo"]
    assert _righe(uscita)[_nome(ragazza)] == [
        (["Contanti"], ""),
        ([], "Non pagato"),
        ([], "Non pagato"),
    ]
    assert _conteggio(dati)[0] == "Acconto: hanno pagato 1, da pagare 1."
    larghezza, altezza = _pagine(pdf(uscita))[0][2:]
    assert altezza > larghezza


def test_i_capi_pagano_solo_con_il_saldo(capo, ragazza, csq, uscita):
    _fissa(capo, uscita, "Acconto", "Saldo", importo_capi="10.00")
    tipo = uscita.quota
    saldo = tipo.periodi()[-1]
    altro = crea_capo("Ivo", "Capo", "ivo-quote@example.invalid")
    Quota.objects.create(
        tipo=tipo, persona=altro, periodo=saldo[0], scadenza=saldo[1], importo=Decimal("10")
    )
    assert _righe(uscita)[_nome(altro)] == [None, ([], "Non pagato")]


def test_molte_rate_in_orizzontale(capo, ragazza, uscita):
    _fissa(capo, uscita, "Uno", "Due", "Tre", "Quattro")
    larghezza, altezza = _pagine(pdf(uscita))[0][2:]
    assert larghezza > altezza


def test_in_parte_restituita_e_coperta(capo, capogruppo, ragazza, csq, reparto, uscita):
    cassa = Cassa.objects.create(
        nome="Contanti reparto",
        tipo=TipoCassa.CONTANTI,
        unita=reparto,
        data_saldo_iniziale=INIZIO_ANNO,
    )
    _fissa(capo, uscita, "")
    sua = Quota.objects.get(persona=ragazza)
    _paga(capo, sua, "5.00", giorno=IERI)
    assert _righe(uscita)[_nome(ragazza)] == [(["Contanti"], "Pagato in parte")]
    secondo = _paga(capo, sua, "15.00", MetodoPagamento.BONIFICO)
    assert _righe(uscita)[_nome(ragazza)] == [(["Contanti", "Bonifico"], "")]
    # Given back whole: as if that payment were not there.
    for riga in [secondo.righe.get(), sua.pagamenti.exclude(pagamento=secondo).get()]:
        quote.restituisci(
            riga,
            importo=riga.importo,
            data=OGGI,
            motivo="Prova",
            utente=capogruppo.utente,
            cassa=cassa,
        )
    assert _righe(uscita)[_nome(ragazza)] == [([], "Non pagato")]
    # Covered by the group: said without the reason.
    Agevolazione.objects.create(
        quota=Quota.objects.get(persona=csq), importo=Decimal("20"), decisa_il=OGGI
    )
    assert _righe(uscita)[_nome(csq)] == [([], "Non dovuta")]
    assert _conteggio(riepilogo(uscita)) == ["Soci: hanno pagato 0, da pagare 1."]


def test_annullati_non_contano(capo, capogruppo, ragazza, csq, uscita):
    _fissa(capo, uscita, "")
    pagamento = _paga(capo, Quota.objects.get(persona=ragazza))
    quote.annulla_pagamento(pagamento, capogruppo.utente, "Errore")
    quote.annulla_quota(Quota.objects.get(persona=csq), capo.utente, "Errore")
    assert _righe(uscita) == {_nome(ragazza): [([], "Non pagato")]}


def test_segnalato_dalla_famiglia_da_verificare(capo, ragazza, genitore, uscita):
    _fissa(capo, uscita, "")
    sua = Quota.objects.get(persona=ragazza)
    segnalazioni.segnala(genitore.utente, MetodoPagamento.BONIFICO, [sua], OGGI)
    assert _righe(uscita)[_nome(ragazza)] == [([], "Pagato, da verificare")]
    # Neither paid nor to pay.
    assert _conteggio(riepilogo(uscita)) == ["Soci: hanno pagato 0, da verificare 1, da pagare 1."]


def _esterna(chi, evento, nome="Anna Esterna"):
    risposta = _client(chi).post(
        f"/api/v1/eventi/{evento.pk}/quote-esterne",
        {"nome": nome, "importo": "25.00", "data": OGGI.isoformat(), "metodo": "CONTANTI"},
        content_type="application/json",
    )
    assert risposta.status_code == 201, risposta.content
    return risposta.json()


def test_chi_non_e_in_anagrafica_e_in_fondo_allo_stesso_elenco(
    capo, capogruppo, ragazza, csq, uscita
):
    _fissa(capo, uscita, "Acconto", "Saldo")
    Evento.objects.filter(pk=uscita.pk).update(
        inizio=timezone.now() - timedelta(days=3), fine=timezone.now() - timedelta(days=2)
    )
    _esterna(capogruppo, uscita)
    uscita.refresh_from_db()
    dati = riepilogo(uscita)
    ultima = dati.righe[-1]
    assert (ultima.nome, ultima.esterna) == ("Anna Esterna", True)
    assert ultima.caselle[0].versamenti == [(OGGI, "Contanti")] and ultima.caselle[1] is None
    assert _conteggio(dati)[-1] == "Non in anagrafica: hanno pagato 1."
    assert pdf(uscita).startswith(b"%PDF")


def test_caratteri_strani_e_molte_pagine(capo, reparto, ragazza, uscita):
    Persona.objects.filter(pk=ragazza.pk).update(cognome="Ro<b>&ssi 🔥")
    uscita.titolo = "Campo <estivo> & 🔥"
    uscita.save()
    _fissa(capo, uscita, "")
    tipo = uscita.quota
    periodo, scadenza = tipo.periodi()[0]
    for n in range(80):
        persona = Persona.objects.create(nome="Prova", cognome=f"Numero{n:02d}")
        Quota.objects.create(
            tipo=tipo, persona=persona, periodo=periodo, scadenza=scadenza, importo=Decimal("20")
        )
    assert len(_pagine(pdf(uscita))) > 1


def test_evento_buonacaccia(capo, ragazza):
    inizio = timezone.now() + timedelta(days=30)
    evento = salva_evento(
        Evento(
            titolo="Piccole Orme",
            tipo=TipoEvento.CAMPO,
            inizio=inizio,
            fine=inizio + timedelta(days=2),
        ),
        EventoBuonaCaccia(),
        capo.utente,
    )
    url = f"/api/v1/eventi/{evento.pk}"
    assert _client(capo).get(url).json()["puo_stampare_quote"] is False
    assert _client(capo).get(f"{url}/quote.pdf").status_code == 404
    iscrivi(
        evento,
        ragazza,
        capo.utente,
        iscritto_il=OGGI,
        stato=StatoIscrizione.AMMESSO,
        importo=Decimal("30"),
        scadenza_quota=OGGI + timedelta(days=9),
    )
    evento = Evento.objects.get(pk=evento.pk)
    assert _righe(evento) == {_nome(ragazza): [([], "Non pagato")]}
    assert _client(capo).get(url).json()["puo_stampare_quote"] is True
    assert _client(capo).get(f"{url}/quote.pdf").status_code == 200


def test_chi_lo_scarica(capo, capogruppo, gruppo, coca, ragazza, csq, genitore, estraneo, uscita):
    tesoriere = crea_capo("Gino", "Tesoriere", "gino-riepilogo@example.invalid")
    Incarico.objects.create(
        persona=tesoriere,
        ruolo=RuoloIncarico.TESORIERE_GRUPPO,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    altro_capo = crea_capo("Ivo", "Capo", "ivo-riepilogo@example.invalid")
    url = f"/api/v1/eventi/{uscita.pk}/quote.pdf"
    assert _client(capo).get(url).status_code == 404  # no fee yet
    _fissa(capo, uscita, "", provvisoria=True)
    assert _client(capo).get(url).status_code == 404  # not to be paid yet
    _fissa(capo, uscita, "")
    for chi in (capo, capogruppo, tesoriere):
        assert policy.puo_stampare_quote_evento(chi.utente, uscita)
        risposta = _client(chi).get(url)
        assert risposta.status_code == 200 and risposta.content.startswith(b"%PDF")
        assert risposta["Content-Type"] == "application/pdf"
    for chi in (altro_capo, ragazza, csq, genitore, estraneo):
        assert not policy.puo_stampare_quote_evento(chi.utente, uscita)
        assert _client(chi).get(url).status_code in (403, 404)
        dettaglio = _client(chi).get(f"/api/v1/eventi/{uscita.pk}")
        if dettaglio.status_code == 200:
            assert dettaglio.json()["puo_stampare_quote"] is False
    # A capo waiting for BuonaStrada sees nobody's fees.
    Persona.objects.filter(pk=capo.pk).update(codice_socio="9000000001")
    in_attesa = Persona.objects.get(pk=capo.pk).utente
    assert policy.e_capo_in_attesa(in_attesa)
    assert not policy.puo_stampare_quote_evento(in_attesa, uscita)


def test_mai_per_le_riunioni(capogruppo, uscita):
    uscita.tipo = TipoEvento.RIUNIONE
    assert not policy.puo_stampare_quote_evento(capogruppo.utente, uscita)


def test_i_file_hanno_il_titolo_dell_evento(capo, ragazza, uscita):
    """DEC-552: not the event's number; a meeting has its day too."""

    def nome(cosa):
        risposta = _client(capo).get(f"/api/v1/eventi/{uscita.pk}/{cosa}.pdf")
        assert risposta.status_code == 200, risposta.content
        return risposta["Content-Disposition"]

    _fissa(capo, uscita, "")
    Evento.objects.filter(pk=uscita.pk).update(titolo="Campo Invernale: è già qui!")
    assert nome("quote") == 'attachment; filename="quote-campo-invernale-e-gia-qui.pdf"'
    assert (
        nome("foglio-presenze") == 'attachment; filename="presenze-campo-invernale-e-gia-qui.pdf"'
    )
    Evento.objects.filter(pk=uscita.pk).update(titolo="🔥")
    assert nome("quote") == f'attachment; filename="quote-{uscita.pk}.pdf"'
    Evento.objects.filter(pk=uscita.pk).update(titolo="Riunione", tipo=TipoEvento.RIUNIONE)
    giorno = timezone.localdate(uscita.inizio).isoformat()
    assert nome("foglio-presenze") == f'attachment; filename="presenze-riunione-{giorno}.pdf"'
