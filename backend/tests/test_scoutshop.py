"""ScoutShop orders (DEC-483…DEC-489): the catalog from the site, the families' requests, the
staff's confirmations, orders and deliveries, the fees and the cash book."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.test import Client

from apps.cassa.catalogo import ACQUISTI_SCOUTSHOP, RIMBORSO_SCOUTSHOP
from apps.cassa.models import Cassa, Movimento, TipoCassa, TipoMovimento
from apps.impostazioni import funzioni
from apps.quote import servizi as quote
from apps.quote.models import MetodoPagamento
from apps.scoutshop import servizi, sito
from apps.scoutshop.models import (
    AggiornamentoCatalogo,
    ArticoloShop,
    CategoriaShop,
    RichiestaShop,
    StatoRichiesta,
)
from tests.conftest import INIZIO_ANNO

pytestmark = pytest.mark.django_db
OGGI = date.today()


@pytest.fixture(autouse=True)
def accesa(db):
    funzioni.imposta(funzioni.SCOUTSHOP, True)


@pytest.fixture
def camicia(db):
    return ArticoloShop.objects.create(
        codice_sito=10548,
        categoria=CategoriaShop.UNIFORME,
        nome="Camicia uniforme",
        link="https://www.scoutshopcampania.it/prodotto/camicia/",
        taglie=[
            {"id": 1, "taglia": "XS", "prezzo": "25.90", "disponibile": True},
            {"id": 2, "taglia": "S", "prezzo": "26.90", "disponibile": True},
        ],
    )


@pytest.fixture
def banca(gruppo):
    return Cassa.objects.create(nome="Conto", tipo=TipoCassa.BANCA, data_saldo_iniziale=INIZIO_ANNO)


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _json(chi, metodo, url, dati=None):
    return getattr(_client(chi), metodo)(url, dati or {}, content_type="application/json")


def _chiedi(chi, persona, articolo, taglia="XS", quantita=1):
    return _json(
        chi,
        "post",
        "/api/v1/scoutshop/richieste",
        {
            "persona_id": persona.pk,
            "articolo_id": articolo.pk,
            "taglia": taglia,
            "quantita": quantita,
        },
    )


# --- The catalog from the site (DEC-484) -------------------------------------------------------


class _Risposta:
    def __init__(self, dati, pagine=1):
        self._dati, self.headers = dati, {"X-WP-TotalPages": str(pagine)}

    def json(self):
        return self._dati


def _get_finto(url, **parametri):
    if url.endswith("/24126"):
        return _Risposta(
            {
                "variation": "Taglia: 35/38",
                "prices": {"price": "910", "currency_minor_unit": 2},
                "is_in_stock": True,
            }
        )
    if parametri.get("category") == 340:
        return _Risposta(
            [
                {
                    "id": 24114,
                    "name": "Calze &#8211; Scout Tech",
                    "permalink": "https://www.scoutshopcampania.it/prodotto/calze/",
                    "is_in_stock": True,
                    "prices": {"price": "910", "currency_minor_unit": 2},
                    "variations": [{"id": 24126}],
                }
            ]
        )
    return _Risposta(
        [
            {
                "id": 500,
                "name": "Distintivo di Promessa",
                "permalink": "https://www.scoutshopcampania.it/prodotto/promessa/",
                "is_in_stock": False,
                "prices": {"price": "150", "currency_minor_unit": 2},
                "variations": [],
            }
        ]
    )


def test_lettura_anteprima_e_applica(monkeypatch, camicia, capo, ragazza):
    monkeypatch.setattr(sito, "SINCRONO", True)
    monkeypatch.setattr(sito, "_get", _get_finto)
    assert ragazza  # a member, to exercise the pages
    risposta = _json(capo, "post", "/api/v1/scoutshop/aggiornamento")
    assert risposta.status_code == 202, risposta.content
    dati = _json(capo, "get", "/api/v1/scoutshop/aggiornamento").json()
    assert dati["finito"] and not dati["errore"]
    assert not dati["primo"]  # the shirt was already loaded from the site
    assert {n["nome"] for n in dati["nuovi"]} == {"Calze – Scout Tech", "Distintivo di Promessa"}
    assert dati["tolti"] == ["Camicia uniforme"]
    risposta = _json(capo, "post", f"/api/v1/scoutshop/aggiornamento/{dati['id']}/applica")
    assert risposta.status_code == 200
    calze = ArticoloShop.objects.get(codice_sito=24114)
    assert calze.taglie == [{"id": 24126, "taglia": "35/38", "prezzo": "9.10", "disponibile": True}]
    assert ArticoloShop.objects.get(codice_sito=500).prezzo == Decimal("1.50")
    camicia.refresh_from_db()
    assert not camicia.attivo  # gone from the site, kept for the requests


def test_il_sito_che_non_risponde_lascia_il_catalogo(monkeypatch, camicia, capo):
    import requests

    def rotto():
        raise requests.ConnectionError

    monkeypatch.setattr(sito, "SINCRONO", True)
    monkeypatch.setattr(sito, "leggi", rotto)
    _json(capo, "post", "/api/v1/scoutshop/aggiornamento")
    assert AggiornamentoCatalogo.objects.get().errore
    camicia.refresh_from_db()
    assert camicia.attivo


# --- Who asks and who sees (DEC-485) -----------------------------------------------------------


def test_chi_chiede(camicia, genitore, ragazza, capo, estraneo, django_capture_on_commit_callbacks):
    assert _chiedi(ragazza, ragazza, camicia).status_code == 403  # a minor never
    assert _chiedi(estraneo, ragazza, camicia).status_code == 403
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _chiedi(genitore, ragazza, camicia, "S", 2)
    assert risposta.status_code == 201, risposta.content
    assert risposta.json()["totale"] == "53.80" and risposta.json()["puo_annullare"]
    assert [m.to for m in mail.outbox if "nuova richiesta" in m.subject] == [[capo.utente.email]]
    mie = _json(genitore, "get", "/api/v1/scoutshop/mie").json()
    assert [r["nome_articolo"] for r in mie["richieste"]] == ["Camicia uniforme"]
    assert [p["id"] for p in mie["per_chi"]] == [ragazza.pk]
    # The capo is an adult member: asks for themself; the staff writes for a family.
    assert _chiedi(capo, capo, camicia).status_code == 201
    staff = _chiedi(capo, ragazza, camicia)
    assert staff.status_code == 201
    assert RichiestaShop.objects.get(pk=staff.json()["id"]).dallo_staff


def test_spenta_non_esiste(camicia, genitore, ragazza):
    funzioni.imposta(funzioni.SCOUTSHOP, False)
    assert _json(genitore, "get", "/api/v1/scoutshop/mie").status_code == 404


def test_la_famiglia_annulla_solo_prima_della_conferma(camicia, genitore, ragazza, capo):
    prima = _chiedi(genitore, ragazza, camicia).json()["id"]
    assert _json(genitore, "delete", f"/api/v1/scoutshop/richieste/{prima}").status_code == 200
    dopo = _chiedi(genitore, ragazza, camicia).json()["id"]
    _json(
        capo, "post", f"/api/v1/scoutshop/richieste/{dopo}/conferma", {"quando_pagare": "CONSEGNA"}
    )
    risposta = _json(genitore, "delete", f"/api/v1/scoutshop/richieste/{dopo}")
    assert risposta.status_code == 400


# --- The whole flow (DEC-486, DEC-488) ---------------------------------------------------------


def test_conferma_quota_ordine_consegna(
    camicia, banca, genitore, ragazza, capo, django_capture_on_commit_callbacks
):
    rid = _chiedi(genitore, ragazza, camicia).json()["id"]
    scadenza = OGGI + timedelta(days=15)
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _json(
            capo,
            "post",
            f"/api/v1/scoutshop/richieste/{rid}/conferma",
            {"quando_pagare": "SUBITO", "scadenza": str(scadenza), "prezzo": "24.00"},
        )
    assert risposta.status_code == 200, risposta.content
    assert risposta.json()["da_pagare"] == "24.00"
    richiesta = RichiestaShop.objects.get(pk=rid)
    assert richiesta.quota.tipo.categoria == "SCOUTSHOP" and richiesta.quota.scadenza == scadenza
    assert [m for m in mail.outbox if m.subject.endswith("richiesta confermata")]
    # The family pays: an income A.3 "Rimborso ordini ScoutShop".
    quote.registra_pagamento(
        data=OGGI,
        metodo=MetodoPagamento.BONIFICO,
        versato_da="Mario Genitore",
        righe=[quote.Riga(richiesta.quota, Decimal("24"))],
        utente=capo.utente,
    )
    assert Movimento.objects.get(tipo=TipoMovimento.ENTRATA).voce_id == RIMBORSO_SCOUTSHOP
    casse = _json(capo, "get", f"/api/v1/scoutshop/casse?unita_id={richiesta.unita_id}").json()
    assert banca.pk in [c["id"] for c in casse]
    risposta = _json(
        capo,
        "post",
        "/api/v1/scoutshop/ordini",
        {"richieste": [rid], "data": str(OGGI), "importo": "27.50", "cassa_id": banca.pk},
    )
    assert risposta.status_code == 201, risposta.content
    uscita = Movimento.objects.get(tipo=TipoMovimento.USCITA)
    assert (uscita.importo, uscita.voce_id) == (Decimal("27.50"), ACQUISTI_SCOUTSHOP)
    # Ordered: neither the family nor the staff cancel it any more.
    risposta = _json(capo, "post", f"/api/v1/scoutshop/richieste/{rid}/annulla", {"motivo": "x"})
    assert risposta.status_code == 400
    with django_capture_on_commit_callbacks(execute=True):
        assert _json(capo, "post", f"/api/v1/scoutshop/richieste/{rid}/pronta").status_code == 200
    assert [m for m in mail.outbox if m.subject.endswith("pronto per il ritiro")]
    assert _json(capo, "post", f"/api/v1/scoutshop/richieste/{rid}/consegnata").status_code == 200
    assert RichiestaShop.objects.get(pk=rid).stato == StatoRichiesta.CONSEGNATA


def test_pagata_alla_consegna(camicia, genitore, ragazza, capo, banca):
    rid = _chiedi(genitore, ragazza, camicia).json()["id"]
    _json(
        capo, "post", f"/api/v1/scoutshop/richieste/{rid}/conferma", {"quando_pagare": "CONSEGNA"}
    )
    richiesta = RichiestaShop.objects.get(pk=rid)
    assert richiesta.quota is None
    servizi.ordina(
        [richiesta],
        unita=richiesta.unita,
        data=OGGI,
        importo=Decimal("25.90"),
        cassa=banca,
        utente=None,
    )
    servizi.consegna(richiesta)
    assert richiesta.quota.scadenza == OGGI and richiesta.quota.residuo == Decimal("25.90")


def test_annullata_dallo_staff_toglie_la_quota(camicia, genitore, ragazza, capo, estraneo):
    rid = _chiedi(genitore, ragazza, camicia).json()["id"]
    _json(
        capo,
        "post",
        f"/api/v1/scoutshop/richieste/{rid}/conferma",
        {"quando_pagare": "SUBITO", "scadenza": str(OGGI + timedelta(days=5))},
    )
    # An unrelated person does not even see it.
    risposta = _json(
        estraneo, "post", f"/api/v1/scoutshop/richieste/{rid}/annulla", {"motivo": "x"}
    )
    assert risposta.status_code in (403, 404)
    risposta = _json(
        capo, "post", f"/api/v1/scoutshop/richieste/{rid}/annulla", {"motivo": "Esaurita"}
    )
    assert risposta.status_code == 200
    assert RichiestaShop.objects.get(pk=rid).quota.annullata_il is not None


def test_prezzo_cambiato_corregge_la_quota(camicia, genitore, ragazza, capo):
    rid = _chiedi(genitore, ragazza, camicia).json()["id"]
    _json(
        capo,
        "post",
        f"/api/v1/scoutshop/richieste/{rid}/conferma",
        {"quando_pagare": "SUBITO", "scadenza": str(OGGI + timedelta(days=5))},
    )
    risposta = _json(
        capo,
        "post",
        f"/api/v1/scoutshop/richieste/{rid}/prezzo",
        {"prezzo": "28", "motivo": "Listino"},
    )
    assert risposta.status_code == 200, risposta.content
    assert RichiestaShop.objects.get(pk=rid).quota.importo == Decimal("28.00")


def test_promemoria_allo_staff(camicia, genitore, ragazza, capo):
    rid = _chiedi(genitore, ragazza, camicia).json()["id"]
    RichiestaShop.objects.filter(pk=rid).update(
        creato_il=RichiestaShop.objects.get(pk=rid).creato_il - timedelta(days=8)
    )
    mail.outbox.clear()
    assert servizi.promemoria() == 1
    assert servizi.promemoria() == 0  # once
    assert [m.to for m in mail.outbox] == [[capo.utente.email]]


def test_lettura_interrotta_si_chiude_e_si_riprova(monkeypatch, capo):
    """A reading cut by a restart of the server does not block the button for ever."""
    from django.utils import timezone

    vecchia = AggiornamentoCatalogo.objects.create()
    AggiornamentoCatalogo.objects.filter(pk=vecchia.pk).update(
        avviato_il=timezone.now() - timedelta(minutes=31)
    )
    dati = _json(capo, "get", "/api/v1/scoutshop/aggiornamento").json()
    assert dati["finito"] and "interrotta" in dati["errore"]
    monkeypatch.setattr(sito, "SINCRONO", True)
    monkeypatch.setattr(sito, "_get", _get_finto)
    risposta = _json(capo, "post", "/api/v1/scoutshop/aggiornamento")
    assert risposta.json()["id"] != vecchia.pk and risposta.json()["finito"]


def test_errore_imprevisto_chiude_la_lettura(monkeypatch, capo):
    def rotto():
        raise RuntimeError

    monkeypatch.setattr(sito, "SINCRONO", True)
    monkeypatch.setattr(sito, "leggi", rotto)
    _json(capo, "post", "/api/v1/scoutshop/aggiornamento")
    assert "interrotta" in AggiornamentoCatalogo.objects.get().errore


def test_primo_caricamento(monkeypatch, capo):
    """With an empty catalog the preview says it is the first reading (DEC-496)."""
    monkeypatch.setattr(sito, "SINCRONO", True)
    monkeypatch.setattr(sito, "_get", _get_finto)
    _json(capo, "post", "/api/v1/scoutshop/aggiornamento")
    dati = _json(capo, "get", "/api/v1/scoutshop/aggiornamento").json()
    assert dati["primo"]
    calze = next(n for n in dati["nuovi"] if n["categoria"] == "UNIFORME")
    assert calze["taglie"][0]["taglia"] == "35/38"


# --- The shop with its cart (DEC-496) ----------------------------------------------------------


@pytest.mark.parametrize(
    ("nome", "branca"),
    [
        ("Specialità L/C Cuoco", "LC"),
        ("Specialità e/g fotografo", "EG"),
        ("Distintivo brevetto di competenza EG Maestro dei nodi", "EG"),
        ("Distintivo di sestiglia Rossi lupetti", "LC"),
        ("Barretta Capo Squadriglia", "EG"),
        ("Distintivo di progressione personale prima tappa", "EG"),
        ("Barretta Capo Clan/Fuoco", "RS"),
        ("Bandiera Italia", None),
        ("Promessa Scout ricamata", None),
        ("Camicia Junior Uniforme Scout Agesci", None),
    ],
)
def test_branca_dal_nome(nome, branca):
    from apps.scoutshop.branche import branca_articolo

    assert branca_articolo(nome) == branca


def test_catalogo_senza_le_branche_che_il_gruppo_non_ha(camicia, genitore, ragazza, capo):
    """The group has a reparto and no branco: the L/C items are not offered."""
    for nome in ("Specialità L/C Cuoco", "Specialità E/G Cuoco"):
        ArticoloShop.objects.create(categoria=CategoriaShop.DISTINTIVI, nome=nome, prezzo="1.60")
    nomi = {a["nome"] for a in _json(genitore, "get", "/api/v1/scoutshop/catalogo").json()}
    assert nomi == {"Camicia uniforme", "Specialità E/G Cuoco"}
    tutti = _json(capo, "get", "/api/v1/scoutshop/catalogo?tutti=true").json()
    assert {a["nome"]: a["branca"] for a in tutti}["Specialità L/C Cuoco"] == "LC"
    mie = _json(genitore, "get", "/api/v1/scoutshop/mie").json()
    assert mie["per_chi"] == [{"id": ragazza.pk, "nome": "Giulia Esploratrice", "branca": "EG"}]


def _carrello(chi, righe):
    return _json(chi, "post", "/api/v1/scoutshop/carrello", {"righe": righe})


def test_carrello(camicia, genitore, ragazza, capo, estraneo, django_capture_on_commit_callbacks):
    promessa = ArticoloShop.objects.create(
        categoria=CategoriaShop.DISTINTIVI, nome="Promessa Scout ricamata", prezzo="2.50"
    )
    righe = [
        {"persona_id": ragazza.pk, "articolo_id": camicia.pk, "taglia": "S", "quantita": 1},
        {"persona_id": ragazza.pk, "articolo_id": promessa.pk, "quantita": 2, "note": "Persa"},
    ]
    assert _carrello(ragazza, righe).status_code == 403  # a minor never
    assert _carrello(estraneo, righe).status_code == 403
    # All or none: a wrong size refuses the whole cart.
    sbagliata = [{**righe[0], "taglia": "XXL"}, righe[1]]
    assert _carrello(genitore, sbagliata).status_code == 400
    assert not RichiestaShop.objects.exists()
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _carrello(genitore, righe)
    assert risposta.status_code == 201, risposta.content
    assert [r["totale"] for r in risposta.json()] == ["26.90", "5.00"]
    assert RichiestaShop.objects.count() == 2
    # One message to the staff for the member, with both items and the total.
    [messaggio] = [m for m in mail.outbox if "nuova richiesta" in m.subject]
    assert messaggio.to == [capo.utente.email]
    assert "Camicia uniforme S" in messaggio.body and "31,90" in messaggio.body
    assert "/scoutshop/gestione" in messaggio.body
