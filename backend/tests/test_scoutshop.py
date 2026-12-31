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
from apps.scoutshop import deposito, servizi, sito
from apps.scoutshop.models import (
    AggiornamentoCatalogo,
    ArticoloShop,
    CategoriaShop,
    CategoriaSitoShop,
    NovitaVistaShop,
    RichiestaShop,
    SogliaScorta,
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


# --- Several confirmed at once, one fee per person (DEC-534) ----------------------------------


@pytest.fixture
def fratello(reparto, genitore):
    from apps.anagrafica.models import Appartenenza, RelazioneTutela, RuoloAppartenenza
    from tests.conftest import crea_persona, nato_anni_fa

    persona = crea_persona("Marco", "Esploratore", data_nascita=nato_anni_fa(13))
    Appartenenza.objects.create(
        persona=persona, unita=reparto, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    RelazioneTutela.objects.create(tutore=genitore, minore=persona, tipo="GENITORE")
    return persona


def _conferma_molte(chi, richieste, quando="SUBITO", prezzi=None):
    prezzi = prezzi or {}
    corpo = {
        "richieste": [{"id": r, "prezzo": prezzi.get(r)} for r in richieste],
        "quando_pagare": quando,
    }
    if quando == "SUBITO":
        corpo["scadenza"] = str(OGGI + timedelta(days=10))
    return _json(chi, "post", "/api/v1/scoutshop/conferme", corpo)


def test_conferma_molte_una_quota_per_persona_una_email(
    camicia, genitore, ragazza, fratello, capo, estraneo, django_capture_on_commit_callbacks
):
    xs = _chiedi(genitore, ragazza, camicia).json()["id"]
    s = _chiedi(genitore, ragazza, camicia, "S").json()["id"]
    suo = _chiedi(genitore, fratello, camicia).json()["id"]
    assert _conferma_molte(estraneo, [xs, s, suo]).status_code == 404
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _conferma_molte(capo, [xs, s, suo], prezzi={s: "20.00"})
    assert risposta.status_code == 200, risposta.content
    assert [r["articoli_nella_quota"] for r in risposta.json()] == [2, 2, 1]
    assert [r["da_pagare"] for r in risposta.json()] == ["45.90", "45.90", "25.90"]
    di_lei = RichiestaShop.objects.get(pk=xs).quota
    assert RichiestaShop.objects.get(pk=s).quota == di_lei
    assert (di_lei.persona, di_lei.importo) == (ragazza, Decimal("45.90"))
    assert di_lei.tipo.nome == servizi.NOME_QUOTA
    del_fratello = RichiestaShop.objects.get(pk=suo).quota
    assert del_fratello.persona == fratello and del_fratello.importo == Decimal("25.90")
    confermate = [m for m in mail.outbox if m.subject.endswith("richiesta confermata")]
    assert [m.to for m in confermate] == [[genitore.utente.email]]
    testo = confermate[0].body
    assert "Giulia Esploratrice e Marco Esploratore" in testo and "71,80" in testo


def test_conferma_molte_tutto_o_niente(camicia, genitore, ragazza, capo):
    prima = _chiedi(genitore, ragazza, camicia).json()["id"]
    dopo = _chiedi(genitore, ragazza, camicia, "S").json()["id"]
    assert _conferma_molte(capo, [prima], quando="CONSEGNA").status_code == 200
    risposta = _conferma_molte(capo, [prima, dopo])
    assert risposta.status_code == 400
    assert RichiestaShop.objects.get(pk=dopo).stato == StatoRichiesta.INVIATA
    assert _conferma_molte(capo, []).status_code == 400


def _paga(quota, importo, capo):
    quote.registra_pagamento(
        data=OGGI,
        metodo=MetodoPagamento.BONIFICO,
        versato_da="Mario Genitore",
        righe=[quote.Riga(quota, Decimal(importo))],
        utente=capo.utente,
    )


def test_la_quota_comune_si_ricalcola(camicia, genitore, ragazza, capo):
    xs = _chiedi(genitore, ragazza, camicia).json()["id"]
    s = _chiedi(genitore, ragazza, camicia, "S").json()["id"]
    _conferma_molte(capo, [xs, s])
    quota = RichiestaShop.objects.get(pk=xs).quota
    _paga(quota, "20", capo)
    # A new price: the fee follows.
    risposta = _json(
        capo, "post", f"/api/v1/scoutshop/richieste/{s}/prezzo", {"prezzo": "24", "motivo": "x"}
    )
    assert risposta.status_code == 200, risposta.content
    quota.refresh_from_db()
    assert quota.importo == Decimal("49.90")
    # One cancelled: down by its part, still more than what was paid.
    url = f"/api/v1/scoutshop/richieste/{xs}/annulla"
    assert _json(capo, "post", url, {"motivo": "Esaurita"}).status_code == 200
    quota.refresh_from_db()
    assert quota.importo == Decimal("24.00") and quota.annullata_il is None
    # Below what was paid: the refund from the receipt comes first.
    risposta = _json(
        capo, "post", f"/api/v1/scoutshop/richieste/{s}/prezzo", {"prezzo": "15", "motivo": "x"}
    )
    assert risposta.status_code == 400
    risposta = _json(capo, "post", f"/api/v1/scoutshop/richieste/{s}/annulla", {"motivo": "x"})
    assert risposta.status_code == 400
    assert RichiestaShop.objects.get(pk=s).stato == StatoRichiesta.CONFERMATA
    annullata = _json(genitore, "get", "/api/v1/scoutshop/mie").json()["richieste"]
    assert {r["id"]: r["da_pagare"] for r in annullata}[xs] is None


def test_annullate_tutte_la_quota_comune_si_annulla(camicia, genitore, ragazza, capo):
    xs = _chiedi(genitore, ragazza, camicia).json()["id"]
    s = _chiedi(genitore, ragazza, camicia, "S").json()["id"]
    _conferma_molte(capo, [xs, s])
    for rid in (xs, s):
        url = f"/api/v1/scoutshop/richieste/{rid}/annulla"
        assert _json(capo, "post", url, {"motivo": "Esaurita"}).status_code == 200
    assert RichiestaShop.objects.get(pk=xs).quota.annullata_il is not None


def test_mancante_annullata_senza_restituire_se_il_resto_copre(camicia, genitore, ragazza, capo):
    xs = _chiedi(genitore, ragazza, camicia).json()["id"]
    s = _chiedi(genitore, ragazza, camicia, "S").json()["id"]
    _conferma_molte(capo, [xs, s])
    richiesta = RichiestaShop.objects.get(pk=xs)
    _paga(richiesta.quota, "10", capo)
    servizi.segna_mancante(richiesta)
    servizi.scegli_mancante(richiesta, "ANNULLA", dalla_famiglia=True)
    richiesta.refresh_from_db()
    assert richiesta.stato == StatoRichiesta.ANNULLATA
    assert richiesta.quota.importo == Decimal("26.90")


def test_alla_consegna_una_quota_per_giorno(camicia, genitore, ragazza, capo, banca):
    ids = [_chiedi(genitore, ragazza, camicia, t).json()["id"] for t in ("XS", "S", "XS")]
    assert _conferma_molte(capo, ids, quando="CONSEGNA").status_code == 200
    richieste = list(RichiestaShop.objects.filter(pk__in=ids).order_by("pk"))
    assert all(r.quota is None for r in richieste)
    servizi.ordina(
        richieste,
        unita=richieste[0].unita,
        data=OGGI,
        importo=Decimal("78.70"),
        cassa=banca,
        utente=None,
    )
    prima, seconda, terza = richieste
    servizi.consegna(prima)
    servizi.consegna(seconda)
    assert seconda.quota == prima.quota
    prima.quota.refresh_from_db()
    assert prima.quota.importo == Decimal("52.80")
    # Something paid on it: a later delivery opens another fee.
    _paga(prima.quota, "52.80", capo)
    servizi.consegna(terza)
    assert terza.quota != prima.quota and terza.quota.importo == Decimal("25.90")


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


# --- Requests of a unit or of the group (DEC-497) ----------------------------------------------


@pytest.fixture
def branco(gruppo):
    from apps.organizzazione.models import Composizione, TipoUnita, Unita

    return Unita.objects.create(
        gruppo=gruppo, nome="Branco Prova", tipo=TipoUnita.BRANCO, composizione=Composizione.MISTA
    )


@pytest.fixture
def promessa(db):
    return ArticoloShop.objects.create(
        categoria=CategoriaShop.DISTINTIVI, nome="Promessa Scout ricamata", prezzo="2.50"
    )


def _per_unita(chi, unita, articolo, quantita=10, taglia=""):
    return _json(
        chi,
        "post",
        "/api/v1/scoutshop/richieste-unita",
        {
            "unita_id": unita.pk if unita else None,
            "articolo_id": articolo.pk,
            "taglia": taglia,
            "quantita": quantita,
        },
    )


def test_richiesta_dell_unita(
    promessa,
    camicia,
    banca,
    reparto,
    branco,
    genitore,
    ragazza,
    capo,
    capogruppo,
    estraneo,
    django_capture_on_commit_callbacks,
):
    # Who asks: the unit's staff for its unit, the capigruppo also for the group.
    assert _per_unita(genitore, reparto, promessa).status_code == 403
    assert _per_unita(estraneo, reparto, promessa).status_code == 403
    assert _per_unita(capo, branco, promessa).status_code == 403
    assert _per_unita(capo, None, promessa).status_code == 403
    assert _per_unita(capogruppo, None, promessa).status_code == 201
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _per_unita(capo, reparto, promessa)
    assert risposta.status_code == 201, risposta.content
    dati = risposta.json()
    assert dati["della_unita"] and dati["persona_id"] is None
    assert dati["stato"] == "CONFERMATA" and dati["da_pagare"] is None
    assert dati["persona"] == str(reparto) and dati["totale"] == "25.00"
    assert not mail.outbox  # no family, nobody to tell
    unita_rid = dati["id"]
    # Already confirmed: nothing to confirm.
    conferma = _json(
        capo,
        "post",
        f"/api/v1/scoutshop/richieste/{unita_rid}/conferma",
        {"quando_pagare": "CONSEGNA"},
    )
    assert conferma.status_code == 400
    # The staff sees the unit's request, not the group's; the capigruppo both.
    del_capo = _json(capo, "get", "/api/v1/scoutshop/gestione").json()
    assert [r["id"] for r in del_capo["richieste"]] == [unita_rid]
    assert [u["nome"] for u in del_capo["unita"]] == [str(reparto)]
    assert len(_json(capogruppo, "get", "/api/v1/scoutshop/gestione").json()["richieste"]) == 2

    # One order with a family's request: one outflow, the unit's part in its description.
    rid = _chiedi(genitore, ragazza, camicia).json()["id"]
    _json(
        capo, "post", f"/api/v1/scoutshop/richieste/{rid}/conferma", {"quando_pagare": "CONSEGNA"}
    )
    risposta = _json(
        capo,
        "post",
        "/api/v1/scoutshop/ordini",
        {
            "richieste": [rid, unita_rid],
            "data": str(OGGI),
            "importo": "50.90",
            "cassa_id": banca.pk,
        },
    )
    assert risposta.status_code == 201, risposta.content
    uscita = Movimento.objects.get(tipo=TipoMovimento.USCITA)
    assert uscita.importo == Decimal("50.90") and uscita.voce_id == ACQUISTI_SCOUTSHOP
    assert "25,00" in uscita.descrizione and "unità" in uscita.descrizione
    with django_capture_on_commit_callbacks(execute=True):
        assert (
            _json(capo, "post", f"/api/v1/scoutshop/richieste/{unita_rid}/pronta").status_code
            == 200
        )
        assert (
            _json(capo, "post", f"/api/v1/scoutshop/richieste/{unita_rid}/consegnata").status_code
            == 200
        )
    assert not mail.outbox
    richiesta = RichiestaShop.objects.get(pk=unita_rid)
    assert richiesta.stato == StatoRichiesta.CONSEGNATA and richiesta.quota_id is None


def test_richiesta_del_gruppo_solo_con_ordine_del_gruppo(promessa, banca, capogruppo):
    rid = _per_unita(capogruppo, None, promessa).json()["id"]
    risposta = _json(
        capogruppo,
        "post",
        "/api/v1/scoutshop/ordini",
        {
            "richieste": [rid],
            "data": str(OGGI),
            "importo": "25.00",
            "cassa_id": banca.pk,
            "del_gruppo": True,
        },
    )
    assert risposta.status_code == 201, risposta.content
    risposta = _json(
        capogruppo, "post", f"/api/v1/scoutshop/richieste/{rid}/annulla", {"motivo": "x"}
    )
    assert risposta.status_code == 400  # ordered


def test_annullare_una_richiesta_dell_unita(promessa, reparto, capo):
    rid = _per_unita(capo, reparto, promessa).json()["id"]
    url = f"/api/v1/scoutshop/richieste/{rid}/annulla"
    assert _json(capo, "post", url, {"motivo": " "}).status_code == 400
    assert _json(capo, "post", url, {"motivo": "Doppia"}).status_code == 200
    assert RichiestaShop.objects.get(pk=rid).stato == StatoRichiesta.ANNULLATA


# --- Kits (DEC-498, DEC-499) -------------------------------------------------------------------


def _kit(chi, nome, righe, metodo="post", url="/api/v1/scoutshop/kit", **altro):
    return _json(chi, metodo, url, {"nome": nome, "righe": righe, **altro})


def test_kit(
    camicia, promessa, reparto, branco, genitore, ragazza, capo, capogruppo, estraneo, gruppo
):
    from apps.anagrafica.models import Appartenenza, RelazioneTutela, RuoloAppartenenza
    from tests.conftest import crea_persona, nato_anni_fa

    maglione = ArticoloShop.objects.create(
        categoria=CategoriaShop.UNIFORME, nome="Maglione blu", prezzo="30.00"
    )
    righe = [
        {"articolo_id": camicia.pk, "quantita": 1},
        {"articolo_id": promessa.pk, "quantita": 2},
        {"articolo_id": maglione.pk, "facoltativo": True},
    ]
    # Who prepares: the staff for its unit; a branch's or the group's kit, the capigruppo.
    assert _kit(genitore, "Nuovo", righe, unita_id=reparto.pk).status_code == 403
    assert _kit(estraneo, "Nuovo", righe, unita_id=reparto.pk).status_code == 403
    assert _kit(capo, "Nuovo", righe, unita_id=branco.pk).status_code == 403
    assert _kit(capo, "Nuovo", righe).status_code == 403
    assert _kit(capo, "Nuovo", righe, branca="EG").status_code == 403
    # Checked: a name, items once, a unit or a branch.
    assert _kit(capo, " ", righe, unita_id=reparto.pk).status_code == 400
    assert _kit(capo, "Doppio", righe + righe[:1], unita_id=reparto.pk).status_code == 400
    assert _kit(capogruppo, "Due", righe, unita_id=reparto.pk, branca="EG").status_code == 400
    assert _kit(capogruppo, "Vuoto", [], branca="EG").status_code == 400

    del_reparto = _kit(capo, "Nuovo esploratore", righe, unita_id=reparto.pk)
    assert del_reparto.status_code == 201, del_reparto.content
    assert del_reparto.json()["di_chi"] == str(reparto)
    assert [r["facoltativo"] for r in del_reparto.json()["righe"]] == [False, False, True]
    entra = _kit(capogruppo, "Chi entra in E/G", righe[:2], branca="EG", per_chi_entra=True)
    assert entra.status_code == 201 and entra.json()["di_chi"] == "Branca E/G"
    assert _kit(capogruppo, "Lupetto", righe[:1], branca="LC").status_code == 201
    assert _kit(capogruppo, "Di tutti", righe[2:]).status_code == 201

    # The staff changes only its unit's kits; the capigruppo every one.
    assert len(_json(capo, "get", "/api/v1/scoutshop/kit/gestione").json()) == 1
    assert len(_json(capogruppo, "get", "/api/v1/scoutshop/kit/gestione").json()) == 4
    assert _json(genitore, "get", "/api/v1/scoutshop/kit/gestione").status_code == 403
    url_entra = f"/api/v1/scoutshop/kit/{entra.json()['id']}"
    assert _kit(capo, "Mio", righe, "put", url_entra, unita_id=reparto.pk).status_code == 404
    url = f"/api/v1/scoutshop/kit/{del_reparto.json()['id']}"
    cambiato = _kit(capo, "Nuova esploratrice", righe[:2], "put", url, unita_id=reparto.pk)
    assert cambiato.status_code == 200 and len(cambiato.json()["righe"]) == 2

    # The family: the kits of the unit, its branch and the group, not the L/C one.
    kit = _json(genitore, "get", "/api/v1/scoutshop/kit").json()
    assert {k["nome"] for k in kit} == {"Nuova esploratrice", "Chi entra in E/G", "Di tutti"}
    assert all(k["per"] == [ragazza.pk] and not k["in_evidenza"] for k in kit)
    assert _json(estraneo, "get", "/api/v1/scoutshop/kit").json() == []

    # A brother who entered this year: the kit for who enters comes first, for him.
    fratello = crea_persona("Luca", "Esploratore", data_nascita=nato_anni_fa(12))
    Appartenenza.objects.create(
        persona=fratello, unita=reparto, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=OGGI
    )
    RelazioneTutela.objects.create(tutore=genitore, minore=fratello, tipo="GENITORE")
    kit = _json(genitore, "get", "/api/v1/scoutshop/kit").json()
    assert kit[0]["nome"] == "Chi entra in E/G" and kit[0]["in_evidenza"] == [fratello.pk]
    assert set(kit[0]["per"]) == {ragazza.pk, fratello.pk}

    assert _json(capo, "delete", url).status_code == 204
    assert _json(capo, "delete", url_entra).status_code == 404


# --- The list for the order (DEC-500) ----------------------------------------------------------


def test_elenco_per_l_ordine(
    camicia, promessa, reparto, branco, genitore, ragazza, capo, capogruppo, estraneo
):
    from apps.anagrafica.models import RelazioneTutela

    sorella = ArticoloShop.objects.create(
        categoria=CategoriaShop.DISTINTIVI, nome="Distintivo tolto", prezzo="1.00"
    )
    for articolo, taglia in ((camicia, "XS"), (camicia, "XS"), (sorella, "")):
        rid = _chiedi(genitore, ragazza, articolo, taglia=taglia).json()["id"]
        _json(
            capo,
            "post",
            f"/api/v1/scoutshop/richieste/{rid}/conferma",
            {"quando_pagare": "CONSEGNA"},
        )
    _chiedi(genitore, ragazza, camicia, taglia="S")  # not confirmed: not in the list
    _per_unita(capo, reparto, promessa, quantita=4)
    _per_unita(capogruppo, branco, promessa, quantita=6)
    sorella.attivo = False  # no longer on the shop since it was asked
    sorella.save()
    camicia.taglie[0]["disponibile"] = False  # XS sold out
    camicia.save()

    elenco = _json(capo, "get", "/api/v1/scoutshop/elenco").json()
    assert elenco["titolo"] == "Le tue unità" and elenco["totale"] == "62.80"
    righe = [
        (r["nome_articolo"], r["taglia"], r["quantita"], r["disponibile"]) for r in elenco["righe"]
    ]
    assert righe == [
        ("Promessa Scout ricamata", "", 4, True),
        ("Distintivo tolto", "", 1, False),
        ("Camicia uniforme", "XS", 2, False),
    ]
    camicie = elenco["righe"][2]
    assert camicie["prezzi"] == ["25.90"] and camicie["totale"] == "51.80"
    assert [p["nome"] for p in camicie["per_chi"]] == ["Giulia Esploratrice"] * 2
    assert elenco["righe"][0]["per_chi"][0]["della_unita"]

    tutto = _json(capogruppo, "get", "/api/v1/scoutshop/elenco").json()
    assert tutto["titolo"] == "Tutto il gruppo" and tutto["righe"][0]["quantita"] == 10
    del_branco = _json(capogruppo, "get", f"/api/v1/scoutshop/elenco?unita_id={branco.pk}").json()
    assert [r["quantita"] for r in del_branco["righe"]] == [6]
    assert _json(capo, "get", f"/api/v1/scoutshop/elenco?unita_id={branco.pk}").status_code == 404
    assert _json(genitore, "get", "/api/v1/scoutshop/elenco").status_code == 403
    assert _json(estraneo, "get", "/api/v1/scoutshop/elenco").status_code == 403
    assert RelazioneTutela.objects.exists()


# --- The nightly reading (DEC-501) -------------------------------------------------------------


def test_lettura_di_notte(monkeypatch, camicia, capogruppo, capo):
    from django.core.management import call_command
    from django.utils import timezone

    monkeypatch.setattr(sito, "_get", _get_finto)
    # Corrected by hand and no longer on the site: left as it is, said in the email.
    camicia.corretto_a_mano_il = timezone.now()
    camicia.save()
    promessa = ArticoloShop.objects.create(
        codice_sito=500, categoria=CategoriaShop.DISTINTIVI, nome="Promessa", prezzo="2.00"
    )
    sparito = ArticoloShop.objects.create(
        codice_sito=777, categoria=CategoriaShop.DISTINTIVI, nome="Distintivo sparito", prezzo="1"
    )
    call_command("aggiorna_catalogo_scoutshop")
    promessa.refresh_from_db()
    assert (promessa.prezzo, promessa.disponibile) == (Decimal("1.50"), False)
    sparito.refresh_from_db()
    assert not sparito.attivo
    camicia.refresh_from_db()
    assert camicia.attivo and camicia.taglie[0]["prezzo"] == "25.90"
    assert not ArticoloShop.objects.filter(codice_sito=24114).exists()  # new: waits
    [messaggio] = [m for m in mail.outbox if "catalogo dello ScoutShop aggiornato" in m.subject]
    assert messaggio.to == [capogruppo.utente.email]
    assert "Calze – Scout Tech" in messaggio.body and "Distintivo sparito" in messaggio.body
    assert "Camicia uniforme (non più sul sito)" in messaggio.body
    # The preview keeps what is left: the new item and the one corrected by hand.
    dati = _json(capogruppo, "get", "/api/v1/scoutshop/aggiornamento").json()
    assert dati["automatico"] and not dati["applicato"]
    assert [n["nome"] for n in dati["nuovi"]] == ["Calze – Scout Tech"]
    assert dati["tolti"] == ["Camicia uniforme"] and dati["prezzi"] == []


def test_lettura_di_notte_senza_novita(monkeypatch, capogruppo):
    from django.core.management import call_command

    monkeypatch.setattr(sito, "_get", _get_finto)
    call_command("aggiorna_catalogo_scoutshop")
    lettura = AggiornamentoCatalogo.objects.get()
    sito.applica(lettura)  # the capigruppo add the new items
    mail.outbox.clear()
    call_command("aggiorna_catalogo_scoutshop")
    seconda = AggiornamentoCatalogo.objects.first()
    assert seconda.automatico and seconda.applicato_il is not None  # nothing for the preview
    assert not mail.outbox


def _da_vedere(chi):
    return _json(chi, "get", "/api/v1/io").json()["scoutshop_catalogo_da_vedere"]


def _notte(monkeypatch, *letti):
    """A nightly reading of the site with these products; the emails it sent."""
    from django.core.management import call_command

    monkeypatch.setattr(sito, "leggi", lambda: [dict(x) for x in letti])
    mail.outbox.clear()
    call_command("aggiorna_catalogo_scoutshop")
    return [m.body for m in mail.outbox if "catalogo dello ScoutShop aggiornato" in m.subject]


def _prodotto(codice, nome, prezzo="5.00"):
    return {
        "codice_sito": codice,
        "categoria": CategoriaShop.DISTINTIVI,
        "nome": nome,
        "link": "",
        "prezzo": prezzo,
        "disponibile": True,
        "taglie": [],
    }


def test_numero_del_catalogo_e_visto(monkeypatch, capogruppo, capo, genitore, ragazza):
    from django.utils import timezone

    ArticoloShop.objects.create(
        codice_sito=1,
        categoria=CategoriaShop.DISTINTIVI,
        nome="Corretto",
        prezzo="9.00",
        corretto_a_mano_il=timezone.now(),
    )
    assert _da_vedere(capo) == 0  # never read
    corretto, nuovo = _prodotto(1, "Corretto"), _prodotto(2, "Nuovo")
    [email] = _notte(monkeypatch, corretto, nuovo)
    assert "Nuovo" in email and "Corretto" in email
    # The number for who keeps the catalog, not for the families.
    assert (_da_vedere(capogruppo), _da_vedere(capo), _da_vedere(genitore)) == (2, 2, 0)
    url = "/api/v1/scoutshop/aggiornamento"
    lettura = _json(capo, "get", url).json()
    assert lettura["da_vedere"] == 2 and lettura["a_mano"] == ["Corretto"]
    # Until somebody answers it is told again the night after.
    assert len(_notte(monkeypatch, corretto, nuovo)) == 1

    lettura = _json(capo, "get", url).json()
    assert _json(genitore, "post", f"{url}/{lettura['id']}/visto").status_code == 403
    dati = _json(capo, "post", f"{url}/{lettura['id']}/visto").json()
    assert dati["da_vedere"] == 0 and not dati["applicato"]
    assert [n["nome"] for n in dati["nuovi"]] == ["Nuovo"]  # still in the preview
    assert not ArticoloShop.objects.filter(codice_sito=2).exists()
    assert _da_vedere(capogruppo) == 0  # off for everybody

    # The same news: silence. Only what is different counts and is told.
    assert _notte(monkeypatch, corretto, nuovo) == []
    assert _da_vedere(capogruppo) == 0
    [email] = _notte(monkeypatch, corretto, nuovo, _prodotto(3, "Altro ancora"))
    assert "Altro ancora" in email and "Nuovo" not in email and "Corretto" not in email
    assert _da_vedere(capo) == 1
    [email] = _notte(
        monkeypatch, _prodotto(1, "Corretto", "6.00"), nuovo, _prodotto(3, "Altro ancora")
    )
    assert "Corretto" in email and _da_vedere(capo) == 2

    # What was seen can still be added later.
    lettura = _json(capo, "get", url).json()
    assert _json(capo, "post", f"{url}/{lettura['id']}/applica").status_code == 200
    assert _da_vedere(capo) == 0
    assert ArticoloShop.objects.filter(codice_sito__in=[2, 3], attivo=True).count() == 2
    assert _json(capo, "post", f"{url}/{lettura['id']}/visto").status_code == 400
    assert NovitaVistaShop.objects.count() == 0


def test_numero_del_catalogo_se_un_articolo_torna_sul_sito(monkeypatch, capogruppo):
    nuovo, altro = _prodotto(2, "Nuovo"), _prodotto(3, "Altro")
    _notte(monkeypatch, nuovo, altro)
    lettura = AggiornamentoCatalogo.objects.first()
    _json(capogruppo, "post", f"/api/v1/scoutshop/aggiornamento/{lettura.pk}/visto")
    assert _notte(monkeypatch, altro) == [] and _da_vedere(capogruppo) == 0
    [email] = _notte(monkeypatch, nuovo, altro)
    assert "Nuovo" in email and "Altro" not in email and _da_vedere(capogruppo) == 1


def test_numero_del_catalogo_spento_con_la_funzione(monkeypatch, capogruppo):
    _notte(monkeypatch, _prodotto(2, "Nuovo"))
    assert _da_vedere(capogruppo) == 1
    funzioni.imposta(funzioni.SCOUTSHOP, False)
    assert _da_vedere(capogruppo) == 0


def test_tre_notti_senza_risposta(monkeypatch, capogruppo):
    import requests
    from django.core.management import call_command

    def rotto():
        raise requests.ConnectionError

    monkeypatch.setattr(sito, "leggi", rotto)
    for _notte in range(4):
        call_command("aggiorna_catalogo_scoutshop")
    fermo = [m for m in mail.outbox if "non risponde" in m.subject]
    assert len(fermo) == 1 and fermo[0].to == [capogruppo.utente.email]
    assert AggiornamentoCatalogo.objects.filter(automatico=True).count() == 4


def test_lettura_di_notte_spenta(monkeypatch, capogruppo):
    from django.core.management import call_command

    funzioni.imposta(funzioni.SCOUTSHOP, False)
    monkeypatch.setattr(sito, "_get", _get_finto)
    call_command("aggiorna_catalogo_scoutshop")
    assert not AggiornamentoCatalogo.objects.exists()


# --- Missing at the shop (DEC-502) -------------------------------------------------------------


def _confermata(genitore, ragazza, capo, articolo, quando="CONSEGNA", **altro):
    rid = _chiedi(genitore, ragazza, articolo).json()["id"]
    corpo = {"quando_pagare": quando, **altro}
    risposta = _json(capo, "post", f"/api/v1/scoutshop/richieste/{rid}/conferma", corpo)
    assert risposta.status_code == 200, risposta.content
    return rid


def test_mancante_prima_dell_ordine_la_famiglia_aspetta(
    camicia, genitore, ragazza, capo, estraneo, django_capture_on_commit_callbacks
):
    rid = _confermata(genitore, ragazza, capo, camicia)
    url = f"/api/v1/scoutshop/richieste/{rid}"
    assert _json(genitore, "post", f"{url}/mancante").status_code == 404  # the staff only
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _json(capo, "post", f"{url}/mancante")
    assert risposta.status_code == 200 and risposta.json()["mancante_il"] == str(OGGI)
    assert [m for m in mail.outbox if m.subject.endswith("articolo esaurito allo ScoutShop")]
    assert _json(capo, "post", f"{url}/mancante").status_code == 400  # already
    # Who chooses: the family, or the staff for it; nobody else.
    assert _json(estraneo, "post", f"{url}/scelta", {"scelta": "ASPETTA"}).status_code == 404
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _json(genitore, "post", f"{url}/scelta", {"scelta": "ASPETTA"})
    assert risposta.status_code == 200 and risposta.json()["scelta_mancante"] == "ASPETTA"
    [allo_staff] = [m for m in mail.outbox if "la famiglia ha scelto" in m.subject]
    assert allo_staff.to == [capo.utente.email] and "aspetta" in allo_staff.body
    # Still among those to order, marked as missing before.
    elenco = _json(capo, "get", "/api/v1/scoutshop/elenco").json()
    assert elenco["righe"][0]["per_chi"][0]["mancante_il"] == str(OGGI)


def test_mancante_dopo_l_ordine_e_rimborso_dello_shop(camicia, banca, genitore, ragazza, capo):
    rid = _confermata(genitore, ragazza, capo, camicia)
    ordine = _json(
        capo,
        "post",
        "/api/v1/scoutshop/ordini",
        {"richieste": [rid], "data": str(OGGI), "importo": "30.00", "cassa_id": banca.pk},
    ).json()
    assert _json(capo, "post", f"/api/v1/scoutshop/richieste/{rid}/mancante").status_code == 200
    richiesta = RichiestaShop.objects.get(pk=rid)
    assert richiesta.stato == StatoRichiesta.CONFERMATA and richiesta.ordine_id is None
    assert richiesta.ordine_mancante_id == ordine["id"]
    [da_rimborsare] = _json(capo, "get", "/api/v1/scoutshop/gestione").json()[
        "ordini_da_rimborsare"
    ]
    assert da_rimborsare["proposta"] == "25.90" and da_rimborsare["mancanti"] == [
        "Camicia uniforme XS"
    ]
    url = f"/api/v1/scoutshop/ordini/{ordine['id']}/rimborso"
    corpo = {"importo": "25.90", "data": str(OGGI), "cassa_id": banca.pk}
    assert _json(capo, "post", url, {**corpo, "importo": "31"}).status_code == 400
    risposta = _json(capo, "post", url, corpo)
    assert risposta.status_code == 200, risposta.content
    assert _json(capo, "post", url, corpo).status_code == 400  # once
    rimborso = Movimento.objects.get(importo=Decimal("-25.90"))
    assert rimborso.tipo == TipoMovimento.USCITA and rimborso.voce_id == ACQUISTI_SCOUTSHOP
    assert not _json(capo, "get", "/api/v1/scoutshop/gestione").json()["ordini_da_rimborsare"]
    # Back on the shop and ordered again: no longer missing.
    _json(
        capo,
        "post",
        "/api/v1/scoutshop/ordini",
        {"richieste": [rid], "data": str(OGGI), "importo": "25.90", "cassa_id": banca.pk},
    )
    richiesta.refresh_from_db()
    assert richiesta.stato == StatoRichiesta.ORDINATA and richiesta.mancante_il is None


def test_annullare_un_mancante(
    camicia, banca, genitore, ragazza, capo, django_capture_on_commit_callbacks
):
    # Not paid: cancelled at once, the fee with it, no email to who cancelled.
    rid = _confermata(
        genitore, ragazza, capo, camicia, quando="SUBITO", scadenza=str(OGGI + timedelta(days=9))
    )
    _json(capo, "post", f"/api/v1/scoutshop/richieste/{rid}/mancante")
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _json(
            genitore, "post", f"/api/v1/scoutshop/richieste/{rid}/scelta", {"scelta": "ANNULLA"}
        )
    assert risposta.json()["stato"] == "ANNULLATA"
    assert RichiestaShop.objects.get(pk=rid).quota.annullata_il is not None
    assert not [m for m in mail.outbox if genitore.utente.email in m.to]
    # Paid: it waits for the staff to give the fee back; not ordered meanwhile.
    rid = _confermata(
        genitore, ragazza, capo, camicia, quando="SUBITO", scadenza=str(OGGI + timedelta(days=9))
    )
    richiesta = RichiestaShop.objects.get(pk=rid)
    quote.registra_pagamento(
        data=OGGI,
        metodo=MetodoPagamento.BONIFICO,
        versato_da="Mario Genitore",
        righe=[quote.Riga(richiesta.quota, Decimal("25.90"))],
        utente=capo.utente,
    )
    _json(capo, "post", f"/api/v1/scoutshop/richieste/{rid}/mancante")
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _json(
            genitore, "post", f"/api/v1/scoutshop/richieste/{rid}/scelta", {"scelta": "ANNULLA"}
        )
    assert risposta.json()["stato"] == "CONFERMATA"
    assert risposta.json()["scelta_mancante"] == "ANNULLA"
    assert [m for m in mail.outbox if "restituisci la quota" in m.body]
    assert not _json(capo, "get", "/api/v1/scoutshop/elenco").json()["righe"]
    ordine = _json(
        capo,
        "post",
        "/api/v1/scoutshop/ordini",
        {"richieste": [rid], "data": str(OGGI), "importo": "25.90", "cassa_id": banca.pk},
    )
    assert ordine.status_code == 400


def test_promemoria_dopo_trenta_giorni(camicia, genitore, ragazza, capo):
    rid = _confermata(genitore, ragazza, capo, camicia)
    _json(capo, "post", f"/api/v1/scoutshop/richieste/{rid}/mancante")
    RichiestaShop.objects.filter(pk=rid).update(mancante_il=OGGI - timedelta(days=30))
    mail.outbox.clear()
    servizi.promemoria(OGGI)
    servizi.promemoria(OGGI)  # once
    ancora = [m for m in mail.outbox if m.subject.endswith("articolo ancora esaurito")]
    assert sorted(m.to[0] for m in ancora) == sorted([genitore.utente.email, capo.utente.email])
    assert RichiestaShop.objects.get(pk=rid).stato == StatoRichiesta.CONFERMATA  # not cancelled


# --- Closed for an update (DEC-504) ------------------------------------------------------------


def test_scoutshop_chiuso_per_aggiornamento(camicia, genitore, ragazza, capo, capogruppo, estraneo):
    url = "/api/v1/scoutshop/chiusura"
    rid = _chiedi(genitore, ragazza, camicia).json()["id"]  # sent before closing
    # Who closes: the staffs and the capigruppo.
    for chi in (genitore, estraneo):
        assert _json(chi, "put", url, {"chiuso": True}).status_code == 403
    risposta = _json(capo, "put", url, {"chiuso": True, "nota": "Riapre lunedì."})
    assert risposta.status_code == 200 and risposta.json()["chiuso_da"] == "Anna Capo"
    # The families: the message, nothing new.
    catalogo = _json(genitore, "get", "/api/v1/scoutshop/catalogo")
    assert catalogo.status_code == 403
    assert catalogo.json()["detail"] == (
        "Lo ScoutShop è chiuso per aggiornamento: riapre a breve. Riapre lunedì."
    )
    assert _chiedi(genitore, ragazza, camicia).status_code == 403
    carrello = [{"persona_id": ragazza.pk, "articolo_id": camicia.pk, "taglia": "S"}]
    assert (
        _json(genitore, "post", "/api/v1/scoutshop/carrello", {"righe": carrello}).status_code
        == 403
    )
    assert _json(genitore, "get", "/api/v1/scoutshop/kit").status_code == 403
    # Their own requests stay, and one not confirmed is cancelled as always.
    mie = _json(genitore, "get", "/api/v1/scoutshop/mie").json()
    assert mie["chiuso"] and "Riapre lunedì." in mie["messaggio_chiusura"]
    assert not mie["puo_chiudere"] and [r["id"] for r in mie["richieste"]] == [rid]
    assert _json(genitore, "delete", f"/api/v1/scoutshop/richieste/{rid}").status_code == 200
    # Who manages it goes on: catalog, requests for a family.
    assert _json(capo, "get", "/api/v1/scoutshop/catalogo").status_code == 200
    assert _chiedi(capo, ragazza, camicia).status_code == 201
    assert _json(capogruppo, "get", "/api/v1/scoutshop/mie").json()["puo_chiudere"]
    # Open again by hand: the note goes.
    riaperto = _json(capogruppo, "put", url, {"chiuso": False, "nota": "x"}).json()
    assert not riaperto["chiuso"] and riaperto["nota"] == ""
    assert _json(genitore, "get", "/api/v1/scoutshop/catalogo").status_code == 200


# --- Generic items (DEC-505) --------------------------------------------------------------------


def _camicie():
    def camicia(nome, taglie):
        return ArticoloShop.objects.create(
            categoria=CategoriaShop.UNIFORME,
            nome=nome,
            taglie=[
                {"id": n, "taglia": t, "prezzo": "26.00", "disponibile": True}
                for n, t in enumerate(taglie)
            ],
        )

    return (
        camicia("Camicia uomo", ["M", "L"]),
        camicia("Camicia donna", ["S", "M"]),
        camicia("Camicia junior", ["10", "12"]),
    )


def test_voci_generiche(capo, capogruppo, genitore, ragazza, estraneo, promessa, reparto):
    uomo, donna, junior = _camicie()
    url = "/api/v1/scoutshop/voci"
    corpo = {"nome": "Camicia", "categoria": "UNIFORME", "articoli": [uomo.pk, donna.pk, junior.pk]}
    assert _json(genitore, "post", url, corpo).status_code == 403
    assert _json(capo, "post", url, {**corpo, "nome": " "}).status_code == 400
    assert _json(capo, "post", url, {**corpo, "articoli": [promessa.pk]}).status_code == 400
    risposta = _json(capo, "post", url, corpo)
    assert risposta.status_code == 201, risposta.content
    voce = risposta.json()
    assert [a["nome"] for a in voce["articoli"]] == [
        "Camicia donna",
        "Camicia junior",
        "Camicia uomo",
    ]
    # An item is in one generic item at most.
    doppia = _json(capogruppo, "post", url, {**corpo, "nome": "Altra", "articoli": [uomo.pk]})
    assert doppia.status_code == 400 and "Camicia uomo" in doppia.json()["detail"]
    # A version no longer on the site leaves the families' list.
    junior.attivo = False
    junior.save()
    for_famiglia = _json(genitore, "get", url).json()
    assert [a["nome"] for a in for_famiglia[0]["articoli"]] == ["Camicia donna", "Camicia uomo"]
    assert len(_json(capo, "get", url + "?tutti=true").json()[0]["articoli"]) == 3
    # In a kit: the family chooses the version; the request is for that version.
    kit = _json(
        capo,
        "post",
        "/api/v1/scoutshop/kit",
        {
            "nome": "Nuovo",
            "unita_id": reparto.pk,
            "righe": [{"voce_id": voce["id"]}, {"articolo_id": promessa.pk}],
        },
    )
    assert kit.status_code == 201, kit.content
    riga = kit.json()["righe"][0]
    assert riga["articolo"] is None and riga["voce"]["nome"] == "Camicia"
    vuota = {"nome": "Rotto", "unita_id": reparto.pk, "righe": [{"quantita": 1}]}
    assert _json(capo, "post", "/api/v1/scoutshop/kit", vuota).status_code == 400
    # A generic item in a kit is not deleted.
    assert _json(capo, "delete", f"{url}/{voce['id']}").status_code == 400
    _json(capo, "delete", f"/api/v1/scoutshop/kit/{kit.json()['id']}")
    assert _json(capo, "delete", f"{url}/{voce['id']}").status_code == 204
    assert estraneo


# --- The group's own items and their stock (DEC-506) ------------------------------------------


@pytest.fixture
def distintivo_gruppo(db):
    articolo = ArticoloShop.objects.create(
        categoria=CategoriaShop.DISTINTIVI,
        nome="Distintivo di gruppo",
        prezzo="3.00",
        del_gruppo=True,
    )
    SogliaScorta.objects.create(articolo=articolo, pezzi=20)
    return articolo


def test_articolo_del_gruppo_e_scorta(
    distintivo_gruppo, camicia, banca, genitore, ragazza, capo, capogruppo, reparto
):
    articolo = distintivo_gruppo
    # Only items written by hand are the group's.
    dati_camicia = {
        "nome": camicia.nome,
        "categoria": "UNIFORME",
        "prezzo": "1",
        "del_gruppo": True,
    }
    assert (
        _json(capo, "put", f"/api/v1/scoutshop/catalogo/{camicia.pk}", dati_camicia).status_code
        == 400
    )
    # The bulk purchase: the group's own request, ordered and delivered, fills the stock.
    blocco = _per_unita(capogruppo, None, articolo, quantita=100).json()["id"]
    elenco = _json(capogruppo, "get", "/api/v1/scoutshop/elenco").json()
    assert elenco["righe"][0]["quantita"] == 100
    assert elenco["da_ricomprare"] == [
        {
            "nome_articolo": "Distintivo di gruppo",
            "taglia": "",
            "deposito": "Gruppo",
            "scorta": 0,
            "in_arrivo": 0,
            "soglia": 20,
        }
    ]
    ordine = _json(
        capogruppo,
        "post",
        "/api/v1/scoutshop/ordini",
        {
            "richieste": [blocco],
            "data": str(OGGI),
            "importo": "250",
            "cassa_id": banca.pk,
            "del_gruppo": True,
        },
    )
    assert ordine.status_code == 201, ordine.content
    assert (
        _json(capogruppo, "post", f"/api/v1/scoutshop/richieste/{blocco}/consegnata").status_code
        == 200
    )
    assert deposito.pezzi(articolo) == 100
    # A family's request: confirmed with its fee, delivered from the stock, never ordered.
    rid = _chiedi(genitore, ragazza, articolo, taglia="", quantita=2).json()["id"]
    _json(
        capo, "post", f"/api/v1/scoutshop/richieste/{rid}/conferma", {"quando_pagare": "CONSEGNA"}
    )
    gestione = _json(capo, "get", "/api/v1/scoutshop/gestione").json()
    assert next(r for r in gestione["richieste"] if r["id"] == rid)["dal_deposito"]
    assert not _json(capo, "get", "/api/v1/scoutshop/elenco").json()["righe"]
    nell_ordine = _json(
        capo,
        "post",
        "/api/v1/scoutshop/ordini",
        {"richieste": [rid], "data": str(OGGI), "importo": "6", "cassa_id": banca.pk},
    )
    assert nell_ordine.status_code == 400 and "scorta" in nell_ordine.json()["detail"]
    assert _json(capo, "post", f"/api/v1/scoutshop/richieste/{rid}/consegnata").status_code == 200
    richiesta = RichiestaShop.objects.get(pk=rid)
    assert richiesta.stato == StatoRichiesta.CONSEGNATA and richiesta.quota.importo == Decimal(
        "6.00"
    )
    assert deposito.pezzi(articolo) == 98
    # The unit's own request too comes from the stock, without a fee.
    unita = _per_unita(capo, reparto, articolo, quantita=90).json()["id"]
    assert _json(capo, "post", f"/api/v1/scoutshop/richieste/{unita}/consegnata").status_code == 200
    assert deposito.pezzi(articolo) == 8
    # Not enough pieces: refused; corrected by hand with the reason.
    altra = _per_unita(capo, reparto, articolo, quantita=10).json()["id"]
    troppi = _json(capo, "post", f"/api/v1/scoutshop/richieste/{altra}/consegnata")
    assert troppi.status_code == 400 and "solo 8 pezzi" in troppi.json()["detail"]
    deposito.conta(None, [deposito.Conteggio(articolo.pk, "", 8, 13)], "Trovati", capo.utente)
    assert _json(capo, "post", f"/api/v1/scoutshop/richieste/{altra}/consegnata").status_code == 200
    # Below the threshold: to buy again.
    assert _json(capo, "get", "/api/v1/scoutshop/elenco").json()["da_ricomprare"][0]["scorta"] == 3


# --- Abbigliamento, and items taken away by hand (DEC-507) -------------------------------------


def _get_con_abbigliamento(url, **parametri):
    if parametri.get("category") == 363:
        return _Risposta(
            [
                # Also in the uniform: read once, in the first category.
                {
                    "id": 24114,
                    "name": "Calze &#8211; Scout Tech",
                    "permalink": "",
                    "is_in_stock": True,
                    "prices": {"price": "910", "currency_minor_unit": 2},
                    "variations": [],
                },
                {
                    "id": 900,
                    "name": "Micropile Junior Scout Tech",
                    "permalink": "https://www.scoutshopcampania.it/prodotto/micropile/",
                    "is_in_stock": True,
                    "prices": {"price": "3500", "currency_minor_unit": 2},
                    "variations": [],
                },
            ]
        )
    return _get_finto(url, **parametri)


def test_abbigliamento_letto_una_volta(capo):
    letti = sito.leggi(get=_get_con_abbigliamento)
    assert [d["codice_sito"] for d in letti].count(24114) == 1
    calze = next(d for d in letti if d["codice_sito"] == 24114)
    assert calze["categoria"] == CategoriaShop.UNIFORME
    micropile = next(d for d in letti if d["codice_sito"] == 900)
    assert micropile["categoria"] == CategoriaShop.ABBIGLIAMENTO


def test_articolo_tolto_a_mano_resta_fuori(monkeypatch, capo, capogruppo):
    from django.core.management import call_command

    monkeypatch.setattr(sito, "_get", _get_con_abbigliamento)
    sito.applica(_lettura())
    micropile = ArticoloShop.objects.get(codice_sito=900)
    assert micropile.attivo and micropile.categoria == CategoriaShop.ABBIGLIAMENTO
    # Taken away by hand: «Nel catalogo» off.
    dati = {"nome": micropile.nome, "categoria": "ABBIGLIAMENTO", "prezzo": "35", "attivo": False}
    url = f"/api/v1/scoutshop/catalogo/{micropile.pk}"
    assert _json(capo, "put", url, dati).status_code == 200
    # The night does not call it new; «Applica» does not put it back.
    mail.outbox.clear()
    call_command("aggiorna_catalogo_scoutshop")
    assert not [m for m in mail.outbox if "Micropile" in m.body]
    lettura = AggiornamentoCatalogo.objects.first()
    assert "Micropile Junior Scout Tech" not in [
        n["nome"] for n in sito.anteprima(lettura)["nuovi"]
    ]
    sito.applica(lettura)
    micropile.refresh_from_db()
    assert not micropile.attivo
    # Put back by hand, it is in the catalog again.
    assert _json(capo, "put", url, {**dati, "attivo": True}).status_code == 200
    assert ArticoloShop.objects.get(pk=micropile.pk).attivo


def _lettura():
    lettura = AggiornamentoCatalogo.objects.create(letti=sito.leggi())
    return lettura


# --- Text-only lines (DEC-508) ------------------------------------------------------------------


def test_righe_di_solo_testo(capo, genitore, ragazza, reparto, promessa):
    uomo, donna, _junior = _camicie()
    voce = _json(
        capo,
        "post",
        "/api/v1/scoutshop/voci",
        {
            "nome": "Camicia",
            "categoria": "UNIFORME",
            "articoli": [uomo.pk, donna.pk],
            "alternativa": "  Camicia di un fratello, già in casa  ",
        },
    ).json()
    assert voce["alternativa"] == "Camicia di un fratello, già in casa"
    righe = [
        {"voce_id": voce["id"]},
        {"testo": "Scarponcini da trekking"},
        {"articolo_id": promessa.pk},
    ]
    kit = _json(
        capo,
        "post",
        "/api/v1/scoutshop/kit",
        {"nome": "Nuovo", "unita_id": reparto.pk, "righe": righe},
    )
    assert kit.status_code == 201, kit.content
    testo = kit.json()["righe"][1]
    assert (testo["testo"], testo["articolo"], testo["voce"]) == (
        "Scarponcini da trekking",
        None,
        None,
    )
    # A line is one thing: an item, a generic item or a text.
    due = [{"articolo_id": promessa.pk, "testo": "Anche questo"}]
    assert (
        _json(
            capo,
            "post",
            "/api/v1/scoutshop/kit",
            {"nome": "X", "unita_id": reparto.pk, "righe": due},
        ).status_code
        == 400
    )
    vuota = [{"testo": "   "}]
    assert (
        _json(
            capo,
            "post",
            "/api/v1/scoutshop/kit",
            {"nome": "X", "unita_id": reparto.pk, "righe": vuota},
        ).status_code
        == 400
    )
    # The family sees them in the kit.
    dalla_famiglia = _json(genitore, "get", "/api/v1/scoutshop/kit").json()[0]
    assert dalla_famiglia["righe"][1]["testo"] == "Scarponcini da trekking"
    assert (
        dalla_famiglia["righe"][0]["voce"]["alternativa"] == "Camicia di un fratello, già in casa"
    )
    assert ragazza


# --- The site's categories (DEC-509) ------------------------------------------------------------

_CATEGORIE_DEL_SITO = [
    {"id": 339, "parent": 0, "name": "Scout"},
    {"id": 340, "parent": 339, "name": "Uniforme Scout AGESCI"},
    {"id": 349, "parent": 340, "name": "Camicie Scout AGESCI"},
    {"id": 343, "parent": 339, "name": "Distintivi AGESCI"},
    {"id": 355, "parent": 339, "name": "Abbigliamento Scout"},
    {"id": 363, "parent": 0, "name": "Abbigliamento"},
    {"id": 365, "parent": 363, "name": "Abbigliamento Donna"},
    {"id": 360, "parent": 0, "name": "Attrezzatura"},
]


def _get_con_categorie(url, **parametri):
    if url == sito.API_CATEGORIE:
        return _Risposta(_CATEGORIE_DEL_SITO)
    if parametri.get("category") == 355:
        return _Risposta(
            [
                {
                    "id": 11984,
                    "name": "T-shirt Agesci blu/ bianca Adulto",
                    "permalink": "",
                    "is_in_stock": True,
                    "prices": {"price": "1500", "currency_minor_unit": 2},
                    "variations": [],
                },
                # Also in the uniform, read there first.
                {
                    "id": 24114,
                    "name": "Calze &#8211; Scout Tech",
                    "permalink": "",
                    "is_in_stock": True,
                    "prices": {"price": "910", "currency_minor_unit": 2},
                    "variations": [],
                },
            ]
        )
    return _get_con_abbigliamento(url, **parametri)


def test_categorie_lette_dal_sito(capo, monkeypatch):
    monkeypatch.setattr(sito, "_get", _get_con_categorie)
    elenco = _json(capo, "post", "/api/v1/scoutshop/categorie-sito/leggi").json()
    per_codice = {c["codice_sito"]: c for c in elenco}
    # Only the ones read until now are on; the two fixed ones cannot be switched off.
    assert {c["codice_sito"] for c in elenco if c["attiva"]} == {340, 343, 363}
    assert per_codice[340]["fissa"] and per_codice[343]["fissa"]
    assert not per_codice[363]["fissa"]
    # The tab proposed from the nearest known ancestor.
    assert per_codice[349]["categoria"] == "UNIFORME"
    assert per_codice[365]["categoria"] == "ABBIGLIAMENTO"
    assert per_codice[355]["categoria"] == "ALTRO"
    assert per_codice[360]["categoria"] == "ALTRO"
    # Tree order, and who already brings a subcategory.
    assert [c["codice_sito"] for c in elenco][:3] == [363, 365, 360]
    assert per_codice[349]["livello"] == 2 and per_codice[349]["compresa_in"] == (
        "Uniforme Scout AGESCI"
    )
    assert per_codice[365]["compresa_in"] == "Abbigliamento"
    assert per_codice[355]["compresa_in"] == ""
    # A category gone from the site is marked, not deleted.
    monkeypatch.setattr(
        sito,
        "_get",
        lambda url, **p: _Risposta([c for c in _CATEGORIE_DEL_SITO if c["id"] != 360]),
    )
    sito.leggi_categorie()
    assert not CategoriaSitoShop.objects.get(codice_sito=360).sul_sito


def test_categoria_accesa_e_spenta(capo, genitore, monkeypatch):
    monkeypatch.setattr(sito, "_get", _get_con_categorie)
    sito.leggi_categorie()
    url = "/api/v1/scoutshop/categorie-sito"
    # Uniforme and Distintivi are always read.
    fissa = _json(capo, "put", f"{url}/340", {"attiva": False, "categoria": "UNIFORME"})
    assert fissa.status_code == 400
    # Switched on, with its tab: its products are read in it; the one also in the uniform
    # stays in the uniform.
    accesa = _json(capo, "put", f"{url}/355", {"attiva": True, "categoria": "ABBIGLIAMENTO"})
    assert accesa.status_code == 200, accesa.content
    sito.applica(_lettura())
    tshirt = ArticoloShop.objects.get(codice_sito=11984)
    assert tshirt.attivo and tshirt.categoria == CategoriaShop.ABBIGLIAMENTO
    assert ArticoloShop.objects.get(codice_sito=24114).categoria == CategoriaShop.UNIFORME
    # Switched off: its products leave at the next reading; switched on again, they return.
    _json(capo, "put", f"{url}/355", {"attiva": False, "categoria": "ABBIGLIAMENTO"})
    _json(capo, "put", f"{url}/363", {"attiva": False, "categoria": "ABBIGLIAMENTO"})
    sito.applica(_lettura())
    assert not ArticoloShop.objects.get(codice_sito=11984).attivo
    assert not ArticoloShop.objects.get(codice_sito=900).attivo
    assert ArticoloShop.objects.get(codice_sito=24114).attivo
    _json(capo, "put", f"{url}/355", {"attiva": True, "categoria": "ALTRO"})
    sito.applica(_lettura())
    tshirt.refresh_from_db()
    assert tshirt.attivo and tshirt.categoria == CategoriaShop.ALTRO
    # Only who keeps the catalog.
    assert _json(genitore, "get", url).status_code == 403
    assert (
        _json(genitore, "put", f"{url}/355", {"attiva": False, "categoria": "ALTRO"}).status_code
        == 403
    )


def test_categorie_sito_non_risponde(capo, monkeypatch):
    import requests

    def _giu(url, **parametri):
        raise requests.ConnectionError

    monkeypatch.setattr(sito, "_get", _giu)
    risposta = _json(capo, "post", "/api/v1/scoutshop/categorie-sito/leggi")
    assert risposta.status_code == 502
    # The list already there stays.
    assert CategoriaSitoShop.objects.filter(attiva=True).count() == 3


def test_limite_alle_richieste_di_una_famiglia(accesa, promessa, genitore, ragazza, capo):
    riga = {"persona_id": ragazza.pk, "articolo_id": promessa.pk, "quantita": 1}

    def manda(chi, url, dati):
        client = Client()
        client.force_login(chi.utente)
        return client.post(f"/api/v1/scoutshop/{url}", dati, content_type="application/json")

    # A whole cart counts as one.
    assert manda(genitore, "carrello", {"righe": [riga] * 30}).status_code == 201
    assert {manda(genitore, "richieste", riga).status_code for _ in range(29)} == {201}
    for url, dati in (("richieste", riga), ("carrello", {"righe": [riga]})):
        troppe = manda(genitore, url, dati)
        assert troppe.status_code == 429 and "aspetta" in troppe.json()["detail"]
    # The staff writes those of many families, and nobody is told: no limit.
    assert {manda(capo, "richieste", riga).status_code for _ in range(35)} == {201}
