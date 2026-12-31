"""Requests, confirmations, orders and deliveries of the ScoutShop orders (DEC-485…DEC-489),
the requests of a unit or of the group (DEC-497), the kits (DEC-498, DEC-499), the list of
what to order (DEC-500), the items missing at the shop (DEC-502), the generic items (DEC-505)
and the requests served from the stock (DEC-506, DEC-543: `deposito.py`).

Flow: inviata → confermata (fee now, or at delivery) → ordinata (an order of the unit or of
the group, its outflow) → pronta per il ritiro → consegnata; annullata by the family until
confirmed, by the staff until ordered. Served from the stock it is never ordered: pronta or
consegnata right after the confirmation. A request may be split between the two: the family sees
one (`riunisci`) and is never told of the stock. Emails and notifications say only what is needed: the
item's name, never health or other personal data.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.anagrafica.models import Persona
from apps.core.anno import AnnoAssociativo
from apps.core.blocchi import blocca
from apps.core.euro import euro
from apps.impostazioni.email import invia
from apps.notifiche.servizi import notifica
from apps.organizzazione.models import Incarico, RuoloIncarico

from . import deposito
from .models import (
    ArticoloShop,
    KitShop,
    OrdineShop,
    QuandoPagare,
    RichiestaShop,
    RigaKitShop,
    SceltaMancante,
    StatoRichiesta,
    VoceShop,
)

GIORNI_PROMEMORIA = 7  # requests waiting for the staff longer than this (DEC-487)
GIORNI_MANCANTE = 30  # still missing at the shop after this long: a reminder (DEC-502)
APERTE = (StatoRichiesta.INVIATA, StatoRichiesta.CONFERMATA)
# The pages of the ScoutShop menu (DEC-496): the family's requests, the staff's.
LINK = "/scoutshop/richieste"
LINK_STAFF = "/scoutshop/gestione"


# --- Who is told -------------------------------------------------------------------------------


def staff_da_avvisare(unita_id: int | None) -> list[Persona]:
    """The unit's staff (capo unità included); without a unit, the capigruppo. Only who may
    handle the request."""
    from apps.permessi.policy import STAFF_DI_UNITA, chi_puo, puo_gestire_shop

    if unita_id is None:
        incarichi = Incarico.objects.attivi().filter(
            ruolo__in={RuoloIncarico.CAPOGRUPPO, RuoloIncarico.AE_GRUPPO}
        )
    else:
        incarichi = Incarico.objects.attivi().filter(unita_id=unita_id, ruolo__in=STAFF_DI_UNITA)
    return chi_puo(
        (i.persona for i in incarichi.select_related("persona__utente")),
        lambda user: puo_gestire_shop(user, unita_id),
    )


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


# --- A request split between the stock and the order (DEC-543) --------------------------------


def _parti(richiesta: RichiestaShop) -> list[RichiestaShop]:
    """Every part of the request, itself included."""
    prima = richiesta.divisa_da_id or richiesta.pk
    return list(
        RichiestaShop.objects.filter(Q(pk=prima) | Q(divisa_da_id=prima))
        .select_related("persona", "unita", "articolo", "quota")
        .order_by("pk")
    )


def riunisci(richieste) -> list[list[RichiestaShop]]:
    """The parts of each request together, in the order given: what the family sees as one."""
    gruppi: dict[int, list[RichiestaShop]] = {}
    for r in richieste:
        gruppi.setdefault(r.divisa_da_id or r.pk, []).append(r)
    return list(gruppi.values())


def valide(parti: list[RichiestaShop]) -> list[RichiestaShop]:
    """Without the cancelled parts, unless all are."""
    return [r for r in parti if r.stato != StatoRichiesta.ANNULLATA] or parti


def stato_per_la_famiglia(parti: list[RichiestaShop]) -> StatoRichiesta:
    """One state for the whole request: ready when every piece still to give is."""
    stati = {r.stato for r in valide(parti)}
    if len(stati) == 1:
        return StatoRichiesta(stati.pop())
    da_dare = [r for r in valide(parti) if r.stato != StatoRichiesta.CONSEGNATA]
    if all(r.stato == StatoRichiesta.PRONTA for r in da_dare):
        return StatoRichiesta.PRONTA
    # Where the pieces to order are: those in the stock only wait for them.
    da_ordinare = {r.stato for r in da_dare if not r.dal_deposito}
    if StatoRichiesta.CONFERMATA in da_ordinare or not da_ordinare:
        return StatoRichiesta.CONFERMATA
    return StatoRichiesta.ORDINATA


def _pronti(richiesta: RichiestaShop) -> int:
    """The pieces to collect, once every one still to give is ready; otherwise 0."""
    da_dare = [
        r
        for r in _parti(richiesta)
        if r.stato not in (StatoRichiesta.CONSEGNATA, StatoRichiesta.ANNULLATA)
    ]
    if any(r.stato != StatoRichiesta.PRONTA for r in da_dare):
        return 0
    return sum(r.quantita for r in da_dare)


def _avvisa_pronta(richiesta: RichiestaShop, gia_pronti: int = 0) -> None:
    """Told once, when the last piece is ready."""
    pezzi = _pronti(richiesta)
    if pezzi and not gia_pronti:
        transaction.on_commit(lambda: _pronte_alle_famiglie([(richiesta, pezzi)]))


def _valori(richiesta: RichiestaShop, link: str = LINK, pezzi: int | None = None) -> dict[str, str]:
    """`pezzi`: how many of the request's it is about; its own when None. A part of a split
    request says so («2 di 5 pezzi»)."""
    pezzi = pezzi or richiesta.quantita
    tutti = sum(
        r.quantita
        for r in _parti(richiesta)
        if r.pk == richiesta.pk or r.stato != StatoRichiesta.ANNULLATA
    )
    articolo = f"{richiesta.nome_articolo} {richiesta.taglia}".strip()
    if pezzi < tutti:
        articolo += f" ({pezzi} di {tutti} pezzi)"
    elif pezzi > 1:
        articolo += f" ({pezzi} pezzi)"
    return {
        "Persona": richiesta.per_chi,
        "Articolo": articolo,
        "Importo": euro(richiesta.prezzo * pezzi),
        "Link": f"{settings.FRONTEND_URL}{link}",
    }


def _alla_famiglia(
    richiesta: RichiestaShop, tipo: str, titolo: str, pezzi: int | None = None, **altri: str
) -> None:
    if richiesta.persona_id is None:
        return  # a unit's own request: no family to tell (DEC-497)
    persone = famiglia_da_avvisare(richiesta.persona)
    notifica("avvisi", persone, titolo, LINK)
    invia(tipo, {**_valori(richiesta, pezzi=pezzi), **altri}, _indirizzi(persone))


def _allo_staff(richiesta: RichiestaShop, tipo: str, titolo: str) -> None:
    persone = staff_da_avvisare(richiesta.unita_id)
    notifica("riepiloghi", persone, titolo, LINK_STAFF)
    invia(tipo, _valori(richiesta, LINK_STAFF), _indirizzi(persone))


# --- Requests ----------------------------------------------------------------------------------


def _unita_di(persona: Persona):
    from apps.cassa.servizi import unita_del_socio

    return unita_del_socio(persona)


def _prezzo(articolo: ArticoloShop, taglia: str) -> tuple[str, Decimal]:
    """The size checked against the item and its price."""
    if not articolo.attivo:
        raise ValidationError("Questo articolo non è più nel catalogo.")
    if articolo.taglie:
        trovata = next((t for t in articolo.taglie if t["taglia"] == taglia), None)
        if trovata is None:
            raise ValidationError("Scegli una taglia dell'articolo.")
        return taglia, Decimal(str(trovata["prezzo"]))
    if articolo.prezzo is None:
        raise ValidationError("L'articolo non ha un prezzo: chiedi allo staff.")
    return "", articolo.prezzo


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
    if quantita < 1 or quantita > 20:
        raise ValidationError("La quantità va da 1 a 20.")
    taglia, prezzo = _prezzo(articolo, taglia)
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
def chiedi_per_unita(
    *,
    unita,
    articolo: ArticoloShop,
    taglia: str,
    quantita: int,
    utente,
    note: str = "",
    per_deposito: bool = False,
) -> RichiestaShop:
    """What a unit (or, `unita` None, the group) needs (DEC-497): confirmed at once, no fee,
    nobody to tell. `per_deposito`: to fill its stock (DEC-543); always so for the group's
    request of its own item, the bulk purchase (DEC-506)."""
    if quantita < 1 or quantita > 200:
        raise ValidationError("La quantità va da 1 a 200.")
    taglia, prezzo = _prezzo(articolo, taglia)
    per_deposito = per_deposito or (articolo.del_gruppo and unita is None)
    richiesta = RichiestaShop.objects.create(
        persona=None,
        unita=unita,
        articolo=articolo,
        nome_articolo=articolo.nome,
        taglia=taglia,
        quantita=quantita,
        prezzo=prezzo,
        richiesta_da=utente,
        dallo_staff=True,
        stato=StatoRichiesta.CONFERMATA,
        confermata_il=timezone.now(),
        note=note.strip()[:300],
        per_deposito=per_deposito,
    )
    if articolo.del_gruppo and not per_deposito:
        deposito.blocca([articolo.pk])
        deposito.salva(deposito.assegna(richiesta, None, deposito.Conti([articolo.pk])))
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


@transaction.atomic
def annulla_dalla_famiglia(richiesta: RichiestaShop) -> None:
    """Only until the staff confirms (DEC-485)."""
    _blocca_e_rileggi([richiesta])
    if richiesta.stato == StatoRichiesta.ANNULLATA:
        raise ValidationError("La richiesta è già annullata.")
    if richiesta.stato != StatoRichiesta.INVIATA:
        raise ValidationError("La richiesta è già confermata: chiedi allo staff di annullarla.")
    richiesta.stato = StatoRichiesta.ANNULLATA
    richiesta.motivo_annullamento = "Annullata dalla famiglia"
    richiesta.save()


NOME_QUOTA = "Rimborso acquisti ScoutShop"  # every ScoutShop fee (DEC-534)


def _tipo_quota(importo: Decimal, scadenza: date):
    from apps.quote.models import CategoriaQuota, Destinatari, TipoQuota

    tipo = TipoQuota(
        nome=NOME_QUOTA,
        categoria=CategoriaQuota.SCOUTSHOP,
        anno=AnnoAssociativo.corrente().anno_fine,
        importo=importo,
        destinatari=Destinatari.TUTTI,
        scadenza=scadenza,
    )
    tipo.full_clean()
    tipo.save()
    return tipo


def _nuova_quota(richieste: list[RichiestaShop], scadenza: date) -> None:
    """The family pays back the cost (DEC-486): one fee for the requests of one person,
    no family discount (DEC-534). The caller saves the requests."""
    from apps.quote.models import Quota

    totale = sum((r.totale for r in richieste), Decimal("0"))
    quota = Quota.objects.create(
        tipo=_tipo_quota(totale, scadenza),
        persona=richieste[0].persona,
        periodo=timezone.localdate(),
        scadenza=scadenza,
        importo=totale,
    )
    for r in richieste:
        r.quota = quota


def _dovuto(quota, importo: Decimal) -> Decimal:
    return max(importo - min(quota.sconto, importo) - quota.agevolata, Decimal("0"))


def _totale_nella_quota(quota, senza: RichiestaShop | None = None) -> Decimal:
    richieste = quota.richieste_shop.exclude(stato=StatoRichiesta.ANNULLATA)
    if senza is not None:
        richieste = richieste.exclude(pk=senza.pk)
    return sum((r.totale for r in richieste), Decimal("0"))


def _ricalcola_quota(quota, motivo: str) -> None:
    """The shared fee follows its requests (DEC-534): their total, cancelled when none is
    left. A family that paid more gives the staff a refund to make first, from the receipt
    (DEC-472). Call it with the requests already saved, inside their transaction."""
    from apps.quote.servizi import annulla_quota, imposta_importo

    if quota is None:
        return
    blocca(quota)
    if quota.annullata_il:
        return
    rimaste = quota.richieste_shop.exclude(stato=StatoRichiesta.ANNULLATA).exists()
    totale = _totale_nella_quota(quota)
    if _dovuto(quota, totale) < quota.pagato:
        raise ValidationError(
            "La famiglia ha già pagato più di quanto resta nella quota: restituisci prima "
            "la differenza dalla sua ricevuta."
            if rimaste
            else "La famiglia ha già pagato: restituisci prima la quota dalla sua ricevuta."
        )
    if rimaste:
        imposta_importo(quota, totale)
    else:
        annulla_quota(quota, None, motivo[:300])


def senza_restituire(richiesta: RichiestaShop) -> bool:
    """Whether the request can be cancelled with no refund first: the rest of its fee still
    covers what the family paid (DEC-502, DEC-534)."""
    quota = richiesta.quota
    if quota is None or quota.annullata_il:
        return True
    return _dovuto(quota, _totale_nella_quota(quota, senza=richiesta)) >= quota.pagato


def conferma(
    richiesta: RichiestaShop,
    *,
    utente,
    quando_pagare: str,
    scadenza: date | None = None,
    prezzo: Decimal | None = None,
    da_dove: deposito.DaDove | None = None,
) -> list[RichiestaShop]:
    """One request: the same as confirming several (DEC-534)."""
    return conferma_molte(
        [richiesta],
        utente=utente,
        quando_pagare=quando_pagare,
        scadenza=scadenza,
        prezzi={richiesta.pk: prezzo},
        da_dove={richiesta.pk: da_dove},
    )


@transaction.atomic
def conferma_molte(
    richieste: list[RichiestaShop],
    *,
    utente,
    quando_pagare: str,
    scadenza: date | None = None,
    prezzi: dict[int, Decimal | None] | None = None,
    da_dove: dict[int, deposito.DaDove | None] | None = None,
) -> list[RichiestaShop]:
    """The staff confirms, also correcting each price; when the family pays is chosen once
    (DEC-486). All or none: one fee per person, paid now, or at delivery; one message per
    family with every item, of every child (DEC-534). `da_dove`: the pieces taken from the
    stocks, which may split a request in parts, all returned (DEC-543)."""
    if not richieste:
        raise ValidationError("Scegli almeno una richiesta da confermare.")
    if quando_pagare not in QuandoPagare.values:
        raise ValidationError("Scegli quando la famiglia paga.")
    if quando_pagare == QuandoPagare.SUBITO and scadenza is None:
        raise ValidationError("Indica entro quando la famiglia paga.")
    prezzi, da_dove = prezzi or {}, da_dove or {}
    adesso = timezone.now()
    articoli = [r.articolo_id for r in richieste if r.articolo_id]
    _blocca_e_rileggi(richieste)
    conti = deposito.Conti(articoli)
    parti: list[RichiestaShop] = []
    for richiesta in richieste:
        if richiesta.persona_id is None:
            raise ValidationError("Le richieste dell'unità sono già confermate.")
        if richiesta.stato != StatoRichiesta.INVIATA:
            raise ValidationError("Si confermano solo le richieste inviate.")
        prezzo = prezzi.get(richiesta.pk)
        if prezzo is not None:
            if prezzo < 0:
                raise ValidationError("Il prezzo non può essere negativo.")
            richiesta.prezzo = prezzo
        richiesta.quando_pagare = quando_pagare
        richiesta.stato = StatoRichiesta.CONFERMATA
        richiesta.confermata_il = adesso
        if quando_pagare == QuandoPagare.SUBITO:
            richiesta.scadenza_quota = scadenza
        parti += deposito.assegna(richiesta, da_dove.get(richiesta.pk), conti)
    if quando_pagare == QuandoPagare.SUBITO:
        for della_persona in _per_persona(parti).values():
            if sum((r.totale for r in della_persona), Decimal("0")) > 0:
                _nuova_quota(della_persona, scadenza)
    deposito.salva(parti)
    quando = scadenza.strftime("%d/%m/%Y") if scadenza else "alla consegna"
    transaction.on_commit(lambda: _conferme_alle_famiglie(parti, quando))
    return parti


def _per_persona(richieste: list[RichiestaShop]) -> dict[int, list[RichiestaShop]]:
    gruppi: dict[int, list[RichiestaShop]] = {}
    for r in richieste:
        gruppi.setdefault(r.persona_id, []).append(r)
    return gruppi


def _elenco_nomi(nomi: list[str]) -> str:
    return nomi[0] if len(nomi) == 1 else f"{', '.join(nomi[:-1])} e {nomi[-1]}"


def _per_famiglia(
    richieste: list[RichiestaShop],
) -> list[tuple[list[Persona], list[RichiestaShop]]]:
    """Who is told and of what: the children who share their parents together. A unit's own
    requests have no family (DEC-497)."""
    famiglie: dict[tuple, tuple[list[Persona], list[RichiestaShop]]] = {}
    per_persona = _per_persona([r for r in richieste if r.persona_id is not None])
    for della_persona in per_persona.values():
        persone = famiglia_da_avvisare(della_persona[0].persona)
        chiave = tuple(sorted(p.pk for p in persone)) or ("persona", della_persona[0].persona_id)
        famiglie.setdefault(chiave, (persone, []))[1].extend(della_persona)
    return list(famiglie.values())


def _insieme(voci: list[tuple[RichiestaShop, int, str]]) -> dict[str, str]:
    """The placeholders of one message about several requests: each with its pieces and what
    to add after them; whose they are only when the children are more than one."""
    nomi = list(dict.fromkeys(r.per_chi for r, _, _ in voci))
    articoli = [
        _valori(r, pezzi=pezzi)["Articolo"] + nota + (f" ({r.per_chi})" if len(nomi) > 1 else "")
        for r, pezzi, nota in voci
    ]
    return {
        **_valori(voci[0][0]),
        "Persona": _elenco_nomi(nomi),
        "Articolo": "; ".join(articoli),
    }


def _conferme_alle_famiglie(richieste: list[RichiestaShop], quando: str) -> None:
    """One message per family."""
    for persone, della_famiglia in _per_famiglia(richieste):
        # A request split between the stock and the order is one for the family (DEC-543).
        intere = [
            (parti[0], sum(r.quantita for r in parti), "") for parti in riunisci(della_famiglia)
        ]
        titolo = "Richiesta confermata" if len(intere) == 1 else "Richieste confermate"
        notifica("avvisi", persone, titolo, LINK)
        valori = {
            **_insieme(intere),
            "Importo": euro(sum((r.totale for r in della_famiglia), Decimal("0"))),
            "Scadenza": quando,
        }
        invia("scoutshop_confermata", valori, _indirizzi(persone))


def _pronte_alle_famiglie(pronte: list[tuple[RichiestaShop, int]]) -> None:
    """One message per family with everything to collect; the pieces of each (DEC-544)."""
    pezzi = {r.pk: n for r, n in pronte}
    for persone, della_famiglia in _per_famiglia([r for r, _ in pronte]):
        titolo = "Pronta per il ritiro" if len(della_famiglia) == 1 else "Pronte per il ritiro"
        notifica("avvisi", persone, titolo, LINK)
        valori = _insieme([(r, pezzi[r.pk], "") for r in della_famiglia])
        invia("scoutshop_pronta", valori, _indirizzi(persone))


def _consegne_alle_famiglie(richieste: list[RichiestaShop], ora_pronte: dict[int, int]) -> None:
    """One message per family with what was collected and what is left to pay (DEC-544).
    `ora_pronte`: by request, the other pieces that this delivery left ready to collect."""
    for persone, della_famiglia in _per_famiglia(richieste):
        voci = []
        for parti in riunisci(della_famiglia):
            altri = ora_pronte.get(parti[0].divisa_da_id or parti[0].pk)
            nota = f" - pronti per il ritiro altri {altri}" if altri else ""
            voci.append((parti[0], sum(r.quantita for r in parti), nota))
        titolo = "Articolo consegnato" if len(voci) == 1 else "Articoli consegnati"
        notifica("avvisi", persone, titolo, LINK)
        quote = {r.quota_id: r.quota for r in della_famiglia if r.quota_id is not None}
        for quota in quote.values():
            quota.refresh_from_db()
        resta = sum(
            (max(q.residuo, Decimal("0")) for q in quote.values() if q.annullata_il is None),
            Decimal("0"),
        )
        valori = {
            **_insieme(voci),
            "Da pagare": (
                f"Resta da pagare {euro(resta)}: lo trovi in «Le mie quote»."
                if resta
                else "Non resta niente da pagare."
            ),
        }
        invia("scoutshop_consegnata", valori, _indirizzi(persone))


@transaction.atomic
def annulla(richiesta: RichiestaShop, motivo: str, avvisa: bool = True) -> None:
    """The staff, until ordered; an unpaid fee goes with it, a shared one goes down (DEC-485,
    DEC-534). `avvisa` False: the
    family cancelled it themselves (DEC-502). From the stock also once ready: nothing was
    ordered, its pieces are free again (DEC-543)."""
    _blocca_e_rileggi([richiesta])
    if richiesta.stato == StatoRichiesta.ANNULLATA:
        raise ValidationError("La richiesta è già annullata.")
    pronta_dal_deposito = richiesta.dal_deposito and richiesta.stato == StatoRichiesta.PRONTA
    if richiesta.stato not in APERTE and not pronta_dal_deposito:
        raise ValidationError("Si annulla solo prima che l'ordine parta.")
    if not motivo.strip():
        raise ValidationError("Indica il motivo dell'annullamento.")
    gia_pronti = _pronti(richiesta)
    richiesta.stato = StatoRichiesta.ANNULLATA
    richiesta.motivo_annullamento = motivo.strip()[:300]
    richiesta.save()
    # A shared fee goes down by its part; alone, it goes with it (DEC-534).
    _ricalcola_quota(richiesta.quota, f"Richiesta annullata: {motivo.strip()}")
    _avvisa_pronta(richiesta, gia_pronti)
    if not avvisa:
        return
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
    altre = [r for r in _parti(richiesta) if r.pk != richiesta.pk]
    _blocca_e_rileggi([richiesta, *altre])
    if richiesta.stato in (StatoRichiesta.ANNULLATA, StatoRichiesta.CONSEGNATA):
        raise ValidationError("Questa richiesta non si cambia più.")
    if prezzo is None or prezzo < 0:
        raise ValidationError("Il prezzo non può essere negativo.")
    if not motivo.strip():
        raise ValidationError("Indica il motivo del cambio di prezzo.")
    # A split request has one price: the parts not delivered yet change together (DEC-543).
    chiuse = (StatoRichiesta.ANNULLATA, StatoRichiesta.CONSEGNATA)
    altre = [r for r in altre if r.stato not in chiuse]
    for parte in (richiesta, *altre):
        parte.prezzo = prezzo
        parte.save()
    _ricalcola_quota(richiesta.quota, "Prezzo cambiato")  # its part of a shared fee (DEC-534)
    transaction.on_commit(
        lambda: _alla_famiglia(
            richiesta,
            "scoutshop_cambiata",
            "Richiesta cambiata",
            pezzi=richiesta.quantita + sum(r.quantita for r in altre),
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
    _blocca_e_rileggi(richieste)
    if any(r.stato != StatoRichiesta.CONFERMATA for r in richieste):
        raise ValidationError("Si ordinano solo richieste confermate.")
    if any(r.scelta_mancante == SceltaMancante.ANNULLA for r in richieste):
        raise ValidationError(
            "Una richiesta è da annullare: la famiglia ha scelto di non aspettare l'articolo."
        )
    if any(r.dal_deposito for r in richieste):
        raise ValidationError(
            "Una richiesta prende i pezzi dalla scorta in deposito: non si ordina."
        )
    if importo is None or importo <= 0:
        raise ValidationError("Indica quanto è stato pagato allo ScoutShop.")
    ordine = OrdineShop.objects.create(unita=unita, data=data, importo=importo, creato_da=utente)
    descrizione = f"Ordine ScoutShop ({len(richieste)} richieste)"
    # One outflow for the whole order; who pays nothing back is the unit's part (DEC-497).
    delle_unita = proposta_importo([r for r in richieste if r.persona_id is None])
    if delle_unita:
        descrizione = (
            f"Ordine ScoutShop ({len(richieste)} richieste, "
            f"{euro(delle_unita)} per le unità e il gruppo)"
        )
    ordine.uscita = cassa_servizi.registra(
        cassa=cassa,
        tipo=TipoMovimento.USCITA,
        data=data,
        importo=importo,
        descrizione=descrizione,
        voce_id=ACQUISTI_SCOUTSHOP,
        unita=unita,
        giustificativo=giustificativo,
        utente=utente,
    )
    ordine.save(update_fields=["uscita", "aggiornato_il"])
    for r in richieste:
        r.ordine = ordine
        r.stato = StatoRichiesta.ORDINATA
        # Back on the shop: no longer missing (DEC-502).
        r.mancante_il = r.promemoria_mancante_il = None
        r.scelta_mancante = ""
        r.save(
            update_fields=[
                "ordine",
                "stato",
                "mancante_il",
                "promemoria_mancante_il",
                "scelta_mancante",
                "aggiornato_il",
            ]
        )
    return ordine


def proposta_importo(richieste: list[RichiestaShop]) -> Decimal:
    return sum((r.totale for r in richieste), Decimal("0"))


def segna_pronta(richiesta: RichiestaShop) -> None:
    segna_pronte([richiesta])


def _blocca_e_rileggi(richieste: list[RichiestaShop]) -> None:
    """The items first (`deposito.blocca`), then the requests, whose item may be gone."""
    deposito.blocca([r.articolo_id for r in richieste])
    blocca(*richieste)


@transaction.atomic
def segna_pronte(richieste: list[RichiestaShop]) -> None:
    """After the order, or right after the confirmation from the stock (DEC-543). All or
    none, one message per family (DEC-544)."""
    if not richieste:
        raise ValidationError("Scegli almeno una richiesta da segnare pronta.")
    _blocca_e_rileggi(richieste)
    for richiesta in richieste:
        if richiesta.dal_deposito:
            if richiesta.stato != StatoRichiesta.CONFERMATA:
                raise ValidationError("Si segna pronta una richiesta confermata.")
        elif richiesta.stato != StatoRichiesta.ORDINATA:
            raise ValidationError("Pronta per il ritiro si segna dopo l'ordine.")
    deposito.controlla_pezzi(*(r for r in richieste if r.dal_deposito))
    for richiesta in richieste:
        richiesta.stato = StatoRichiesta.PRONTA
        richiesta.pronta_il = timezone.localdate()
        richiesta.save()
    # A split request is told once its last piece is ready.
    pronte = [(parti[0], _pronti(parti[0])) for parti in riunisci(richieste)]
    pronte = [(r, pezzi) for r, pezzi in pronte if pezzi]
    transaction.on_commit(lambda: _pronte_alle_famiglie(pronte))


def consegna(richiesta: RichiestaShop, utente=None) -> None:
    consegna_molte([richiesta], utente)


@transaction.atomic
def consegna_molte(richieste: list[RichiestaShop], utente=None) -> None:
    """Delivered; the fee to pay at delivery is due that day (DEC-486). From the stock as soon
    as confirmed; what was ordered for a stock fills it (DEC-506, DEC-543). All or none, one
    message per family (DEC-544)."""
    if not richieste:
        raise ValidationError("Scegli almeno una richiesta da segnare consegnata.")
    _blocca_e_rileggi(richieste)
    gia_pronti = {parti[0].pk: _pronti(parti[0]) for parti in riunisci(richieste)}
    for richiesta in richieste:
        _consegna_una(richiesta, utente)
    ora_pronte = {
        parti[0].divisa_da_id or parti[0].pk: _pronti(parti[0])
        for parti in riunisci(richieste)
        if not gia_pronti[parti[0].pk]
    }
    transaction.on_commit(lambda: _consegne_alle_famiglie(richieste, ora_pronte))


def _consegna_una(richiesta: RichiestaShop, utente) -> None:
    ammessi = (
        (StatoRichiesta.CONFERMATA, StatoRichiesta.PRONTA)
        if richiesta.dal_deposito
        else (StatoRichiesta.ORDINATA, StatoRichiesta.PRONTA)
    )
    if richiesta.stato not in ammessi:
        raise ValidationError(
            "Si consegna dal deposito una richiesta confermata."
            if richiesta.dal_deposito
            else "Si consegna dopo l'ordine."
        )
    if richiesta.dal_deposito:
        deposito.esce(richiesta, utente)
    elif richiesta.per_deposito:
        deposito.entra(richiesta, utente)
    oggi = timezone.localdate()
    richiesta.stato = StatoRichiesta.CONSEGNATA
    richiesta.consegnata_il = oggi
    if (
        richiesta.quando_pagare == QuandoPagare.CONSEGNA
        and richiesta.quota_id is None
        and richiesta.totale > 0
    ):
        _quota_alla_consegna(richiesta, oggi)
    richiesta.save()
    if richiesta.quando_pagare == QuandoPagare.CONSEGNA:
        _ricalcola_quota(richiesta.quota, "Consegnata")


def _quota_alla_consegna(richiesta: RichiestaShop, oggi: date) -> None:
    """What one person gets on the same day goes in one fee, until something is paid on it;
    a later delivery opens another (DEC-534)."""
    compagna = (
        RichiestaShop.objects.filter(
            persona_id=richiesta.persona_id,
            quando_pagare=QuandoPagare.CONSEGNA,
            stato=StatoRichiesta.CONSEGNATA,
            consegnata_il=oggi,
            quota__isnull=False,
            quota__annullata_il__isnull=True,
        )
        .exclude(pk=richiesta.pk)
        .select_related("quota")
        .first()
    )
    if compagna is not None and not compagna.quota.pagato:
        richiesta.quota = compagna.quota
    else:
        _nuova_quota([richiesta], oggi)


# --- Missing at the shop (DEC-502) ------------------------------------------------------------


@transaction.atomic
def segna_mancante(richiesta: RichiestaShop) -> None:
    """The shop has not got it, before or after the order: the request goes back among those
    to order and the family chooses whether to wait or cancel."""
    _blocca_e_rileggi([richiesta])
    if richiesta.dal_deposito:
        raise ValidationError(
            "I pezzi di questa richiesta sono in deposito: per ordinarla scegli prima da dove "
            "prenderli."
        )
    if richiesta.stato not in (
        StatoRichiesta.CONFERMATA,
        StatoRichiesta.ORDINATA,
        StatoRichiesta.PRONTA,
    ):
        raise ValidationError("Si segna mancante una richiesta confermata e non consegnata.")
    if richiesta.stato == StatoRichiesta.CONFERMATA and richiesta.mancante_il:
        raise ValidationError("La richiesta è già segnata mancante.")
    if richiesta.stato != StatoRichiesta.CONFERMATA:
        richiesta.ordine_mancante = richiesta.ordine
        richiesta.ordine = None
        richiesta.pronta_il = None
        richiesta.stato = StatoRichiesta.CONFERMATA
    richiesta.mancante_il = timezone.localdate()
    richiesta.scelta_mancante = ""
    richiesta.promemoria_mancante_il = None
    richiesta.save()
    transaction.on_commit(
        lambda: _alla_famiglia(richiesta, "scoutshop_mancante", "Articolo esaurito allo ScoutShop")
    )


@transaction.atomic
def scegli_mancante(richiesta: RichiestaShop, scelta: str, *, dalla_famiglia: bool) -> None:
    """Wait, or cancel: an unpaid fee is cancelled with the request; a paid one waits for the
    staff to give it back from the receipt, then the staff cancels."""
    _blocca_e_rileggi([richiesta])
    if richiesta.stato != StatoRichiesta.CONFERMATA or not richiesta.mancante_il:
        raise ValidationError("La richiesta non è segnata mancante allo ScoutShop.")
    if scelta not in SceltaMancante.values:
        raise ValidationError("Scegli se aspettare o annullare.")
    pagata = not senza_restituire(richiesta)
    if scelta == SceltaMancante.ANNULLA and not pagata:
        motivo = "Esaurito allo ScoutShop: " + (
            "annullata dalla famiglia" if dalla_famiglia else "annullata dallo staff"
        )
        annulla(richiesta, motivo, avvisa=not dalla_famiglia)
    else:
        richiesta.scelta_mancante = scelta
        richiesta.save(update_fields=["scelta_mancante", "aggiornato_il"])
    if dalla_famiglia:
        cosa = (
            "aspetta che l'articolo torni disponibile"
            if scelta == SceltaMancante.ASPETTA
            else (
                "vuole annullarla: restituisci la quota dalla ricevuta, poi annulla la richiesta"
                if pagata
                else "l'ha annullata"
            )
        )
        transaction.on_commit(lambda: _allo_staff_scelta(richiesta, cosa))


def _allo_staff_scelta(richiesta: RichiestaShop, cosa: str) -> None:
    persone = staff_da_avvisare(richiesta.unita_id)
    notifica("riepiloghi", persone, "Articolo mancante: la famiglia ha scelto", LINK_STAFF)
    invia("scoutshop_scelta", {**_valori(richiesta, LINK_STAFF), "Cosa": cosa}, _indirizzi(persone))


@transaction.atomic
def rimborso_dallo_shop(ordine: OrdineShop, *, importo: Decimal, data: date, cassa, utente):
    """What the shop gave back for the items it did not have: a negative outflow in the
    order's category, so the order costs less (DEC-502)."""
    from apps.cassa import servizi as cassa_servizi
    from apps.cassa.catalogo import ACQUISTI_SCOUTSHOP
    from apps.cassa.models import TipoMovimento

    blocca(ordine)
    if ordine.rimborso_id is not None:
        raise ValidationError("Il rimborso di questo ordine è già registrato.")
    if not ordine.mancanti.exists():
        raise ValidationError("In questo ordine non manca niente.")
    if importo is None or importo <= 0:
        raise ValidationError("Indica quanto ha restituito lo ScoutShop.")
    if importo > ordine.importo:
        raise ValidationError("Il rimborso non può superare quanto è stato pagato.")
    ordine.rimborso = cassa_servizi.registra(
        cassa=cassa,
        tipo=TipoMovimento.USCITA,
        data=data,
        importo=-importo,
        descrizione=f"Rimborso dallo ScoutShop: articoli mancanti dell'ordine del "
        f"{ordine.data:%d/%m/%Y}",
        voce_id=ACQUISTI_SCOUTSHOP,
        unita=ordine.unita,
        utente=utente,
        rimborso_fornitore=True,
    )
    ordine.save(update_fields=["rimborso", "aggiornato_il"])
    return ordine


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
    # Still missing at the shop after 30 days: once, to the family and the staff (DEC-502).
    attese = RichiestaShop.objects.filter(
        stato=StatoRichiesta.CONFERMATA,
        mancante_il__lte=oggi - timedelta(days=GIORNI_MANCANTE),
        promemoria_mancante_il__isnull=True,
    ).select_related("persona", "unita")
    for richiesta in attese:
        richiesta.promemoria_mancante_il = oggi
        richiesta.save(update_fields=["promemoria_mancante_il"])
        _alla_famiglia(richiesta, "scoutshop_mancante_attesa", "Articolo ancora esaurito")
        _allo_staff(richiesta, "scoutshop_mancante_attesa", "Articolo ancora esaurito")
        fatti += 1
    return fatti


# --- Kits (DEC-498, DEC-499) -------------------------------------------------------------------

BRANCHE_KIT = ("LC", "EG", "RS")


@transaction.atomic
def salva_kit(
    kit: KitShop,
    *,
    nome: str,
    descrizione: str,
    unita,
    branca: str,
    per_chi_entra: bool,
    righe: list[dict],
    utente,
) -> KitShop:
    """A unit's, a branch's or the group's kit; its items replaced as given, in that order.
    `righe`: [{"articolo": ArticoloShop | None, "voce": VoceShop | None, "quantita": int,
    "facoltativo": bool}], one of the two (DEC-505)."""
    if not nome.strip():
        raise ValidationError("Scrivi il nome del kit.")
    if branca and branca not in BRANCHE_KIT:
        raise ValidationError("Scegli la branca tra L/C, E/G e R/S.")
    if unita is not None and branca:
        raise ValidationError("Un kit è di un'unità o di una branca, non di entrambe.")
    if not righe:
        raise ValidationError("Metti almeno un articolo nel kit.")
    for r in righe:
        r["testo"] = (r.get("testo") or "").strip()[:200]
    if any(
        sum(bool(x) for x in (r.get("articolo"), r.get("voce"), r["testo"])) != 1 for r in righe
    ):
        raise ValidationError("Ogni riga del kit è un articolo, una voce o un testo.")
    chiavi = {
        (
            ("a", r["articolo"].pk)
            if r.get("articolo")
            else ("v", r["voce"].pk) if r.get("voce") else ("t", r["testo"].lower())
        )
        for r in righe
    }
    if len(chiavi) != len(righe):
        raise ValidationError("Ogni articolo compare una volta sola nel kit.")
    if any(not 1 <= r["quantita"] <= 20 for r in righe):
        raise ValidationError("La quantità va da 1 a 20.")
    kit.nome = nome.strip()[:120]
    kit.descrizione = descrizione.strip()[:300]
    kit.unita = unita
    kit.branca = branca
    kit.per_chi_entra = per_chi_entra
    if kit.pk is None:
        kit.creato_da = utente
    kit.save()
    kit.righe.all().delete()
    RigaKitShop.objects.bulk_create(
        RigaKitShop(
            kit=kit,
            articolo=r.get("articolo"),
            voce=r.get("voce"),
            testo=r["testo"],
            quantita=r["quantita"],
            facoltativo=r["facoltativo"],
            posizione=n,
        )
        for n, r in enumerate(righe)
    )
    return kit


def kit_della_persona(persona: Persona):
    """The kits a member's family sees: of their unit (and the reparto linked to it), of its
    branch and of the group (DEC-498)."""
    from apps.organizzazione.models import Branca, reparti_insieme

    unita = _unita_di(persona)
    if unita is None:
        return KitShop.objects.none()
    filtro = Q(unita=None, branca="") | Q(unita_id__in={u.pk for u in reparti_insieme(unita)})
    filtro |= Q(unita=unita)
    if unita.branca != Branca.COCA:
        filtro |= Q(unita=None, branca=unita.branca.value)
    return KitShop.objects.filter(filtro)


def entrato_quest_anno(persona: Persona) -> bool:
    """Their first period in a unit of the group began in the current associative year
    (DEC-499)."""
    from apps.anagrafica.models import Appartenenza

    prima = (
        Appartenenza.objects.filter(persona=persona)
        .order_by("data_inizio")
        .values_list("data_inizio", flat=True)
        .first()
    )
    return prima is not None and prima >= AnnoAssociativo.corrente().inizio


# --- The list for the order (DEC-500) ----------------------------------------------------------


def disponibile(articolo: ArticoloShop | None, taglia: str) -> bool:
    """Still on the shop: in the catalog, not sold out, its size not sold out."""
    if articolo is None or not articolo.attivo:
        return False
    if articolo.taglie:
        trovata = next((t for t in articolo.taglie if t["taglia"] == taglia), None)
        return trovata is not None and trovata.get("disponibile", True)
    return articolo.disponibile


def elenco_per_ordine(richieste: list[RichiestaShop]) -> list[dict]:
    """One row per item and size: total quantity, prices and for whom; what is no longer
    available goes last."""
    righe: dict[tuple[str, str], dict] = {}
    # Not to order: who chose to cancel an item missing at the shop (DEC-502), what comes from
    # a stock (DEC-543).
    richieste = [
        r for r in richieste if r.scelta_mancante != SceltaMancante.ANNULLA and not r.dal_deposito
    ]
    for r in richieste:
        chiave = (r.nome_articolo, r.taglia)
        riga = righe.get(chiave)
        if riga is None:
            articolo = r.articolo
            ordine_taglia = 0
            if articolo is not None and articolo.taglie:
                nomi = [t["taglia"] for t in articolo.taglie]
                ordine_taglia = nomi.index(r.taglia) if r.taglia in nomi else len(nomi)
            riga = righe[chiave] = {
                "nome_articolo": r.nome_articolo,
                "taglia": r.taglia,
                "link": articolo.link if articolo is not None else "",
                "categoria": articolo.categoria if articolo is not None else "",
                "disponibile": disponibile(articolo, r.taglia),
                "quantita": 0,
                "prezzi": set(),
                "totale": Decimal("0"),
                "per_chi": [],
                "_ordine": ordine_taglia,
            }
        riga["quantita"] += r.quantita
        riga["prezzi"].add(r.prezzo)
        riga["totale"] += r.totale
        riga["per_chi"].append(
            {
                "nome": r.per_chi,
                "unita": str(r.unita) if r.unita_id and r.persona_id else "",
                "quantita": r.quantita,
                "della_unita": r.persona_id is None,
                # Missing at the shop before: waiting for it to come back (DEC-502).
                "mancante_il": r.mancante_il,
            }
        )
    uscita = sorted(
        righe.values(),
        key=lambda x: (not x["disponibile"], x["categoria"], x["nome_articolo"], x["_ordine"]),
    )
    for riga in uscita:
        del riga["_ordine"]
        riga["prezzi"] = sorted(riga["prezzi"])
        riga["per_chi"].sort(key=lambda p: (not p["della_unita"], p["nome"]))
    return uscita


# --- Generic items (DEC-505) -------------------------------------------------------------------


@transaction.atomic
def salva_voce(
    voce: VoceShop,
    *,
    nome: str,
    categoria: str,
    articoli: list[ArticoloShop],
    alternativa: str = "",
):
    """«Camicia» and its versions: items of its category, each in one generic item at most."""
    if not nome.strip():
        raise ValidationError("Scrivi il nome della voce, per esempio «Camicia».")
    if not articoli:
        raise ValidationError("Scegli almeno una versione della voce.")
    if any(a.categoria != categoria for a in articoli):
        raise ValidationError("Le versioni sono articoli della stessa categoria della voce.")
    altre = VoceShop.objects.filter(articoli__in=articoli)
    if voce.pk:
        altre = altre.exclude(pk=voce.pk)
    for altra in altre.distinct():
        gia = sorted(a.nome for a in articoli if altra.articoli.filter(pk=a.pk).exists())
        raise ValidationError(f"«{gia[0]}» è già nella voce «{altra.nome}».")
    voce.nome = nome.strip()[:120]
    voce.categoria = categoria
    voce.alternativa = alternativa.strip()[:200]
    voce.save()
    voce.articoli.set(articoli)
    return voce


def togli_voce(voce: VoceShop) -> None:
    if voce.righe_kit.exists():
        raise ValidationError("La voce è in un kit: toglila prima dal kit.")
    voce.delete()
