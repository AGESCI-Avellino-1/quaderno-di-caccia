"""Payments with PayPal inside the app (DEC-533): the link with the group's account, the
payment from the button to the receipt, money given back, contested payments.

The money moves only when the app asks PayPal for it (`cattura`), after checking under lock
that the fees are still due: until then an order costs nobody anything. Every request is
saved before it is sent and carries the same key when sent again, so an answer that got lost
never makes a second payment. The family's page, PayPal's notification and the cron may all
arrive at the same payment: whoever is first records it, the others find it done.

Never in the logs: names, emails, PayPal's answers.
"""

import logging
import uuid
from contextlib import suppress
from datetime import timedelta
from decimal import ROUND_CEILING, Decimal
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.cassa.catalogo import QUOTA_PAYPAL, TRATTENUTA_PAYPAL
from apps.core.blocchi import blocca
from apps.core.chiusura import controlla_anno_aperto
from apps.core.euro import euro
from apps.impostazioni import segreti
from apps.impostazioni.email import invia
from apps.notifiche.servizi import notifica
from apps.organizzazione.models import Gruppo
from apps.permessi import policy

from . import paypal, segnalazioni, servizi
from .models import (
    ORDINI_IN_ATTESA,
    RIMBORSI_IN_ATTESA,
    AmbientePayPal,
    CollegamentoPayPal,
    Credito,
    EventoPayPal,
    MetodoPagamento,
    OrdinePayPal,
    Quota,
    RigaOrdinePayPal,
    RimborsoPayPal,
    StatoOrdine,
    StatoRimborso,
)
from .modi_pagamento import crea_conto_paypal

logger = logging.getLogger(__name__)

ZERO = Decimal("0.00")
CENTESIMO = Decimal("0.01")
AVVISI = "/api/v1/paypal/avvisi"
# An order never approved is forgotten: no money has moved.
ABBANDONATO_DOPO = timedelta(days=1)
# A capture asked for and still without an answer: someone has to look on PayPal.
SENZA_RISPOSTA_DOPO = timedelta(days=3)
# An order still to be paid is proposed again for the same fees; PayPal lets older ones expire.
RIUSABILE_PER = timedelta(hours=2)
# PayPal documents that it remembers a request's key for six hours (create order): later the
# same refund could be made twice, so it is no longer sent again by itself.
RIPETIBILE_PER = timedelta(hours=5)

# What PayPal's codes mean for who is paying; anything else gets a general message.
RIFIUTI = {
    "INSTRUMENT_DECLINED": "PayPal non ha accettato la carta o il conto scelto: provane un altro.",
    "PAYER_ACTION_REQUIRED": "PayPal chiede ancora una conferma: torna su PayPal per darla.",
    "PAYER_CANNOT_PAY": "PayPal non permette di pagare con questo account.",
    "TRANSACTION_REFUSED": "PayPal ha rifiutato il pagamento.",
}
NON_APPROVATO = {"ORDER_NOT_APPROVED"}
NON_ESISTE = {"RESOURCE_NOT_FOUND", "INVALID_RESOURCE_ID", "ORDER_EXPIRED"}
RIMBORSI_RIFIUTATI = {
    "CAPTURE_FULLY_REFUNDED": "Su PayPal questo pagamento risulta già restituito tutto.",
    "REFUND_AMOUNT_EXCEEDED": "Su PayPal resta da restituire meno di così.",
    "REFUND_TIME_LIMIT_EXCEEDED": (
        "È passato troppo tempo: PayPal non permette più di restituire questo pagamento. "
        "Restituiscilo da un'altra cassa."
    ),
    "INSUFFICIENT_FUNDS": "Sul conto PayPal non ci sono abbastanza soldi.",
    "REFUND_FAILED_INSUFFICIENT_FUNDS": "Sul conto PayPal non ci sono abbastanza soldi.",
}


# --- The link with the group's account --------------------------------------------------------


def collegamento() -> CollegamentoPayPal | None:
    return CollegamentoPayPal.objects.first()


def _credenziali(c: CollegamentoPayPal) -> paypal.Credenziali:
    segreto = segreti.decifra(c.segreto)
    if segreto is None:
        raise paypal.ErrorePayPal(
            "Le credenziali di PayPal non si leggono più: vanno inserite di nuovo nelle "
            "Impostazioni."
        )
    return paypal.Credenziali(c.ambiente, c.client_id, segreto)


def _credenziali_di(ordine: OrdinePayPal) -> paypal.Credenziali:
    c = collegamento()
    if c is None or (c.client_id, c.ambiente) != (ordine.client_id, ordine.ambiente):
        raise paypal.ErrorePayPal(
            "Questo pagamento è arrivato su un conto PayPal che non è più collegato all'app."
        )
    return _credenziali(c)


def indirizzo_avvisi() -> str:
    """Where PayPal sends its notifications; empty when it could not reach the app: it wants
    HTTPS on the usual port."""
    base = settings.QDC_PAYPAL_AVVISI_URL or settings.FRONTEND_URL
    parti = urlsplit(base)
    if parti.scheme != "https" or parti.port not in (None, 443):
        return ""
    return f"{base.rstrip('/')}{AVVISI}"


def collega(ambiente: str, client_id: str, segreto: str, utente) -> bool:
    """Try the credentials and save them. True when the PayPal account of the cash book was
    created (DEC-254)."""
    client_id, segreto = client_id.strip(), segreto.strip()
    if ambiente not in AmbientePayPal.values:
        raise ValidationError("Scegli l'ambiente di PayPal.")
    if ambiente == AmbientePayPal.PROVA and not settings.QDC_PAYPAL_PROVA:
        raise ValidationError("L'ambiente di prova di PayPal si usa solo su un server di prova.")
    if not segreti.disponibile():
        raise ValidationError(
            "Sul server manca la chiave che protegge le credenziali (QDC_CHIAVE_SEGRETI)."
        )
    if not client_id or not segreto:
        raise ValidationError("Scrivi il client ID e il secret dell'app di PayPal.")
    credenziali = paypal.Credenziali(ambiente, client_id, segreto)
    paypal.dimentica_accessi()
    try:
        paypal.accesso(credenziali)
        url = indirizzo_avvisi()
        avviso = paypal.crea_avviso(credenziali, url) if url else ""
    except paypal.ErrorePayPal as errore:
        raise ValidationError(str(errore)) from errore
    vecchio = collegamento()
    if vecchio and (vecchio.client_id, vecchio.ambiente) != (client_id, ambiente):
        _togli_avviso(vecchio)
        _chiudi_in_attesa(vecchio)
    with transaction.atomic():
        CollegamentoPayPal.objects.all().delete()
        CollegamentoPayPal.objects.create(
            ambiente=ambiente,
            client_id=client_id,
            segreto=segreti.cifra(segreto),
            avviso_id=avviso,
            collegato_da=utente,
        )
        return crea_conto_paypal()


def scollega() -> None:
    c = collegamento()
    if c is None:
        return
    _togli_avviso(c)
    _chiudi_in_attesa(c)
    c.delete()
    paypal.dimentica_accessi()


def _togli_avviso(c: CollegamentoPayPal) -> None:
    """Best effort: the credentials may have been withdrawn already."""
    if not c.avviso_id:
        return
    try:
        paypal.togli_avviso(_credenziali(c), c.avviso_id)
    except paypal.ErrorePayPal as errore:
        logger.warning("PayPal: avvisi automatici non tolti (%s)", errore.motivo or errore.stato)


def _chiudi_in_attesa(c: CollegamentoPayPal) -> None:
    """Nobody can ask PayPal about these any more."""
    suoi = OrdinePayPal.objects.filter(client_id=c.client_id, ambiente=c.ambiente)
    suoi.filter(stato=StatoOrdine.CREATO).update(stato=StatoOrdine.ANNULLATO)
    for ordine in suoi.filter(stato__in=ORDINI_IN_ATTESA):
        _da_sistemare(
            ordine,
            "Il conto PayPal è stato scollegato mentre questo pagamento era in corso: "
            "controlla su PayPal se i soldi sono arrivati.",
        )


# --- What the family pays ---------------------------------------------------------------------


def aggiunta_nell_app(gruppo: Gruppo, importo: Decimal) -> Decimal:
    """What the family adds inside the app: PayPal's exact fee, or the extra of the group's
    rule, as with the link (DEC-539)."""
    from .modi_pagamento import maggiorazione_paypal

    if gruppo.paypal_commissione_esatta:
        return quota_paypal(gruppo, importo)
    return maggiorazione_paypal(gruppo, importo)


def quota_paypal(gruppo: Gruppo, importo: Decimal) -> Decimal:
    """What is added so that `importo` arrives whole after PayPal's fee, which is taken on
    the total: (importo + fixed) / (1 - percentage), up to the next cent (DEC-533)."""
    if importo <= 0:
        return ZERO
    percentuale = (gruppo.paypal_commissione_percentuale or ZERO) / 100
    fissa = gruppo.paypal_commissione_fissa or ZERO
    if percentuale >= 1:
        raise ValidationError("La commissione di PayPal nelle Impostazioni non è valida.")
    totale = ((importo + fissa) / (1 - percentuale)).quantize(CENTESIMO, rounding=ROUND_CEILING)
    return totale - importo


def crea(utente, quote: list[Quota]) -> OrdinePayPal:
    """An order for what is left of these fees; the family goes to `pagina` to pay."""
    c, gruppo = collegamento(), Gruppo.objects.first()
    if c is None or gruppo is None:
        raise ValidationError("Il pagamento con PayPal non è attivo.")
    oggi = timezone.localdate()
    controlla_anno_aperto(oggi)  # better now than once the money has arrived
    if not quote or any(q.annullata_il or q.residuo <= 0 for q in quote):
        raise ValidationError("Una di queste quote non è più da pagare: ricarica la pagina.")
    if segnalazioni.in_verifica(quote):
        raise ValidationError("Una di queste quote ha già un pagamento in verifica.")
    famiglia = servizi.famiglia(quote[0].persona)
    if any(q.persona_id not in famiglia for q in quote):
        raise ValidationError("Un pagamento copre solo quote della stessa famiglia.")
    importo = sum((q.residuo for q in quote), ZERO)
    aggiunta = aggiunta_nell_app(gruppo, importo)
    da_pagare = {q.pk: q.residuo for q in quote}
    for aperto in OrdinePayPal.objects.filter(
        utente=utente,
        client_id=c.client_id,
        ambiente=c.ambiente,
        stato=StatoOrdine.CREATO,
        importo=importo,
        quota_paypal=aggiunta,
        creato_il__gt=timezone.now() - RIUSABILE_PER,
    ).exclude(pagina=""):
        if dict(aperto.righe.values_list("quota_id", "importo")) == da_pagare:
            return aperto
    with transaction.atomic():
        ordine = OrdinePayPal.objects.create(
            ambiente=c.ambiente,
            client_id=c.client_id,
            utente=utente,
            importo=importo,
            quota_paypal=aggiunta,
        )
        RigaOrdinePayPal.objects.bulk_create(
            RigaOrdinePayPal(ordine=ordine, quota=q, importo=q.residuo) for q in quote
        )
    ritorno = f"{settings.FRONTEND_URL.rstrip('/')}/mie-quote/paypal/{ordine.riferimento}"
    try:
        ordine.ordine_id, ordine.pagina = paypal.crea_ordine(
            _credenziali(c),
            riferimento=ordine.riferimento,
            totale=ordine.totale,
            # No names: what PayPal need not know stays here.
            descrizione=f"Quote scout ({len(quote)})" if len(quote) > 1 else "Quota scout",
            nome=str(gruppo),
            ritorno=ritorno,
            annullo=f"{ritorno}?annullato=1",
        )
    except paypal.ErrorePayPal as errore:
        logger.warning("PayPal: ordine non creato (%s)", errore.motivo or errore.stato)
        ordine.delete()
        raise ValidationError(str(errore)) from errore
    ordine.save(update_fields=["ordine_id", "pagina", "aggiornato_il"])
    return ordine


def annulla(ordine: OrdinePayPal) -> None:
    """The family came back without paying; what is already moving is left alone."""
    OrdinePayPal.objects.filter(pk=ordine.pk, stato=StatoOrdine.CREATO).update(
        stato=StatoOrdine.ANNULLATO, aggiornato_il=timezone.now()
    )
    ordine.refresh_from_db()


# --- The money --------------------------------------------------------------------------------


def _bloccato(ordine: OrdinePayPal) -> OrdinePayPal:
    """Inside a transaction: one at a time on the same payment."""
    return OrdinePayPal.objects.select_for_update().get(pk=ordine.pk)


def _segna(ordine: OrdinePayPal, stato: str, problema: str = "") -> None:
    ordine.stato, ordine.problema = stato, problema[:300]
    ordine.save(update_fields=["stato", "problema", "aggiornato_il"])


@transaction.atomic
def _prenota(ordine: OrdinePayPal) -> OrdinePayPal:
    """Before asking for the money: the fees, locked, are still due for the same amount and
    nobody else is paying them. Otherwise the order ends here and nothing is taken."""
    ordine = _bloccato(ordine)
    if ordine.stato != StatoOrdine.CREATO:
        return ordine
    righe = list(ordine.righe.all())
    quote = {
        q.pk: q
        for q in Quota.objects.select_for_update()
        .filter(pk__in=[r.quota_id for r in righe])
        .order_by("pk")
    }
    cambiate = any(
        quote[r.quota_id].annullata_il or quote[r.quota_id].residuo != r.importo for r in righe
    )
    if not righe or cambiate or segnalazioni.in_verifica(quote.values()):
        _segna(
            ordine,
            StatoOrdine.ANNULLATO,
            "Nel frattempo le quote sono cambiate o qualcun altro le ha pagate: non ti è "
            "stato addebitato niente. Controlla le quote e, se serve, paga di nuovo.",
        )
        return ordine
    _segna(ordine, StatoOrdine.IN_CORSO)
    return ordine


def _chiave_cattura(ordine: OrdinePayPal) -> str:
    # After a refused card the next try must be a new request, or PayPal repeats the refusal.
    return str(uuid.uuid5(uuid.UUID(ordine.riferimento), f"cattura-{ordine.tentativi}"))


def cattura(ordine: OrdinePayPal, *, in_pagina: bool = False) -> OrdinePayPal:
    """Take the money the payer approved and record it. `in_pagina`: who pays is looking, no
    need to write to them that it went wrong."""
    ordine = _prenota(ordine)
    if ordine.stato != StatoOrdine.IN_CORSO:
        return ordine
    try:
        credenziali = _credenziali_di(ordine)
        risposta = paypal.cattura_ordine(credenziali, ordine.ordine_id, _chiave_cattura(ordine))
    except paypal.PayPalNonRisponde:
        return ordine  # maybe taken: the cron asks again
    except paypal.ErrorePayPal as errore:
        if errore.motivo != "ORDER_ALREADY_CAPTURED":
            return _cattura_rifiutata(ordine, errore)
        try:
            risposta = paypal.leggi_ordine(credenziali, ordine.ordine_id)
        except paypal.ErrorePayPal:
            return ordine
    presa = paypal.cattura_di(risposta)
    if presa is None:
        return ordine
    return applica(ordine, presa, in_pagina=in_pagina)


@transaction.atomic
def _cattura_rifiutata(ordine: OrdinePayPal, errore: paypal.ErrorePayPal) -> OrdinePayPal:
    ordine = _bloccato(ordine)
    if ordine.stato != StatoOrdine.IN_CORSO:
        return ordine
    logger.warning("PayPal: cattura rifiutata (%s)", errore.motivo or errore.stato)
    if errore.motivo in NON_APPROVATO:
        _segna(ordine, StatoOrdine.CREATO, "Il pagamento su PayPal non è stato completato.")
    elif errore.motivo in RIFIUTI:
        ordine.tentativi += 1
        ordine.save(update_fields=["tentativi"])
        _segna(ordine, StatoOrdine.CREATO, RIFIUTI[errore.motivo])
    elif errore.motivo in NON_ESISTE:
        _segna(ordine, StatoOrdine.ANNULLATO, "Il pagamento su PayPal è scaduto: ricomincia.")
    # Anything else (credentials withdrawn, a code never seen) stays in progress: the cron
    # tries again, and after a while it tells the treasurer.
    return ordine


def applica(ordine: OrdinePayPal, presa: dict, *, in_pagina: bool = False) -> OrdinePayPal:
    """What PayPal says of the money, on our side. Safe to repeat."""
    stato = presa.get("status")
    if stato == "COMPLETED" and "seller_receivable_breakdown" not in presa and presa.get("id"):
        # Without it the payment is recorded all the same, only its fee is missing.
        with suppress(paypal.ErrorePayPal):
            presa = paypal.leggi_cattura(_credenziali_di(ordine), presa["id"])
    with transaction.atomic():
        ordine = _bloccato(ordine)
        if ordine.pagamento_id or ordine.stato in (
            StatoOrdine.COMPLETATO,
            StatoOrdine.DA_SISTEMARE,
            StatoOrdine.SISTEMATO,
        ):
            return ordine
        suo = presa.get("custom_id") or presa.get("invoice_id")
        if stato == "COMPLETED" and suo and suo != ordine.riferimento:
            _da_sistemare(
                ordine,
                "PayPal ha risposto con l'incasso di un altro pagamento: controlla sul sito.",
            )
            return ordine
        if presa.get("id"):
            ordine.cattura_id = presa["id"]
            ordine.save(update_fields=["cattura_id"])
        if stato == "COMPLETED":
            _registra(ordine, presa)
        elif stato == "PENDING":
            _segna(ordine, StatoOrdine.SOSPESO)
        elif stato in ("DECLINED", "FAILED"):
            _segna(ordine, StatoOrdine.RIFIUTATO, "PayPal ha rifiutato il pagamento.")
            if not in_pagina:
                transaction.on_commit(lambda: _avvisa_rifiuto(ordine))
        elif stato == "REFUNDED":
            _segna(ordine, StatoOrdine.ANNULLATO, "Il pagamento è stato restituito su PayPal.")
        else:
            _da_sistemare(ordine, "PayPal dà per questo pagamento uno stato che l'app non conosce.")
    return ordine


def _registra(ordine: OrdinePayPal, presa: dict) -> None:
    """Payment, receipt and cash book (DEC-152), inside the caller's transaction."""
    if paypal.importo(presa.get("amount")) != ordine.totale:
        _da_sistemare(ordine, "PayPal ha incassato un importo diverso da quello chiesto.")
        return
    netto = paypal.importo((presa.get("seller_receivable_breakdown") or {}).get("net_amount"))
    righe = [
        servizi.Riga(r.quota, r.importo)
        for r in ordine.righe.select_related("quota__persona", "quota__tipo")
    ]
    try:
        with transaction.atomic():
            pagamento = servizi.registra_pagamento(
                data=timezone.localdate(),
                metodo=MetodoPagamento.PAYPAL,
                versato_da=segnalazioni._nome(ordine.utente) if ordine.utente else "PayPal",
                righe=righe,
                utente=ordine.utente,
            )
            segnalazioni.movimenti_paypal(pagamento, ordine.quota_paypal, netto, ordine.utente)
    except ValidationError as errore:
        # Paid meanwhile, cancelled, the year closed: the group decides (maintainer, 21/12).
        _da_sistemare(
            ordine,
            "I soldi sono arrivati su PayPal ma l'app non ha potuto registrarli: "
            + " ".join(errore.messages),
        )
        return
    ordine.pagamento = pagamento
    ordine.save(update_fields=["pagamento"])
    _segna(ordine, StatoOrdine.COMPLETATO)
    transaction.on_commit(lambda: servizi.invia_ricevuta(pagamento))


def _da_sistemare(ordine: OrdinePayPal, problema: str) -> None:
    _segna(ordine, StatoOrdine.DA_SISTEMARE, problema)
    transaction.on_commit(lambda: avvisa_gestori(ordine, problema))


def sistema(ordine: OrdinePayPal, utente, *, rimborsa_tutto: bool) -> OrdinePayPal:
    """A payment the app could not record: given back whole on PayPal, or dealt with by hand
    (recorded, or refunded elsewhere)."""
    if not rimborsa_tutto:
        with transaction.atomic():
            ordine = _bloccato(ordine)
            if ordine.stato != StatoOrdine.DA_SISTEMARE:
                raise ValidationError("Questo pagamento è già stato sistemato.")
            _segna(ordine, StatoOrdine.SISTEMATO, "Sistemato a mano.")
        return ordine
    with transaction.atomic():
        ordine = _bloccato(ordine)
        if ordine.stato != StatoOrdine.DA_SISTEMARE:
            raise ValidationError("Questo pagamento è già stato sistemato.")
        if not ordine.cattura_id:
            raise ValidationError(
                "PayPal non ha detto se ha incassato: controlla sul sito di PayPal."
            )
        if ordine.rimborsi.filter(stato__in=RIMBORSI_IN_ATTESA).exists():
            raise ValidationError("La restituzione su PayPal è già in corso.")
        rimborso = RimborsoPayPal.objects.create(
            ordine=ordine,
            importo=ordine.totale,
            motivo="Pagamento non dovuto",
            utente=utente,
        )
    _chiedi_rimborso(rimborso, subito=True)
    ordine.refresh_from_db()
    return ordine


# --- Money given back (DEC-472) ---------------------------------------------------------------


def rimborsa(
    riga, *, importo: Decimal, motivo: str, utente, atteso: Decimal | None = None
) -> RimborsoPayPal:
    """Give back on PayPal all or part of what a payment put on a fee: the fee's money only,
    never the extra for PayPal's costs. `atteso` is what the caller found still to be given
    back: if it is not that any more, another request came first."""
    ordine = OrdinePayPal.objects.filter(pagamento=riga.pagamento_id).first()
    if ordine is None:
        raise ValidationError(
            "Questo pagamento non è passato dall'app: restituiscilo da una cassa o da un conto."
        )
    if not motivo.strip():
        raise ValidationError("Indica il motivo.")
    if importo is None or importo <= 0:
        raise ValidationError("L'importo deve essere positivo.")
    controlla_anno_aperto(timezone.localdate())
    with transaction.atomic():
        ordine = _bloccato(ordine)
        in_attesa = sum(
            (r.importo for r in riga.rimborsi_paypal.filter(stato__in=RIMBORSI_IN_ATTESA)), ZERO
        )
        disponibile = riga.restituibile - in_attesa
        if atteso is not None and disponibile != atteso:
            raise ValidationError(
                "Nel frattempo i pagamenti di questo evento sono cambiati: ricarica la pagina."
            )
        if importo > disponibile:
            raise ValidationError(
                f"Su questa quota si possono restituire al massimo {euro(max(disponibile, ZERO))}."
            )
        rimborso = RimborsoPayPal.objects.create(
            ordine=ordine,
            riga=riga,
            importo=importo,
            motivo=motivo.strip()[:300],
            utente=utente,
        )
    return _chiedi_rimborso(rimborso, subito=True)


def _chiedi_rimborso(rimborso: RimborsoPayPal, *, subito: bool = False) -> RimborsoPayPal:
    """`subito`: who asked is looking and gets the refusal as an error, not as an email."""
    ordine = rimborso.ordine
    try:
        risposta = paypal.rimborsa(
            _credenziali_di(ordine),
            ordine.cattura_id,
            rimborso.importo,
            chiave=rimborso.riferimento,
            nota=rimborso.motivo,
        )
    except paypal.PayPalNonRisponde:
        return rimborso
    except paypal.ErrorePayPal as errore:
        messaggio = RIMBORSI_RIFIUTATI.get(errore.motivo) or (
            "PayPal non ha accettato la restituzione." if errore.motivo else str(errore)
        )
        logger.warning("PayPal: restituzione rifiutata (%s)", errore.motivo or errore.stato)
        _fallito(rimborso, "" if subito else messaggio)
        if subito:
            raise ValidationError(messaggio) from errore
        return rimborso
    return _applica_rimborso(rimborso, risposta)


def _fallito(rimborso: RimborsoPayPal, avviso: str = "") -> None:
    rimborso.stato = StatoRimborso.FALLITO
    rimborso.save(update_fields=["stato", "aggiornato_il"])
    if avviso:
        testo = f"La restituzione di {euro(rimborso.importo)} su PayPal non è riuscita. {avviso}"
        transaction.on_commit(lambda: avvisa_gestori(rimborso.ordine, testo))


@transaction.atomic
def _applica_rimborso(rimborso: RimborsoPayPal, risposta: dict) -> RimborsoPayPal:
    ordine = _bloccato(rimborso.ordine)
    rimborso = RimborsoPayPal.objects.select_for_update().get(pk=rimborso.pk)
    if rimborso.stato not in RIMBORSI_IN_ATTESA:
        return rimborso
    rimborso.rimborso_id = risposta.get("id") or rimborso.rimborso_id
    stato = risposta.get("status")
    if stato in ("FAILED", "CANCELLED"):
        rimborso.save(update_fields=["rimborso_id"])
        _fallito(rimborso, "Controlla sul sito di PayPal.")
        return rimborso
    if stato != "COMPLETED":
        rimborso.stato = StatoRimborso.SOSPESO
        rimborso.save()
        return rimborso
    if rimborso.riga_id is None:
        _segna(ordine, StatoOrdine.SISTEMATO, "Restituito tutto su PayPal.")
    else:
        commissione = paypal.importo(
            (risposta.get("seller_payable_breakdown") or {}).get("paypal_fee")
        )
        rimborso.restituzione = servizi.restituisci(
            rimborso.riga,
            importo=rimborso.importo,
            data=timezone.localdate(),
            motivo=rimborso.motivo,
            utente=rimborso.utente,
        )
        rimborso.trattenuta_resa = _trattenuta_resa(
            rimborso.restituzione, commissione, rimborso.utente
        )
    rimborso.stato = StatoRimborso.COMPLETATO
    rimborso.save()
    return rimborso


def _trattenuta_resa(restituzione, commissione: Decimal | None, utente):
    """The part of its fee PayPal gives back lowers "Trattenuta PayPal"."""
    from apps.cassa.models import TipoMovimento
    from apps.cassa.servizi import registra

    if not commissione or commissione <= 0:
        return None
    return registra(
        cassa=restituzione.movimento.cassa,
        tipo=TipoMovimento.USCITA,
        data=restituzione.data,
        importo=-commissione,
        descrizione=f"Trattenuta PayPal resa, ricevuta n. {restituzione.riga.pagamento.numero}",
        voce_id=TRATTENUTA_PAYPAL,
        rimborso_fornitore=True,
        utente=utente,
    )


# --- Contested payments -----------------------------------------------------------------------


def _soldi_tolti(ordine: OrdinePayPal) -> None:
    """PayPal took the whole payment back."""
    _restituito_tutto(
        ordine,
        "PayPal ha restituito il pagamento dopo una contestazione",
        "PayPal ha tolto al gruppo i soldi di un pagamento contestato.",
    )


def _restituito_tutto(ordine: OrdinePayPal, motivo: str, perche: str) -> None:
    """The whole payment went back to who paid: what is still recorded on the fees is given
    back by itself, they are due again, and so is PayPal's extra (DEC-538). Safe to repeat:
    the second time nothing is left."""
    with transaction.atomic():
        ordine = _bloccato(ordine)
        if ordine.stato in ORDINI_IN_ATTESA or ordine.stato == StatoOrdine.DA_SISTEMARE:
            _segna(ordine, StatoOrdine.SISTEMATO, "Restituito tutto a chi ha pagato.")
        if ordine.pagamento_id is None:
            return
        pagamento = ordine.pagamento
        blocca(pagamento)
        # Money kept as a credit of the family (DEC-553), and now gone from PayPal.
        crediti = Credito.objects.filter(restituzione__riga__pagamento=pagamento)
        if crediti:
            rimasti = sum((c.residuo for c in crediti), ZERO)
            avviso = (
                f"{perche} Una parte di questo pagamento era diventata un credito della "
                f"famiglia: ne restano {euro(rimasti)}. Se i soldi le sono tornati, registra il "
                "rimborso del credito dalla scheda della persona, dal conto PayPal. "
                + _quote_del_pagamento(ordine)
            )
            transaction.on_commit(lambda: avvisa_gestori(ordine, avviso))
        righe = [r for r in pagamento.righe.all() if r.restituibile > 0]
        if not righe or pagamento.annullato_il:
            return
        try:
            with transaction.atomic():
                restituzioni = [
                    servizi.restituisci(
                        riga,
                        importo=riga.restituibile,
                        data=timezone.localdate(),
                        motivo=motivo,
                        utente=None,
                    )
                    for riga in righe
                ]
                _quota_paypal_resa(ordine, restituzioni[0].movimento.cassa)
        except ValidationError as errore:
            esito = "L'app non ha potuto registrare la restituzione: " + " ".join(errore.messages)
        else:
            esito = "L'app ha registrato la restituzione e le quote tornano da pagare."
        testo = f"{perche} {esito} {_quote_del_pagamento(ordine)}"
        transaction.on_commit(lambda: avvisa_gestori(ordine, testo))


def _quota_paypal_resa(ordine: OrdinePayPal, cassa) -> None:
    """The extra for PayPal's costs went back with the payment: a negative "Quota PayPal".
    PayPal keeps its fee (seen in its sandbox, 22/12/2026), so "Trattenuta PayPal" stays."""
    from apps.cassa.models import TipoMovimento
    from apps.cassa.servizi import registra

    pagamento = ordine.pagamento
    gia = pagamento.movimenti.filter(voce_id=QUOTA_PAYPAL, importo__lt=0).exists()
    if ordine.quota_paypal <= 0 or gia:
        return
    registra(
        cassa=cassa,
        tipo=TipoMovimento.ENTRATA,
        data=timezone.localdate(),
        importo=-ordine.quota_paypal,
        descrizione=f"Quota PayPal restituita, ricevuta n. {pagamento.numero}",
        voce_id=QUOTA_PAYPAL,
        pagamento=pagamento,
        utente=None,
    )


# --- PayPal's notifications -------------------------------------------------------------------


def autentico(intestazioni, corpo: str) -> bool:
    """PayPalNonRisponde goes up: the notification will be sent again."""
    c = collegamento()
    return bool(c and c.avviso_id) and paypal.avviso_autentico(
        _credenziali(c), c.avviso_id, intestazioni, corpo
    )


def _cerca(*, cattura_id: str = "", ordine_id: str = "", riferimento: str = ""):
    for campo, valore in (
        ("cattura_id", cattura_id),
        ("ordine_id", ordine_id),
        ("riferimento", riferimento),
    ):
        if valore:
            trovato = OrdinePayPal.objects.filter(**{campo: valore}).first()
            if trovato:
                return trovato
    return None


def _ordine_della_risorsa(risorsa: dict) -> OrdinePayPal | None:
    """Of a capture or of a refund: which of the two arrives with a refund is not written in
    PayPal's documentation, a refund has a link "up" to its capture."""
    collegati = (risorsa.get("supplementary_data") or {}).get("related_ids") or {}
    sopra = paypal.collegamento(risorsa, "up").rstrip("/").rsplit("/", 1)[-1]
    return (
        _cerca(cattura_id=risorsa.get("id", ""))
        or _cerca(cattura_id=sopra)
        or _cerca(
            cattura_id=collegati.get("capture_id", ""),
            ordine_id=collegati.get("order_id", ""),
            riferimento=risorsa.get("custom_id") or risorsa.get("invoice_id") or "",
        )
    )


def ricevi(evento: dict) -> None:
    """A notification already verified. Dealt with once: were something to fail, it is not
    marked and PayPal sends it again (for three days)."""
    evento_id, tipo = evento.get("id", ""), evento.get("event_type", "")
    risorsa = evento.get("resource") or {}
    if not evento_id or EventoPayPal.objects.filter(evento_id=evento_id).exists():
        return
    if tipo == "CHECKOUT.ORDER.APPROVED":
        ordine = _cerca(ordine_id=risorsa.get("id", ""))
        if ordine:
            aggiorna(ordine)
    elif tipo.startswith("PAYMENT.CAPTURE."):
        _evento_cattura(tipo.rsplit(".", 1)[-1], risorsa)
    elif tipo.startswith("CUSTOMER.DISPUTE."):
        _evento_contestazione(tipo.rsplit(".", 1)[-1], risorsa)
    EventoPayPal.objects.get_or_create(evento_id=evento_id, defaults={"tipo": tipo[:80]})


def _evento_cattura(cosa: str, risorsa: dict) -> None:
    ordine = _ordine_della_risorsa(risorsa)
    if ordine is None:
        return  # a payment that did not come from the app
    if cosa == "REVERSED":
        _soldi_tolti(ordine)
    elif cosa == "REFUNDED":
        _evento_rimborso(ordine, risorsa)
    else:
        # The notifications may arrive out of order: what counts is what PayPal says now.
        cattura_id = risorsa.get("id") or ordine.cattura_id
        applica(ordine, paypal.leggi_cattura(_credenziali_di(ordine), cattura_id))


def _evento_rimborso(ordine: OrdinePayPal, risorsa: dict) -> None:
    nostro = ordine.rimborsi.filter(rimborso_id=risorsa.get("id") or "-").first() or (
        ordine.rimborsi.filter(riferimento=risorsa.get("custom_id") or "-").first()
    )
    if nostro:
        aggiorna_rimborso(nostro)
        return
    # Given back from PayPal's site (DEC-538): whole, the app records it; in part, it cannot
    # know on which fees, so who manages the payments is told.
    if risorsa.get("status") not in (None, "COMPLETED"):
        return
    cattura = paypal.leggi_cattura(_credenziali_di(ordine), ordine.cattura_id)
    in_attesa = ordine.rimborsi.filter(stato__in=RIMBORSI_IN_ATTESA).exists()
    if cattura.get("status") == "REFUNDED" and not in_attesa:
        _restituito_tutto(
            ordine,
            "Restituito dal sito di PayPal",
            "Il pagamento è stato restituito tutto dal sito di PayPal, non dall'app.",
        )
        return
    restituito = paypal.importo(risorsa.get("amount"))
    avvisa_gestori(
        ordine,
        f"Dal sito di PayPal sono stati restituiti {euro(restituito) if restituito else 'dei soldi'}"
        " di questo pagamento, non dall'app. Registra la restituzione sulle quote giuste: "
        "dalla scheda della persona, «Restituisci», come «Già restituita dal sito di PayPal». "
        + _quote_del_pagamento(ordine),
    )


def _quote_del_pagamento(ordine: OrdinePayPal) -> str:
    if ordine.pagamento_id is None:
        return ""
    righe = ordine.pagamento.righe.select_related("quota__persona", "quota__tipo")
    return (
        "Quote pagate: "
        + "; ".join(
            f"{r.quota.persona.nome} {r.quota.persona.cognome}, {r.quota.tipo.nome} "
            f"({euro(r.importo)})"
            for r in righe
        )
        + "."
    )


def _evento_contestazione(cosa: str, risorsa: dict) -> None:
    ordine = None
    for t in risorsa.get("disputed_transactions") or []:
        ordine = ordine or _cerca(
            cattura_id=t.get("seller_transaction_id", ""),
            riferimento=t.get("custom") or t.get("invoice_number") or "",
        )
    if ordine is None:
        return
    if cosa == "CREATED":
        avvisa_gestori(
            ordine,
            "Su PayPal è stata aperta una contestazione: rispondi sul sito di PayPal prima "
            "della scadenza che indica.",
        )
    elif cosa == "RESOLVED":
        esito = risorsa.get("dispute_outcome") or {}
        if esito.get("outcome_code") != "RESOLVED_BUYER_FAVOUR":
            return
        reso = paypal.importo(esito.get("amount_refunded"))
        if reso is not None and reso < ordine.totale:
            avvisa_gestori(
                ordine,
                f"PayPal ha chiuso una contestazione restituendo {euro(reso)}: registra la "
                "restituzione dalla scheda della persona.",
            )
        else:
            _soldi_tolti(ordine)


# --- What was left halfway (cron) -------------------------------------------------------------


def aggiorna(ordine: OrdinePayPal) -> OrdinePayPal:
    """How a payment not finished stands, asked to PayPal."""
    if ordine.stato not in (StatoOrdine.CREATO, *ORDINI_IN_ATTESA):
        return ordine
    da = timezone.now() - ordine.aggiornato_il
    if not ordine.ordine_id:  # still being created, or the server stopped in the middle
        if da > ABBANDONATO_DOPO:
            annulla(ordine)
        return ordine
    if ordine.stato == StatoOrdine.SOSPESO:
        try:
            presa = paypal.leggi_cattura(_credenziali_di(ordine), ordine.cattura_id)
        except paypal.ErrorePayPal:
            return ordine
        return applica(ordine, presa) if presa.get("status") != "PENDING" else ordine
    try:
        letto = paypal.leggi_ordine(_credenziali_di(ordine), ordine.ordine_id)
    except paypal.PayPalNonRisponde:
        letto = {}
    except paypal.ErrorePayPal as errore:
        letto = {"status": "VOIDED"} if errore.motivo in NON_ESISTE else {}
    presa = paypal.cattura_di(letto)
    if presa:
        return applica(ordine, presa)
    if letto.get("status") == "APPROVED":
        ordine = cattura(ordine)
    elif letto.get("status") and ordine.stato == StatoOrdine.IN_CORSO:
        # PayPal has no capture: nothing was taken.
        with transaction.atomic():
            ordine = _bloccato(ordine)
            if ordine.stato == StatoOrdine.IN_CORSO:
                _segna(ordine, StatoOrdine.CREATO, "Il pagamento su PayPal non è stato completato.")
        return ordine
    if ordine.stato == StatoOrdine.CREATO and da > ABBANDONATO_DOPO:
        annulla(ordine)
    elif ordine.stato == StatoOrdine.IN_CORSO and da > SENZA_RISPOSTA_DOPO:
        with transaction.atomic():
            ordine = _bloccato(ordine)
            if ordine.stato == StatoOrdine.IN_CORSO:
                _da_sistemare(
                    ordine,
                    "PayPal non ha mai detto se il pagamento è riuscito: controlla sul sito di "
                    "PayPal se i soldi sono arrivati.",
                )
    return ordine


def aggiorna_rimborso(rimborso: RimborsoPayPal) -> RimborsoPayPal:
    if rimborso.stato not in RIMBORSI_IN_ATTESA:
        return rimborso
    if rimborso.rimborso_id:
        try:
            risposta = paypal.leggi_rimborso(_credenziali_di(rimborso.ordine), rimborso.rimborso_id)
        except paypal.ErrorePayPal:
            return rimborso
        return _applica_rimborso(rimborso, risposta)
    if timezone.now() - rimborso.creato_il < RIPETIBILE_PER:
        return _chiedi_rimborso(rimborso)
    _fallito(
        rimborso,
        "PayPal non ha mai risposto: controlla sul suo sito se i soldi sono usciti, prima di "
        "rifarla.",
    )
    return rimborso


def ricontrolla() -> int:
    """Everything still open; one that fails does not stop the others."""
    aperti = [
        *((aggiorna, o) for o in OrdinePayPal.objects.filter(
            stato__in=(StatoOrdine.CREATO, *ORDINI_IN_ATTESA)
        )),
        *((aggiorna_rimborso, r) for r in RimborsoPayPal.objects.filter(
            stato__in=RIMBORSI_IN_ATTESA
        ).select_related("ordine")),
    ]  # fmt: skip
    for funzione, cosa in aperti:
        try:
            funzione(cosa)
        except Exception:
            logger.exception("PayPal: controllo non riuscito (%s %s)", type(cosa).__name__, cosa.pk)
    return len(aperti)


# --- Notices ----------------------------------------------------------------------------------


def avvisa_gestori(ordine: OrdinePayPal, testo: str) -> None:
    persone = policy.da_avvisare_per_paypal()
    notifica("riepiloghi", persone, "Pagamento con PayPal da controllare", "/impostazioni")
    invia(
        "paypal_da_controllare",
        {
            "Cosa è successo": testo,
            "Importo": euro(ordine.totale),
            "Codice": ordine.cattura_id or ordine.ordine_id or "—",
            "Link": f"{settings.FRONTEND_URL}/impostazioni",
        },
        [p.utente.email for p in persone],
    )


def _avvisa_rifiuto(ordine: OrdinePayPal) -> None:
    if ordine.utente is None:
        return
    persona = policy.persona_di(ordine.utente)
    if persona:
        notifica("promemoria_quote", [persona], "Pagamento con PayPal non riuscito", "/mie-quote")
    invia(
        "paypal_rifiutato",
        {
            "Importo": euro(ordine.totale),
            "Data": f"{timezone.localtime(ordine.creato_il):%d/%m/%Y}",
            "Link": f"{settings.FRONTEND_URL}/mie-quote",
        },
        [ordine.utente.email],
    )
