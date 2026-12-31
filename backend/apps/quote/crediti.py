"""A family's credit (DEC-553, #204): who paid an event's fee and can no longer take part.

The group decides how much of what was paid it keeps, how much it gives back in money
(`servizi.restituisci`, DEC-472, or PayPal) and how much stays as a credit. The fees of that
event are closed in the same step, so nothing is due again. A credit pays the next fees of the
family by itself, whatever they are, the one due first before the others, until it is used up;
it never expires. What is left may always be handed back, and must be when the member leaves
and nobody else of the family is in the group.

It is applied when it is born, whenever a fee is issued or changed (a signal, after the
commit) and every day (`manage.py emetti_quote`), for what became due in any other way.
"""

import logging
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models.signals import post_save
from django.utils import timezone

from apps.anagrafica.models import Persona
from apps.core.chiusura import anno_chiuso, controlla_anno_aperto
from apps.core.euro import euro
from apps.impostazioni.email import invia
from apps.notifiche.servizi import notifica

from . import segnalazioni, servizi
from .models import (
    RIMBORSI_IN_ATTESA,
    ZERO,
    Agevolazione,
    CategoriaQuota,
    Credito,
    MetodoPagamento,
    OrdinePayPal,
    Quota,
    RimborsoCredito,
    RipartizionePagamento,
    UsoCredito,
)

logger = logging.getLogger(__name__)

# The fees of an event, the group's own or on BuonaCaccia.
DI_EVENTO = (CategoriaQuota.EVENTO, CategoriaQuota.BUONACACCIA)


# --- Whose it is ------------------------------------------------------------------------------


def _famiglia(persona: Persona) -> set[int]:
    """Who shares a credit: the family of the payments. An adult who keeps their fees from
    their parents (DEC-26) is on their own, both ways."""
    from apps.permessi.policy import genitori_vedono

    if not genitori_vedono(persona, "quote"):
        return {persona.pk}
    altri = Persona.objects.filter(pk__in=servizi.famiglia(persona)).exclude(pk=persona.pk)
    return {persona.pk} | {p.pk for p in altri if genitori_vedono(p, "quote")}


def della_famiglia(persone) -> list[Credito]:
    """The open credits these people may use."""
    ids: set[int] = set()
    for persona in persone:
        ids |= _famiglia(persona)
    return list(
        Credito.objects.aperti()
        .filter(persona_id__in=ids)
        .select_related("persona", "cassa", "restituzione__riga__pagamento")
        .select_related("restituzione__riga__quota__tipo")
    )


def da_rimborsare(credito: Credito) -> bool:
    """The member left and nobody else who may use it is in the group."""
    return (
        not servizi.soci_al(timezone.localdate()).filter(pk__in=_famiglia(credito.persona)).exists()
    )


# --- Born -------------------------------------------------------------------------------------


@transaction.atomic
def lascia_a_credito(
    riga: RipartizionePagamento, *, importo: Decimal, motivo: str, utente
) -> Credito:
    """All or part of what a payment put on a fee, kept for the family's next fees."""
    from apps.cassa.servizi import registra_credito

    restituzione = servizi.restituisci(
        riga,
        importo=importo,
        data=timezone.localdate(),
        motivo=motivo,
        utente=utente,
        a_credito=True,
    )
    credito = Credito.objects.create(
        restituzione=restituzione,
        persona=riga.quota.persona,
        importo=importo,
        cassa=restituzione.movimento.cassa,
    )
    registra_credito(credito, utente)
    return credito


# --- Used -------------------------------------------------------------------------------------


def _quote_da_pagare(credito: Credito) -> list[Quota]:
    """The one due first before the others, the member's own first on the same day. Not those
    already on their way (reported, on PayPal), nor those of an event they do not take part in:
    paid in part, the staff still has to decide on them."""
    from apps.eventi.models import Partecipazione, StatoPartecipazione

    quote = [
        q
        for q in Quota.objects.valide()
        .filter(persona_id__in=_famiglia(credito.persona))
        .select_related("tipo", "persona", "agevolazione")
        if q.residuo > 0
    ]
    in_verifica = segnalazioni.in_verifica(quote)
    assenti = set(
        Partecipazione.objects.filter(
            persona_id__in={q.persona_id for q in quote},
            evento_id__in={q.tipo.evento_id for q in quote if q.tipo.evento_id},
        )
        .exclude(stato=StatoPartecipazione.INVITATO)
        .values_list("evento_id", "persona_id")
    )
    return sorted(
        (
            q
            for q in quote
            if q.pk not in in_verifica and (q.tipo.evento_id, q.persona_id) not in assenti
        ),
        key=lambda q: (q.scadenza, q.persona_id != credito.persona_id, q.pk),
    )


@transaction.atomic
def _usa(credito_id: int) -> UsoCredito | None:
    from apps.cassa.servizi import cassa_del_credito, registra_uso_credito

    credito = Credito.objects.select_for_update().get(pk=credito_id)
    resta = credito.residuo
    righe = []
    for quota in _quote_da_pagare(credito) if resta > 0 else []:
        if resta <= 0:
            break
        importo = min(resta, quota.residuo)
        righe.append(servizi.Riga(quota, importo))
        resta -= importo
    if not righe:
        return None
    cassa = cassa_del_credito(credito)
    if cassa is None:
        raise ValidationError("La cassa del credito non è più attiva.")
    origine = credito.restituzione.riga.pagamento
    pagamento = servizi.registra_pagamento(
        data=timezone.localdate(),
        metodo=MetodoPagamento.CREDITO,
        versato_da=origine.versato_da,
        righe=righe,
        utente=None,
        cassa=cassa,
        da_credito=True,
    )
    uso = UsoCredito.objects.create(credito=credito, importo=pagamento.importo, pagamento=pagamento)
    registra_uso_credito(credito, pagamento, cassa, None)
    transaction.on_commit(lambda: _avvisa_uso(uso), robust=True)
    return uso


def applica(persone=None) -> int:
    """Use the open credits, the oldest first: those `persone` may use, or all of them. One that
    cannot be used now (its year is closed) waits for the next time."""
    crediti = Credito.objects.aperti() if persone is None else della_famiglia(persone)
    usati = 0
    for credito_id in [c.pk for c in crediti]:
        try:
            usati += _usa(credito_id) is not None
        except ValidationError as errore:
            logger.warning("Credito n. %s non usato: %s", credito_id, " ".join(errore.messages))
    return usati


def _quota_salvata(sender, instance: Quota, raw: bool = False, **kwargs) -> None:
    if raw or instance.annullata_il or not Credito.objects.exists():
        return
    persona_id = instance.persona_id
    transaction.on_commit(lambda: applica(Persona.objects.filter(pk=persona_id)), robust=True)


def collega_segnali() -> None:
    post_save.connect(_quota_salvata, sender=Quota, dispatch_uid="crediti_su_quota")


# --- Handed back ------------------------------------------------------------------------------


@transaction.atomic
def rimborsa(
    credito: Credito, *, importo: Decimal, data: date, motivo: str, utente, cassa=None
) -> RimborsoCredito:
    """What is left, or a part of it, in money after all, from any box."""
    from apps.cassa.servizi import cassa_del_credito, registra_rimborso_credito

    credito = Credito.objects.select_for_update().get(pk=credito.pk)
    if not motivo.strip():
        raise ValidationError("Indica il motivo.")
    if importo is None or importo <= 0:
        raise ValidationError("L'importo deve essere positivo.")
    if importo > credito.residuo:
        raise ValidationError(f"Del credito restano {euro(credito.residuo)}.")
    if data < credito.restituzione.data:
        raise ValidationError("Il rimborso non può essere prima del credito.")
    cassa = cassa or cassa_del_credito(credito)
    if cassa is None:
        raise ValidationError("Scegli la cassa da cui escono i soldi.")
    rimborso = RimborsoCredito.objects.create(
        credito=credito,
        importo=importo,
        data=data,
        motivo=motivo.strip()[:300],
        registrato_da=utente,
    )
    registra_rimborso_credito(rimborso, cassa, utente)
    transaction.on_commit(lambda: _avvisa_rimborso(rimborso), robust=True)
    return rimborso


# --- Who no longer takes part ------------------------------------------------------------------


def _righe_pagate(evento, persona: Persona) -> list[tuple[RipartizionePagamento, Decimal]]:
    """What was paid on this event's fees and may still be given back, the last instalment
    first: what the group keeps is on the first ones."""
    righe = []
    for riga in (
        RipartizionePagamento.objects.filter(
            quota__tipo__evento=evento,
            quota__persona=persona,
            quota__annullata_il__isnull=True,
            pagamento__annullato_il__isnull=True,
        )
        .select_related("quota__tipo", "quota__persona", "pagamento")
        .order_by("-quota__periodo", "-pagamento__data", "-pk")
    ):
        in_attesa = sum(
            (r.importo for r in riga.rimborsi_paypal.filter(stato__in=RIMBORSI_IN_ATTESA)), ZERO
        )
        resta = riga.restituibile - in_attesa
        if resta > 0:
            righe.append((riga, resta))
    return righe


def _su_paypal(riga: RipartizionePagamento) -> bool:
    return OrdinePayPal.objects.filter(pagamento=riga.pagamento_id).exists()


def eventi_pagati(persona: Persona) -> list[dict]:
    """The events this member paid something for, still to be given back; not of a closed year."""
    from apps.eventi.models import Evento, StatoPartecipazione

    risultato = []
    for evento in (
        Evento.objects.filter(
            quota__categoria__in=DI_EVENTO,
            quota__quote__persona=persona,
            quota__quote__annullata_il__isnull=True,
            quota__quote__pagamenti__pagamento__annullato_il__isnull=True,
        )
        .distinct()
        .order_by("inizio")
    ):
        righe = _righe_pagate(evento, persona)
        if not righe or anno_chiuso(evento.inizio):
            continue
        iscrizione = _iscrizione_buonacaccia(evento, persona)
        risultato.append(
            {
                "evento": evento,
                "pagato": sum((resta for _, resta in righe), ZERO),
                "su_paypal": sum((resta for r, resta in righe if _su_paypal(r)), ZERO),
                "partecipa": evento.partecipazioni.filter(
                    persona=persona, stato=StatoPartecipazione.INVITATO
                ).exists(),
                "buonacaccia": evento.quota.categoria == CategoriaQuota.BUONACACCIA,
                # The group already paid it to BuonaCaccia (DEC-473).
                "anticipata": iscrizione is not None and iscrizione.anticipo_id is not None,
            }
        )
    return risultato


def _iscrizione_buonacaccia(evento, persona: Persona):
    from apps.buonacaccia.models import IscrizioneBuonaCaccia

    return IscrizioneBuonaCaccia.objects.filter(
        partecipazione__evento=evento, partecipazione__persona=persona
    ).first()


def _controlla(evento, persona: Persona, a_credito) -> None:
    """What would stop it halfway, asked before any money goes back on PayPal."""
    from apps.cassa.servizi import cassa_della_restituzione
    from apps.eventi.servizi import staff_presente

    if persona.pk in (staff_presente(evento) or ()):
        raise ValidationError(
            f"{persona.nome} è tra lo staff presente all'evento: togli prima la sua presenza."
        )
    for riga, _ in a_credito:
        if cassa_della_restituzione(riga.pagamento) is None:
            raise ValidationError(servizi.fuori_cassa(riga.pagamento))


def _segna_assente(evento, persona: Persona, utente) -> None:
    """Whoever stays among the participants would get the fee again."""
    from apps.eventi.models import StatoPartecipazione
    from apps.eventi.servizi import non_partecipa

    partecipazione = evento.partecipazioni.filter(
        persona=persona, stato=StatoPartecipazione.INVITATO
    ).first()
    # On BuonaCaccia the registration has its own steps (DEC-144).
    if partecipazione and evento.quota.categoria == CategoriaQuota.EVENTO:
        non_partecipa(partecipazione, utente)


def _chiudi_quota(quota: Quota, trattenuto: Decimal, in_attesa: bool) -> None:
    """Nothing more is due: only what the group keeps, or the fee goes."""
    Agevolazione.objects.filter(quota=quota).delete()
    quota = Quota.objects.get(pk=quota.pk)
    if trattenuto > 0 or in_attesa:
        quota.importo, quota.sconto = trattenuto, ZERO
    else:
        quota.annullata_il = timezone.now()
        quota.motivo_annullamento = servizi.MOTIVO_ASSENZA
    quota.save()


def rinuncia(
    evento,
    persona: Persona,
    *,
    rimborso: Decimal,
    credito: Decimal,
    motivo: str,
    data: date,
    utente,
    cassa=None,
    su_paypal: bool = False,
) -> list[Credito]:
    """The member no longer takes part: of what they paid, `rimborso` goes back in money (from
    `cassa`, or on PayPal), `credito` stays for the next fees, the group keeps the rest. Their
    fees for the event are closed."""
    oggi = timezone.localdate()
    rimborso, credito = rimborso or ZERO, credito or ZERO
    if not motivo.strip():
        raise ValidationError("Indica il motivo.")
    if rimborso < 0 or credito < 0 or rimborso + credito <= 0:
        raise ValidationError("Indica quanto rimborsare o lasciare a credito.")
    if data > oggi:
        raise ValidationError("La data non può essere nel futuro.")
    quote = list(Quota.objects.valide().filter(tipo__evento=evento, persona=persona))
    controlla_anno_aperto(oggi, data, evento.inizio, *(q.periodo for q in quote))
    if segnalazioni.in_verifica(quote):
        raise ValidationError("C'è un pagamento ancora da verificare: verificalo prima.")
    righe = _righe_pagate(evento, persona)
    pagato = sum((resta for _, resta in righe), ZERO)
    if rimborso + credito > pagato:
        raise ValidationError(
            f"Per questo evento ha pagato {euro(pagato)}: non si può dare di più."
        )
    # The refund first on what came from PayPal, which only there can go back by itself.
    con_paypal = {r.pk for r, _ in righe if _su_paypal(r)}
    if su_paypal and rimborso > sum((x for r, x in righe if r.pk in con_paypal), ZERO):
        raise ValidationError("Con PayPal si può restituire solo quello che è stato pagato lì.")
    if su_paypal:
        righe.sort(key=lambda x: x[0].pk not in con_paypal)
    da_rimborsare_, da_accreditare = [], []
    for riga, resta in righe:
        parte = min(rimborso, resta)
        if parte:
            da_rimborsare_.append((riga, parte))
            rimborso, resta = rimborso - parte, resta - parte
        parte = min(credito, resta)
        if parte:
            da_accreditare.append((riga, parte))
            credito -= parte
    _controlla(evento, persona, da_accreditare)
    if su_paypal:
        from . import pagamenti_paypal

        trovato = {riga.pk: resta for riga, resta in righe}
        # Outside the transaction: once PayPal gave the money back there is no undoing it.
        for riga, parte in da_rimborsare_:
            pagamenti_paypal.rimborsa(
                riga, importo=parte, motivo=motivo, utente=utente, atteso=trovato[riga.pk]
            )
    with transaction.atomic():
        list(Quota.objects.select_for_update().filter(pk__in=[q.pk for q in quote]).order_by("pk"))
        if not su_paypal and {(r.pk, resta) for r, resta in righe} != {
            (r.pk, resta) for r, resta in _righe_pagate(evento, persona)
        }:
            raise ValidationError(
                "Nel frattempo i pagamenti di questo evento sono cambiati: ricarica la pagina."
            )
        if not su_paypal:
            for riga, parte in da_rimborsare_:
                servizi.restituisci(
                    riga, importo=parte, data=data, motivo=motivo, utente=utente, cassa=cassa
                )
        nati = [
            lascia_a_credito(riga, importo=parte, motivo=motivo, utente=utente)
            for riga, parte in da_accreditare
        ]
        _segna_assente(evento, persona, utente)
        for quota in Quota.objects.valide().filter(pk__in=[q.pk for q in quote]):
            in_attesa = sum(
                (
                    r.importo
                    for riga in quota.pagamenti.all()
                    for r in riga.rimborsi_paypal.filter(stato__in=RIMBORSI_IN_ATTESA)
                ),
                ZERO,
            )
            _chiudi_quota(quota, quota.pagato - in_attesa, bool(in_attesa))
        if nati:
            transaction.on_commit(lambda: _nato(nati, persona), robust=True)
    return nati


def _nato(crediti: list[Credito], persona: Persona) -> None:
    _avvisa_credito(crediti)
    applica([persona])


# --- Emails and notices ------------------------------------------------------------------------


def _avvisa_credito(crediti: list[Credito]) -> None:
    primo = crediti[0].restituzione
    indirizzi = servizi.destinatari_della_persona(crediti[0].persona)
    invia(
        "credito_nato",
        {
            "Importo": euro(sum((c.importo for c in crediti), ZERO)),
            "Nome": crediti[0].persona.nome,
            "Quota": primo.riga.quota.tipo.nome,
            "Motivo": primo.motivo,
            "Link": f"{settings.FRONTEND_URL}/mie-quote",
        },
        indirizzi,
    )


def _avvisa_uso(uso: UsoCredito) -> None:
    """Instead of the receipt's email: no money was paid. The receipt is attached."""
    from .ricevute import allegato

    pagamento = uso.pagamento
    invia(
        "credito_usato",
        {
            "Importo": euro(uso.importo),
            "Quote": "\n".join(
                f"- {r.quota.persona.nome}: {r.quota.descrizione}, {euro(r.importo)}"
                for r in pagamento.righe.select_related("quota__persona", "quota__tipo")
            ),
            "Resta": euro(uso.credito.residuo),
            "Numero": pagamento.numero,
        },
        servizi.destinatari_ricevuta(pagamento),
        allegati=(allegato(pagamento),),
    )
    pagamento.ricevuta_inviata_il = timezone.now()
    pagamento.save(update_fields=["ricevuta_inviata_il"])


def _avvisa_rimborso(rimborso: RimborsoCredito) -> None:
    invia(
        "credito_rimborsato",
        {
            "Importo": euro(rimborso.importo),
            "Nome": rimborso.credito.persona.nome,
            "Motivo": rimborso.motivo,
        },
        servizi.destinatari_della_persona(rimborso.credito.persona),
    )


def avvisa_da_rimborsare() -> int:
    """Daily: who left with a credit and nobody else of the family in the group. The group's
    treasurers and the capigruppo are told once; coming back clears it."""
    from apps.permessi.policy import da_avvisare_per_crediti

    nuovi = []
    for credito in Credito.objects.aperti().select_related("persona"):
        fuori = da_rimborsare(credito)
        if fuori and credito.avvisato_il is None:
            nuovi.append(credito)
        elif not fuori and credito.avvisato_il is not None:
            credito.avvisato_il = None
            credito.save(update_fields=["avvisato_il", "aggiornato_il"])
    persone = da_avvisare_per_crediti() if nuovi else []
    if not persone:
        return 0
    notifica("riepiloghi", persone, "Credito da rimborsare", "/cassa")
    invia(
        "credito_da_rimborsare",
        {
            "Elenco": "\n".join(
                f"- {c.persona.nome} {c.persona.cognome}: {euro(c.residuo)}" for c in nuovi
            ),
            "Link": f"{settings.FRONTEND_URL}/cassa",
        },
        [p.utente.email for p in persone],
    )
    for credito in nuovi:
        credito.avvisato_il = timezone.localdate()
        credito.save(update_fields=["avvisato_il", "aggiornato_il"])
    return len(nuovi)
