"""What is done once is done once, also when it is asked twice at the same moment."""

import uuid
from datetime import date
from decimal import Decimal

import pytest
from django.db.models import Sum
from django.test import Client

from apps.banca import servizi as banca_servizi
from apps.banca.models import RigaBanca
from apps.buonacaccia import servizi as buonacaccia
from apps.buonacaccia.models import IscrizioneBuonaCaccia
from apps.cassa import servizi as cassa
from apps.cassa.models import Cassa, Movimento, SpesaAnticipata, TipoMovimento
from apps.core import blocchi
from apps.quote.models import MetodoPagamento, Pagamento, Quota, Restituzione
from apps.scoutshop import servizi as shop
from apps.scoutshop.models import ArticoloShop, OrdineShop, RichiestaShop
from tests import (
    test_banca,
    test_buonacaccia,
    test_cassa,
    test_cassa_comune,
    test_crediti,
    test_scoutshop,
)
from tests.concorrenza import SOLO_POSTGRESQL, incontro, insieme

pytestmark = SOLO_POSTGRESQL
banca, contanti = test_cassa.banca, test_cassa.contanti
gemello, contanti_gemello = test_cassa_comune.gemello, test_cassa_comune.contanti_gemello
censimento = test_banca.censimento
accesa, promessa = test_scoutshop.accesa, test_scoutshop.promessa
piccole_orme = test_buonacaccia.piccole_orme
OGGI = date.today()


def _post(chi, url, dati=None, metodo="post", **altro):
    client = Client(raise_request_exception=False)
    client.force_login(chi.utente)
    return lambda: getattr(client, metodo)(
        f"/api/v1{url}", dati or {}, content_type="application/json", **altro
    )


def _due_volte(chi, url, dati=None, **altro):
    """The outcomes, and what the refused one was told."""
    risposte = insieme(*[_post(chi, url, dati, **altro) for _ in range(2)])
    risposte.sort(key=lambda r: r.status_code)
    return [r.status_code for r in risposte], risposte[-1].json().get("detail", "")


@pytest.fixture
def pagamento(ragazza, genitore, banca):
    return test_crediti._paga(test_crediti._quota(ragazza, "40"))


@pytest.fixture
def spesa(capo, reparto):
    return SpesaAnticipata.objects.create(
        capo=capo, data=OGGI, importo=Decimal("30"), descrizione="Colla", unita=reparto
    )


def _restituzione(pagamento):
    return {
        "quota_id": pagamento.righe.get().quota_id,
        "importo": "40",
        "data": str(OGGI),
        "motivo": "Assente",
    }


def test_restituzione(pagamento, capogruppo, banca, monkeypatch):
    incontro(monkeypatch, cassa, "registra_restituzione")
    stati, motivo = _due_volte(
        capogruppo, f"/pagamenti/{pagamento.pk}/restituzioni", _restituzione(pagamento)
    )
    assert stati == [201, 400] and "già stato restituito" in motivo
    assert Restituzione.objects.aggregate(t=Sum("importo"))["t"] == 40
    assert banca.saldo() == 1000


def test_annullo_di_un_pagamento(pagamento, capogruppo, banca, monkeypatch):
    incontro(monkeypatch, Pagamento, "save")
    stati, motivo = _due_volte(
        capogruppo, f"/pagamenti/{pagamento.pk}/annulla", {"motivo": "Errore"}
    )
    assert stati == [200, 400] and "già annullato" in motivo
    assert banca.saldo() == 1000


def test_annullo_e_restituzione(pagamento, capogruppo, banca):
    insieme(
        _post(capogruppo, f"/pagamenti/{pagamento.pk}/restituzioni", _restituzione(pagamento)),
        _post(capogruppo, f"/pagamenti/{pagamento.pk}/annulla", {"motivo": "Errore"}),
    )
    assert banca.saldo() == 1000


def test_rimborso_di_una_spesa(spesa, contanti, capo, monkeypatch):
    incontro(monkeypatch, cassa, "voce_rimborsi")
    stati, motivo = _due_volte(
        capo, f"/spese-anticipate/{spesa.pk}/rimborsa", {"cassa_id": contanti.pk}
    )
    assert stati == [200, 400] and "già stata rimborsata" in motivo
    assert Movimento.objects.count() == 1


def test_spesa_rimborsata_o_respinta(spesa, contanti, capo):
    url = f"/spese-anticipate/{spesa.pk}"
    risposte = insieme(
        _post(capo, f"{url}/rimborsa", {"cassa_id": contanti.pk}),
        _post(capo, f"{url}/respingi", {"motivo": "No"}),
    )
    assert sorted(r.status_code for r in risposte) == [200, 400]
    spesa.refresh_from_db()
    assert bool(spesa.rimborso_id) == Movimento.objects.exists() != bool(spesa.respinta_il)


def test_storno(contanti, capo, monkeypatch):
    movimento = test_cassa._uscita(contanti)
    incontro(monkeypatch, cassa, "controlla_anno_aperto")
    stati, motivo = _due_volte(capo, f"/movimenti/{movimento.pk}/storno", {"motivo": "Errore"})
    assert stati == [200, 400] and "già stornato" in motivo
    assert contanti.saldo() == 50


def test_verifica_di_cassa(contanti, capo, monkeypatch):
    incontro(monkeypatch, cassa, "registra")
    _due_volte(
        capo,
        f"/casse/{contanti.pk}/verifiche",
        {"data": str(OGGI), "saldo_contato": "45", "motivo": "Mancano"},
    )
    assert contanti.saldo() == 45 and Movimento.objects.count() == 1


def test_stessa_chiave(contanti, capo, monkeypatch):
    incontro(monkeypatch, cassa, "registra")
    dati = {
        "cassa_id": contanti.pk,
        "tipo": "USCITA",
        "data": str(test_cassa.GENNAIO),
        "importo": "12",
        "descrizione": "Cancelleria",
        "voce_id": test_cassa.SPESA,
    }
    stati, _ = _due_volte(capo, "/movimenti", dati, headers={"Idempotency-Key": str(uuid.uuid4())})
    assert stati in ([201, 429], [201, 201]) and Movimento.objects.count() == 1


def test_pagamenti_riportati_in_prima_nota(ragazza, genitore, capogruppo, gruppo, monkeypatch):
    test_crediti._paga(test_crediti._quota(ragazza, "40"), metodo=MetodoPagamento.BONIFICO)
    conto = Cassa.objects.create(
        nome="Conto", tipo="BANCA", data_saldo_iniziale=test_cassa.INIZIO_ANNO
    )
    incontro(monkeypatch, cassa, "registra")
    assert _due_volte(capogruppo, "/pagamenti-fuori-prima-nota")[0] == [200, 200]
    assert conto.saldo() == 40


def test_casse_unite(capo, reparto, contanti, contanti_gemello, monkeypatch):
    incontro(monkeypatch, cassa, "registra")
    stati, motivo = _due_volte(capo, f"/unita/{reparto.pk}/casse-unite")
    assert stati == [200, 400] and "già unite" in motivo
    assert contanti.saldo() == 80 and contanti_gemello.saldo() == 0


def _riga_banca(conto, chi, movimento) -> RigaBanca:
    banca_servizi.carica(conto, test_banca._estratto(movimento), chi.utente)
    return RigaBanca.objects.get()


def test_riga_della_banca(banca, censimento, capogruppo, monkeypatch):
    """A fee of 80 paid by halves: one transfer pays one half."""
    Quota.objects.filter(pk=censimento.pk).update(importo=Decimal("80"))
    riga = _riga_banca(banca, capogruppo, test_banca.BONIFICO)
    incontro(monkeypatch, banca_servizi, "registra_pagamento")
    stati, motivo = _due_volte(
        capogruppo,
        f"/banca/righe/{riga.pk}/conferma",
        {"azione": "quote", "quote": [{"quota_id": censimento.pk, "importo": "40"}]},
    )
    assert stati == [200, 400] and "già in prima nota" in motivo
    assert Pagamento.objects.count() == 1 and banca.saldo() == 1040


@pytest.fixture
def richiesta(accesa, promessa, genitore, ragazza, capo) -> RichiestaShop:
    dati = {"persona_id": ragazza.pk, "articolo_id": promessa.pk, "quantita": 1}
    assert _post(genitore, "/scoutshop/richieste", dati)().status_code == 201
    return RichiestaShop.objects.get()


@pytest.mark.parametrize("con_articolo", [True, False])
def test_richiesta_annullata_mentre_si_conferma(richiesta, genitore, capo, con_articolo):
    if not con_articolo:  # no longer in the catalog
        ArticoloShop.objects.all().delete()
    url = f"/scoutshop/richieste/{richiesta.pk}"
    risposte = insieme(
        _post(genitore, url, metodo="delete"),
        _post(capo, f"{url}/conferma", {"quando_pagare": "SUBITO", "scadenza": "2027-01-31"}),
    )
    assert sorted(r.status_code for r in risposte) == [200, 400]
    richiesta.refresh_from_db()
    assert any(q.residuo > 0 for q in Quota.objects.all()) == (richiesta.stato == "CONFERMATA")


def test_annullata_e_segnata_mancante(richiesta, capo, monkeypatch):
    RichiestaShop.objects.update(stato="CONFERMATA")
    incontro(monkeypatch, RichiestaShop, "save")
    url = f"/scoutshop/richieste/{richiesta.pk}"
    risposte = insieme(
        _post(capo, f"{url}/annulla", {"motivo": "Doppia"}), _post(capo, f"{url}/mancante")
    )
    richiesta.refresh_from_db()
    if richiesta.stato == "ANNULLATA":
        assert richiesta.motivo_annullamento == "Doppia"
    assert risposte[0].status_code == 200 and richiesta.stato == "ANNULLATA"


def test_prezzi_di_una_quota_condivisa(accesa, promessa, genitore, ragazza, capo, monkeypatch):
    """Two requests in one fee, of different items: the fee follows both changes."""
    altro = ArticoloShop.objects.create(categoria=promessa.categoria, nome="Altro", prezzo="5")
    for articolo in (promessa, altro):
        dati = {"persona_id": ragazza.pk, "articolo_id": articolo.pk, "quantita": 1}
        assert _post(genitore, "/scoutshop/richieste", dati)().status_code == 201
    richieste = list(RichiestaShop.objects.order_by("pk"))
    shop.conferma_molte(richieste, utente=capo.utente, quando_pagare="SUBITO", scadenza=OGGI)
    incontro(monkeypatch, shop, "_ricalcola_quota")
    dati = {"prezzo": "7", "motivo": "Listino nuovo"}
    risposte = insieme(
        *[_post(capo, f"/scoutshop/richieste/{r.pk}/prezzo", dati) for r in richieste]
    )
    assert [r.status_code for r in risposte] == [200, 200]
    assert Quota.objects.get().importo == 14


def test_rimborso_dello_scoutshop(richiesta, banca, capogruppo, monkeypatch):
    ordine = OrdineShop.objects.create(data=OGGI, importo=10, creato_da=capogruppo.utente)
    RichiestaShop.objects.update(stato="CONFERMATA", ordine_mancante=ordine)
    incontro(monkeypatch, cassa, "registra")
    stati, motivo = _due_volte(
        capogruppo,
        f"/scoutshop/ordini/{ordine.pk}/rimborso",
        {"importo": "5", "data": str(OGGI), "cassa_id": banca.pk},
    )
    assert stati[1] == 400 and "già registrato" in motivo
    assert banca.saldo() == 1005


def test_cancellato_nel_frattempo(contanti, capo):
    movimento = test_cassa._uscita(contanti)
    Movimento.objects.all().delete()
    with pytest.raises(blocchi.ValidationError, match="cancellato"):
        cassa.storna(movimento, capo.utente, "Errore")
    assert not Movimento.objects.filter(tipo=TipoMovimento.USCITA).exists()


# --- BuonaCaccia -----------------------------------------------------------------------------


def test_un_pagamento_su_buonacaccia_e_una_sola_uscita(
    capo, ragazza, contanti, piccole_orme, monkeypatch
):
    iscrizione = test_buonacaccia._iscrivi(capo, piccole_orme, ragazza)
    buonacaccia.imposta_quota(iscrizione, Decimal("30"), OGGI, capo.utente)
    incontro(monkeypatch, cassa, "uscita_automatica")
    esiti = insieme(
        *[
            lambda: buonacaccia.segna_passi(
                IscrizioneBuonaCaccia.objects.get(pk=iscrizione.pk),
                capo.utente,
                contanti,
                pagata_il=OGGI,
            )
            for _ in range(2)
        ]
    )
    assert esiti == [None, None]
    assert Movimento.objects.filter(tipo=TipoMovimento.USCITA).count() == 1
