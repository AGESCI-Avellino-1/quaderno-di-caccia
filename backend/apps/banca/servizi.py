"""Loading a statement and turning its lines into cash book movements (DEC-221…DEC-224):
the bank's, PayPal's (DEC-494), Nexi's list of POS payments, which explains the bank's
POS payouts (DEC-495), and another bank's with the account's own format (DEC-503).

Proposals only: nothing enters the cash book until the treasurer confirms. The bank's
text holds personal data: never logged."""

import hashlib
import re
import unicodedata
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Case, Q, Sum, When
from django.utils import timezone

from apps.anagrafica.models import Persona
from apps.cassa import servizi as cassa_servizi
from apps.cassa.catalogo import ENTRATA, TRATTENUTA_PAYPAL, USCITA, catalogo_del_giorno
from apps.cassa.models import Cassa, Movimento, TipoCassa, TipoMovimento
from apps.core.blocchi import blocca
from apps.quote.models import MetodoPagamento, OrdinePayPal, Quota, RimborsoPayPal
from apps.quote.segnalazioni import movimenti_paypal
from apps.quote.servizi import Riga, famiglia, invia_ricevuta, registra_pagamento

from . import configurabile, nexi, paypal
from . import estratto as lettore
from .models import CartaUnita, EstrattoConto, RigaBanca, TransazionePOS, VoceImparata

ZERO = Decimal("0.00")
# A movement recorded by hand may carry a date a few days off the bank's.
TOLLERANZA = timedelta(days=10)
# Bank operations whose cost goes to "Oneri e servizi bancari" (DEC-223).
SPESE_BANCARIE = ("COSTO ", "COMMISSIONE", "CANONE", "BOLLO", "SPESE")
CARTA = re.compile(r"CARTA\s+(?:N\.\s*)?(\d{4})\b")
# The bank's line for a payout of POS payments ("Accredito POS al netto…").
ACCREDITO_POS = "ACCREDITO POS"
# Nexi pays a day's payments some days after it accounted them.
ATTESA_POS = timedelta(days=15)
FORMATO_IGNOTO = (
    "File non riconosciuto: si caricano la «Lista movimenti» della banca (Excel), le attività "
    "di PayPal (CSV) e le transazioni del POS Nexi (CSV). Per un'altra banca, configura il "
    "formato del conto."
)


def formato_del_conto(cassa: Cassa):
    """The account's own format (DEC-503), if any."""
    from .models import FormatoEstratto

    return FormatoEstratto.objects.filter(cassa=cassa).first()


# --- Loading ---------------------------------------------------------------------------


def _testo(contenuto: bytes) -> str:
    try:
        return contenuto.decode("utf-8-sig")
    except UnicodeDecodeError:
        return ""


def formato(contenuto: bytes, cassa: Cassa | None = None) -> str:
    """ "banca" (an Excel: Intesa's, or another bank's with the account's format), "paypal",
    "pos" (Nexi), or "configurato" (a CSV of another bank, DEC-503), from the file itself."""
    if contenuto.startswith(b"PK"):
        return "banca"
    testo = _testo(contenuto[:4096])
    if paypal.riconosce(testo):
        return "paypal"
    if nexi.riconosce(testo):
        return "pos"
    if cassa is not None and formato_del_conto(cassa) is not None:
        return "configurato"
    raise ValidationError(FORMATO_IGNOTO)


def carica_file(
    cassa: Cassa,
    contenuto: bytes,
    utente,
    saldo_iniziale: Decimal | None = None,
    saldo_finale: Decimal | None = None,
) -> dict:
    """Any of the files, on the account it belongs to. Balances written by hand are used
    only for a file without them (DEC-503)."""
    tipo = formato(contenuto, cassa)
    if tipo == "pos":
        nuove, presenti = carica_pos(cassa, contenuto)
        return {
            "formato": tipo,
            "righe_nuove": nuove,
            "righe_gia_presenti": presenti,
            "abbinate": abbina_pos(cassa),
        }
    estratto = carica(cassa, contenuto, utente, saldo_iniziale, saldo_finale)
    return {
        "formato": tipo,
        "senza_controllo_saldi": estratto.data_finale is None,
        "righe_nuove": estratto.righe_nuove,
        "righe_gia_presenti": estratto.righe_gia_presenti,
        "saldo_iniziale": estratto.saldo_iniziale,
        "saldo_finale": estratto.saldo_finale,
        "data_finale": estratto.data_finale,
        "abbinate": abbina_pos(cassa) if cassa.tipo == TipoCassa.BANCA else 0,
    }


def _saldi_a_mano(letto, saldo_iniziale: Decimal | None, saldo_finale: Decimal | None):
    """A file without balances (DEC-503): those written by hand are checked against its
    lines; without them the check is skipped (no final date, so no comparison later)."""
    if (saldo_iniziale is None) != (saldo_finale is None):
        raise ValidationError("Scrivi tutti e due i saldi, o nessuno.")
    if saldo_iniziale is None:
        letto.saldo_iniziale = letto.saldo_finale = ZERO
        letto.data_finale = None
        return
    if saldo_iniziale + sum((m.importo for m in letto.movimenti), ZERO) != saldo_finale:
        raise ValidationError(
            "I movimenti del file non tornano con i saldi che hai scritto: controllali."
        )
    letto.saldo_iniziale, letto.saldo_finale = saldo_iniziale, saldo_finale


def carica(
    cassa: Cassa,
    contenuto: bytes,
    utente,
    saldo_iniziale: Decimal | None = None,
    saldo_finale: Decimal | None = None,
) -> EstrattoConto:
    """Store the lines not loaded yet; a line before the account's initial balance is
    already in it and is not stored."""
    tipo = formato(contenuto, cassa)
    if tipo == "paypal":
        if cassa.tipo != TipoCassa.PAYPAL:
            raise ValidationError("Le attività di PayPal vanno sul conto PayPal.")
        letto = paypal.leggi(contenuto)
    elif tipo in ("banca", "configurato"):
        if cassa.tipo != TipoCassa.BANCA:
            raise ValidationError("L'estratto conto della banca va sul conto bancario.")
        proprio = formato_del_conto(cassa)
        try:
            if tipo == "configurato":
                raise ValidationError(FORMATO_IGNOTO)
            letto = lettore.leggi(contenuto)
        except ValidationError as errore:
            # Not Intesa's at all: the account's own format, if it has one (DEC-503). An
            # Intesa file with wrong balances keeps its own message.
            altro = errore.messages not in ([lettore.NON_E_LISTA_MOVIMENTI], [FORMATO_IGNOTO])
            if proprio is None or altro:
                raise
            letto = configurabile.leggi(contenuto, proprio)
        if letto.saldo_iniziale is None:
            _saldi_a_mano(letto, saldo_iniziale, saldo_finale)
    else:
        raise ValidationError("Le transazioni del POS vanno sul conto bancario dove arrivano.")
    with transaction.atomic():
        estratto = EstrattoConto.objects.create(
            cassa=cassa,
            data_iniziale=letto.data_iniziale,
            saldo_iniziale=letto.saldo_iniziale,
            data_finale=letto.data_finale,
            saldo_finale=letto.saldo_finale,
            caricato_da=utente,
        )
        presenti = set(
            RigaBanca.objects.filter(
                impronta__in=[m.impronta for m in letto.movimenti]
            ).values_list("impronta", flat=True)
        )
        nuove = [
            RigaBanca(
                estratto=estratto,
                cassa=cassa,
                data=m.data,
                data_valuta=m.data_valuta,
                operazione=m.operazione,
                dettaglio=m.dettaglio,
                importo=m.importo + m.commissione,
                commissione=m.commissione,
                impronta=m.impronta,
            )
            for m in letto.movimenti
            if m.impronta not in presenti and m.data >= cassa.data_saldo_iniziale
        ]
        RigaBanca.objects.bulk_create(nuove)
        estratto.righe_nuove = len(nuove)
        estratto.righe_gia_presenti = len(presenti)
        estratto.save(update_fields=["righe_nuove", "righe_gia_presenti"])
        if tipo == "paypal":
            codici = {m.impronta: m.codice for m in letto.movimenti}
            _collega_pagati_nell_app({codici[r.impronta]: r for r in nuove}, utente)
    return estratto


def _collega_pagati_nell_app(righe: dict[str, RigaBanca], utente) -> None:
    """What was paid or given back on PayPal inside the app is already in the cash book: the
    line with the same transaction code links by itself (DEC-533). When the amounts do not
    match the line stays to be linked by hand."""
    trovati: dict[str, list[int]] = {}
    for ordine in OrdinePayPal.objects.filter(
        cattura_id__in=[c for c in righe if c], pagamento__isnull=False
    ).select_related("pagamento"):
        trovati[ordine.cattura_id] = [m.pk for m in ordine.pagamento.movimenti.all()]
    for rimborso in RimborsoPayPal.objects.filter(
        rimborso_id__in=[c for c in righe if c], restituzione__isnull=False
    ).select_related("restituzione__movimento"):
        trovati[rimborso.rimborso_id] = [rimborso.restituzione.movimento.pk] + (
            [rimborso.trattenuta_resa_id] if rimborso.trattenuta_resa_id else []
        )
    for codice, movimenti in trovati.items():
        with suppress(ValidationError):
            collega(righe[codice], movimenti, utente)


def carica_pos(cassa: Cassa, contenuto: bytes) -> tuple[int, int]:
    """Nexi's payments not loaded yet, on the bank account where Nexi pays them."""
    if cassa.tipo != TipoCassa.BANCA:
        raise ValidationError("Le transazioni del POS vanno sul conto bancario dove arrivano.")
    lette = nexi.leggi(contenuto)
    presenti = set(
        TransazionePOS.objects.filter(impronta__in=[t.impronta for t in lette]).values_list(
            "impronta", flat=True
        )
    )
    nuove = [
        TransazionePOS(
            cassa=cassa,
            data=t.data,
            data_contabile=t.data_contabile,
            importo=t.importo,
            commissione=t.commissione,
            netto=t.netto,
            circuito=t.circuito,
            impronta=t.impronta,
        )
        for t in lette
        if t.impronta not in presenti
    ]
    TransazionePOS.objects.bulk_create(nuove)
    return len(nuove), len(presenti)


def _sottoinsieme(transazioni: list[TransazionePOS], obiettivo: Decimal):
    """The earliest payments whose net amounts add up to `obiettivo`, or None."""
    centesimi = int(obiettivo * 100)
    raggiunti: dict[int, list[int]] = {0: []}
    for i, t in enumerate(transazioni):
        valore = int(t.netto * 100)
        for somma, scelti in list(raggiunti.items()):
            nuova = somma + valore
            if nuova <= centesimi and nuova not in raggiunti:
                raggiunti[nuova] = [*scelti, i]
        if centesimi in raggiunti:
            return [transazioni[k] for k in raggiunti[centesimi]]
    return None


def _transazioni_dell_accredito(riga: RigaBanca, libere: list[TransazionePOS]):
    """Nexi pays each card circuit apart (seen in the group's statements, 2025/26): one
    circuit first, then any mix."""
    candidate = [t for t in libere if riga.data - ATTESA_POS <= t.data_contabile <= riga.data]
    for circuito in dict.fromkeys(t.circuito for t in candidate):
        trovate = _sottoinsieme([t for t in candidate if t.circuito == circuito], riga.importo)
        if trovate:
            return trovate
    return _sottoinsieme(candidate, riga.importo)


@transaction.atomic
def abbina_pos(cassa: Cassa) -> int:
    """Each POS payout of the bank still to confirm, and not changed by hand, gets the
    payments it is made of and their fee (DEC-495). A proposal: the treasurer may change it
    until the line is confirmed (`cambia_pos`). The larger payouts of a day first: they
    leave fewer ways."""
    libere = list(
        TransazionePOS.objects.filter(cassa=cassa, riga__isnull=True).order_by(
            "data_contabile", "data", "pk"
        )
    )
    accrediti = (
        da_abbinare(cassa)
        .filter(
            operazione__istartswith=ACCREDITO_POS,
            transazioni_pos__isnull=True,
            pos_a_mano_il__isnull=True,
        )
        .order_by("data", "-importo", "pk")
    )
    abbinate = 0
    for riga in accrediti:
        trovate = _transazioni_dell_accredito(riga, libere)
        if not trovate:
            continue
        lordo = sum((t.importo for t in trovate), ZERO)
        riga.commissione = riga.importo - lordo
        riga.save(update_fields=["commissione"])
        TransazionePOS.objects.filter(pk__in=[t.pk for t in trovate]).update(riga=riga)
        libere = [t for t in libere if t not in trovate]
        abbinate += 1
    return abbinate


def e_accredito_pos(riga: RigaBanca) -> bool:
    return riga.operazione.upper().startswith(ACCREDITO_POS) and riga.importo > ZERO


def pos_liberi(riga: RigaBanca) -> list[TransazionePOS]:
    """The POS payments the treasurer may add to a payout: not in another line, accounted
    in the month before it (DEC-495)."""
    if not e_accredito_pos(riga):
        return []
    return list(
        TransazionePOS.objects.filter(
            cassa=riga.cassa,
            riga__isnull=True,
            data_contabile__range=(riga.data - timedelta(days=31), riga.data),
        ).order_by("data", "pk")
    )


@transaction.atomic
def cambia_pos(riga: RigaBanca, transazione_ids: list[int]) -> RigaBanca:
    """The treasurer's choice of the payments a POS payout is made of, until the line is
    confirmed (DEC-495): their net amounts must make the bank's; none clears the match. The
    app does not match the line again by itself."""
    blocca(riga)
    if not e_accredito_pos(riga):
        raise ValidationError("Solo un accredito del POS è fatto di pagamenti con il POS.")
    if not da_abbinare(riga.cassa).filter(pk=riga.pk).exists():
        raise ValidationError("La riga è già in prima nota: scollegala prima di cambiarla.")
    scelte = list(
        TransazionePOS.objects.select_for_update().filter(
            Q(riga__isnull=True) | Q(riga=riga), cassa=riga.cassa, pk__in=transazione_ids
        )
    )
    if len(scelte) != len(set(transazione_ids)):
        raise ValidationError("Pagamenti del POS non trovati o già in un altro accredito.")
    if scelte and sum((t.netto for t in scelte), ZERO) != riga.importo:
        raise ValidationError(
            "La somma dei pagamenti scelti, tolte le commissioni, deve essere uguale "
            "all'accredito della banca."
        )
    riga.transazioni_pos.update(riga=None)
    TransazionePOS.objects.filter(pk__in=[t.pk for t in scelte]).update(riga=riga)
    riga.commissione = riga.importo - sum((t.importo for t in scelte), ZERO) if scelte else ZERO
    riga.pos_a_mano_il = timezone.now()
    riga.save(update_fields=["commissione", "pos_a_mano_il"])
    return riga


def da_abbinare(cassa: Cassa):
    """Lines with no movement in the cash book, or whose movements were all reversed."""
    collegate = RigaBanca.objects.filter(
        movimenti__isnull=False,
        movimenti__storno__isnull=True,
        movimenti__storno_di__isnull=True,
    )
    return RigaBanca.objects.filter(cassa=cassa).exclude(pk__in=collegate).order_by("data", "pk")


# --- Proposals -------------------------------------------------------------------------


def _parole(testo: str) -> set[str]:
    normale = unicodedata.normalize("NFKD", testo.upper())
    lettere = "".join(c if "A" <= c <= "Z" or c.isdigit() else " " for c in normale)
    return {p for p in lettere.split() if len(p) >= 3}


def unita_della_carta(riga: RigaBanca):
    trovata = CARTA.search(riga.dettaglio.upper())
    if not trovata:
        return None
    carta = CartaUnita.objects.filter(ultime_cifre=trovata.group(1)).select_related("unita")
    return carta.first().unita if carta.exists() else None


def _gia_collegati(cassa: Cassa):
    """Movements already on a line of this account. A transfer between the bank and PayPal
    sits on one line of each (DEC-494)."""
    return RigaBanca.objects.filter(cassa=cassa, movimenti__isnull=False).values("movimenti")


def _sul_conto(cassa: Cassa) -> Q:
    """Movements of the account: its own, and transfers into it from another box (cash paid
    in, PayPal moved to the bank)."""
    return Q(cassa=cassa) | Q(cassa_destinazione=cassa, tipo=TipoMovimento.GIROCONTO)


def effetto_sul_conto(movimento: Movimento, cassa: Cassa) -> Decimal:
    """What a movement changes on the account: a transfer into it adds its amount."""
    if movimento.cassa_destinazione_id == cassa.pk:
        return movimento.importo
    return movimento.effetto


def movimenti_registrati(riga: RigaBanca) -> list[dict]:
    """Movements recorded by hand that may be this line: same amount on the account,
    close date, not reversed, not linked to another line; a fee payment counts as one,
    with all its movements."""
    vicini = (
        Movimento.objects.filter(
            _sul_conto(riga.cassa),
            data__range=(riga.data - TOLLERANZA, riga.data + TOLLERANZA),
            storno__isnull=True,
            storno_di__isnull=True,
        )
        .exclude(pk__in=_gia_collegati(riga.cassa))
        .exclude(tipo=TipoMovimento.RETTIFICA)
        # A family's credit born or used (DEC-553): no money moved. Refunded, it did.
        .exclude(pagamento__metodo=MetodoPagamento.CREDITO)
        .exclude(restituzione__credito__isnull=False)
        .exclude(credito__isnull=False, importo__gt=0)
    )
    importi = {riga.importo, riga.lordo}
    proposte = []
    pos = _pagamenti_pos(riga, vicini)
    if pos:
        proposte.append(pos)
    for m in vicini.filter(pagamento__isnull=True, cassa=riga.cassa, effetto__in=importi):
        proposte.append({"movimenti": [m.pk], "descrizione": m.descrizione, "data": m.data})
    # A transfer into the account recorded from the other box (DEC-465).
    for m in vicini.filter(cassa_destinazione=riga.cassa, importo__in=importi):
        proposte.append(
            {
                "movimenti": [m.pk],
                "descrizione": f"Giroconto da «{m.cassa.nome}»: {m.descrizione}",
                "data": m.data,
            }
        )
    pagamenti = (
        vicini.filter(pagamento__isnull=False, cassa=riga.cassa)
        .values("pagamento")
        .annotate(totale=Sum("effetto"))
        .filter(totale__in=importi)
    )
    for p in pagamenti:
        movimenti = list(vicini.filter(pagamento=p["pagamento"], cassa=riga.cassa))
        pagamento = movimenti[0].pagamento
        proposte.append(
            {
                "movimenti": [m.pk for m in movimenti],
                "descrizione": f"Pagamento di quote, ricevuta n. {pagamento.numero}",
                "data": pagamento.data,
            }
        )
    return proposte


def _pagamenti_pos(riga: RigaBanca, vicini) -> dict | None:
    """A POS payout: the payments recorded by hand (by card, DEC-462), one for each of
    Nexi's, same amount and close date; all of them or no proposal."""
    transazioni = list(riga.transazioni_pos.order_by("data", "pk"))
    if not transazioni:
        return None
    usati: set[int] = set()
    scelti: list[Movimento] = []
    numeri: list[str] = []
    for t in transazioni:
        intorno = vicini.filter(
            cassa=riga.cassa, data__range=(t.data - TOLLERANZA, t.data + TOLLERANZA)
        ).exclude(pk__in=usati)
        gruppi = (
            intorno.filter(pagamento__isnull=False)
            .values("pagamento")
            .annotate(totale=Sum("effetto"))
            .filter(totale=t.importo)
            .order_by(Case(When(pagamento__metodo=MetodoPagamento.CARTA, then=0), default=1))
        )
        if gruppi:
            movimenti = list(intorno.filter(pagamento=gruppi[0]["pagamento"]))
            numeri.append(str(movimenti[0].pagamento.numero))
        else:
            singolo = intorno.filter(pagamento__isnull=True, effetto=t.importo).first()
            if singolo is None:
                return None
            movimenti = [singolo]
        usati.update(m.pk for m in movimenti)
        scelti.extend(movimenti)
    descrizione = "Pagamenti con il POS" + (f", ricevute n. {', '.join(numeri)}" if numeri else "")
    return {"movimenti": [m.pk for m in scelti], "descrizione": descrizione, "data": riga.data}


@dataclass
class Famiglia:
    punti: int = 0
    quote: list[Quota] = field(default_factory=list)


def quote_proposte(riga: RigaBanca, quante: int = 5) -> list[dict]:
    """Families with open fees, best first: names of a member or a parent in the bank's
    text (the payer and the reason), the codice socio, an amount equal to one fee or to
    all the family's open fees (DEC-222)."""
    if riga.importo <= ZERO:
        return []
    parole = _parole(riga.dettaglio)
    aperte = [
        q
        for q in Quota.objects.valide().select_related("persona", "tipo").order_by("scadenza")
        if q.residuo > ZERO
    ]
    famiglie: dict[frozenset, Famiglia] = {}
    per_persona: dict[int, frozenset] = {}
    for quota in aperte:
        chiave = per_persona.get(quota.persona_id)
        if chiave is None:
            chiave = frozenset(famiglia(quota.persona))
            for pk in chiave:
                per_persona[pk] = chiave
        famiglie.setdefault(chiave, Famiglia()).quote.append(quota)
    risultato = []
    for chiave, fam in famiglie.items():
        persone = Persona.objects.filter(pk__in=chiave)
        for p in persone:
            if _parole(p.cognome) & parole:
                fam.punti += 2 + (1 if _parole(p.nome) & parole else 0)
            if p.codice_socio and p.codice_socio in parole:
                fam.punti += 5
        totale = sum((q.residuo for q in fam.quote), ZERO)
        # Among fees of the same amount, the one of the member named in the bank's text,
        # then the one whose type is named ("censimento"); else the earliest due.
        stesso_importo = [q for q in fam.quote if q.residuo == riga.lordo]
        singola = (
            max(
                stesso_importo,
                key=lambda q: (
                    len(_parole(f"{q.persona.nome} {q.persona.cognome}") & parole),
                    len(_parole(q.tipo.nome) & parole),
                ),
            )
            if stesso_importo
            else None
        )
        if totale == riga.lordo:
            fam.punti += 3
            ripartizione = [(q, q.residuo) for q in fam.quote]
        elif singola is not None:
            fam.punti += 2
            ripartizione = [(singola, singola.residuo)]
        else:
            ripartizione = []
        if fam.punti < 2:
            continue
        risultato.append(
            {
                "punti": fam.punti,
                "quote": fam.quote,
                "ripartizione": {q.pk: importo for q, importo in ripartizione},
            }
        )
    risultato.sort(key=lambda f: -f["punti"])
    return risultato[:quante]


def ordinante(riga: RigaBanca) -> str:
    """Who sent a transfer, as the bank or PayPal writes it (to fill "versato da")."""
    if riga.cassa.tipo == TipoCassa.PAYPAL:
        trovato = re.match(r"Nome:\s*(.+?)(?:\s·\s|$)", riga.dettaglio)
        return trovato.group(1).strip()[:200] if trovato else ""
    trovato = re.search(r"ORD\.:\s*(.+?)(?:\s{2,}|$)", riga.dettaglio) or re.search(
        r"MITT\.:\s*(.+?)\s+BENEF\.:", riga.dettaglio
    )
    return trovato.group(1).strip()[:200] if trovato else ""


def _conto_di(tipo: str) -> Cassa | None:
    """The group's account of that kind, when there is only one."""
    conti = list(Cassa.objects.filter(attiva=True, tipo=tipo)[:2])
    return conti[0] if len(conti) == 1 else None


def _verso_l_altro_conto(riga: RigaBanca) -> bool:
    """Money between the bank and PayPal (DEC-494): PayPal taking from the bank what its
    balance lacks, or sending its balance to the bank."""
    if riga.cassa.tipo == TipoCassa.PAYPAL:
        operazione = riga.operazione.upper()
        return operazione.startswith("BONIFICO BANCARIO SUL CONTO PAYPAL") or (
            "TRASFERIMENTO" in operazione and riga.importo < 0
        )
    return "PAYPAL" in riga.dettaglio.upper()


def _altro_conto(riga: RigaBanca) -> Cassa | None:
    return _conto_di(TipoCassa.BANCA if riga.cassa.tipo == TipoCassa.PAYPAL else TipoCassa.PAYPAL)


def proposta_entrata(riga: RigaBanca) -> dict:
    """For money in: the box it comes from when it is money moved between the bank and
    PayPal (DEC-465, DEC-494)."""
    if riga.importo > ZERO and _verso_l_altro_conto(riga):
        return {"cassa_origine": _altro_conto(riga)}
    return {"cassa_origine": None}


def proposta_uscita(riga: RigaBanca) -> dict:
    """For money out: a transfer to the unit's cash for a withdrawal with its card, the
    bank charges category for costs and fees, the unit of a card (DEC-223, DEC-224);
    money moved between the bank and PayPal (DEC-494)."""
    operazione = riga.operazione.upper()
    if _verso_l_altro_conto(riga):
        return {
            "tipo": TipoMovimento.GIROCONTO,
            "unita": None,
            "cassa_destinazione": _altro_conto(riga),
        }
    unita = unita_della_carta(riga)
    if operazione.startswith("PRELIEVO"):
        contanti = (
            Cassa.objects.filter(attiva=True, tipo=TipoCassa.CONTANTI, unita=unita).first()
            if unita
            else None
        )
        return {"tipo": TipoMovimento.GIROCONTO, "unita": unita, "cassa_destinazione": contanti}
    voce = ""
    if operazione.startswith(SPESE_BANCARIE):
        voce = catalogo_del_giorno(riga.data).cerca(USCITA, "A.2", "Oneri e servizi bancari").id
    return {"tipo": TipoMovimento.USCITA, "unita": unita, "voce_id": voce}


# --- What the treasurer chose last time (DEC-513) ----------------------------------------


def impronta_testo(riga: RigaBanca) -> str:
    """The same text for the lines that only differ by dates, amounts, codes and numbers: the
    words without a digit, money in and money out apart. Only its fingerprint is kept."""
    testo = unicodedata.normalize("NFKD", f"{riga.operazione} {riga.dettaglio}".upper())
    testo = "".join(c for c in testo if not unicodedata.combining(c))
    parole = [p for p in re.split(r"[^A-Z0-9]+", testo) if p and not re.search(r"\d", p)]
    lato = "E" if riga.importo > ZERO else "U"
    return hashlib.sha256(f"{lato} {' '.join(parole)}".encode()).hexdigest()


def _impara(riga: RigaBanca, *, voce_id: str, unita, descrizione: str, altra_cassa) -> None:
    azione = VoceImparata.Azione.GIROCONTO if altra_cassa else VoceImparata.Azione.MOVIMENTO
    voce, creata = VoceImparata.objects.get_or_create(
        cassa=riga.cassa,
        impronta=impronta_testo(riga),
        defaults={
            "azione": azione,
            "voce_id": voce_id,
            "unita": unita,
            "altra_cassa": altra_cassa,
            "descrizione": descrizione[:300],
        },
    )
    if not creata:
        voce.azione, voce.voce_id, voce.unita = azione, voce_id, unita
        voce.altra_cassa, voce.descrizione = altra_cassa, descrizione[:300]
        voce.volte += 1
        voce.save()


def imparata(riga: RigaBanca) -> VoceImparata | None:
    """What was chosen for a line with the same text, if it still applies: a category of the
    line's balance year on the right side, an active other box."""
    voce = (
        VoceImparata.objects.filter(cassa=riga.cassa, impronta=impronta_testo(riga))
        .select_related("altra_cassa")
        .first()
    )
    if voce is None:
        return None
    if voce.azione == VoceImparata.Azione.GIROCONTO:
        altra = voce.altra_cassa
        return voce if altra is not None and altra.attiva and altra.pk != riga.cassa_id else None
    trovata = catalogo_del_giorno(riga.data).voce(voce.voce_id)
    lato = ENTRATA if riga.lordo > ZERO else USCITA
    return voce if trovata is not None and trovata.lato == lato and trovata.a_mano else None


def senza_voce(riga: RigaBanca) -> bool:
    """A line the app has nothing to propose for: what the optional AI may look at (DEC-513)."""
    if imparata(riga) is not None:
        return False
    if riga.lordo > ZERO:
        return proposta_entrata(riga)["cassa_origine"] is None and not quote_proposte(riga)
    proposta = proposta_uscita(riga)
    return proposta["tipo"] == TipoMovimento.USCITA and not proposta.get("voce_id")


# --- Confirmations ---------------------------------------------------------------------


def _commissione(riga: RigaBanca, utente) -> Movimento:
    """The fee kept on the way, an outflow of its own: "Trattenuta PayPal" (DEC-254) or the
    bank charges for Nexi's (DEC-495)."""
    if riga.cassa.tipo == TipoCassa.PAYPAL:
        voce, descrizione = TRATTENUTA_PAYPAL, "Trattenuta PayPal"
    else:
        voce = catalogo_del_giorno(riga.data).cerca(USCITA, "A.2", "Oneri e servizi bancari").id
        descrizione = "Commissioni del POS"
    return cassa_servizi.registra(
        cassa=riga.cassa,
        tipo=TipoMovimento.USCITA,
        data=riga.data,
        importo=-riga.commissione,
        descrizione=descrizione,
        utente=utente,
        voce_id=voce,
    )


def _libera(riga: RigaBanca) -> None:
    blocca(riga)
    if riga.pk in da_abbinare(riga.cassa).values_list("pk", flat=True):
        riga.movimenti.clear()
        return
    raise ValidationError("Questa riga della banca è già in prima nota.")


def _conferma(riga: RigaBanca, movimenti: list[Movimento], utente) -> RigaBanca:
    """The movements must make the line's amount; when they make the money moved before
    the fee, the fee is recorded with them."""
    totale = sum((effetto_sul_conto(m, riga.cassa) for m in movimenti), ZERO)
    if riga.commissione and totale == riga.lordo:
        movimenti = [*movimenti, _commissione(riga, utente)]
    elif totale != riga.importo:
        raise ValidationError("L'importo non corrisponde a quello della banca.")
    riga.movimenti.set(movimenti)
    riga.confermata_il = timezone.now()
    riga.confermata_da = utente
    riga.save(update_fields=["confermata_il", "confermata_da"])
    return riga


@transaction.atomic
def collega(riga: RigaBanca, movimento_ids: list[int], utente) -> RigaBanca:
    """Movements already recorded by hand: no second copy."""
    _libera(riga)
    # Of two lines linked to the same movement, only one gets it.
    blocca(*Movimento.objects.filter(pk__in=movimento_ids))
    movimenti = list(
        Movimento.objects.filter(
            _sul_conto(riga.cassa),
            pk__in=movimento_ids,
            storno__isnull=True,
            storno_di__isnull=True,
        ).exclude(pk__in=_gia_collegati(riga.cassa))
    )
    if len(movimenti) != len(set(movimento_ids)):
        raise ValidationError("Movimenti non trovati o già collegati ad altre righe della banca.")
    return _conferma(riga, movimenti, utente)


@transaction.atomic
def paga_quote(riga: RigaBanca, righe: list[Riga], versato_da: str, utente) -> RigaBanca:
    """A transfer for fees: the payment with its receipt, in the cash book on this
    account with the bank's date (DEC-152, DEC-222); the receipt is emailed as for any
    other payment (DEC-84). On PayPal what the family paid beyond the fees is the "Quota
    PayPal" and what PayPal kept the "Trattenuta PayPal" (DEC-254, DEC-494); a POS payout
    is a card payment, its fee recorded with it (DEC-495)."""
    _libera(riga)
    if riga.lordo <= ZERO:
        raise ValidationError("Solo un accredito può pagare delle quote.")
    totale = sum((r.importo for r in righe), ZERO)
    su_paypal = riga.cassa.tipo == TipoCassa.PAYPAL
    if totale > riga.lordo or (totale != riga.lordo and not su_paypal):
        raise ValidationError("La somma delle quote deve essere uguale all'importo ricevuto.")
    if su_paypal:
        metodo = MetodoPagamento.PAYPAL
    elif riga.transazioni_pos.exists():
        metodo = MetodoPagamento.CARTA
    else:
        metodo = MetodoPagamento.BONIFICO
    pagamento = registra_pagamento(
        data=riga.data,
        metodo=metodo,
        versato_da=versato_da or ordinante(riga) or metodo.label,
        righe=righe,
        utente=utente,
        cassa=riga.cassa,
    )
    if su_paypal:
        movimenti_paypal(pagamento, riga.lordo - totale, riga.importo, utente)
    movimenti = list(Movimento.objects.filter(pagamento=pagamento, cassa=riga.cassa))
    if not movimenti:
        raise ValidationError("Il conto bancario non è configurato in prima nota.")
    confermata = _conferma(riga, movimenti, utente)
    transaction.on_commit(lambda: invia_ricevuta(pagamento))
    return confermata


@transaction.atomic
def nuovo_movimento(
    riga: RigaBanca,
    *,
    utente,
    descrizione: str,
    voce_id: str = "",
    unita=None,
    cassa_destinazione: Cassa | None = None,
    cassa_origine: Cassa | None = None,
    evento=None,
) -> RigaBanca:
    """An income, an outflow, a transfer to another box, or a transfer into the account
    from another box (cash paid in, PayPal moved to the bank, DEC-465, DEC-494), with the
    bank's date and the money moved; a fee kept on the way is recorded with it."""
    _libera(riga)
    cassa = riga.cassa
    if cassa_destinazione is not None:
        if riga.importo >= ZERO:
            raise ValidationError("Un giroconto verso una cassa è un'uscita dal conto.")
        if cassa_destinazione.pk == riga.cassa_id:
            raise ValidationError("Scegli la cassa dove vanno i soldi.")
        tipo = TipoMovimento.GIROCONTO
    elif cassa_origine is not None:
        if riga.importo <= ZERO:
            raise ValidationError("Un giroconto da un'altra cassa è un accredito sul conto.")
        if cassa_origine.pk == riga.cassa_id:
            raise ValidationError("Scegli la cassa da cui arrivano i soldi.")
        tipo, cassa, cassa_destinazione = TipoMovimento.GIROCONTO, cassa_origine, riga.cassa
        unita = cassa_origine.unita
    else:
        tipo = TipoMovimento.ENTRATA if riga.lordo > ZERO else TipoMovimento.USCITA
    _impara(
        riga,
        voce_id=voce_id if tipo != TipoMovimento.GIROCONTO else "",
        unita=unita,
        descrizione=descrizione,
        altra_cassa=(
            cassa_origine
            if cassa_origine is not None
            else cassa_destinazione if tipo == TipoMovimento.GIROCONTO else None
        ),
    )
    movimento = cassa_servizi.registra(
        cassa=cassa,
        tipo=tipo,
        data=riga.data,
        importo=abs(riga.lordo),
        descrizione=descrizione or riga.operazione.capitalize(),
        utente=utente,
        voce_id=voce_id,
        unita=unita,
        cassa_destinazione=cassa_destinazione,
        evento=evento,
    )
    return _conferma(riga, [movimento], utente)


@transaction.atomic
def scollega(riga: RigaBanca) -> None:
    """Undo a link by mistake: the movements stay in the cash book (they are reversed
    there, if wrong); the line goes back to the ones to match."""
    blocca(riga)
    riga.movimenti.clear()
    riga.confermata_il = None
    riga.confermata_da = None
    riga.save(update_fields=["confermata_il", "confermata_da"])


def verifica_saldo(cassa: Cassa) -> dict | None:
    """The last statement's final balance against the cash book on that day."""
    ultimo = cassa.estratti.exclude(data_finale__isnull=True).order_by("-data_finale").first()
    if ultimo is None:
        return None
    prima_nota = cassa.saldo(ultimo.data_finale)
    return {
        "al": ultimo.data_finale,
        "banca": ultimo.saldo_finale,
        "prima_nota": prima_nota,
        "differenza": prima_nota - ultimo.saldo_finale,
    }
