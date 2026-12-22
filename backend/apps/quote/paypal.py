"""PayPal's REST API for the group that links its Business account (DEC-533): the client only,
no rule of the app. Contracts from PayPal's own OpenAPI files (Orders v2, Payments v2,
Webhooks v1). Never logs names, emails nor PayPal's answers, which carry them.
"""

import json
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import requests

BASI = {
    "PROVA": "https://api-m.sandbox.paypal.com",
    "REALE": "https://api-m.paypal.com",
}
ATTESA = 30  # seconds
VALUTA = "EUR"
# What PayPal is asked to tell the app. The two names of a refused capture are both in its
# documentation: only those the account knows are asked for (`crea_avviso`).
EVENTI = (
    "CHECKOUT.ORDER.APPROVED",
    "PAYMENT.CAPTURE.COMPLETED",
    "PAYMENT.CAPTURE.PENDING",
    "PAYMENT.CAPTURE.DECLINED",
    "PAYMENT.CAPTURE.DENIED",
    "PAYMENT.CAPTURE.REFUNDED",
    "PAYMENT.CAPTURE.REVERSED",
    "CUSTOMER.DISPUTE.CREATED",
    "CUSTOMER.DISPUTE.UPDATED",
    "CUSTOMER.DISPUTE.RESOLVED",
)
# The headers of a notification, and the field each fills in the signature's check.
INTESTAZIONI_AVVISO = {
    "auth_algo": "PAYPAL-AUTH-ALGO",
    "cert_url": "PAYPAL-CERT-URL",
    "transmission_id": "PAYPAL-TRANSMISSION-ID",
    "transmission_sig": "PAYPAL-TRANSMISSION-SIG",
    "transmission_time": "PAYPAL-TRANSMISSION-TIME",
}


class ErrorePayPal(Exception):
    """PayPal said no. `motivo` is its code (e.g. INSTRUMENT_DECLINED), never shown."""

    def __init__(self, messaggio: str, motivo: str = "", stato: int | None = None):
        super().__init__(messaggio)
        self.motivo = motivo
        self.stato = stato


class PayPalNonRisponde(ErrorePayPal):
    """No answer, or an error of its own: what was asked may have happened all the same."""


@dataclass(frozen=True)
class Credenziali:
    ambiente: str
    client_id: str
    segreto: str


_token: dict[Credenziali, tuple[str, float]] = {}


def dimentica_accessi() -> None:
    _token.clear()


def _chiama(metodo: str, url: str, **opzioni) -> requests.Response:
    try:
        risposta = requests.request(metodo, url, timeout=ATTESA, **opzioni)
    except requests.RequestException as errore:
        raise PayPalNonRisponde("PayPal non risponde: riprova tra poco.") from errore
    if risposta.status_code >= 500 or risposta.status_code == 429:
        raise PayPalNonRisponde(
            "PayPal non risponde: riprova tra poco.", stato=risposta.status_code
        )
    return risposta


def _json(risposta: requests.Response) -> dict:
    try:
        dati = risposta.json()
    except ValueError:
        return {}
    return dati if isinstance(dati, dict) else {}


def accesso(credenziali: Credenziali) -> str:
    """The access token, kept until a minute before it expires."""
    salvato = _token.get(credenziali)
    if salvato and salvato[1] > time.time() + 60:
        return salvato[0]
    risposta = _chiama(
        "POST",
        f"{BASI[credenziali.ambiente]}/v1/oauth2/token",
        auth=(credenziali.client_id, credenziali.segreto),
        data={"grant_type": "client_credentials"},
    )
    dati = _json(risposta)
    if risposta.status_code != 200 or not dati.get("access_token"):
        raise ErrorePayPal(
            "PayPal non accetta queste credenziali: controlla client ID, secret e ambiente.",
            stato=risposta.status_code,
        )
    _token[credenziali] = (dati["access_token"], time.time() + int(dati.get("expires_in", 300)))
    return dati["access_token"]


def _richiesta(
    credenziali: Credenziali,
    metodo: str,
    percorso: str,
    *,
    corpo: dict | str | None = None,
    chiave: str = "",
    intera: bool = False,
) -> dict:
    """`chiave` is PayPal-Request-Id: the same request sent again is not done twice."""
    intestazioni = {"Content-Type": "application/json"}
    if chiave:
        intestazioni["PayPal-Request-Id"] = chiave
    if intera:
        intestazioni["Prefer"] = "return=representation"
    testo = corpo if isinstance(corpo, str) else json.dumps(corpo) if corpo is not None else None
    for tentativo in range(2):
        risposta = _chiama(
            metodo,
            f"{BASI[credenziali.ambiente]}{percorso}",
            headers={**intestazioni, "Authorization": f"Bearer {accesso(credenziali)}"},
            data=testo.encode() if testo is not None else None,
        )
        if risposta.status_code == 401 and tentativo == 0:
            _token.pop(credenziali, None)  # withdrawn before its time
            continue
        break
    dati = _json(risposta)
    if risposta.status_code >= 400:
        dettagli = dati.get("details") or [{}]
        motivo = (dettagli[0] or {}).get("issue") or dati.get("name") or ""
        raise ErrorePayPal("PayPal non ha accettato l'operazione.", motivo, risposta.status_code)
    return dati


def importo(denaro: dict | None) -> Decimal | None:
    """{"currency_code": "EUR", "value": "10.00"} → 10.00; None when missing or not euro."""
    if not denaro or denaro.get("currency_code") != VALUTA:
        return None
    try:
        return Decimal(denaro["value"]).quantize(Decimal("0.01"))
    except InvalidOperation, KeyError, TypeError:
        return None


def _denaro(valore: Decimal) -> dict:
    return {"currency_code": VALUTA, "value": f"{valore:.2f}"}


def collegamento(dati: dict, *nomi: str) -> str:
    """The address of the first of the links called one of `nomi`."""
    for nome in nomi:
        for link in dati.get("links") or []:
            if link.get("rel") == nome:
                return link.get("href", "")
    return ""


# --- Orders -----------------------------------------------------------------------------------


def crea_ordine(
    credenziali: Credenziali,
    *,
    riferimento: str,
    totale: Decimal,
    descrizione: str,
    nome: str,
    ritorno: str,
    annullo: str,
) -> tuple[str, str]:
    """(PayPal's order id, the page where the payer goes)."""
    dati = _richiesta(
        credenziali,
        "POST",
        "/v2/checkout/orders",
        chiave=riferimento,
        corpo={
            "intent": "CAPTURE",
            "purchase_units": [
                {
                    "custom_id": riferimento,
                    "invoice_id": riferimento,
                    "description": descrizione[:127],
                    "amount": _denaro(totale),
                }
            ],
            "payment_source": {
                "paypal": {
                    "experience_context": {
                        "brand_name": nome[:127],
                        "locale": "it-IT",
                        "shipping_preference": "NO_SHIPPING",
                        "user_action": "PAY_NOW",
                        "return_url": ritorno,
                        "cancel_url": annullo,
                    }
                }
            },
        },
    )
    pagina = collegamento(dati, "payer-action", "approve")
    if not dati.get("id") or not pagina:
        raise ErrorePayPal("PayPal non ha aperto il pagamento: riprova.")
    return dati["id"], pagina


def leggi_ordine(credenziali: Credenziali, ordine: str) -> dict:
    return _richiesta(credenziali, "GET", f"/v2/checkout/orders/{ordine}")


def cattura_ordine(credenziali: Credenziali, ordine: str, chiave: str) -> dict:
    return _richiesta(
        credenziali,
        "POST",
        f"/v2/checkout/orders/{ordine}/capture",
        corpo={},
        chiave=chiave,
        intera=True,
    )


def cattura_di(ordine: dict) -> dict | None:
    """The capture inside an order: the app makes orders of one unit, captured once."""
    for unita in ordine.get("purchase_units") or []:
        catture = (unita.get("payments") or {}).get("captures") or []
        if catture:
            return catture[-1]
    return None


# --- Payments ---------------------------------------------------------------------------------


def leggi_cattura(credenziali: Credenziali, cattura: str) -> dict:
    return _richiesta(credenziali, "GET", f"/v2/payments/captures/{cattura}")


def rimborsa(
    credenziali: Credenziali, cattura: str, valore: Decimal, *, chiave: str, nota: str
) -> dict:
    return _richiesta(
        credenziali,
        "POST",
        f"/v2/payments/captures/{cattura}/refund",
        corpo={"amount": _denaro(valore), "custom_id": chiave, "note_to_payer": nota[:255]},
        chiave=chiave,
        intera=True,
    )


def leggi_rimborso(credenziali: Credenziali, rimborso: str) -> dict:
    return _richiesta(credenziali, "GET", f"/v2/payments/refunds/{rimborso}")


# --- Notifications (webhooks) -----------------------------------------------------------------


def crea_avviso(credenziali: Credenziali, url: str) -> str:
    """Asks PayPal to tell `url` what happens; one already there for the same address (linked
    before) is replaced. Returns its id, needed to check the signatures."""
    for esistente in _richiesta(credenziali, "GET", "/v1/notifications/webhooks").get(
        "webhooks", []
    ):
        if esistente.get("url") == url:
            togli_avviso(credenziali, esistente["id"])
    noti = {
        e.get("name")
        for e in _richiesta(credenziali, "GET", "/v1/notifications/webhooks-event-types").get(
            "event_types", []
        )
    }
    eventi = [e for e in EVENTI if e in noti] if noti else list(EVENTI)
    dati = _richiesta(
        credenziali,
        "POST",
        "/v1/notifications/webhooks",
        corpo={"url": url, "event_types": [{"name": e} for e in eventi]},
    )
    if not dati.get("id"):
        raise ErrorePayPal("PayPal non ha attivato gli avvisi automatici: riprova.")
    return dati["id"]


def togli_avviso(credenziali: Credenziali, avviso: str) -> None:
    try:
        _richiesta(credenziali, "DELETE", f"/v1/notifications/webhooks/{avviso}")
    except ErrorePayPal as errore:
        if errore.stato != 404:
            raise


def avviso_autentico(
    credenziali: Credenziali, avviso: str, intestazioni: dict[str, str], corpo: str
) -> bool:
    """Whether PayPal really sent this notification. The event goes back exactly as it came:
    read and written again it could differ by a space, and the signature would not match."""
    campi = {c: intestazioni.get(n, "") for c, n in INTESTAZIONI_AVVISO.items()}
    if not avviso or not all(campi.values()):
        return False
    busta = json.dumps({**campi, "webhook_id": avviso})
    dati = _richiesta(
        credenziali,
        "POST",
        "/v1/notifications/verify-webhook-signature",
        corpo=f'{busta[:-1]}, "webhook_event": {corpo}}}',
    )
    return dati.get("verification_status") == "SUCCESS"
