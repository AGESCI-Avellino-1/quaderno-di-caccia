"""Fees: family, issue with discount, payments with their receipts (see models)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.anagrafica.models import Appartenenza, Persona, RelazioneTutela, RuoloAppartenenza
from apps.core.anno import AnnoAssociativo
from apps.core.blocchi import blocca
from apps.core.chiusura import anno_chiuso, controlla_anno_aperto
from apps.core.euro import euro
from apps.impostazioni.email import invia

from .models import (
    ZERO,
    CategoriaQuota,
    ContatoreRicevute,
    Destinatari,
    LegameConiugale,
    MetodoPagamento,
    Pagamento,
    Quota,
    Restituzione,
    RipartizionePagamento,
    TipoQuota,
)

# --- Family (DEC-81, DEC-33) -------------------------------------------------------------


def famiglia(persona: Persona) -> set[int]:
    """Ids of the people linked to `persona` by guardianship or marriage, directly or
    through others: siblings (a common parent), a parent and their children, two
    parents of the same child, spouses recorded by hand. Members and non-members
    alike; who counts for the discount is decided by `soci_della_famiglia`."""
    trovati = {persona.pk}
    da_visitare = [persona.pk]
    while da_visitare:
        lotto, da_visitare = da_visitare, []
        vicini = set()
        for tutore, minore in RelazioneTutela.objects.filter(
            Q(tutore_id__in=lotto) | Q(minore_id__in=lotto)
        ).values_list("tutore_id", "minore_id"):
            vicini.update((tutore, minore))
        for a, b in LegameConiugale.objects.filter(
            Q(persona_id__in=lotto) | Q(coniuge_id__in=lotto)
        ).values_list("persona_id", "coniuge_id"):
            vicini.update((a, b))
        nuovi = vicini - trovati
        trovati |= nuovi
        da_visitare = list(nuovi)
    return trovati


def soci_al(giorno: date) -> QuerySet[Persona]:
    return Persona.objects.filter(
        pk__in=Appartenenza.objects.attive(giorno).values("persona_id")
    ).distinct()


def soci_della_famiglia(persona: Persona, giorno: date) -> int:
    return soci_al(giorno).filter(pk__in=famiglia(persona)).count()


# --- Issue ---------------------------------------------------------------------------------


def _appartenenze(tipo: TipoQuota, dal: date, al: date) -> QuerySet[Appartenenza]:
    """Memberships matching the fee's recipients and overlapping [dal, al]."""
    appartenenze = Appartenenza.objects.filter(data_inizio__lte=al).filter(
        Q(data_fine__isnull=True) | Q(data_fine__gt=dal)
    )
    if tipo.destinatari == Destinatari.RAGAZZI:
        appartenenze = appartenenze.filter(ruolo=RuoloAppartenenza.RAGAZZO)
    elif tipo.destinatari == Destinatari.CAPI:
        appartenenze = appartenenze.filter(ruolo=RuoloAppartenenza.CAPO)
    elif tipo.destinatari == Destinatari.UNITA:
        appartenenze = appartenenze.filter(unita__in=tipo.unita.all())
    return appartenenze


def emetti(tipo: TipoQuota, oggi: date | None = None) -> list[Quota]:
    """Issue the fees not yet issued whose period has started. Idempotent: run daily
    (`manage.py emetti_quote`) and when the group asks.

    A monthly fee is owed by who belongs to a matching unit on the first day of the
    month, so who joins mid-year pays from the next months on. A yearly fee is owed
    by who belonged at any time from the start of the year to today."""
    if tipo.categoria == CategoriaQuota.EVENTO:
        return emetti_evento(tipo)
    if tipo.categoria in (CategoriaQuota.BUONACACCIA, CategoriaQuota.SCOUTSHOP):
        return []  # one by one, at registration or confirmation (apps.buonacaccia, scoutshop)
    oggi = oggi or date.today()
    anno = tipo.anno_associativo
    if anno_chiuso(anno.fine):
        return []  # nothing new in a closed year; the fees already issued stay due
    nuove = []
    for periodo, scadenza in tipo.periodi():
        if periodo > oggi:
            continue
        if tipo.categoria == CategoriaQuota.MENSILE:
            dal = al = periodo
        else:
            dal, al = anno.inizio, min(oggi, anno.fine)
        giorno_famiglia = al
        gia = Quota.objects.filter(tipo=tipo, periodo=periodo).values("persona_id")
        persone = Persona.objects.filter(
            pk__in=_appartenenze(tipo, dal, al).values("persona_id")
        ).exclude(pk__in=gia)
        for persona in persone:
            sconto = ZERO
            if tipo.sconto_famiglia and soci_della_famiglia(persona, giorno_famiglia) >= 2:
                sconto = min(tipo.sconto_famiglia, tipo.importo)
            nuove.append(
                Quota.objects.create(
                    tipo=tipo,
                    persona=persona,
                    periodo=periodo,
                    scadenza=scadenza,
                    importo=tipo.importo,
                    sconto=sconto,
                )
            )
    return nuove


# An event's fee (DEC-77) ------------------------------------------------------------------

# The reason written on the fees withdrawn by the app: only those come back by themselves
# when the member takes part again.
MOTIVO_ASSENZA = "Non partecipa all'evento"
# The capi pay their own amount, or nothing (DEC-428).
MOTIVO_CAPI = "Quota dei capi dell'evento"
# An event's fee withdrawn when its payments were all cancelled (DEC-444).
MOTIVO_TOLTA = "Quota tolta dall'evento"


def capi_dell_evento(evento) -> set[int]:
    """Who counts as a capo for an event's fee (DEC-428): in the Co.Ca. on its first day,
    whatever they take part as; trainees and capi waiting for BuonaStrada included."""
    giorno = timezone.localdate(evento.inizio)
    return set(
        Appartenenza.objects.attive(giorno)
        .filter(ruolo=RuoloAppartenenza.CAPO)
        .values_list("persona_id", flat=True)
    )


def emetti_evento(tipo: TipoQuota) -> list[Quota]:
    """Every instalment at once, to every participant (invited, not "not taking part",
    not excluded): families see all the due dates from the start. The family discount,
    if any, goes on the last instalment (the balance) (confirmed 2026-10-29). The capi pay
    only their own amount, once with the balance, or nothing (DEC-428)."""
    from apps.eventi.models import StatoPartecipazione

    if tipo.provvisoria:
        return []  # not defined yet: shown on the event only (DEC-444)
    if anno_chiuso(tipo.evento.inizio):
        return []
    from apps.eventi.servizi import staff_presente

    evento = tipo.evento
    # The capi marked as the staff present get the capi's fee too (DEC-452).
    partecipanti = Persona.objects.filter(
        Q(partecipazioni__evento=evento, partecipazioni__stato=StatoPartecipazione.INVITATO)
        | Q(pk__in=staff_presente(evento) or ())
    ).distinct()
    periodi = tipo.periodi()
    ultimo = periodi[-1] if periodi else None
    capi = capi_dell_evento(evento)
    giorno = timezone.localdate(evento.inizio)
    nuove = []
    for persona in partecipanti:
        capo = persona.pk in capi
        if capo and (tipo.importo_capi is None or ultimo is None):
            continue
        famiglia = not capo and tipo.sconto_famiglia and soci_della_famiglia(persona, giorno) >= 2
        for periodo, scadenza in [ultimo] if capo else periodi:
            importo = tipo.importo_capi if capo else tipo.importo_del_periodo(periodo)
            esistente = Quota.objects.filter(tipo=tipo, persona=persona, periodo=periodo).first()
            if esistente is not None:
                if esistente.annullata_il and esistente.motivo_annullamento in (
                    MOTIVO_ASSENZA,
                    MOTIVO_CAPI,
                ):
                    esistente.annullata_il = None
                    esistente.annullata_da = None
                    esistente.motivo_annullamento = ""
                    if capo:
                        esistente.importo, esistente.sconto = importo, ZERO
                    esistente.save()
                continue
            sconto = (
                min(tipo.sconto_famiglia, importo) if famiglia and periodo == ultimo[0] else ZERO
            )
            nuove.append(
                Quota.objects.create(
                    tipo=tipo,
                    persona=persona,
                    periodo=periodo,
                    scadenza=scadenza,
                    importo=importo,
                    sconto=sconto,
                )
            )
    return nuove


def allinea_quote_capi(tipo: TipoQuota, utente, importo_prima: Decimal | None) -> None:
    """After the capi's amount was set (DEC-428): their unpaid fees follow it. With none,
    they are withdrawn; with an amount, only the balance stays, at that amount, unless the
    staff had changed it by hand for that person. Fees paid, even in part, stay."""
    periodi = tipo.periodi()
    if not periodi:
        return
    ultimo = periodi[-1][0]
    importo_ragazzi = tipo.importo_del_periodo(ultimo)
    capi = capi_dell_evento(tipo.evento)
    for quota in Quota.objects.valide().filter(tipo=tipo, persona_id__in=capi):
        if quota.pagato:
            continue
        if tipo.importo_capi is None or quota.periodo != ultimo:
            annulla_quota(quota, utente, MOTIVO_CAPI)
        elif quota.importo != tipo.importo_capi and quota.importo in (
            importo_prima,
            importo_ragazzi,
        ):
            quota.importo, quota.sconto = tipo.importo_capi, ZERO
            quota.save()


def allinea_quote_evento(evento) -> None:
    """After a change of participants: who takes part gets the fees, who does not (or
    is not invited) has the unpaid ones withdrawn. Fees already paid in part stay:
    the staff decides (a refund, a cancellation)."""
    from apps.eventi.models import StatoPartecipazione

    tipo = getattr(evento, "quota", None)
    if tipo is None or tipo.categoria != CategoriaQuota.EVENTO:
        return  # BuonaCaccia fees: the staff withdraws them (DEC-163)
    if anno_chiuso(evento.inizio):
        return
    from apps.eventi.models import StatoPresenza
    from apps.eventi.servizi import staff_segnato

    emetti_evento(tipo)
    assenti = set(
        evento.partecipazioni.exclude(stato=StatoPartecipazione.INVITATO).values_list(
            "persona_id", flat=True
        )
    )
    # A capo of the staff no longer marked present (DEC-452); one with no mark at all, if they
    # had a capi's fee from being marked before.
    segnati = staff_segnato(evento)
    assenti |= {p for p, stato in segnati.items() if stato != StatoPresenza.PRESENTE}
    invitati = set(
        evento.partecipazioni.filter(stato=StatoPartecipazione.INVITATO).values_list(
            "persona_id", flat=True
        )
    )
    assenti |= set(
        Quota.objects.valide()
        .filter(tipo=tipo, persona_id__in=capi_dell_evento(evento))
        .exclude(persona_id__in=invitati | set(segnati))
        .values_list("persona_id", flat=True)
    )
    if evento.di_scelti:
        # Taken away from the people chosen (DEC-531): no participation left at all.
        assenti |= set(
            Quota.objects.valide()
            .filter(tipo=tipo)
            .exclude(persona_id__in=evento.partecipazioni.values("persona_id"))
            .exclude(persona_id__in=set(segnati))
            .values_list("persona_id", flat=True)
        )
    for quota in Quota.objects.valide().filter(tipo=tipo, persona_id__in=assenti):
        if not quota.pagato:
            quota.annullata_il = timezone.now()
            quota.motivo_annullamento = MOTIVO_ASSENZA
            quota.save()


def chi_ha_pagato(tipo: TipoQuota) -> list[str]:
    """Who paid something on an event's fees, or reported a payment still to check: their
    fees cannot be withdrawn (DEC-444)."""
    from .models import SegnalazionePagamento, StatoSegnalazione

    pagate = RipartizionePagamento.objects.filter(
        quota__tipo=tipo, pagamento__annullato_il__isnull=True
    ).values("quota__persona_id")
    segnalate = SegnalazionePagamento.objects.filter(
        quote__tipo=tipo, stato=StatoSegnalazione.IN_VERIFICA
    ).values("quote__persona_id")
    persone = Persona.objects.filter(Q(pk__in=pagate) | Q(pk__in=segnalate))
    return [f"{p.nome} {p.cognome}" for p in persone.order_by("cognome", "nome")]


def ritira_quote_evento(tipo: TipoQuota, utente) -> None:
    """The fees issued for an event go, when nobody paid anything (DEC-444): deleted, the
    audit log keeps who and when. A fee whose payments were all cancelled stays,
    cancelled, so those receipts stay true."""
    nomi = chi_ha_pagato(tipo)
    if nomi:
        raise ValidationError(
            f"Hanno già pagato o segnalato un pagamento: {', '.join(nomi)}. "
            "Annulla prima quei pagamenti."
        )
    for quota in Quota.objects.filter(tipo=tipo):
        controlla_anno_aperto(quota.periodo)
        if quota.pagamenti.exists():
            if not quota.annullata_il:
                quota.annullata_il = timezone.now()
                quota.annullata_da = utente
                quota.motivo_annullamento = MOTIVO_TOLTA
                quota.save()
        else:
            quota.delete()


@transaction.atomic
def togli_quota_evento(tipo: TipoQuota, utente) -> None:
    """The event is left without a fee, as if it had never been set (DEC-444)."""
    ritira_quote_evento(tipo, utente)
    if Quota.objects.filter(tipo=tipo).exists():
        # Kept for the cancelled receipts, no longer the event's.
        tipo.evento = None
        tipo.save(update_fields=["evento", "aggiornato_il"])
    else:
        tipo.delete()


@transaction.atomic
def imposta_importo(quota: Quota, importo: Decimal) -> None:
    """DEC-77: the amount of an event's fee may change per person, down to zero."""
    blocca(quota)
    if quota.tipo.categoria not in (
        CategoriaQuota.EVENTO,
        CategoriaQuota.BUONACACCIA,
        CategoriaQuota.SCOUTSHOP,
    ):
        raise ValidationError("Solo le quote degli eventi si cambiano per persona.")
    controlla_anno_aperto(quota.periodo)
    if importo < 0:
        raise ValidationError("L'importo non può essere negativo.")
    sconto = min(quota.sconto, importo)
    if importo - sconto - quota.agevolata < quota.pagato:
        raise ValidationError("La famiglia ha già pagato più di questo importo.")
    quota.importo = importo
    quota.sconto = sconto
    quota.save()


def emetti_tutte(oggi: date | None = None) -> int:
    oggi = oggi or date.today()
    anno = AnnoAssociativo.da_data(oggi)
    return sum(len(emetti(tipo, oggi)) for tipo in TipoQuota.objects.filter(anno=anno.anno_fine))


@transaction.atomic
def annulla_quota(quota: Quota, utente, motivo: str) -> None:
    """A fee issued by mistake, or of someone who left: payments already made on it
    must be cancelled first, so the cash and the receipts stay true."""
    blocca(quota)
    controlla_anno_aperto(quota.periodo)
    if not motivo.strip():
        raise ValidationError("Indica il motivo.")
    if quota.annullata_il:
        raise ValidationError("La quota è già annullata.")
    if quota.pagato:
        raise ValidationError("La quota ha dei pagamenti: annulla prima quelli.")
    quota.annullata_il = timezone.now()
    quota.annullata_da = utente
    quota.motivo_annullamento = motivo.strip()
    quota.save()


# --- Payments (DEC-83, DEC-84) ------------------------------------------------------------


@dataclass
class Riga:
    quota: Quota
    importo: Decimal


def registra_pagamento(
    *,
    data: date,
    metodo: MetodoPagamento,
    versato_da: str,
    righe: list[Riga],
    utente,
    note: str = "",
    cassa=None,
    da_credito: bool = False,
) -> Pagamento:
    """Record a payment spread over fees of one family. The total is the sum of the
    lines: every euro received goes to a fee. The money enters the cash book by itself
    (`cassa`, or the default box for the method)."""
    if not righe:
        raise ValidationError("Scegli almeno una quota.")
    if not da_credito:
        _non_credito(metodo)
    controlla_anno_aperto(data)
    if not versato_da.strip():
        raise ValidationError("Indica chi ha pagato.")
    if data > date.today():
        raise ValidationError("La data del pagamento non può essere nel futuro.")
    quote = [r.quota for r in righe]
    if len({q.pk for q in quote}) != len(quote):
        raise ValidationError("Ogni quota va indicata una volta sola.")
    stessa_famiglia = famiglia(quote[0].persona)
    if any(q.persona_id not in stessa_famiglia for q in quote):
        raise ValidationError("Un pagamento copre solo quote della stessa famiglia.")
    with transaction.atomic():
        # Lock the fees so two payments recorded together cannot both fill one.
        bloccate = {
            q.pk: q
            for q in Quota.objects.select_for_update()
            .filter(pk__in=[q.pk for q in quote])
            .order_by("pk")
        }
        for riga in righe:
            quota = bloccate[riga.quota.pk]
            if quota.annullata_il:
                raise ValidationError(f"La quota {quota.descrizione} è annullata.")
            if riga.importo <= ZERO:
                raise ValidationError("Gli importi devono essere maggiori di zero.")
            if riga.importo > quota.residuo:
                raise ValidationError(
                    f"Per {quota.descrizione} di {quota.persona.nome} restano da pagare "
                    f"{euro(quota.residuo)}."
                )
        anno, numero = _nuova_ricevuta(data)
        pagamento = Pagamento(
            data=data,
            importo=sum((r.importo for r in righe), ZERO),
            metodo=metodo,
            versato_da=versato_da.strip(),
            note=note.strip(),
            registrato_da=utente,
            anno_ricevuta=anno,
            numero_ricevuta=numero,
        )
        pagamento.full_clean()
        pagamento.save()
        RipartizionePagamento.objects.bulk_create(
            RipartizionePagamento(pagamento=pagamento, quota=r.quota, importo=r.importo)
            for r in righe
        )
        from apps.cassa.servizi import registra_pagamento as in_prima_nota

        in_prima_nota(pagamento, righe, utente, cassa)
    return pagamento


def fuori_cassa(pagamento: Pagamento) -> str:
    return (
        f"I soldi della ricevuta n. {pagamento.numero} non sono in una cassa attiva: riporta il "
        "pagamento in prima nota, oppure rimborsali."
    )


def _non_credito(metodo) -> None:
    if metodo == MetodoPagamento.CREDITO:
        raise ValidationError("Il credito di una famiglia si usa da solo, non si registra a mano.")


def _nuova_ricevuta(data: date) -> tuple[int, int]:
    """The next receipt number of the payment's associative year (DEC-84); inside the
    caller's transaction, which keeps the counter locked."""
    anno = AnnoAssociativo.da_data(data).anno_fine
    contatore, _ = ContatoreRicevute.objects.select_for_update().get_or_create(anno=anno)
    contatore.ultimo += 1
    contatore.save()
    return anno, contatore.ultimo


def registra_quota_esterna(
    *,
    evento,
    nome: str,
    importo: Decimal,
    data: date,
    metodo: MetodoPagamento,
    utente,
    cassa=None,
) -> Pagamento:
    """The fee of someone not in the registry, already received, recorded after the event
    (DEC-461): a receipt in their name, an income in the cash book for the event."""
    from apps.eventi.models import Livello, TipoEvento

    if evento.tipo == TipoEvento.RIUNIONE or evento.livello == Livello.ESTERNO:
        raise ValidationError("Le quote di chi non è in anagrafica si aggiungono agli eventi.")
    if evento.annullato_il:
        raise ValidationError("L'evento è annullato.")
    _non_credito(metodo)
    if not nome.strip():
        raise ValidationError("Scrivi nome e cognome di chi ha pagato.")
    if importo is None or importo <= ZERO:
        raise ValidationError("L'importo deve essere maggiore di zero.")
    if data > date.today():
        raise ValidationError("La data del pagamento non può essere nel futuro.")
    controlla_anno_aperto(data)
    with transaction.atomic():
        anno, numero = _nuova_ricevuta(data)
        pagamento = Pagamento(
            data=data,
            importo=importo,
            metodo=metodo,
            versato_da=nome.strip(),
            registrato_da=utente,
            anno_ricevuta=anno,
            numero_ricevuta=numero,
            evento=evento,
        )
        pagamento.full_clean()
        pagamento.save()
        from apps.cassa.servizi import registra_quota_esterna as in_prima_nota

        in_prima_nota(pagamento, utente, cassa)
    return pagamento


def quote_esterne(evento) -> QuerySet[Pagamento]:
    """The fees of people not in the registry still valid (DEC-461)."""
    return Pagamento.objects.filter(evento=evento, annullato_il__isnull=True)


@dataclass
class RigaConDati:
    """A fee of the event's table with its own payment data (DEC-442)."""

    quota: Quota
    importo: Decimal
    data: date
    metodo: MetodoPagamento
    versato_da: str
    cassa: object = None


def chiave_famiglia(persona: Persona) -> int:
    """The same number for everyone in one family (`famiglia`)."""
    return min(famiglia(persona))


def versato_da_proposto(persona: Persona) -> str:
    """Who pays, as the event's table proposes it (DEC-442): a parent with parental
    responsibility for a minor, the member for an adult."""
    if persona.e_minorenne():
        relazione = (
            persona.tutori.filter(responsabilita_genitoriale=True)
            .select_related("tutore")
            .order_by("tutore__cognome", "tutore__nome")
            .first()
        )
        if relazione:
            return f"{relazione.tutore.nome} {relazione.tutore.cognome}"
    return f"{persona.nome} {persona.cognome}"


def registra_pagamenti(righe: list[RigaConDati], utente) -> list[Pagamento]:
    """Several fees marked paid together, all or none (DEC-442): one payment, and one
    receipt, for the fees of one family with the same day, way, cash box and payer."""
    if not righe:
        raise ValidationError("Scegli almeno una quota.")
    gruppi: dict[tuple, list[RigaConDati]] = {}
    for riga in righe:
        chiave = (
            chiave_famiglia(riga.quota.persona),
            riga.data,
            riga.metodo,
            getattr(riga.cassa, "pk", None),
            riga.versato_da.strip(),
        )
        gruppi.setdefault(chiave, []).append(riga)
    with transaction.atomic():
        # All the fees before the receipt counter, which the first payment keeps locked.
        list(
            Quota.objects.select_for_update()
            .filter(pk__in=[r.quota.pk for r in righe])
            .order_by("pk")
        )
        return [
            registra_pagamento(
                data=gruppo[0].data,
                metodo=gruppo[0].metodo,
                versato_da=gruppo[0].versato_da,
                righe=[Riga(r.quota, r.importo) for r in gruppo],
                utente=utente,
                cassa=gruppo[0].cassa,
            )
            for gruppo in gruppi.values()
        ]


@transaction.atomic
def annulla_pagamento(pagamento: Pagamento, utente, motivo: str) -> None:
    """The receipt number stays used, marked cancelled: numbering has no gaps."""
    from apps.cassa.servizi import storna_pagamento

    blocca(pagamento)
    controlla_anno_aperto(pagamento.data)
    if Restituzione.objects.filter(riga__pagamento=pagamento).exists():
        raise ValidationError(
            "Una parte di questo pagamento è già stata restituita: non si annulla più."
        )
    if not motivo.strip():
        raise ValidationError("Indica il motivo.")
    if pagamento.annullato_il:
        raise ValidationError("Il pagamento è già annullato.")
    if hasattr(pagamento, "ordine_paypal"):
        raise ValidationError(
            "Questi soldi sono arrivati davvero su PayPal: per ridarli usa «Restituisci»."
        )
    pagamento.annullato_il = timezone.now()
    pagamento.annullato_da = utente
    pagamento.motivo_annullamento = motivo.strip()
    pagamento.save()
    storna_pagamento(pagamento, utente)


@transaction.atomic
def restituisci(
    riga: RipartizionePagamento,
    *,
    importo: Decimal,
    data: date,
    motivo: str,
    utente,
    cassa=None,
    a_credito: bool = False,
) -> Restituzione:
    """Give back to the family all or part of what a payment put on a fee (DEC-472): the
    fee is due again for the difference, the cash book has a negative income on the day,
    the family gets an email. A cancelled payment has nothing to give back. `a_credito`: the
    money stays in its box, called by `crediti` (DEC-553)."""
    from apps.cassa.servizi import cassa_della_restituzione, registra_restituzione

    pagamento = riga.pagamento
    blocca(pagamento)
    if pagamento.annullato_il:
        raise ValidationError("Il pagamento è annullato: non c'è niente da restituire.")
    if not motivo.strip():
        raise ValidationError("Indica il motivo.")
    if importo is None or importo <= 0:
        raise ValidationError("L'importo deve essere positivo.")
    if riga.restituibile <= 0:
        raise ValidationError("Quello che era stato pagato su questa quota è già stato restituito.")
    if importo > riga.restituibile:
        raise ValidationError(
            f"Su questa quota si possono restituire al massimo {euro(riga.restituibile)}."
        )
    if data < pagamento.data:
        raise ValidationError("La restituzione non può essere prima del pagamento.")
    cassa = cassa or cassa_della_restituzione(pagamento)
    if cassa is None and a_credito:
        raise ValidationError(fuori_cassa(pagamento))
    if cassa is None:
        raise ValidationError("Scegli la cassa da cui escono i soldi.")
    restituzione = Restituzione.objects.create(
        riga=riga, importo=importo, data=data, motivo=motivo.strip()[:300], registrata_da=utente
    )
    registra_restituzione(restituzione, cassa, utente, a_credito=a_credito)
    if not a_credito:
        transaction.on_commit(lambda: avvisa_restituzione(restituzione))
    return restituzione


def avvisa_restituzione(restituzione: Restituzione) -> None:
    """To who gets the receipts of the payment (DEC-84)."""
    indirizzi = destinatari_ricevuta(restituzione.riga.pagamento)
    if indirizzi:
        invia(
            "quota_restituita",
            {
                "Importo": euro(restituzione.importo),
                "Quota": restituzione.riga.quota.descrizione,
                "Numero": restituzione.riga.pagamento.numero,
                "Motivo": restituzione.motivo,
            },
            indirizzi,
        )


def persone_del_pagamento(pagamento: Pagamento) -> QuerySet[Persona]:
    return Persona.objects.filter(quote__pagamenti__pagamento=pagamento).distinct()


def destinatari_ricevuta(pagamento: Pagamento) -> list[str]:
    """Who gets the receipt (DEC-84): the parents with parental responsibility of a
    minor; an adult member, and their parents while still linked to the fees (DEC-26)."""
    indirizzi: list[str] = []
    for persona in persone_del_pagamento(pagamento):
        indirizzi += destinatari_della_persona(persona)
    return list(dict.fromkeys(indirizzi))


def destinatari_della_persona(persona: Persona) -> list[str]:
    """Who is written to about one member's fees."""
    from apps.permessi.policy import genitori_vedono

    destinatari = []
    if not persona.e_minorenne():
        destinatari.append(persona)
    if persona.e_minorenne() or genitori_vedono(persona, "quote"):
        destinatari += [
            t.tutore
            for t in persona.tutori.select_related("tutore__utente").filter(
                responsabilita_genitoriale=True
            )
        ]
    indirizzi = (chi.email or (chi.utente.email if chi.utente else "") for chi in destinatari)
    return list(dict.fromkeys(i for i in indirizzi if i))


def invia_ricevuta(pagamento: Pagamento) -> bool:
    from .ricevute import allegato, totale

    indirizzi = destinatari_ricevuta(pagamento)
    if not indirizzi:
        return False
    # One message per address, as every other email: nobody sees the others'.
    invia(
        "ricevuta",
        {
            "Numero": pagamento.numero,
            "Importo": euro(totale(pagamento)),
            "Data": pagamento.data.strftime("%d/%m/%Y"),
        },
        indirizzi,
        allegati=(allegato(pagamento),),
    )
    pagamento.ricevuta_inviata_il = timezone.now()
    pagamento.save(update_fields=["ricevuta_inviata_il"])
    return True
