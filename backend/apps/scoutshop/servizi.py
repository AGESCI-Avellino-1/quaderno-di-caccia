"""Requests, confirmations, orders and deliveries of the ScoutShop orders (DEC-485…DEC-489).

Flow: inviata → confermata (fee now, or at delivery) → ordinata (an order of the unit or of
the group, its outflow) → pronta per il ritiro → consegnata; annullata by the family until
confirmed, by the staff until ordered. Emails and notifications say only what is needed: the
item's name, never health or other personal data.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.anagrafica.models import Persona
from apps.core.anno import AnnoAssociativo
from apps.core.euro import euro
from apps.impostazioni.email import invia
from apps.notifiche.servizi import notifica
from apps.organizzazione.models import Incarico, RuoloIncarico

from .models import ArticoloShop, OrdineShop, QuandoPagare, RichiestaShop, StatoRichiesta

GIORNI_PROMEMORIA = 7  # requests waiting for the staff longer than this (DEC-487)
APERTE = (StatoRichiesta.INVIATA, StatoRichiesta.CONFERMATA)
# The pages of the ScoutShop menu (DEC-496): the family's requests, the staff's.
LINK = "/scoutshop/richieste"
LINK_STAFF = "/scoutshop/gestione"


# --- Who is told -------------------------------------------------------------------------------


def staff_da_avvisare(unita_id: int | None) -> list[Persona]:
    """The unit's staff (capo unità included); without a unit, the capigruppo."""
    from apps.permessi.policy import STAFF_DI_UNITA

    if unita_id is None:
        incarichi = Incarico.objects.attivi().filter(
            ruolo__in={RuoloIncarico.CAPOGRUPPO, RuoloIncarico.AE_GRUPPO}
        )
    else:
        incarichi = Incarico.objects.attivi().filter(unita_id=unita_id, ruolo__in=STAFF_DI_UNITA)
    persone = {i.persona_id: i.persona for i in incarichi.select_related("persona__utente")}
    return [p for p in persone.values() if p.utente_id and p.utente.is_active]


def famiglia_da_avvisare(persona: Persona) -> list[Persona]:
    """An adult member themself; for a minor, the parents with parental responsibility."""
    if not persona.e_minorenne():
        return [persona]
    return [
        t.tutore
        for t in persona.tutori.select_related("tutore__utente").filter(
            responsabilita_genitoriale=True
        )
    ]


def _indirizzi(persone: list[Persona]) -> list[str]:
    indirizzi = []
    for p in persone:
        email = p.email or (p.utente.email if p.utente_id else "")
        if email and email not in indirizzi:
            indirizzi.append(email)
    return indirizzi


def _valori(richiesta: RichiestaShop, link: str = LINK) -> dict[str, str]:
    articolo = f"{richiesta.nome_articolo} {richiesta.taglia}".strip()
    if richiesta.quantita > 1:
        articolo += f" ({richiesta.quantita} pezzi)"
    return {
        "Persona": f"{richiesta.persona.nome} {richiesta.persona.cognome}",
        "Articolo": articolo,
        "Importo": euro(richiesta.totale),
        "Link": f"{settings.FRONTEND_URL}{link}",
    }


def _alla_famiglia(richiesta: RichiestaShop, tipo: str, titolo: str, **altri: str) -> None:
    persone = famiglia_da_avvisare(richiesta.persona)
    notifica("avvisi", persone, titolo, LINK)
    invia(tipo, {**_valori(richiesta), **altri}, _indirizzi(persone))


def _allo_staff(richiesta: RichiestaShop, tipo: str, titolo: str) -> None:
    persone = staff_da_avvisare(richiesta.unita_id)
    notifica("riepiloghi", persone, titolo, LINK_STAFF)
    invia(tipo, _valori(richiesta, LINK_STAFF), _indirizzi(persone))


# --- Requests ----------------------------------------------------------------------------------


def _unita_di(persona: Persona):
    from apps.cassa.servizi import unita_del_socio

    return unita_del_socio(persona)


@transaction.atomic
def chiedi(
    *,
    persona: Persona,
    articolo: ArticoloShop,
    taglia: str,
    quantita: int,
    utente,
    dallo_staff: bool = False,
    note: str = "",
    avvisa: bool = True,
) -> RichiestaShop:
    """A request for one member (DEC-485); the staff of their unit is told."""
    if not articolo.attivo:
        raise ValidationError("Questo articolo non è più nel catalogo.")
    if quantita < 1 or quantita > 20:
        raise ValidationError("La quantità va da 1 a 20.")
    if articolo.taglie:
        trovata = next((t for t in articolo.taglie if t["taglia"] == taglia), None)
        if trovata is None:
            raise ValidationError("Scegli una taglia dell'articolo.")
        prezzo = Decimal(str(trovata["prezzo"]))
    else:
        taglia = ""
        if articolo.prezzo is None:
            raise ValidationError("L'articolo non ha un prezzo: chiedi allo staff.")
        prezzo = articolo.prezzo
    unita = _unita_di(persona)
    if unita is None:
        raise ValidationError("Le richieste sono per i soci del gruppo.")
    richiesta = RichiestaShop.objects.create(
        persona=persona,
        unita=unita,
        articolo=articolo,
        nome_articolo=articolo.nome,
        taglia=taglia,
        quantita=quantita,
        prezzo=prezzo,
        richiesta_da=utente,
        dallo_staff=dallo_staff,
        note=note.strip()[:300],
    )
    if avvisa and not dallo_staff:
        transaction.on_commit(
            lambda: _allo_staff(richiesta, "scoutshop_nuova", "Nuova richiesta allo ScoutShop")
        )
    return richiesta


@transaction.atomic
def chiedi_carrello(righe: list[dict], utente) -> list[RichiestaShop]:
    """The family's cart (DEC-496): one request per line, all or none. The staff of each
    member's unit gets one message for that member, with every item."""
    richieste = [chiedi(**riga, utente=utente, avvisa=False) for riga in righe]
    per_persona: dict[int, list[RichiestaShop]] = {}
    for r in richieste:
        per_persona.setdefault(r.persona_id, []).append(r)
    for gruppo in per_persona.values():
        transaction.on_commit(lambda gruppo=gruppo: _carrello_allo_staff(gruppo))
    return richieste


def _carrello_allo_staff(richieste: list[RichiestaShop]) -> None:
    prima = richieste[0]
    persone = staff_da_avvisare(prima.unita_id)
    notifica("riepiloghi", persone, "Nuova richiesta allo ScoutShop", LINK_STAFF)
    valori = {
        **_valori(prima, LINK_STAFF),
        "Articolo": "; ".join(_valori(r)["Articolo"] for r in richieste),
        "Importo": euro(sum((r.totale for r in richieste), Decimal("0"))),
    }
    invia("scoutshop_nuova", valori, _indirizzi(persone))


def annulla_dalla_famiglia(richiesta: RichiestaShop) -> None:
    """Only until the staff confirms (DEC-485)."""
    if richiesta.stato != StatoRichiesta.INVIATA:
        raise ValidationError("La richiesta è già confermata: chiedi allo staff di annullarla.")
    richiesta.stato = StatoRichiesta.ANNULLATA
    richiesta.motivo_annullamento = "Annullata dalla famiglia"
    richiesta.save()


def _tipo_quota(richiesta: RichiestaShop, scadenza: date):
    from apps.quote.models import CategoriaQuota, Destinatari, TipoQuota

    nome = f"ScoutShop: {richiesta.nome_articolo} {richiesta.taglia}".strip()
    if richiesta.quantita > 1:
        nome += f" ×{richiesta.quantita}"
    tipo = TipoQuota(
        nome=nome[:120],
        categoria=CategoriaQuota.SCOUTSHOP,
        anno=AnnoAssociativo.corrente().anno_fine,
        importo=richiesta.totale,
        destinatari=Destinatari.TUTTI,
        scadenza=scadenza,
    )
    tipo.full_clean()
    tipo.save()
    return tipo


def _crea_quota(richiesta: RichiestaShop, scadenza: date) -> None:
    """The family pays back the cost (DEC-486): a fee of its own, no family discount."""
    from apps.quote.models import Quota

    if richiesta.quota_id is not None:
        return
    richiesta.quota = Quota.objects.create(
        tipo=_tipo_quota(richiesta, scadenza),
        persona=richiesta.persona,
        periodo=timezone.localdate(),
        scadenza=scadenza,
        importo=richiesta.totale,
    )


@transaction.atomic
def conferma(
    richiesta: RichiestaShop,
    *,
    utente,
    quando_pagare: str,
    scadenza: date | None = None,
    prezzo: Decimal | None = None,
) -> None:
    """The staff confirms, also correcting the price; the fee now or at delivery (DEC-486)."""
    if richiesta.stato != StatoRichiesta.INVIATA:
        raise ValidationError("Si confermano solo le richieste inviate.")
    if quando_pagare not in QuandoPagare.values:
        raise ValidationError("Scegli quando la famiglia paga.")
    if prezzo is not None:
        if prezzo < 0:
            raise ValidationError("Il prezzo non può essere negativo.")
        richiesta.prezzo = prezzo
    richiesta.quando_pagare = quando_pagare
    if quando_pagare == QuandoPagare.SUBITO:
        if scadenza is None:
            raise ValidationError("Indica entro quando la famiglia paga.")
        richiesta.scadenza_quota = scadenza
        if richiesta.totale > 0:
            _crea_quota(richiesta, scadenza)
    richiesta.stato = StatoRichiesta.CONFERMATA
    richiesta.confermata_il = timezone.now()
    richiesta.save()
    altri = {"Scadenza": scadenza.strftime("%d/%m/%Y") if scadenza else "alla consegna"}
    transaction.on_commit(
        lambda: _alla_famiglia(richiesta, "scoutshop_confermata", "Richiesta confermata", **altri)
    )


@transaction.atomic
def annulla(richiesta: RichiestaShop, motivo: str) -> None:
    """The staff, until ordered; an unpaid fee goes with it (DEC-485)."""
    from apps.quote.servizi import annulla_quota

    if richiesta.stato not in APERTE:
        raise ValidationError("Si annulla solo prima che l'ordine parta.")
    if not motivo.strip():
        raise ValidationError("Indica il motivo: lo legge la famiglia.")
    quota = richiesta.quota
    if quota is not None and not quota.annullata_il:
        if quota.pagato:
            raise ValidationError(
                "La famiglia ha già pagato: restituisci prima la quota dalla sua ricevuta."
            )
        annulla_quota(quota, None, f"Richiesta annullata: {motivo.strip()}"[:300])
    richiesta.stato = StatoRichiesta.ANNULLATA
    richiesta.motivo_annullamento = motivo.strip()[:300]
    richiesta.save()
    transaction.on_commit(
        lambda: _alla_famiglia(
            richiesta,
            "scoutshop_cambiata",
            "Richiesta annullata",
            Cosa=f"è stata annullata: {richiesta.motivo_annullamento}",
        )
    )


@transaction.atomic
def cambia_prezzo(richiesta: RichiestaShop, prezzo: Decimal, motivo: str) -> None:
    """A different price (or an item partly missing): an unpaid fee follows; one paid more
    than the new total is given back from its receipt (DEC-486)."""
    from apps.quote.servizi import imposta_importo

    if richiesta.stato in (StatoRichiesta.ANNULLATA, StatoRichiesta.CONSEGNATA):
        raise ValidationError("Questa richiesta non si cambia più.")
    if prezzo is None or prezzo < 0:
        raise ValidationError("Il prezzo non può essere negativo.")
    if not motivo.strip():
        raise ValidationError("Indica il motivo: lo legge la famiglia.")
    richiesta.prezzo = prezzo
    quota = richiesta.quota
    if quota is not None and not quota.annullata_il:
        if richiesta.totale < quota.pagato:
            raise ValidationError(
                "La famiglia ha già pagato di più: restituisci la differenza dalla sua ricevuta."
            )
        imposta_importo(quota, richiesta.totale)
    richiesta.save()
    transaction.on_commit(
        lambda: _alla_famiglia(
            richiesta,
            "scoutshop_cambiata",
            "Richiesta cambiata",
            Cosa=f"ha ora un prezzo di {euro(richiesta.prezzo)} al pezzo: {motivo.strip()}",
        )
    )


# --- Orders ------------------------------------------------------------------------------------


@transaction.atomic
def ordina(
    richieste: list[RichiestaShop],
    *,
    unita,
    data: date,
    importo: Decimal,
    cassa,
    utente,
    giustificativo=None,
) -> OrdineShop:
    """Confirmed requests ordered at once, by a unit or by the group (`unita` None): the
    outflow is the amount really paid, A.1 "Acquisti per ordini ScoutShop" (DEC-488)."""
    from apps.cassa import servizi as cassa_servizi
    from apps.cassa.catalogo import ACQUISTI_SCOUTSHOP
    from apps.cassa.models import TipoMovimento

    if not richieste:
        raise ValidationError("Scegli le richieste da ordinare.")
    if any(r.stato != StatoRichiesta.CONFERMATA for r in richieste):
        raise ValidationError("Si ordinano solo richieste confermate.")
    if importo is None or importo <= 0:
        raise ValidationError("Indica quanto è stato pagato allo ScoutShop.")
    ordine = OrdineShop.objects.create(unita=unita, data=data, importo=importo, creato_da=utente)
    ordine.uscita = cassa_servizi.registra(
        cassa=cassa,
        tipo=TipoMovimento.USCITA,
        data=data,
        importo=importo,
        descrizione=f"Ordine ScoutShop ({len(richieste)} richieste)",
        voce_id=ACQUISTI_SCOUTSHOP,
        unita=unita,
        giustificativo=giustificativo,
        utente=utente,
    )
    ordine.save(update_fields=["uscita", "aggiornato_il"])
    for r in richieste:
        r.ordine = ordine
        r.stato = StatoRichiesta.ORDINATA
        r.save(update_fields=["ordine", "stato", "aggiornato_il"])
    return ordine


def proposta_importo(richieste: list[RichiestaShop]) -> Decimal:
    return sum((r.totale for r in richieste), Decimal("0"))


@transaction.atomic
def segna_pronta(richiesta: RichiestaShop) -> None:
    if richiesta.stato != StatoRichiesta.ORDINATA:
        raise ValidationError("Pronta per il ritiro si segna dopo l'ordine.")
    richiesta.stato = StatoRichiesta.PRONTA
    richiesta.pronta_il = timezone.localdate()
    richiesta.save()
    transaction.on_commit(
        lambda: _alla_famiglia(richiesta, "scoutshop_pronta", "Pronta per il ritiro")
    )


@transaction.atomic
def consegna(richiesta: RichiestaShop) -> None:
    """Delivered; the fee to pay at delivery is due that day (DEC-486)."""
    if richiesta.stato not in (StatoRichiesta.ORDINATA, StatoRichiesta.PRONTA):
        raise ValidationError("Si consegna dopo l'ordine.")
    oggi = timezone.localdate()
    if richiesta.quando_pagare == QuandoPagare.CONSEGNA and richiesta.totale > 0:
        _crea_quota(richiesta, oggi)
    richiesta.stato = StatoRichiesta.CONSEGNATA
    richiesta.consegnata_il = oggi
    richiesta.save()


# --- Daily (DEC-487) ---------------------------------------------------------------------------


def promemoria(oggi: date | None = None) -> int:
    """To the staff, once, for requests still to confirm after a week."""
    oggi = oggi or timezone.localdate()
    limite = timezone.now() - timedelta(days=GIORNI_PROMEMORIA)
    ferme = RichiestaShop.objects.filter(
        stato=StatoRichiesta.INVIATA, creato_il__lte=limite, promemoria_il__isnull=True
    ).select_related("persona")
    fatti = 0
    for richiesta in ferme:
        richiesta.promemoria_il = oggi
        richiesta.save(update_fields=["promemoria_il"])
        _allo_staff(richiesta, "scoutshop_da_confermare", "Richiesta ScoutShop da confermare")
        fatti += 1
    return fatti
