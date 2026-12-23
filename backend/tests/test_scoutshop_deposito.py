"""The stocks of the ScoutShop items (DEC-543): requests served from them, split between the
stock and the order, what the families see (nothing), the count by hand and with Excel."""

import io
from decimal import Decimal

import pytest
from django.core import mail
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import load_workbook

from apps.core.euro import euro
from apps.diritti.servizi import fascicolo
from apps.impostazioni import funzioni
from apps.organizzazione import servizi as organizzazione
from apps.organizzazione.models import Composizione, TipoUnita, Unita
from apps.scoutshop import deposito
from apps.scoutshop.models import ArticoloShop, MovimentoScorta, RichiestaShop, SogliaScorta
from tests import test_scoutshop as ordini
from tests.test_scoutshop import OGGI, _chiedi, _client, _json, _per_unita

# The fixtures of the orders' tests.
accesa = ordini.accesa
banca = ordini.banca
branco = ordini.branco
camicia = ordini.camicia
distintivo_gruppo = ordini.distintivo_gruppo
promessa = ordini.promessa

pytestmark = pytest.mark.django_db
URL = "/api/v1/scoutshop"


def _metti(articolo, unita, pezzi, taglia=""):
    MovimentoScorta.objects.create(
        articolo=articolo, unita=unita, taglia=taglia, quantita=pezzi, motivo="Conteggio"
    )


def _conferma(chi, rid, unita=0, gruppo=0, quando="CONSEGNA", **altro):
    corpo = {"quando_pagare": quando, "da_dove": {"unita": unita, "gruppo": gruppo}, **altro}
    return _json(chi, "post", f"{URL}/richieste/{rid}/conferma", corpo)


def _fai(chi, rid, azione, dati=None):
    return _json(chi, "post", f"{URL}/richieste/{rid}/{azione}", dati)


def _gestione(chi):
    return {r["id"]: r for r in _json(chi, "get", f"{URL}/gestione").json()["richieste"]}


def _ordina(chi, ids, cassa):
    return _json(
        chi,
        "post",
        f"{URL}/ordini",
        {"richieste": ids, "data": str(OGGI), "importo": "10", "cassa_id": cassa.pk},
    )


@pytest.fixture
def gemello(gruppo):
    return Unita.objects.create(
        gruppo=gruppo,
        nome="Secondo",
        tipo=TipoUnita.REPARTO,
        composizione=Composizione.MISTA,
        codice_unita="G",
        progressivo=9,
    )


# --- Who -----------------------------------------------------------------------------------


def test_solo_i_capi_vedono_il_deposito(
    promessa, capo, capogruppo, csq, ragazza, genitore, estraneo, branco
):
    for chi, atteso in (
        (capo, 200),
        (capogruppo, 200),
        (csq, 403),
        (ragazza, 403),
        (genitore, 403),
        (estraneo, 403),
    ):
        if not chi.utente_id:
            continue
        righe = {
            "righe": [{"articolo_id": promessa.pk, "prima": 0}],
            "motivo": "Conteggio",
        }
        sposta = {"articolo_id": promessa.pk, "a_unita_id": branco.pk, "quantita": 1}
        assert _json(chi, "get", f"{URL}/depositi").status_code == atteso
        assert _json(chi, "get", f"{URL}/deposito").status_code == atteso
        assert _client(chi).get(f"{URL}/deposito.xlsx").status_code == atteso
        movimenti = f"{URL}/deposito/movimenti?articolo_id={promessa.pk}"
        assert _json(chi, "get", movimenti).status_code == atteso
        assert _json(chi, "post", f"{URL}/deposito/conteggio", righe).status_code == atteso
        if atteso == 403:
            assert _json(chi, "post", f"{URL}/deposito/sposta", sposta).status_code == 403
            assert _client(chi).post(f"{URL}/deposito/anteprima").status_code in (403, 422)
        io_ = _json(chi, "get", "/api/v1/io").json()
        assert io_["scoutshop_deposito"] is (atteso == 200)


def test_spento_non_risponde(capo):
    funzioni.imposta(funzioni.SCOUTSHOP, False)
    assert _json(capo, "get", f"{URL}/deposito").status_code == 404


def test_un_capo_conta_e_sposta_in_ogni_deposito(promessa, capo, reparto, branco):
    # The branco is not the capo's unit: every capo does everything.
    corpo = {
        "unita_id": branco.pk,
        "righe": [{"articolo_id": promessa.pk, "prima": 0, "pezzi": 7, "soglia": 3}],
        "motivo": "Conteggio in sede",
    }
    assert _json(capo, "post", f"{URL}/deposito/conteggio", corpo).json() == {"cambiate": 1}
    # Counted by someone else in the meantime: refused.
    di_nuovo = _json(capo, "post", f"{URL}/deposito/conteggio", corpo)
    assert di_nuovo.status_code == 400 and "nel frattempo" in di_nuovo.json()["detail"]
    sposta = {
        "articolo_id": promessa.pk,
        "da_unita_id": branco.pk,
        "a_unita_id": None,
        "quantita": 5,
    }
    risposta = _json(capo, "post", f"{URL}/deposito/sposta", sposta)
    assert risposta.status_code == 200, risposta.content
    riga = next(r for r in risposta.json()["righe"] if r["articolo_id"] == promessa.pk)
    assert (riga["pezzi"], riga["soglia"]) == (2, 3)
    assert deposito.pezzi(promessa) == 5
    assert _json(capo, "post", f"{URL}/deposito/sposta", sposta).status_code == 400
    movimenti = _json(
        capo,
        "get",
        f"{URL}/deposito/movimenti?articolo_id={promessa.pk}&unita_id={branco.pk}",
    ).json()
    assert [m["quantita"] for m in movimenti] == [-5, 7]
    assert movimenti[1]["da"] == f"{capo.nome} {capo.cognome}"


def test_conteggio_rifiutato(promessa, camicia, capo):
    riga = {"articolo_id": promessa.pk, "prima": 0, "pezzi": 1}
    for righe, motivo in (
        ([riga], " "),
        ([riga, riga], "x"),
        ([{**riga, "pezzi": -1}], "x"),
        ([{**riga, "articolo_id": camicia.pk, "taglia": "XXL"}], "x"),
        ([{**riga, "articolo_id": 99999}], "x"),
    ):
        corpo = {"righe": righe, "motivo": motivo}
        assert _json(capo, "post", f"{URL}/deposito/conteggio", corpo).status_code == 400
    assert not MovimentoScorta.objects.exists()


# --- Requests ------------------------------------------------------------------------------


def test_proposta_prima_l_unita_poi_il_gruppo(camicia, genitore, ragazza, capo, reparto):
    _metti(camicia, reparto, 1, "S")
    _metti(camicia, None, 1, "S")
    _metti(camicia, None, 9, "XS")
    prima = _chiedi(genitore, ragazza, camicia, "S", quantita=3).json()["id"]
    dopo = _chiedi(genitore, ragazza, camicia, "S").json()["id"]
    viste = _gestione(capo)
    proposta = viste[prima]["provenienza"]
    assert (proposta["da_unita"], proposta["da_gruppo"]) == (1, 1)
    # The second finds the pieces already proposed to who asked first.
    altra = viste[dopo]["provenienza"]
    assert (altra["liberi_unita"], altra["da_unita"], altra["da_gruppo"]) == (1, 0, 0)


def test_dal_deposito_senza_ordine(
    camicia, genitore, ragazza, capo, reparto, banca, django_capture_on_commit_callbacks
):
    _metti(camicia, reparto, 2, "S")
    rid = _chiedi(genitore, ragazza, camicia, "S", quantita=2).json()["id"]
    altra = _chiedi(genitore, ragazza, camicia, "S").json()["id"]
    assert _conferma(capo, rid, unita=2).status_code == 200
    # Booked: nobody else takes them, and they do not move.
    troppi = _conferma(capo, altra, unita=1)
    assert troppi.status_code == 400 and "abbastanza pezzi" in troppi.json()["detail"]
    with pytest.raises(ValidationError):
        deposito.sposta(camicia, "S", reparto, None, 1, None)
    assert not _json(capo, "get", f"{URL}/elenco").json()["righe"]
    assert _ordina(capo, [rid], banca).status_code == 400
    assert _fai(capo, rid, "mancante").status_code == 400
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        assert _fai(capo, rid, "pronta").status_code == 200
    assert [m.to for m in mail.outbox] == [[genitore.utente.email]]
    assert "deposito" not in (mail.outbox[0].subject + mail.outbox[0].body).lower()
    assert _fai(capo, rid, "consegnata").status_code == 200
    assert _fai(capo, rid, "consegnata").status_code == 400  # once only
    assert deposito.pezzi(camicia, "S", reparto) == 0
    uscita = MovimentoScorta.objects.get(quantita=-2)
    assert ragazza.nome not in uscita.motivo
    assert RichiestaShop.objects.get(pk=rid).quota.importo == Decimal("53.80")


def test_annullata_libera_i_pezzi(camicia, genitore, ragazza, capo, reparto):
    _metti(camicia, reparto, 1, "S")
    rid = _chiedi(genitore, ragazza, camicia, "S").json()["id"]
    _conferma(capo, rid, unita=1)
    _fai(capo, rid, "pronta")
    assert _fai(capo, rid, "annulla", {"motivo": "Non serve più"}).status_code == 200
    assert deposito.Conti().disponibili(camicia.pk, "S", reparto) == 1


def test_senza_scelta_si_ordina(camicia, genitore, ragazza, capo, reparto):
    _metti(camicia, reparto, 5, "S")
    rid = _chiedi(genitore, ragazza, camicia, "S").json()["id"]
    risposta = _fai(capo, rid, "conferma", {"quando_pagare": "CONSEGNA"})
    assert risposta.json()["dal_deposito"] is False
    # Changed after the confirmation: from the stock, and back.
    risposta = _fai(capo, rid, "provenienza", {"unita": 1})
    assert risposta.status_code == 200 and risposta.json()[0]["dal_deposito"]
    risposta = _fai(capo, rid, "provenienza", {})
    assert not risposta.json()[0]["dal_deposito"]
    assert _fai(genitore, rid, "provenienza", {}).status_code == 404


CHIAVI_DEL_DEPOSITO = {
    "dal_deposito",
    "nome_deposito",
    "per_deposito",
    "divisa",
    "provenienza",
    "del_gruppo",
}


def test_divisa_per_la_famiglia_e_una_sola(
    camicia, genitore, ragazza, capo, reparto, banca, django_capture_on_commit_callbacks
):
    _metti(camicia, reparto, 3, "S")
    rid = _chiedi(genitore, ragazza, camicia, "S", quantita=5).json()["id"]
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _conferma(capo, rid, unita=3, quando="SUBITO", scadenza=str(OGGI))
    assert risposta.status_code == 200, risposta.content
    parti = {r.dal_deposito: r for r in RichiestaShop.objects.all()}
    assert (parti[True].quantita, parti[False].quantita) == (3, 2)
    # One fee and one message with every piece.
    assert parti[True].quota == parti[False].quota
    assert parti[True].quota.importo == Decimal("134.50")
    assert len(mail.outbox) == 1
    assert "(5 pezzi)" in mail.outbox[0].body and "134,50" in mail.outbox[0].body

    def sua():
        dati = _json(genitore, "get", f"{URL}/mie").json()["richieste"]
        assert len(dati) == 1
        assert not CHIAVI_DEL_DEPOSITO & set(dati[0])
        return dati[0]

    vista = sua()
    assert (vista["id"], vista["quantita"], vista["stato"]) == (rid, 5, "CONFERMATA")
    assert (vista["totale"], vista["da_pagare"]) == ("134.50", "134.50")
    assert vista["articoli_nella_quota"] == 1
    # The part in stock is ready: nothing for the family until every piece is.
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        assert _fai(capo, parti[True].pk, "pronta").status_code == 200
    assert not mail.outbox and sua()["stato"] == "CONFERMATA"
    assert _ordina(capo, [parti[False].pk], banca).status_code == 201
    assert sua()["stato"] == "ORDINATA"
    # Delivered in two goes.
    assert _fai(capo, parti[True].pk, "consegnata").status_code == 200
    vista = sua()
    assert (vista["stato"], vista["consegnati"], vista["quantita"]) == ("ORDINATA", 3, 5)
    with django_capture_on_commit_callbacks(execute=True):
        assert _fai(capo, parti[False].pk, "pronta").status_code == 200
    assert len(mail.outbox) == 1 and "(2 di 5 pezzi)" in mail.outbox[0].body
    assert sua()["stato"] == "PRONTA"
    assert _fai(capo, parti[False].pk, "consegnata").status_code == 200
    vista = sua()
    assert (vista["stato"], vista["consegnati"]) == ("CONSEGNATA", 0)
    # The full export says the same.
    ordini = fascicolo(ragazza)["ordini_scoutshop"]
    assert [(o["Quantità"], o["Stato"]) for o in ordini] == [(5, "Consegnata")]


def test_pronta_quando_arriva_l_ultima_parte_consegnando_l_altra(
    camicia, genitore, ragazza, capo, reparto, banca, django_capture_on_commit_callbacks
):
    _metti(camicia, reparto, 1, "S")
    rid = _chiedi(genitore, ragazza, camicia, "S", quantita=2).json()["id"]
    _conferma(capo, rid, unita=1)
    parti = {r.dal_deposito: r.pk for r in RichiestaShop.objects.all()}
    _ordina(capo, [parti[False]], banca)
    _fai(capo, parti[True], "pronta")
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        assert _fai(capo, parti[False], "consegnata").status_code == 200
    assert len(mail.outbox) == 1
    testo = " ".join(mail.outbox[0].body.split())
    assert "(1 di 2 pezzi) - pronti per il ritiro altri 1" in testo
    assert "Resta da pagare 26,90" in testo


def test_pronte_e_consegnate_insieme_una_email_per_famiglia(
    camicia,
    promessa,
    genitore,
    ragazza,
    capo,
    reparto,
    estraneo,
    django_capture_on_commit_callbacks,
):
    _metti(camicia, reparto, 3, "S")
    _metti(promessa, reparto, 5)
    prima = _chiedi(genitore, ragazza, camicia, "S").json()["id"]
    seconda = _chiedi(genitore, ragazza, promessa, quantita=2).json()["id"]
    assert _json(capo, "get", "/api/v1/io").json()["scoutshop_da_confermare"] == 2
    assert _json(genitore, "get", "/api/v1/io").json()["scoutshop_da_confermare"] == 0
    _conferma(capo, prima, unita=1)
    assert _json(capo, "get", "/api/v1/io").json()["scoutshop_da_confermare"] == 1
    _conferma(capo, seconda, unita=2)
    # What the unit needs goes along, with nobody to tell.
    reparto_id = reparto.pk
    corpo = {"unita_id": reparto_id, "articolo_id": promessa.pk, "taglia": "", "quantita": 1}
    della_unita = _json(capo, "post", f"{URL}/richieste-unita", corpo).json()["id"]
    _fai(capo, della_unita, "provenienza", {"unita": 1, "gruppo": 0})
    ids = {"richieste": [prima, seconda]}
    for chi in (genitore, estraneo):
        assert _json(chi, "post", f"{URL}/pronte", ids).status_code in (403, 404)
        assert _json(chi, "post", f"{URL}/consegne", ids).status_code in (403, 404)
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _json(capo, "post", f"{URL}/pronte", ids)
    assert [r["stato"] for r in risposta.json()] == ["PRONTA", "PRONTA"]
    assert len(mail.outbox) == 1
    testo = " ".join(mail.outbox[0].body.split())
    assert "Camicia" in testo and "(2 pezzi)" in testo and "deposito" not in testo
    # All or none: one is already ready, nothing changes.
    assert _json(capo, "post", f"{URL}/pronte", ids).status_code == 400
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _json(
            capo, "post", f"{URL}/consegne", {"richieste": [prima, seconda, della_unita]}
        )
    assert risposta.status_code == 200, risposta.content
    assert len(mail.outbox) == 1
    testo = " ".join(mail.outbox[0].body.split())
    quote = {r.quota for r in RichiestaShop.objects.filter(pk__in=[prima, seconda])}
    assert len(quote) == 1
    assert f"Resta da pagare {euro(quote.pop().importo)}" in testo
    assert deposito.pezzi(promessa, "", reparto) == 2


def test_pronte_insieme_o_tutte_o_nessuna(
    camicia, genitore, ragazza, capo, reparto, django_capture_on_commit_callbacks
):
    _metti(camicia, reparto, 2, "S")
    ids = [_chiedi(genitore, ragazza, camicia, "S").json()["id"] for _ in range(2)]
    for rid in ids:
        _conferma(capo, rid, unita=1)
    _metti(camicia, reparto, -1, "S")  # one got lost
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        for azione in ("pronte", "consegne"):
            risposta = _json(capo, "post", f"{URL}/{azione}", {"richieste": ids})
            assert risposta.status_code == 400 and "solo" in risposta.json()["detail"]
        assert _json(capo, "post", f"{URL}/pronte", {"richieste": []}).status_code == 400
    assert not mail.outbox
    assert {r.stato for r in RichiestaShop.objects.all()} == {"CONFERMATA"}
    assert deposito.pezzi(camicia, "S", reparto) == 1


def test_parte_mancante_la_famiglia_sceglie_sulla_richiesta(
    camicia, genitore, ragazza, capo, reparto
):
    _metti(camicia, reparto, 1, "S")
    rid = _chiedi(genitore, ragazza, camicia, "S", quantita=3).json()["id"]
    _conferma(capo, rid, unita=1, quando="SUBITO", scadenza=str(OGGI))
    ordine = RichiestaShop.objects.get(dal_deposito=False)
    assert ordine.pk != rid
    assert _fai(capo, ordine.pk, "mancante").status_code == 200
    vista = _json(genitore, "get", f"{URL}/mie").json()["richieste"][0]
    assert vista["pezzi_mancanti"] == 2 and vista["mancante_il"]
    risposta = _fai(genitore, rid, "scelta", {"scelta": "ANNULLA"})
    assert risposta.status_code == 200, risposta.content
    # Only the missing part goes, and the fee goes down with it.
    assert risposta.json()["quantita"] == 1 and risposta.json()["totale"] == "26.90"
    assert not CHIAVI_DEL_DEPOSITO & set(risposta.json())
    prima = RichiestaShop.objects.get(pk=rid)
    assert prima.stato == "CONFERMATA" and prima.quota.importo == Decimal("26.90")


def test_prezzo_uno_solo_per_la_richiesta_divisa(camicia, genitore, ragazza, capo, reparto):
    _metti(camicia, reparto, 1, "S")
    rid = _chiedi(genitore, ragazza, camicia, "S", quantita=2).json()["id"]
    _conferma(capo, rid, unita=1, quando="SUBITO", scadenza=str(OGGI))
    assert _fai(capo, rid, "prezzo", {"prezzo": "20", "motivo": "Listino"}).status_code == 200
    assert {r.prezzo for r in RichiestaShop.objects.all()} == {Decimal("20.00")}
    assert RichiestaShop.objects.get(pk=rid).quota.importo == Decimal("40.00")


def test_conferme_insieme_non_prenotano_due_volte(camicia, genitore, ragazza, capo, reparto):
    _metti(camicia, reparto, 1, "S")
    ids = [_chiedi(genitore, ragazza, camicia, "S").json()["id"] for _ in range(2)]

    def corpo(*pezzi):
        return {
            "richieste": [
                {"id": i, "da_dove": {"unita": n}} for i, n in zip(ids, pezzi, strict=True)
            ],
            "quando_pagare": "CONSEGNA",
        }

    assert _json(capo, "post", f"{URL}/conferme", corpo(1, 1)).status_code == 400
    assert not RichiestaShop.objects.filter(stato="CONFERMATA").exists()
    risposta = _json(capo, "post", f"{URL}/conferme", corpo(1, 0))
    assert [r["dal_deposito"] for r in risposta.json()] == [True, False]


def test_ordine_per_il_deposito_dell_unita(promessa, capo, reparto, banca):
    corpo = {
        "unita_id": reparto.pk,
        "articolo_id": promessa.pk,
        "quantita": 30,
        "per_deposito": True,
    }
    risposta = _json(capo, "post", f"{URL}/richieste-unita", corpo)
    assert risposta.status_code == 201 and risposta.json()["per_deposito"]
    rid = risposta.json()["id"]
    assert _fai(capo, rid, "provenienza", {}).status_code == 400
    SogliaScorta.objects.create(articolo=promessa, unita=reparto, pezzi=10)
    da_ricomprare = _json(capo, "get", f"{URL}/elenco").json()["da_ricomprare"]
    assert [d["deposito"] for d in da_ricomprare] == [str(reparto)]
    assert _ordina(capo, [rid], banca).status_code == 201
    # On its way: no longer to buy again.
    assert not _json(capo, "get", f"{URL}/elenco").json()["da_ricomprare"]
    assert _fai(capo, rid, "consegnata").status_code == 200
    assert deposito.pezzi(promessa, "", reparto) == 30
    assert deposito.pezzi(promessa) == 0


def test_la_richiesta_dell_unita_dal_deposito(promessa, capo, reparto):
    _metti(promessa, None, 6)
    rid = _per_unita(capo, reparto, promessa, quantita=10).json()["id"]
    parti = _fai(capo, rid, "provenienza", {"gruppo": 6}).json()
    assert [(p["quantita"], p["dal_deposito"]) for p in parti] == [(6, True), (4, False)]
    assert _fai(capo, rid, "consegnata").status_code == 200
    assert deposito.pezzi(promessa) == 0


# --- What the families see ---------------------------------------------------------------------


def test_le_famiglie_sanno_solo_degli_articoli_del_gruppo(
    distintivo_gruppo, camicia, genitore, reparto
):
    _metti(camicia, None, 4, "S")

    def visti():
        catalogo = _json(genitore, "get", f"{URL}/catalogo").json()
        assert not any("pezzi" in k or "scorta" in k for a in catalogo for k in a)
        return {a["id"]: a["in_deposito"] for a in catalogo}

    assert visti() == {distintivo_gruppo.pk: False, camicia.pk: False}
    _metti(distintivo_gruppo, None, 4)
    assert visti() == {distintivo_gruppo.pk: True, camicia.pk: False}


# --- Linked units ------------------------------------------------------------------------------


def test_unita_collegate_un_solo_deposito(promessa, camicia, capo, reparto, gemello):
    primo, secondo = sorted((reparto, gemello), key=lambda u: u.pk)
    _metti(promessa, primo, 2)
    _metti(promessa, secondo, 3)
    SogliaScorta.objects.create(articolo=promessa, unita=secondo, pezzi=4)
    prenotata = RichiestaShop.objects.create(
        unita=secondo,
        articolo=promessa,
        nome_articolo=promessa.nome,
        quantita=1,
        prezzo="2.50",
        stato="CONFERMATA",
        dal_deposito=True,
        deposito=secondo,
    )
    organizzazione.collega(reparto, gemello)
    primo.refresh_from_db()
    secondo.refresh_from_db()
    assert deposito.deposito_di(secondo) == primo == deposito.deposito_di(primo)
    conti = deposito.Conti()
    assert conti.pezzi[(promessa.pk, "", primo.pk)] == 5
    assert conti.disponibili(promessa.pk, "", primo) == 4
    prenotata.refresh_from_db()
    assert prenotata.deposito == primo
    assert SogliaScorta.objects.get().unita == primo
    nomi = [d["nome"] for d in _json(capo, "get", f"{URL}/depositi").json()]
    assert nomi[0] == "Gruppo"
    assert sum(str(primo) in n for n in nomi) == 1 and f"{primo} e {secondo}" in nomi
    # Unlinked: everything stays with the first.
    reparto.refresh_from_db()
    organizzazione.collega(reparto, None)
    assert deposito.pezzi(promessa, "", primo) == 5


# --- Excel -------------------------------------------------------------------------------------


def _scarica(chi, unita=None):
    risposta = _client(chi).get(f"{URL}/deposito.xlsx" + (f"?unita_id={unita.pk}" if unita else ""))
    assert risposta.status_code == 200
    return load_workbook(io.BytesIO(risposta.content))


def _carica(chi, libro, unita=None):
    uscita = io.BytesIO()
    libro.save(uscita)
    dati = {"file": SimpleUploadedFile("deposito.xlsx", uscita.getvalue())}
    if unita:
        dati["unita_id"] = unita.pk
    return _client(chi).post(f"{URL}/deposito/anteprima", dati)


def _riga(foglio, nome, taglia=None):
    for riga in foglio.iter_rows(min_row=2):
        if riga[3].value == nome and (riga[4].value or "") == (taglia or ""):
            return riga
    raise AssertionError(nome)


def test_excel_andata_e_ritorno(camicia, promessa, capo, reparto):
    _metti(camicia, reparto, 4, "S")
    libro = _scarica(capo, reparto)
    assert libro.sheetnames == ["Istruzioni", "Uniforme", "Distintivi"]
    assert _carica(capo, libro, reparto).json() == {"differenze": [], "non_riconosciute": 0}
    s = _riga(libro["Uniforme"], camicia.nome, "S")
    assert s[5].value == 4
    s[5].value = 0
    xs = _riga(libro["Uniforme"], camicia.nome, "XS")
    assert xs[5].value is None
    xs[6].value = 2
    _riga(libro["Distintivi"], promessa.nome)[5].value = "12"
    # Another stock's file is refused.
    assert "altro deposito" in _carica(capo, libro).json()["detail"]
    # A piece goes out after the download: told in the preview.
    _metti(camicia, reparto, -1, "S")
    anteprima = _carica(capo, libro, reparto)
    assert anteprima.status_code == 200, anteprima.content
    differenze = anteprima.json()["differenze"]
    viste = {
        (d["nome_articolo"], d["taglia"]): (d["prima"], d["pezzi"], d["soglia"], d["cambiato"])
        for d in differenze
    }
    assert viste == {
        (camicia.nome, "S"): (3, 0, None, True),
        (camicia.nome, "XS"): (0, None, 2, False),
        (promessa.nome, ""): (0, 12, None, False),
    }
    assert deposito.pezzi(promessa, "", reparto) == 0  # only a preview
    corpo = {
        "unita_id": reparto.pk,
        "motivo": "File Excel",
        "righe": [
            {k: d[k] for k in ("articolo_id", "taglia", "prima", "pezzi", "soglia")}
            for d in differenze
        ],
    }
    risposta = _json(capo, "post", f"{URL}/deposito/conteggio", corpo)
    assert risposta.json() == {"cambiate": 3}
    assert deposito.pezzi(camicia, "S", reparto) == 0
    assert deposito.pezzi(promessa, "", reparto) == 12


def test_excel_sbagliato(camicia, capo):
    libro = _scarica(capo)
    _riga(libro["Uniforme"], camicia.nome, "S")[5].value = "tanti"
    risposta = _carica(capo, libro)
    assert risposta.status_code == 400 and "numero intero" in risposta.json()["detail"]
    altro = SimpleUploadedFile("a.xlsx", b"non un file excel")
    risposta = _client(capo).post(f"{URL}/deposito/anteprima", {"file": altro})
    assert risposta.status_code == 400 and "Non riconosco" in risposta.json()["detail"]


def test_un_nome_non_diventa_una_formula(capo):
    ArticoloShop.objects.create(categoria="ALTRO", nome="=1+1", prezzo="1")
    riga = _riga(_scarica(capo)["Altro"], "=1+1")
    assert riga[3].data_type == "s"


def test_fuori_catalogo_resta_visibile_finche_ce_ne_sono(camicia, capo):
    _metti(camicia, None, 2, "Vecchia")
    camicia.attivo = False
    camicia.save()
    righe = _json(capo, "get", f"{URL}/deposito").json()["righe"]
    assert [(r["taglia"], r["pezzi"], r["attivo"]) for r in righe] == [("Vecchia", 2, False)]
