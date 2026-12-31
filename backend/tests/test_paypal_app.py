"""Paying with PayPal inside the app (DEC-533). PayPal is a double at the level of `requests`:
no call ever leaves the tests."""

import json
import logging
import uuid
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
import requests
from django.core import mail
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.anagrafica.models import Appartenenza, RelazioneTutela, RuoloAppartenenza
from apps.cassa.catalogo import QUOTA_PAYPAL, TRATTENUTA_PAYPAL
from apps.cassa.models import Cassa, Movimento, TipoCassa
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy
from apps.quote import pagamenti_paypal, paypal, servizi
from apps.quote.models import (
    CategoriaQuota,
    CollegamentoPayPal,
    Destinatari,
    EventoPayPal,
    MetodoPagamento,
    OrdinePayPal,
    Pagamento,
    Quota,
    Restituzione,
    RimborsoPayPal,
    StatoOrdine,
    StatoRimborso,
    TipoQuota,
)
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa
from tests.estratto_sintetico import costruisci_paypal, movimento_paypal

pytestmark = pytest.mark.django_db

API = "/api/v1"
GENNAIO = date(2026, 1, 15)


class Risposta:
    def __init__(self, stato, dati=None):
        self.status_code, self._dati = stato, dati

    def json(self):
        if self._dati is None:
            raise ValueError
        return self._dati


def rifiuto(motivo, stato=422):
    return Risposta(stato, {"name": "UNPROCESSABLE_ENTITY", "details": [{"issue": motivo}]})


def euro(valore):
    return {"currency_code": "EUR", "value": str(valore)}


class PayPalFinto:
    """Answers with the fields of PayPal's OpenAPI files; remembers what was asked."""

    def __init__(self):
        self.chiamate = []
        self.ordini = {}
        self.catture = {}
        self.rimborsi = {}
        self.commissione = Decimal("1.61")
        self.stato_cattura = "COMPLETED"
        self.stato_rimborso = "COMPLETED"
        self.firma = "SUCCESS"
        self.credenziali_buone = True
        self.prossima = {}  # path fragment -> answer or exception, once

    def quante(self, frammento):
        return sum(1 for c in self.chiamate if frammento in c["url"])

    def ultima(self, frammento):
        return [c for c in self.chiamate if frammento in c["url"]][-1]

    def __call__(self, metodo, url, **opzioni):
        self.chiamate.append({"metodo": metodo, "url": url, **opzioni})
        for frammento, esito in list(self.prossima.items()):
            if frammento in url:
                del self.prossima[frammento]
                if isinstance(esito, Exception):
                    raise esito
                return esito
        if url.endswith("/v1/oauth2/token"):
            if not self.credenziali_buone:
                return Risposta(401, {"error": "invalid_client"})
            return Risposta(200, {"access_token": "T", "expires_in": 32400})
        dati = json.loads(opzioni["data"]) if opzioni.get("data") else {}
        chiave = opzioni["headers"].get("PayPal-Request-Id")
        parti = url.split("paypal.com")[1].strip("/").split("/")
        if parti[:3] == ["v1", "notifications", "webhooks-event-types"]:
            return Risposta(
                200,
                {"event_types": [{"name": e} for e in paypal.EVENTI if "DENIED" not in e]},
            )
        if parti[:3] == ["v1", "notifications", "webhooks"]:
            if metodo == "GET":
                return Risposta(200, {"webhooks": []})
            if metodo == "DELETE":
                return Risposta(204)
            return Risposta(201, {"id": "AVV1"})
        if parti[-1] == "verify-webhook-signature":
            return Risposta(200, {"verification_status": self.firma})
        if parti == ["v2", "checkout", "orders"]:
            numero = f"ORD{len(self.ordini) + 1}"
            self.ordini[numero] = {
                "id": numero,
                "status": "PAYER_ACTION_REQUIRED",
                "purchase_units": dati["purchase_units"],
            }
            link = [{"rel": "payer-action", "href": f"https://paypal.invalid/{numero}"}]
            return Risposta(200, {"id": numero, "links": link})
        if parti[:3] == ["v2", "checkout", "orders"]:
            ordine = self.ordini[parti[3]]
            if parti[-1] != "capture":
                return Risposta(200, ordine)
            unita = ordine["purchase_units"][0]
            if "payments" not in unita:
                if ordine["status"] != "APPROVED":
                    return rifiuto("ORDER_NOT_APPROVED")
                unita["payments"] = {"captures": [self._cattura(ordine, unita)]}
                ordine["status"] = "COMPLETED"
                ordine["chiave"] = chiave
            elif ordine["chiave"] != chiave:
                return rifiuto("ORDER_ALREADY_CAPTURED")
            return Risposta(201, ordine)
        if parti[:3] == ["v2", "payments", "captures"]:
            cattura = self.catture[parti[3]]
            if parti[-1] != "refund":
                return Risposta(200, cattura)
            if chiave not in self.rimborsi:
                self.rimborsi[chiave] = {
                    "id": f"RIM{len(self.rimborsi) + 1}",
                    "status": self.stato_rimborso,
                    "seller_payable_breakdown": {
                        "gross_amount": dati["amount"],
                        "paypal_fee": euro("0.50"),
                    },
                }
            return Risposta(201, self.rimborsi[chiave])
        if parti[:3] == ["v2", "payments", "refunds"]:
            return Risposta(200, next(r for r in self.rimborsi.values() if r["id"] == parti[3]))
        raise AssertionError(url)

    def _cattura(self, ordine, unita):
        lordo = Decimal(unita["amount"]["value"])
        presa = {
            "id": f"CAT{len(self.catture) + 1}",
            "status": self.stato_cattura,
            "amount": unita["amount"],
            "custom_id": unita["custom_id"],
        }
        if self.stato_cattura == "COMPLETED":
            self._conti(presa, lordo)
        self.catture[presa["id"]] = presa
        return presa

    def _conti(self, presa, lordo):
        presa["seller_receivable_breakdown"] = {
            "gross_amount": euro(lordo),
            "paypal_fee": euro(self.commissione),
            "net_amount": euro(lordo - self.commissione),
        }

    def approva(self, ordine):
        self.ordini[ordine.ordine_id]["status"] = "APPROVED"

    def conclude(self, cattura_id, stato):
        presa = self.catture[cattura_id]
        presa["status"] = stato
        if stato == "COMPLETED":
            self._conti(presa, Decimal(presa["amount"]["value"]))


@pytest.fixture
def finto():
    paypal.dimentica_accessi()
    doppio = PayPalFinto()
    with patch.object(paypal.requests, "request", doppio):
        yield doppio
    paypal.dimentica_accessi()


@pytest.fixture
def tesoriere(coca, gruppo):
    persona = crea_capo("Teresa", "Tesoriera", "tg@example.invalid")
    Incarico.objects.create(
        persona=persona,
        ruolo=RuoloIncarico.TESORIERE_GRUPPO,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    return persona


@pytest.fixture
def conto(gruppo):
    return Cassa.objects.create(
        nome="PayPal",
        tipo=TipoCassa.PAYPAL,
        saldo_iniziale=Decimal("0"),
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def collegato(finto, conto, tesoriere, gruppo, settings):
    settings.FRONTEND_URL = "https://qdc.example.invalid"
    # Most tests use PayPal's exact fee; the group's rule is tried on its own (DEC-539).
    gruppo.paypal_commissione_esatta = True
    gruppo.save(update_fields=["paypal_commissione_esatta"])
    pagamenti_paypal.collega("REALE", "CLIENTE", "SEGRETO", tesoriere.utente)
    return CollegamentoPayPal.objects.get()


def _quota(persona, importo="35", nome="Censimento"):
    tipo, _ = TipoQuota.objects.get_or_create(
        nome=nome,
        defaults={
            "categoria": CategoriaQuota.CENSIMENTO,
            "anno": 2026,
            "importo": Decimal(importo),
            "destinatari": Destinatari.TUTTI,
            "scadenza": date(2025, 11, 30),
        },
    )
    return Quota.objects.create(
        tipo=tipo,
        persona=persona,
        periodo=GENNAIO,
        importo=Decimal(importo),
        scadenza=date(2025, 11, 30),
    )


@pytest.fixture
def quota(ragazza, genitore):
    return _quota(ragazza)


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi if isinstance(chi, User) else chi.utente)
    return client


def _post(chi, percorso, dati=None):
    return _client(chi).post(f"{API}{percorso}", dati or {}, content_type="application/json")


def _paga(chi, *quote):
    return _post(chi, "/pagamenti-paypal", {"quote": [q.pk for q in quote]})


def _ordine(chi, *quote) -> OrdinePayPal:
    risposta = _paga(chi, *quote)
    assert risposta.status_code == 201, risposta.content
    return OrdinePayPal.objects.get(riferimento=risposta.json()["riferimento"])


def _torna(chi, ordine):
    risposta = _post(chi, f"/pagamenti-paypal/{ordine.riferimento}/cattura")
    assert risposta.status_code == 200, risposta.content
    ordine.refresh_from_db()
    return risposta.json()


def _pagato(finto, chi, *quote) -> OrdinePayPal:
    ordine = _ordine(chi, *quote)
    finto.approva(ordine)
    _torna(chi, ordine)
    assert ordine.stato == StatoOrdine.COMPLETATO
    return ordine


def _avviso(tipo, risorsa, evento_id=None):
    intestazioni = {n: "x" for n in paypal.INTESTAZIONI_AVVISO.values()}
    corpo = {"id": evento_id or str(uuid.uuid4()), "event_type": tipo, "resource": risorsa}
    return Client().post(
        f"{API}/paypal/avvisi", corpo, content_type="application/json", headers=intestazioni
    )


# --- Linking the account --------------------------------------------------------------------

COLLEGAMENTO = f"{API}/quote/paypal"
CREDENZIALI = {"ambiente": "REALE", "client_id": " CLIENTE ", "segreto": "SEGRETO"}


def _collega(chi, **campi):
    return _client(chi).put(COLLEGAMENTO, {**CREDENZIALI, **campi}, content_type="application/json")


def test_chi_collega_paypal(
    finto, gruppo, tesoriere, capogruppo, capo, csq, ragazza, genitore, estraneo
):
    amministratore = User.objects.create_user("tecnico@example.invalid", "prova-lunga-1")
    amministratore.amministratore_tecnico = True
    amministratore.save()
    for chi in (tesoriere, capogruppo, amministratore):
        utente = chi if isinstance(chi, User) else chi.utente
        assert policy.puo_collegare_paypal(utente)
        assert _collega(chi).status_code == 200
        assert _client(chi).delete(COLLEGAMENTO).status_code == 200
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert not policy.puo_collegare_paypal(chi.utente)
        assert _client(chi).get(COLLEGAMENTO).status_code == 403
        assert _collega(chi).status_code == 403
        assert _client(chi).delete(COLLEGAMENTO).status_code == 403
        assert _client(chi).get(f"{API}/pagamenti-paypal").status_code == 403


def test_collegare_prova_le_credenziali_e_non_le_ridice(finto, gruppo, tesoriere, settings):
    settings.FRONTEND_URL = "https://qdc.example.invalid"
    risposta = _collega(tesoriere)
    dati = risposta.json()
    assert dati["collegato"] and dati["avvisi_attivi"] and dati["conto_paypal_creato"]
    assert Cassa.objects.filter(tipo=TipoCassa.PAYPAL).count() == 1
    assert "SEGRETO" not in risposta.content.decode()
    c = CollegamentoPayPal.objects.get()
    assert c.client_id == "CLIENTE" and "SEGRETO" not in c.segreto
    richiesta = json.loads(
        [x for x in finto.chiamate if x["url"].endswith("/webhooks") and x["metodo"] == "POST"][0][
            "data"
        ]
    )
    assert richiesta["url"] == "https://qdc.example.invalid/api/v1/paypal/avvisi"
    # Only the events PayPal knows.
    assert {"name": "PAYMENT.CAPTURE.DENIED"} not in richiesta["event_types"]
    # Neither in the history of the changes.
    from auditlog.models import LogEntry

    assert not [v for v in LogEntry.objects.all() if "segreto" in (v.changes or {})]


def test_credenziali_sbagliate_non_si_salvano(finto, gruppo, tesoriere):
    finto.credenziali_buone = False
    risposta = _collega(tesoriere)
    assert risposta.status_code == 400 and "non accetta" in risposta.json()["detail"]
    assert not CollegamentoPayPal.objects.exists()


def test_ambiente_di_prova_solo_dove_e_permesso(finto, gruppo, tesoriere, settings):
    settings.QDC_PAYPAL_PROVA = False
    assert _collega(tesoriere, ambiente="PROVA").status_code == 400
    assert not finto.chiamate
    settings.QDC_PAYPAL_PROVA = True
    assert _collega(tesoriere, ambiente="PROVA").status_code == 200
    assert finto.chiamate[0]["url"].startswith("https://api-m.sandbox.paypal.com/")


def test_senza_indirizzo_pubblico_niente_avvisi(finto, gruppo, tesoriere, settings):
    settings.FRONTEND_URL = "http://localhost:5173"
    assert _collega(tesoriere).json()["avvisi_attivi"] is False
    assert not finto.quante("/webhooks")
    # A test server closed to the internet but for this address.
    settings.QDC_PAYPAL_AVVISI_URL = "https://avvisi.example.invalid/"
    assert _collega(tesoriere).json()["avvisi_attivi"]
    corpo = json.loads(finto.ultima("/webhooks")["data"])
    assert corpo["url"] == "https://avvisi.example.invalid/api/v1/paypal/avvisi"


# --- The amount -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("importo", "percentuale", "fissa"),
    [
        ("35", "3.4", "0.35"),
        ("50", "3.4", "0.35"),
        ("0.01", "3.4", "0.35"),
        ("100", "0", "0"),
        ("999.99", "2.9", "0.35"),
    ],
)
def test_quota_aggiuntiva_esatta(gruppo, importo, percentuale, fissa):
    """The group receives the whole fee, and the family not a cent more than needed."""
    gruppo.paypal_commissione_percentuale = Decimal(percentuale)
    gruppo.paypal_commissione_fissa = Decimal(fissa)
    importo = Decimal(importo)
    totale = importo + pagamenti_paypal.quota_paypal(gruppo, importo)

    def netto(t):
        return t - t * Decimal(percentuale) / 100 - Decimal(fissa)

    assert netto(totale) >= importo > netto(totale - Decimal("0.01"))


def test_modi_di_pagamento_con_e_senza_collegamento(quota, genitore, gruppo, finto, tesoriere):
    gruppo.paypal_attivo, gruppo.link_pagamento = True, "https://paypal.me/gruppo"
    gruppo.save()

    def modo():
        return (
            _client(genitore).get(f"{API}/mie-quote?anno=2026").json()["modi_pagamento"]["paypal"]
        )

    assert modo()["link"].endswith("/35.00") and modo()["dentro_l_app"] is False
    pagamenti_paypal.collega("REALE", "CLIENTE", "SEGRETO", tesoriere.utente)
    dentro = modo()
    assert dentro["dentro_l_app"] and dentro["link"] == ""
    assert dentro["totale"] == "35.00"  # the group's rule at first: none (DEC-539)
    gruppo.paypal_commissione_esatta = True
    gruppo.save()
    assert modo()["totale"] == "36.60"  # (35 + 0,35) / 0,966
    segnala = {"metodo": "PAYPAL", "quote": [quota.pk]}
    assert _post(genitore, "/mie-quote/segnalazioni", segnala).status_code == 400
    segnala["metodo"] = "BONIFICO"
    assert _post(genitore, "/mie-quote/segnalazioni", segnala).status_code == 201


# --- Paying ---------------------------------------------------------------------------------


def test_con_la_regola_del_gruppo(finto, collegato, quota, genitore, gruppo):
    """The group may keep its rule for the extra, also none, instead of the exact fee."""
    gruppo.refresh_from_db()
    gruppo.paypal_commissione_esatta = False
    gruppo.save()
    ordine = _pagato(finto, genitore, quota)  # the rule at first: nothing on top
    assert ordine.quota_paypal == 0 and ordine.totale == 35
    gruppo.paypal_maggiorazione, gruppo.paypal_valore = "FISSA", Decimal("1.50")
    gruppo.save()
    altra = _quota(quota.persona, "20", "Uscita")
    pagina = _client(genitore).get(f"{API}/mie-quote?anno=2026").json()["modi_pagamento"]
    assert pagina["paypal"]["esatta"] is False and pagina["paypal"]["tipo"] == "FISSA"
    assert pagina["paypal"]["totale"] == "21.50"
    assert _ordine(genitore, altra).quota_paypal == Decimal("1.50")


def test_pagamento_dal_pulsante_alla_ricevuta(
    finto, collegato, conto, quota, reparto, ragazza, genitore, django_capture_on_commit_callbacks
):
    fratello = crea_persona("Marco", "Prova", data_nascita=nato_anni_fa(13))
    Appartenenza.objects.create(
        persona=fratello, unita=reparto, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    RelazioneTutela.objects.create(tutore=genitore, minore=fratello, tipo="GENITORE")
    seconda = _quota(fratello)
    ordine = _ordine(genitore, quota, seconda)
    assert ordine.importo == 70 and ordine.pagina == "https://paypal.invalid/ORD1"
    corpo = json.loads(finto.ultima("/v2/checkout/orders")["data"])
    assert corpo["purchase_units"][0]["amount"] == euro(ordine.totale)
    # PayPal is not told who the fees are of.
    testo = json.dumps(corpo)
    assert ragazza.nome not in testo and genitore.cognome not in testo
    # Not approved yet: the fees are still to pay, and may be paid otherwise.
    assert not Pagamento.objects.exists()

    finto.approva(ordine)
    with django_capture_on_commit_callbacks(execute=True):
        esito = _torna(genitore, ordine)
    assert esito["stato"] == "COMPLETATO" and esito["ricevuta"]
    pagamento = Pagamento.objects.get()
    assert pagamento.importo == 70 and pagamento.metodo == MetodoPagamento.PAYPAL
    assert pagamento.versato_da == f"{genitore.nome} {genitore.cognome}"
    assert pagamento.registrato_da == genitore.utente
    assert quota.residuo == seconda.residuo == 0
    voci = {m.voce_id: m.importo for m in pagamento.movimenti.all()}
    assert voci[QUOTA_PAYPAL] == ordine.quota_paypal
    assert voci[TRATTENUTA_PAYPAL] == finto.commissione  # PayPal's own, not the estimate
    assert conto.saldo() == ordine.totale - finto.commissione
    assert any("Ricevuta" in m.subject for m in mail.outbox)

    # Again, from the page and from PayPal: nothing more.
    _torna(genitore, ordine)
    risorsa = {"id": ordine.cattura_id}
    assert _avviso("PAYMENT.CAPTURE.COMPLETED", risorsa).status_code == 200
    assert Pagamento.objects.count() == 1 and finto.quante("/capture") <= 2


def _testi_della_ricevuta(pagamento, monkeypatch):
    from apps.quote import ricevute

    testi = []
    monkeypatch.setattr(ricevute, "in_pdfa", lambda dati: dati)
    originale = ricevute.Paragraph

    def paragrafo(testo, *args, **kwargs):
        testi.append(testo)
        return originale(testo, *args, **kwargs)

    monkeypatch.setattr(ricevute, "Paragraph", paragrafo)
    ricevute.pdf(pagamento)
    return " ".join(testi)


def test_la_ricevuta_ha_i_costi_di_paypal(
    finto, collegato, quota, genitore, monkeypatch, django_capture_on_commit_callbacks
):
    # What the family paid on top is on the receipt too, in the total (DEC-540).
    ordine = _ordine(genitore, quota)
    finto.approva(ordine)
    with django_capture_on_commit_callbacks(execute=True):
        _torna(genitore, ordine)
    pagamento = Pagamento.objects.get()
    from apps.quote import ricevute

    assert ordine.quota_paypal > 0
    assert ricevute.costi_paypal(pagamento) == ordine.quota_paypal
    assert ricevute.totale(pagamento) == ordine.totale
    testo = _testi_della_ricevuta(pagamento, monkeypatch)
    from apps.core.euro import euro as in_euro

    assert "Costi di PayPal" in testo and in_euro(ordine.totale) in testo
    email = next(m for m in mail.outbox if "Ricevuta" in m.subject)
    assert in_euro(ordine.totale) in email.body
    # The family's list of receipts says the same as the PDF.
    (ricevuta,) = _client(genitore).get(f"{API}/mie-quote").json()["pagamenti"]
    assert Decimal(ricevuta["costi_paypal"]) == ordine.quota_paypal


def test_costi_di_paypal_anche_a_mano_mai_in_contanti(conto, quota, capogruppo, monkeypatch):
    riga = [servizi.Riga(quota, Decimal("20"))]
    a_mano = servizi.registra_pagamento(
        data=GENNAIO,
        metodo=MetodoPagamento.PAYPAL,
        versato_da="Chi paga",
        righe=riga,
        utente=capogruppo.utente,
    )
    from apps.quote import ricevute, segnalazioni

    segnalazioni.movimenti_paypal(a_mano, Decimal("1.20"), None, capogruppo.utente)
    assert ricevute.totale(a_mano) == Decimal("21.20")
    assert "Costi di PayPal" in _testi_della_ricevuta(a_mano, monkeypatch)
    contanti = servizi.registra_pagamento(
        data=GENNAIO,
        metodo=MetodoPagamento.CONTANTI,
        versato_da="Chi paga",
        righe=[servizi.Riga(quota, Decimal("15"))],
        utente=capogruppo.utente,
    )
    assert ricevute.totale(contanti) == Decimal("15")
    assert "Costi di PayPal" not in _testi_della_ricevuta(contanti, monkeypatch)


def test_solo_le_proprie_quote(
    finto, collegato, quota, ragazza, estraneo, capo, tesoriere, genitore
):
    for chi in (estraneo, capo, tesoriere):
        assert _paga(chi, quota).status_code == 404
    ordine = _ordine(genitore, quota)
    for azione in ("", "/cattura", "/annulla"):
        url = f"{API}/pagamenti-paypal/{ordine.riferimento}{azione}"
        client = _client(estraneo)
        assert (client.post(url) if azione else client.get(url)).status_code == 404
    assert Client().post(f"{API}/pagamenti-paypal", {}).status_code == 401


def test_senza_collegamento_non_si_paga(quota, genitore, gruppo):
    assert _paga(genitore, quota).status_code == 400


def test_paypal_non_apre_l_ordine(finto, collegato, quota, genitore):
    finto.prossima["/v2/checkout/orders"] = requests.ConnectionError()
    assert _paga(genitore, quota).status_code == 400
    assert not OrdinePayPal.objects.exists()


def test_due_genitori_insieme_i_soldi_una_volta_sola(finto, collegato, quota, ragazza, genitore):
    madre = crea_persona("Maria", "Prova", "madre@example.invalid")
    RelazioneTutela.objects.create(tutore=madre, minore=ragazza, tipo="GENITORE")
    primo, secondo = _ordine(genitore, quota), _ordine(madre, quota)
    finto.approva(primo)
    finto.approva(secondo)
    _torna(genitore, primo)
    esito = _torna(madre, secondo)
    assert esito["stato"] == "ANNULLATO" and "addebitato" in esito["problema"]
    assert finto.quante("ORD2/capture") == 0
    assert Pagamento.objects.count() == 1


def test_quota_pagata_nel_frattempo_non_si_incassa(finto, collegato, quota, genitore, tesoriere):
    ordine = _ordine(genitore, quota)
    finto.approva(ordine)
    servizi.registra_pagamento(
        data=GENNAIO,
        metodo=MetodoPagamento.CONTANTI,
        versato_da="Mario",
        righe=[servizi.Riga(quota, Decimal("5"))],
        utente=tesoriere.utente,
    )
    assert _torna(genitore, ordine)["stato"] == "ANNULLATO"
    assert not finto.quante("/capture")


def test_annullato_o_non_approvato(finto, collegato, quota, genitore):
    ordine = _ordine(genitore, quota)
    esito = _torna(genitore, ordine)  # back without approving
    assert esito["stato"] == "CREATO" and esito["pagina"]
    _post(genitore, f"/pagamenti-paypal/{ordine.riferimento}/annulla")
    ordine.refresh_from_db()
    assert ordine.stato == StatoOrdine.ANNULLATO
    # Approved afterwards from another window: still nothing taken.
    finto.approva(ordine)
    _avviso("CHECKOUT.ORDER.APPROVED", {"id": ordine.ordine_id})
    assert not Pagamento.objects.exists()


def test_carta_rifiutata_si_riprova(finto, collegato, quota, genitore):
    ordine = _ordine(genitore, quota)
    finto.approva(ordine)
    finto.prossima["/capture"] = rifiuto("INSTRUMENT_DECLINED")
    esito = _torna(genitore, ordine)
    assert esito["stato"] == "CREATO" and "carta" in esito["problema"] and esito["pagina"]
    prima = finto.ultima("/capture")["headers"]["PayPal-Request-Id"]
    assert _torna(genitore, ordine)["stato"] == "COMPLETATO"
    assert finto.ultima("/capture")["headers"]["PayPal-Request-Id"] != prima


def test_risposta_persa_non_si_paga_due_volte(finto, collegato, quota, genitore):
    ordine = _ordine(genitore, quota)
    finto.approva(ordine)
    finto.prossima["/capture"] = requests.Timeout()
    assert _torna(genitore, ordine)["stato"] == "IN_CORSO"
    prima = finto.ultima("/capture")["headers"]["PayPal-Request-Id"]
    # Meanwhile the fee waits: nobody pays it again.
    quote = _client(genitore).get(f"{API}/mie-quote?anno=2026").json()["quote"]
    assert quote[0]["in_verifica"]
    assert _paga(genitore, quota).status_code == 400
    call_command("ricontrolla_paypal")
    ordine.refresh_from_db()
    assert ordine.stato == StatoOrdine.COMPLETATO
    assert finto.ultima("/capture")["headers"]["PayPal-Request-Id"] == prima
    assert Pagamento.objects.count() == 1


def test_la_famiglia_non_torna_nell_app(finto, collegato, quota, genitore):
    ordine = _ordine(genitore, quota)
    finto.approva(ordine)
    evento = ("CHECKOUT.ORDER.APPROVED", {"id": ordine.ordine_id}, "EV1")
    assert _avviso(*evento).status_code == 200
    assert _avviso(*evento).status_code == 200
    assert Pagamento.objects.count() == 1 and EventoPayPal.objects.count() == 1


def test_avviso_non_firmato_da_paypal(finto, collegato, quota, genitore):
    ordine = _ordine(genitore, quota)
    finto.approva(ordine)
    finto.firma = "FAILURE"
    assert _avviso("CHECKOUT.ORDER.APPROVED", {"id": ordine.ordine_id}).status_code == 400
    senza = Client().post(f"{API}/paypal/avvisi", {"id": "1"}, content_type="application/json")
    assert senza.status_code == 400
    male = Client().post(f"{API}/paypal/avvisi", "boh", content_type="application/json")
    assert male.status_code == 400
    assert not Pagamento.objects.exists() and not EventoPayPal.objects.exists()


def test_la_firma_si_controlla_sul_testo_ricevuto(finto, collegato):
    corpo = '{"id": "E9",  "event_type":"ALTRO", "importo": 1.0, "resource": {"b":1,"a":2}}'
    Client().post(
        f"{API}/paypal/avvisi",
        corpo,
        content_type="application/json",
        headers={n: "x" for n in paypal.INTESTAZIONI_AVVISO.values()},
    )
    inviato = finto.ultima("verify-webhook-signature")["data"].decode()
    assert corpo in inviato and json.loads(inviato)["webhook_id"] == "AVV1"


def test_paypal_non_risponde_all_avviso(finto, collegato, quota, genitore):
    """An error makes PayPal send it again: it must not be marked as dealt with."""
    finto.prossima["verify-webhook-signature"] = requests.Timeout()
    assert _avviso("CHECKOUT.ORDER.APPROVED", {"id": "ORD1"}).status_code == 503
    assert not EventoPayPal.objects.exists()


@pytest.mark.parametrize("finale", ["COMPLETED", "DECLINED"])
def test_pagamento_in_sospeso(
    finto, collegato, quota, genitore, finale, django_capture_on_commit_callbacks
):
    finto.stato_cattura = "PENDING"
    ordine = _ordine(genitore, quota)
    finto.approva(ordine)
    assert _torna(genitore, ordine)["stato"] == "SOSPESO"
    assert not Pagamento.objects.exists()
    finto.conclude(ordine.cattura_id, finale)
    with django_capture_on_commit_callbacks(execute=True):
        assert _avviso(f"PAYMENT.CAPTURE.{finale}", {"id": ordine.cattura_id}).status_code == 200
    ordine.refresh_from_db()
    if finale == "COMPLETED":
        assert ordine.stato == StatoOrdine.COMPLETATO and quota.residuo == 0
        return
    assert ordine.stato == StatoOrdine.RIFIUTATO and quota.residuo == 35
    assert [m.to for m in mail.outbox] == [[genitore.utente.email]]
    assert _paga(genitore, quota).status_code == 201


def test_abbandonati_e_mai_chiariti(finto, collegato, quota, genitore):
    ordine = _ordine(genitore, quota)
    vecchio = timezone.now() - timedelta(days=4)
    OrdinePayPal.objects.update(aggiornato_il=vecchio)
    call_command("ricontrolla_paypal")
    ordine.refresh_from_db()
    assert ordine.stato == StatoOrdine.ANNULLATO
    OrdinePayPal.objects.update(stato=StatoOrdine.IN_CORSO, aggiornato_il=vecchio)
    finto.prossima["/v2/checkout/orders/"] = Risposta(503)
    call_command("ricontrolla_paypal")
    ordine.refresh_from_db()
    assert ordine.stato == StatoOrdine.DA_SISTEMARE


# --- Arrived, but not recorded -----------------------------------------------------------------


@pytest.fixture
def doppio(finto, collegato, quota, genitore, tesoriere, capogruppo):
    """Pending on PayPal, paid in cash meanwhile, then confirmed by PayPal."""
    finto.stato_cattura = "PENDING"
    ordine = _ordine(genitore, quota)
    finto.approva(ordine)
    _torna(genitore, ordine)
    servizi.registra_pagamento(
        data=GENNAIO,
        metodo=MetodoPagamento.CONTANTI,
        versato_da="Mario",
        righe=[servizi.Riga(quota, Decimal("35"))],
        utente=tesoriere.utente,
    )
    finto.conclude(ordine.cattura_id, "COMPLETED")
    return ordine


def test_pagata_due_volte_decide_il_gruppo(
    finto, doppio, tesoriere, capogruppo, genitore, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        call_command("ricontrolla_paypal")
    doppio.refresh_from_db()
    assert doppio.stato == StatoOrdine.DA_SISTEMARE and Pagamento.objects.count() == 1
    assert {a for m in mail.outbox for a in m.to} == {
        tesoriere.utente.email,
        capogruppo.utente.email,
    }
    elenco = _client(tesoriere).get(f"{API}/pagamenti-paypal").json()
    assert elenco[0]["si_rimborsa"] and elenco[0]["codice"] == doppio.cattura_id
    url = f"/pagamenti-paypal/{doppio.riferimento}/sistema"
    assert _post(genitore, url, {"rimborsa": True}).status_code == 403
    assert _post(tesoriere, url, {"rimborsa": True}).json()["stato"] == "SISTEMATO"
    # Whole, with the extra: nothing of it was due.
    assert json.loads(finto.ultima("/refund")["data"])["amount"] == euro(doppio.totale)
    assert _post(tesoriere, url, {"rimborsa": True}).status_code == 400
    assert not Restituzione.objects.exists()


def test_pagata_due_volte_sistemata_a_mano(finto, doppio, tesoriere):
    call_command("ricontrolla_paypal")
    url = f"/pagamenti-paypal/{doppio.riferimento}/sistema"
    assert _post(tesoriere, url, {"rimborsa": False}).json()["stato"] == "SISTEMATO"
    assert not finto.quante("/refund")


# --- Giving back ----------------------------------------------------------------------------


def _restituisci(chi, ordine, quota, importo="10", **campi):
    dati = {
        "quota_id": quota.pk,
        "importo": importo,
        "data": str(timezone.localdate()),
        "motivo": "Non partecipa",
        "su_paypal": True,
        **campi,
    }
    return _post(chi, f"/pagamenti/{ordine.pagamento_id}/restituzioni", dati)


def test_restituzione_su_paypal(finto, collegato, conto, quota, genitore, tesoriere, capo):
    ordine = _pagato(finto, genitore, quota)
    saldo = conto.saldo()
    assert _restituisci(genitore, ordine, quota).status_code == 403
    risposta = _restituisci(tesoriere, ordine, quota)
    assert risposta.status_code == 201 and risposta.json()["righe"][0]["restituito"] == "10.00"
    assert quota.residuo == 10
    # The part of the fee PayPal gives back lowers its cost.
    resa = Movimento.objects.get(voce_id=TRATTENUTA_PAYPAL, importo__lt=0)
    assert resa.importo == Decimal("-0.50")
    assert conto.saldo() == saldo - 10 + Decimal("0.50")
    # Never more than the fee: PayPal's extra does not go back.
    troppo = _restituisci(tesoriere, ordine, quota, "26")
    assert troppo.status_code == 400 and finto.quante("/refund") == 1
    assert _restituisci(tesoriere, ordine, quota, "25").status_code == 201


def test_restituzione_da_un_altra_cassa(finto, collegato, quota, genitore, tesoriere):
    ordine = _pagato(finto, genitore, quota)
    banca = Cassa.objects.create(
        nome="Banca",
        tipo=TipoCassa.BANCA,
        saldo_iniziale=Decimal("100"),
        data_saldo_iniziale=INIZIO_ANNO,
    )
    esito = _restituisci(tesoriere, ordine, quota, su_paypal=False, cassa_id=banca.pk)
    assert esito.status_code == 201 and not finto.quante("/refund")
    assert banca.saldo() == 90


def test_restituzione_rifiutata_o_senza_risposta(finto, collegato, quota, genitore, tesoriere):
    ordine = _pagato(finto, genitore, quota)
    finto.prossima["/refund"] = rifiuto("REFUND_TIME_LIMIT_EXCEEDED")
    risposta = _restituisci(tesoriere, ordine, quota)
    assert risposta.status_code == 400 and "troppo tempo" in risposta.json()["detail"]
    assert not Restituzione.objects.exists()
    finto.prossima["/refund"] = requests.Timeout()
    risposta = _restituisci(tesoriere, ordine, quota, "35")
    assert risposta.json()["righe"][0]["in_restituzione"] == "35.00"
    assert _restituisci(tesoriere, ordine, quota, "1").status_code == 400  # all on its way
    call_command("ricontrolla_paypal")
    assert Restituzione.objects.get().importo == 35
    assert len(finto.rimborsi) == 1


def test_restituzione_mai_confermata_non_si_ripete(finto, collegato, quota, genitore, tesoriere):
    ordine = _pagato(finto, genitore, quota)
    finto.prossima["/refund"] = requests.Timeout()
    _restituisci(tesoriere, ordine, quota)
    RimborsoPayPal.objects.update(creato_il=timezone.now() - timedelta(hours=7))
    call_command("ricontrolla_paypal")
    assert finto.quante("/refund") == 1
    assert RimborsoPayPal.objects.get().stato == StatoRimborso.FALLITO


def test_restituzione_in_sospeso(finto, collegato, quota, genitore, tesoriere):
    ordine = _pagato(finto, genitore, quota)
    finto.stato_rimborso = "PENDING"
    _restituisci(tesoriere, ordine, quota)
    assert not Restituzione.objects.exists()
    rimborso = RimborsoPayPal.objects.get()
    finto.rimborsi[rimborso.riferimento]["status"] = "COMPLETED"
    risorsa = {
        "id": rimborso.rimborso_id,
        "links": [{"rel": "up", "href": f"https://x/v2/payments/captures/{ordine.cattura_id}"}],
    }
    assert _avviso("PAYMENT.CAPTURE.REFUNDED", risorsa).status_code == 200
    assert Restituzione.objects.count() == 1


def _restituito_dal_sito(finto, ordine, importo, totale=True):
    """PayPal's notification of a refund made on its site, as its sandbox sent it."""
    finto.catture[ordine.cattura_id]["status"] = "REFUNDED" if totale else "PARTIALLY_REFUNDED"
    risorsa = {
        "id": f"SITO{uuid.uuid4().hex[:6]}",
        "status": "COMPLETED",
        "amount": euro(importo),
        "custom_id": ordine.riferimento,
        "seller_payable_breakdown": {"paypal_fee": euro("0.00")},
        "links": [{"rel": "up", "href": f"https://x/v2/payments/captures/{ordine.cattura_id}"}],
    }
    return _avviso("PAYMENT.CAPTURE.REFUNDED", risorsa)


def test_restituito_tutto_dal_sito_di_paypal(
    finto, collegato, conto, quota, genitore, tesoriere, django_capture_on_commit_callbacks
):
    ordine = _pagato(finto, genitore, quota)
    saldo = conto.saldo()
    with django_capture_on_commit_callbacks(execute=True):
        assert _restituito_dal_sito(finto, ordine, ordine.totale).status_code == 200
    assert Restituzione.objects.get().importo == 35 and quota.residuo == 35
    # The extra went back too; PayPal kept its fee.
    resa = Movimento.objects.get(voce_id=QUOTA_PAYPAL, importo__lt=0)
    assert resa.importo == -ordine.quota_paypal
    assert conto.saldo() == saldo - ordine.totale
    avviso = next(m for m in mail.outbox if tesoriere.utente.email in m.to)
    assert "Censimento" in avviso.body and "registrato la restituzione" in avviso.body
    assert "restituito tutto dal sito di PayPal, non dall'app. L'app ha registrato" in avviso.body
    # Told twice, given back once.
    _restituito_dal_sito(finto, ordine, ordine.totale)
    assert _avviso("PAYMENT.CAPTURE.REVERSED", {"id": ordine.cattura_id}).status_code == 200
    assert Restituzione.objects.count() == 1
    assert Movimento.objects.filter(voce_id=QUOTA_PAYPAL, importo__lt=0).count() == 1


def test_restituito_in_parte_dal_sito_di_paypal(
    finto, collegato, conto, quota, genitore, tesoriere, django_capture_on_commit_callbacks
):
    ordine = _pagato(finto, genitore, quota)
    with django_capture_on_commit_callbacks(execute=True):
        _restituito_dal_sito(finto, ordine, "20", totale=False)
    assert not Restituzione.objects.exists() and quota.residuo == 0
    avviso = next(m for m in mail.outbox if tesoriere.utente.email in m.to)
    assert "20,00" in avviso.body and "Censimento" in avviso.body
    # Recorded by hand from the PayPal account, without asking PayPal again.
    esito = _restituisci(tesoriere, ordine, quota, "20", su_paypal=False)
    assert esito.status_code == 201 and not finto.quante("/refund")
    assert Restituzione.objects.get().movimento.cassa == conto


def test_pagato_nell_app_non_si_annulla(finto, collegato, quota, genitore, capogruppo):
    ordine = _pagato(finto, genitore, quota)
    for chi in (capogruppo, genitore):
        assert not policy.puo_annullare_pagamento(chi.utente, ordine.pagamento)
        risposta = _post(chi, f"/pagamenti/{ordine.pagamento_id}/annulla", {"motivo": "x"})
        assert risposta.status_code in (400, 403)


# --- Contested ------------------------------------------------------------------------------


def _contesta(ordine, cosa, **campi):
    transazione = {"seller_transaction_id": ordine.cattura_id}
    risorsa = {"dispute_id": "DISPUTA1", "disputed_transactions": [transazione], **campi}
    return _avviso(f"CUSTOMER.DISPUTE.{cosa}", risorsa)


def test_contestazione_persa(
    finto, collegato, quota, genitore, tesoriere, capogruppo, django_capture_on_commit_callbacks
):
    ordine = _pagato(finto, genitore, quota)
    with django_capture_on_commit_callbacks(execute=True):
        assert _contesta(ordine, "CREATED").status_code == 200
    assert {a for m in mail.outbox for a in m.to} == {
        tesoriere.utente.email,
        capogruppo.utente.email,
    }
    assert quota.residuo == 0
    persa = {"outcome_code": "RESOLVED_BUYER_FAVOUR", "amount_refunded": euro(ordine.totale)}
    _contesta(ordine, "RESOLVED", dispute_outcome=persa)
    # PayPal may tell it in both ways: given back once.
    _avviso("PAYMENT.CAPTURE.REVERSED", {"id": ordine.cattura_id})
    assert Restituzione.objects.get().importo == 35 and quota.residuo == 35


def test_contestazione_vinta(finto, collegato, quota, genitore):
    ordine = _pagato(finto, genitore, quota)
    _contesta(ordine, "RESOLVED", dispute_outcome={"outcome_code": "RESOLVED_SELLER_FAVOUR"})
    assert not Restituzione.objects.exists() and quota.residuo == 0


# --- Around it ------------------------------------------------------------------------------


def test_estratto_paypal_si_collega_da_solo(finto, collegato, conto, quota, genitore, tesoriere):
    from apps.banca import servizi as banca
    from apps.banca.models import RigaBanca

    ordine = _pagato(finto, genitore, quota)
    _restituisci(tesoriere, ordine, quota)
    oggi = timezone.localdate()
    rimborso = RimborsoPayPal.objects.get()
    contenuto = costruisci_paypal(
        Decimal("0"),
        [
            movimento_paypal(
                oggi,
                "Pagamento Express Checkout",
                str(ordine.totale),
                ordine.cattura_id,
                nome="Mario",
                tariffa=f"-{finto.commissione}",
            ),
            movimento_paypal(
                oggi, "Rimborso pagamento", "-10", rimborso.rimborso_id, tariffa="0.50"
            ),
        ],
    )
    banca.carica(conto, contenuto, tesoriere.utente)
    righe = RigaBanca.objects.filter(cassa=conto)
    assert righe.count() == 2 and all(r.confermata_il for r in righe)
    assert sum(r.movimenti.count() for r in righe) == 5


def test_scollegare_non_perde_quelli_in_corso(finto, collegato, quota, genitore, tesoriere):
    finto.stato_cattura = "PENDING"
    ordine = _ordine(genitore, quota)
    finto.approva(ordine)
    _torna(genitore, ordine)
    _client(tesoriere).delete(COLLEGAMENTO)
    ordine.refresh_from_db()
    assert ordine.stato == StatoOrdine.DA_SISTEMARE
    assert not CollegamentoPayPal.objects.exists()


def test_niente_dati_personali_nei_log(finto, collegato, quota, genitore, tesoriere, caplog):
    with caplog.at_level(logging.INFO):
        ordine = _ordine(genitore, quota)
        finto.approva(ordine)
        finto.prossima["/capture"] = rifiuto("INSTRUMENT_DECLINED")
        _torna(genitore, ordine)
        _torna(genitore, ordine)
    for dato in (genitore.nome, genitore.cognome, genitore.utente.email, "SEGRETO"):
        assert dato not in caplog.text


def test_mai_mentre_si_usa_l_app_come_un_altro(finto, collegato, quota, genitore):
    from apps.impersonazione.middleware import BLOCCATE

    for percorso in ("/pagamenti-paypal", "/pagamenti-paypal/x/cattura", "/quote/paypal"):
        assert any(r.search(f"{API}{percorso}") for _, r in BLOCCATE), percorso


# --- The same payment asked again, and limits -------------------------------------------------


def test_un_ordine_ancora_aperto_si_riusa(finto, collegato, quota, genitore):
    primo = _ordine(genitore, quota)
    assert _ordine(genitore, quota) == primo and len(finto.ordini) == 1
    # Not another amount, one given up, nor an old one.
    Quota.objects.filter(pk=quota.pk).update(importo=quota.importo - 1)
    secondo = _ordine(genitore, quota)
    assert secondo != primo
    pagamenti_paypal.annulla(secondo)
    terzo = _ordine(genitore, quota)
    assert terzo != secondo
    vecchio = timezone.now() - pagamenti_paypal.RIUSABILE_PER
    OrdinePayPal.objects.filter(pk=terzo.pk).update(creato_il=vecchio)
    assert _ordine(genitore, quota) != terzo


def test_limite_ai_pagamenti_aperti(finto, collegato, quota, genitore):
    assert {_paga(genitore, quota).status_code for _ in range(30)} == {201}
    troppi = _paga(genitore, quota)
    assert troppi.status_code == 429 and "aspetta" in troppi.json()["detail"]


def test_incasso_con_il_riferimento_di_un_altro_pagamento(finto, collegato, quota, genitore):
    ordine = _ordine(genitore, quota)
    presa = {"id": "C1", "status": "COMPLETED", "amount": euro(ordine.totale)}
    presa["seller_receivable_breakdown"] = {}
    esito = pagamenti_paypal.applica(ordine, {**presa, "custom_id": str(uuid.uuid4())})
    assert esito.stato == StatoOrdine.DA_SISTEMARE and not Pagamento.objects.exists()
    assert not esito.cattura_id


def test_incasso_con_il_proprio_riferimento(finto, collegato, quota, genitore):
    ordine = _ordine(genitore, quota)
    presa = {"id": "C1", "status": "COMPLETED", "amount": euro(ordine.totale)}
    presa |= {"seller_receivable_breakdown": {}, "custom_id": ordine.riferimento}
    assert pagamenti_paypal.applica(ordine, presa).stato == StatoOrdine.COMPLETATO
