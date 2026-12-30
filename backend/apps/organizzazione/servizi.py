"""What follows a ragazzo leaving a reparto (DEC-65), and the end of a unit.

The patrol is the basic body of the reparto: every ragazzo of the reparto is in one,
and whoever leaves the reparto leaves the patrol (DEC-133).

A closed unit is deleted only when nothing refers to it (created by mistake, DEC-273);
with only archived people in its history it is archived instead, and comes back when
one of them returns (DEC-275).
"""

from datetime import date, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction

from apps.anagrafica.models import (
    Appartenenza,
    AppartenenzaSquadriglia,
    DerogaSquadriglia,
    Persona,
    RuoloAppartenenza,
)
from apps.anagrafica.preferenze import accetta
from apps.impostazioni.email import invia
from apps.notifiche.servizi import notifica
from apps.permessi import policy

from .models import (
    RUOLI_DI_SQUADRIGLIA,
    EquiparazioneCsq,
    Incarico,
    RuoloIncarico,
    Squadriglia,
    TipoUnita,
    Unita,
    reparti_insieme,
)


def _chiudi(periodo, giorno: date) -> None:
    """End a period on `giorno` (exclusive); one starting that day never took effect."""
    if periodo.data_inizio >= giorno:
        periodo.delete()
    else:
        periodo.data_fine = giorno
        periodo.save(update_fields=["data_fine", "aggiornato_il"])


def esci_dal_reparto(persona: Persona, unita: Unita, giorno: date) -> list[str]:
    """Close patrol membership, patrol roles and patrol exceptions tied to `unita`,
    and the Consiglio degli Anziani of a branco or cerchio.

    Returns what was closed, for the import summary. Exceptions are not listed there:
    they are special-category data and the summary is read by the technical
    administrator too.
    """
    chiusi = []
    # Leaving a branco or cerchio ends the Consiglio degli Anziani (DEC-182).
    for incarico in Incarico.objects.attivi(giorno).filter(
        persona=persona, ruolo=RuoloIncarico.CONSIGLIO_ANZIANI, unita=unita
    ):
        _chiudi(incarico, giorno)
        chiusi.append(f"{persona} — {incarico.get_ruolo_display()}")
    # And the sestiglia (DEC-312).
    from apps.eventi.models import MembroSestiglia

    for membro in (
        MembroSestiglia.objects.filter(persona=persona, sestiglia__unita=unita)
        .filter(models.Q(data_fine__isnull=True) | models.Q(data_fine__gt=giorno))
        .select_related("sestiglia")
    ):
        _chiudi(membro, giorno)
        chiusi.append(f"{persona} — {membro.sestiglia}")
    if unita.tipo != TipoUnita.REPARTO:
        return chiusi
    # The Alta Squadriglia: the period closes and stays for the history, the antechamber goes
    # (DEC-439).
    from apps.eventi.models import MembroAltaSquadriglia
    from apps.eventi.servizi import togli_dall_alta

    for membro in MembroAltaSquadriglia.objects.filter(
        persona=persona, reparto=unita, data_fine__isnull=True
    ):
        togli_dall_alta(membro, giorno)
        if membro.data_inizio is not None:
            chiusi.append(f"{persona} — Alta Squadriglia")
    for membro in (
        AppartenenzaSquadriglia.objects.attive(giorno)
        .filter(persona=persona, squadriglia__unita=unita)
        .select_related("squadriglia")
    ):
        _chiudi(membro, giorno)
        chiusi.append(f"{persona} — {membro.squadriglia}")
    for incarico in Incarico.objects.attivi(giorno).filter(
        persona=persona, ruolo__in=RUOLI_DI_SQUADRIGLIA, squadriglia__unita=unita
    ):
        _chiudi(incarico, giorno)
        chiusi.append(f"{persona} — {incarico.get_ruolo_display()}")
    for deroga in DerogaSquadriglia.objects.filter(
        persona=persona, reparto=unita, revocata_il__isnull=True
    ):
        deroga.revocata_il = giorno
        deroga.save(update_fields=["revocata_il", "aggiornato_il"])
    # The flame goes with the reparto (DEC-525), also when carried for the linked one.
    for reparto in reparti_insieme(unita):
        if reparto.fiamma_id == persona.pk:
            reparto.fiamma = None
            reparto.save(update_fields=["fiamma", "aggiornato_il"])
            chiusi.append(f"{persona} — fiamma del reparto")
    return chiusi


# --- Roles end with the membership (DEC-591) ------------------------------------------------


def _fine_del_titolo(incarico: Incarico) -> date | None:
    """The day the membership a role needs ended; None while it goes on. The roles of the
    capi need the Co.Ca.; those of the ragazzi their unit; the treasurer of an R/S unit is a
    capo or one of its ragazzi (`Incarico._controlla_titolare`)."""
    in_unita = models.Q(ruolo=RuoloAppartenenza.RAGAZZO)
    if incarico.ruolo in RUOLI_DI_SQUADRIGLIA:
        titolo = in_unita & models.Q(unita=incarico.squadriglia.unita_id)
    elif incarico.ruolo == RuoloIncarico.CONSIGLIO_ANZIANI:
        titolo = in_unita & models.Q(unita=incarico.unita_id)
    else:
        titolo = models.Q(ruolo=RuoloAppartenenza.CAPO)
        if incarico.ruolo == RuoloIncarico.TESORIERE_UNITA:
            titolo |= in_unita & models.Q(unita=incarico.unita_id)
    fini = list(
        Appartenenza.objects.filter(titolo, persona=incarico.persona_id).values_list(
            "data_fine", flat=True
        )
    )
    if None in fini:
        return None
    # No membership left at all: it was deleted (the entrance into the Co.Ca. undone).
    return max(fini, default=date.today())


def chiudi_incarichi_senza_titolo(persona_id: int) -> list[str]:
    """Close the roles still open after the membership they need: they end the same day.
    Returns what was closed, for the import summary."""
    chiusi = []
    oggi = date.today()
    aperti = Incarico.objects.filter(
        models.Q(data_fine__isnull=True) | models.Q(data_fine__gt=oggi), persona=persona_id
    )
    for incarico in aperti.select_related("persona", "unita", "squadriglia", "tipo").order_by("pk"):
        fine = _fine_del_titolo(incarico)
        if fine is None or (incarico.data_fine is not None and incarico.data_fine <= fine):
            continue
        dove = incarico.squadriglia or incarico.unita
        chiusi.append(
            f"{incarico.persona} — {incarico.get_ruolo_display()}" + (f", {dove}" if dove else "")
        )
        if fine <= incarico.data_inizio < oggi:
            # Given after the membership had ended: it stays in the history, for one day.
            fine = incarico.data_inizio + timedelta(days=1)
        _chiudi(incarico, fine)
    return chiusi


# --- The flame of the reparto and the symbols by the names (DEC-525, DEC-526) -------------


def ragazzi_dei_reparti(unita: Unita) -> models.QuerySet:
    """Active E/G of a reparto and of the reparto linked to it."""
    return Persona.objects.filter(
        pk__in=Appartenenza.objects.attive()
        .filter(unita__in=reparti_insieme(unita), ruolo=RuoloAppartenenza.RAGAZZO)
        .values("persona_id")
    )


def nomina_fiamma(unita: Unita, persona: Persona | None) -> Unita:
    """One flame per reparto at most: a new one replaces the previous. Two linked reparti
    may have one each, or one on a single reparto for both (DEC-525)."""
    if unita.tipo != TipoUnita.REPARTO:
        raise ValidationError("La fiamma è del reparto.")
    if persona is not None and not ragazzi_dei_reparti(unita).filter(pk=persona.pk).exists():
        raise ValidationError("La fiamma la porta un esploratore o una guida del reparto.")
    with transaction.atomic():
        if persona is not None:
            # The same E/G does not carry the flame of both linked reparti twice.
            for altro in reparti_insieme(unita):
                if altro.pk != unita.pk and altro.fiamma_id == persona.pk:
                    altro.fiamma = None
                    altro.save(update_fields=["fiamma", "aggiornato_il"])
        unita.fiamma = persona
        unita.save(update_fields=["fiamma", "aggiornato_il"])
    return unita


FIAMMA, CSQ, VCSQ = "fiamma", "csq", "vcsq"


# --- The order of a patrol's members (DEC-527) -----------------------------------------------


def fiamme_dei_reparti(unita: Unita) -> set[int]:
    """Who carries the flame of the reparto or of the reparto linked to it."""
    return {r.fiamma_id for r in reparti_insieme(unita) if r.fiamma_id}


def guide_della_squadriglia(squadriglia: Squadriglia) -> tuple[set[int], set[int]]:
    """Today's CSQ and VCSQ of a patrol, as person ids."""
    capi, vici = set(), set()
    for persona_id, ruolo in (
        Incarico.objects.attivi()
        .filter(squadriglia=squadriglia, ruolo__in=[RuoloIncarico.CSQ, RuoloIncarico.VCSQ])
        .values_list("persona_id", "ruolo")
    ):
        (capi if ruolo == RuoloIncarico.CSQ else vici).add(persona_id)
    return capi, vici


def chiave_in_squadriglia(persona: Persona, capi: set[int], vici: set[int], fiamme: set[int]):
    """The CSQ first, then who carries the flame, the others by name, the VCSQ last; the
    role wins over the flame (DEC-527)."""
    if persona.pk in capi:
        posto = 0
    elif persona.pk in vici:
        posto = 3
    elif persona.pk in fiamme:
        posto = 1
    else:
        posto = 2
    return (posto, persona.cognome.casefold(), persona.nome.casefold())


def ordina_in_squadriglia(squadriglia: Squadriglia, elementi: list, persona=lambda e: e) -> list:
    """`elementi` of one patrol (people, or rows with a person) in the patrol's order."""
    capi, vici = guide_della_squadriglia(squadriglia)
    fiamme = fiamme_dei_reparti(squadriglia.unita)
    return sorted(elementi, key=lambda e: chiave_in_squadriglia(persona(e), capi, vici, fiamme))


def simboli_reparto(unita: Unita) -> dict[str, list[str]]:
    """The symbols by the names on the reparto's pages (DEC-526): who carries the flame,
    the CSQ and the VCSQ of the reparto and of the linked one, by person id."""
    reparti = reparti_insieme(unita)
    simboli: dict[str, list[str]] = {}
    for reparto in reparti:
        if reparto.fiamma_id:
            simboli.setdefault(str(reparto.fiamma_id), []).append(FIAMMA)
    for persona_id, ruolo in (
        Incarico.objects.attivi()
        .filter(ruolo__in=[RuoloIncarico.CSQ, RuoloIncarico.VCSQ], squadriglia__unita__in=reparti)
        .values_list("persona_id", "ruolo")
    ):
        simbolo = CSQ if ruolo == RuoloIncarico.CSQ else VCSQ
        if simbolo not in simboli.setdefault(str(persona_id), []):
            simboli[str(persona_id)].append(simbolo)
    return simboli


# --- The end of a unit (DEC-273, DEC-275) ------------------------------------------------


def _persone_non_archiviate(unita: Unita) -> models.QuerySet:
    return Appartenenza.objects.filter(unita=unita, persona__archiviazioni__isnull=True)


def unita_da_archiviare() -> models.QuerySet:
    """Closed units with someone in their history, all of them archived (DEC-275)."""
    return (
        Unita.objects.filter(attiva=False, archiviata_il__isnull=True, appartenenze__isnull=False)
        .exclude(appartenenze__persona__archiviazioni__isnull=True)
        .distinct()
    )


def archivia_unita(unita: Unita, oggi: date | None = None) -> None:
    if unita.attiva:
        raise ValidationError("Prima chiudi l'unità.")
    if _persone_non_archiviate(unita).exists():
        raise ValidationError(
            "Nello storico dell'unità c'è ancora qualcuno che non è stato archiviato."
        )
    if not unita.appartenenze.exists():
        raise ValidationError("Nell'unità non c'è mai stato nessuno: si può eliminare.")
    unita.archiviata_il = oggi or date.today()
    unita.save(update_fields=["archiviata_il", "aggiornato_il"])


def ripristina_unita(unita: Unita) -> bool:
    """Back among the closed units (DEC-275). True if it was archived."""
    if unita.archiviata_il is None:
        return False
    unita.archiviata_il = None
    unita.save(update_fields=["archiviata_il", "aggiornato_il"])
    return True


def ripristina_unita_di(persona: Persona) -> list[Unita]:
    """Someone archived comes back: the archived units of their history come back too,
    still closed (DEC-275)."""
    unita = Unita.objects.filter(appartenenze__persona=persona, archiviata_il__isnull=False)
    return [u for u in unita.distinct() if ripristina_unita(u)]


def _collegati(unita: Unita) -> list[str]:
    """What still refers to the unit, by name; what is only unlinked (SET_NULL) does not
    count."""
    collegati = []
    for relazione in Unita._meta.get_fields(include_hidden=True):
        if not (relazione.auto_created and not relazione.concrete):
            continue  # not a reverse relation
        if getattr(relazione, "on_delete", None) is models.SET_NULL:
            continue
        modello = relazione.related_model
        if modello._meta.auto_created:
            continue  # a many-to-many table: its model is counted by the other relation
        if modello._default_manager.filter(**{relazione.field.name: unita}).exists():
            collegati.append(str(modello._meta.verbose_name_plural))
    return sorted(set(collegati))


def cancella_unita(unita: Unita) -> None:
    """Only a closed unit nobody was ever in and nothing refers to: created by mistake
    (DEC-273)."""
    if unita.attiva:
        raise ValidationError("Prima chiudi l'unità.")
    if unita.appartenenze.exists():
        raise ValidationError(
            "Nell'unità c'è stato qualcuno: non si può eliminare. Quando tutte le persone "
            "del suo storico saranno archiviate, potrai archiviarla."
        )
    collegati = _collegati(unita)
    if collegati:
        raise ValidationError(
            f"All'unità sono ancora collegati: {', '.join(collegati)}. Non si può eliminare."
        )
    from apps.fascicolo.models import ServizioPassato

    with transaction.atomic():
        # A year rebuilt by hand keeps the unit by name (DEC-207).
        for servizio in ServizioPassato.objects.filter(unita=unita):
            servizio.unita_testo = str(unita)
            servizio.save(update_fields=["unita_testo", "aggiornato_il"])
        unita.delete()


# --- Linked units (DEC-36, DEC-279) ---------------------------------------------------------


def nome_provvisorio(unita: Unita) -> str:
    """ "Nuova Squadriglia" with the first number free among the active patrols (DEC-409)."""
    presi = set(unita.squadriglie.filter(attiva=True).values_list("nome", flat=True))
    n = 1
    while f"Nuova Squadriglia {n}" in presi:
        n += 1
    return f"Nuova Squadriglia {n}"


def avvisa_animale_scelto(squadriglia: Squadriglia) -> None:
    """Its CSQ chose the animal of a new patrol (DEC-409): an optional email and a
    notification to the reparto staff, who may correct it for a month."""
    staff = policy.staff_dell_unita(squadriglia.unita)
    percorso = f"/unita/{squadriglia.unita_id}"
    notifica("riepiloghi", staff, "Una squadriglia ha scelto il suo animale", percorso)
    invia(
        "animale_squadriglia",
        {
            "Squadriglia": squadriglia.nome,
            "Unità": str(squadriglia.unita),
            "Fino al": squadriglia.correggibile_fino().strftime("%d/%m/%Y"),
            "Link": f"{settings.FRONTEND_URL}{percorso}",
        },
        [p.utente.email for p in staff if p.utente_id and accetta(p, "riepiloghi")],
    )


def collega(unita: Unita, altra: Unita | None, nota: str = "") -> None:
    """Link two units both ways, or unlink them (`altra` None).

    Units are linked in pairs: changing a link means removing the old one first, on
    purpose, so neither side loses a link without anyone noticing. Only active units are
    linked. The note is the same on both sides. `unita` must be saved.
    """
    nota = nota.strip()
    attuale = unita.collegata_a
    if unita.cassa_comune_dal and (altra is None or altra.pk != getattr(attuale, "pk", None)):
        raise ValidationError(
            "Queste unità hanno la cassa in comune: dividi prima le casse, poi cambia il "
            "collegamento."
        )
    with transaction.atomic():
        if altra is None:
            if attuale is not None and attuale.collegata_a_id == unita.pk:
                attuale.collegata_a, attuale.nota_collegamento = None, ""
                attuale.save(update_fields=["collegata_a", "nota_collegamento", "aggiornato_il"])
            unita.collegata_a, unita.nota_collegamento = None, ""
        else:
            if altra.pk == unita.pk:
                raise ValidationError("Un'unità non può essere collegata a sé stessa.")
            if attuale is not None and attuale.pk != altra.pk:
                raise ValidationError(
                    f"{unita} è già collegata a {attuale}: togli prima quel collegamento "
                    "(«Collegata a»: Nessuna), poi scegli la nuova unità."
                )
            if altra.collegata_a_id not in (None, unita.pk):
                raise ValidationError(
                    f"{altra} è già collegata a {altra.collegata_a}: togli prima quel "
                    "collegamento dalla sua pagina."
                )
            if attuale is None and (not altra.attiva or altra.archiviata_il):
                raise ValidationError("Si collegano solo unità attive.")
            altra.collegata_a, altra.nota_collegamento = unita, nota
            altra.save(update_fields=["collegata_a", "nota_collegamento", "aggiornato_il"])
            unita.collegata_a, unita.nota_collegamento = altra, nota
        unita.save(update_fields=["collegata_a", "nota_collegamento", "aggiornato_il"])
        if altra is not None and attuale is None:
            # Two linked units have one stock of the ScoutShop items (DEC-543).
            from apps.scoutshop.deposito import unisci

            unisci(unita, altra)


def fine_equiparazione(persona, squadriglia: Squadriglia) -> date | None:
    """The last day (30 September) a member is treated as the patrol's CSQ (DEC-419)."""
    equiparazione = (
        EquiparazioneCsq.objects.attive()
        .filter(appartenenza__persona=persona, appartenenza__squadriglia=squadriglia)
        .first()
    )
    if equiparazione is None:
        return None
    return date.fromordinal(equiparazione.data_fine.toordinal() - 1)
