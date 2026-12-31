"""PayPal inside the app (DEC-533): the group's account in the settings, the payment of a
family, PayPal's notifications, the payments to look into."""

import json
from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.core.limiti import limita, limiti
from apps.impostazioni import avvisi_capigruppo
from apps.permessi import policy

from . import pagamenti_paypal, paypal
from .models import ORDINI_IN_ATTESA, OrdinePayPal, Quota, StatoOrdine

router = Router(tags=["PayPal"])
DIMENSIONE_AVVISO = 256 * 1024


LIMITI_AVVISI = limiti("paypal_avvisi", "600/h")


def _o_errore(funzione, *argomenti, **opzioni):
    try:
        return funzione(*argomenti, **opzioni)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore


# --- The group's account ----------------------------------------------------------------------


class CollegamentoOut(Schema):
    collegato: bool
    ambiente: str = ""
    client_id: str = ""
    collegato_il: datetime | None = None
    # PayPal tells the app by itself how a payment went; not possible without a public address.
    avvisi_attivi: bool = False
    prova_consentita: bool = False
    # Set when linking created the PayPal account of the cash book (DEC-254).
    conto_paypal_creato: bool = False


class CollegamentoIn(Schema):
    ambiente: str = "REALE"
    client_id: str
    segreto: str


def _chi_collega(request) -> None:
    if not policy.puo_collegare_paypal(request.auth):
        raise HttpError(
            403,
            "PayPal lo collegano i capigruppo, il tesoriere di gruppo e l'amministratore tecnico.",
        )


def _collegamento_out(creato: bool = False) -> dict:
    """Never the secret, not even whether it is right: it was tried when saved."""
    c = pagamenti_paypal.collegamento()
    comune = {"prova_consentita": settings.QDC_PAYPAL_PROVA, "conto_paypal_creato": creato}
    if c is None:
        return {"collegato": False, **comune}
    return {
        "collegato": True,
        "ambiente": c.ambiente,
        "client_id": c.client_id,
        "collegato_il": c.creato_il,
        "avvisi_attivi": bool(c.avviso_id),
        **comune,
    }


@router.get("/quote/paypal", response=CollegamentoOut)
def leggi_collegamento(request):
    _chi_collega(request)
    return _collegamento_out()


@router.put("/quote/paypal", response=CollegamentoOut)
def collega(request, dati: CollegamentoIn):
    _chi_collega(request)
    creato = _o_errore(
        pagamenti_paypal.collega, dati.ambiente, dati.client_id, dati.segreto, request.auth
    )
    esito = _collegamento_out(creato)
    avvisi_capigruppo.avvisa(
        "il conto PayPal collegato",
        [
            "ora si paga sul conto dell'app di PayPal con client ID che finisce con "
            f"{esito['client_id'][-4:]}"
            + (" (ambiente di prova)" if esito["ambiente"] == "PROVA" else "")
        ],
        request.auth,
    )
    return esito


@router.delete("/quote/paypal", response=CollegamentoOut)
def scollega(request):
    _chi_collega(request)
    c = pagamenti_paypal.collegamento()
    pagamenti_paypal.scollega()
    if c is not None:
        avvisi_capigruppo.avvisa(
            "il conto PayPal collegato", ["PayPal è stato scollegato dall'app"], request.auth
        )
    return _collegamento_out()


# --- The family pays --------------------------------------------------------------------------


class OrdineIn(Schema):
    quote: list[int]


class OrdineOut(Schema):
    riferimento: str
    stato: StatoOrdine
    stato_nome: str
    importo: Decimal
    quota_paypal: Decimal
    totale: Decimal
    # Where to go to pay, while it can still be paid.
    pagina: str = ""
    problema: str = ""
    ricevuta: str = ""
    prova: bool = False


def _ordine_out(ordine: OrdinePayPal) -> dict:
    return {
        "riferimento": ordine.riferimento,
        "stato": ordine.stato,
        "stato_nome": ordine.get_stato_display(),
        "importo": ordine.importo,
        "quota_paypal": ordine.quota_paypal,
        "totale": ordine.totale,
        "pagina": ordine.pagina if ordine.stato == StatoOrdine.CREATO else "",
        # What is left to the group to sort out is told to the group.
        "problema": "" if ordine.stato == StatoOrdine.DA_SISTEMARE else ordine.problema,
        "ricevuta": ordine.pagamento.numero if ordine.pagamento_id else "",
        "prova": ordine.ambiente == "PROVA",
    }


def _proprio(request, riferimento: str) -> OrdinePayPal:
    return get_object_or_404(OrdinePayPal, riferimento=riferimento, utente=request.auth)


@router.post("/pagamenti-paypal", response={201: OrdineOut})
def paga(request, dati: OrdineIn):
    """Any of the open fees the user sees as a family (DEC-92), each for all that is left."""
    from .api import _persone_della_famiglia

    persone = {p.pk for p in _persone_della_famiglia(request.auth)}
    quote = list(
        Quota.objects.select_related("tipo", "persona", "agevolazione").filter(
            pk__in=dati.quote, persona_id__in=persone
        )
    )
    if not quote or len(quote) != len(set(dati.quote)):
        raise HttpError(404, "Quota non trovata.")
    limita(request, "paypal", "30/h")
    return Status(201, _ordine_out(_o_errore(pagamenti_paypal.crea, request.auth, quote)))


@router.get("/pagamenti-paypal/{uuid:riferimento}", response=OrdineOut)
def leggi(request, riferimento):
    return _ordine_out(_proprio(request, str(riferimento)))


@router.post("/pagamenti-paypal/{uuid:riferimento}/cattura", response=OrdineOut)
def cattura(request, riferimento):
    """Back from PayPal: take the money that was approved. Asked again it does nothing more."""
    ordine = _proprio(request, str(riferimento))
    return _ordine_out(pagamenti_paypal.cattura(ordine, in_pagina=True))


@router.post("/pagamenti-paypal/{uuid:riferimento}/annulla", response=OrdineOut)
def annulla(request, riferimento):
    ordine = _proprio(request, str(riferimento))
    pagamenti_paypal.annulla(ordine)
    return _ordine_out(ordine)


# --- To look into -----------------------------------------------------------------------------


class DaControllare(Schema):
    riferimento: str
    stato: StatoOrdine
    stato_nome: str
    del_giorno: datetime
    persone: list[str]
    totale: Decimal
    problema: str
    codice: str
    si_rimborsa: bool


@router.get("/pagamenti-paypal", response=list[DaControllare])
def da_controllare(request):
    """Those the app could not record, and those still waiting for PayPal."""
    if not policy.puo_gestire_quote(request.auth):
        raise HttpError(403, "I pagamenti li controllano i capigruppo e il tesoriere di gruppo.")
    ordini = OrdinePayPal.objects.filter(
        stato__in=(StatoOrdine.DA_SISTEMARE, *ORDINI_IN_ATTESA)
    ).prefetch_related("righe__quota__persona", "rimborsi")
    return [
        {
            "riferimento": o.riferimento,
            "stato": o.stato,
            "stato_nome": o.get_stato_display(),
            "del_giorno": o.creato_il,
            "persone": sorted(
                {f"{r.quota.persona.nome} {r.quota.persona.cognome}" for r in o.righe.all()}
            ),
            "totale": o.totale,
            "problema": o.problema,
            "codice": o.cattura_id or o.ordine_id,
            "si_rimborsa": o.stato == StatoOrdine.DA_SISTEMARE and bool(o.cattura_id),
        }
        for o in ordini
    ]


class SistemaIn(Schema):
    # Give all of it back on PayPal; otherwise it was dealt with by hand.
    rimborsa: bool


@router.post("/pagamenti-paypal/{uuid:riferimento}/sistema", response=OrdineOut)
def sistema(request, riferimento, dati: SistemaIn):
    if not policy.puo_gestire_quote(request.auth):
        raise HttpError(403, "I pagamenti li controllano i capigruppo e il tesoriere di gruppo.")
    ordine = get_object_or_404(OrdinePayPal, riferimento=str(riferimento))
    return _ordine_out(
        _o_errore(pagamenti_paypal.sistema, ordine, request.auth, rimborsa_tutto=dati.rimborsa)
    )


# --- PayPal's notifications -------------------------------------------------------------------


@router.post("/paypal/avvisi", auth=None, throttle=LIMITI_AVVISI)
def avvisi(request):
    """Nobody is logged in here: what counts is PayPal's signature, checked by PayPal itself.
    An error answer makes it send the notification again."""
    if len(request.body) > DIMENSIONE_AVVISO:
        raise HttpError(400, "Avviso non valido.")
    try:
        corpo = request.body.decode()
        evento = json.loads(corpo)
    except ValueError as errore:
        raise HttpError(400, "Avviso non valido.") from errore
    if not isinstance(evento, dict):
        raise HttpError(400, "Avviso non valido.")
    try:
        if not pagamenti_paypal.autentico(request.headers, corpo):
            raise HttpError(400, "Avviso non valido.")
        pagamenti_paypal.ricevi(evento)
    except paypal.ErrorePayPal as errore:
        raise HttpError(503, "Riprova più tardi.") from errore
    return {"ricevuto": True}
