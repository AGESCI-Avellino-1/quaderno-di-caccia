"""Events: who is involved, recurring meetings, participants, attendance (see models)."""

import logging
from datetime import date, datetime, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from apps.anagrafica.models import (
    Appartenenza,
    AppartenenzaSquadriglia,
    Persona,
    RelazioneTutela,
    RuoloAppartenenza,
    VisibilitaGenitori,
)
from apps.core.anno import AnnoAssociativo
from apps.core.chiusura import anno_chiuso, controlla_anno_aperto
from apps.organizzazione.models import (
    BRANCA_DEL_TIPO,
    EquiparazioneCsq,
    Incarico,
    RuoloIncarico,
    TipoUnita,
    Unita,
)
from apps.permessi.policy import STAFF_DI_UNITA

from .models import (
    CERCHIE_DI_REPARTO,
    AltaSquadriglia,
    Cerchia,
    ConfermaCapo,
    DelegaSquadriglia,
    Evento,
    Livello,
    MembroAltaSquadriglia,
    Modalita,
    Partecipazione,
    Presenza,
    PresenzeAnnue,
    RiunioneRicorrente,
    StatoPartecipazione,
    StatoPresenza,
    TipoEvento,
)

# How long the detail of attendance stays (DEC-78): two associative years.
logger = logging.getLogger(__name__)

ANNI_DETTAGLIO = 2


def giorno_evento(evento: Evento) -> date:
    return timezone.localdate(evento.inizio)


def unita_coinvolte(evento: Evento) -> QuerySet[Unita]:
    if evento.livello == Livello.GRUPPO:
        return Unita.objects.filter(attiva=True)
    if evento.livello == Livello.BRANCA:
        tipi = [tipo for tipo, branca in BRANCA_DEL_TIPO.items() if branca == evento.branca]
        return Unita.objects.filter(attiva=True, tipo__in=tipi)
    if evento.livello == Livello.SQUADRIGLIA:
        return Unita.objects.filter(pk=evento.squadriglia.unita_id)
    if evento.livello == Livello.ESTERNO:
        return Unita.objects.none()  # single participants (DEC-158)
    return evento.unita.all()


def previsti(evento: Evento) -> QuerySet[Persona]:
    """Who is invited by default, and a passage prepared but not executed yet: from the day
    after its date its ragazzi leave the invitees of the unit they leave and join those of
    the unit they go to (DEC-414). An executed passage already changed the units."""
    from apps.progressione.models import PassaggioPersona, StatoPassaggio

    base = _previsti_base(evento)
    if evento.livello == Livello.ESTERNO or evento.cerchia in (
        Cerchia.GENITORI,
        Cerchia.SOCI,
        Cerchia.STAFF,
        Cerchia.SCELTI,
        Cerchia.GRUPPO,  # the whole group: a passage moves nobody out of it (DEC-522)
    ):
        return base
    giorno = giorno_evento(evento)
    unita = list(unita_coinvolte(evento).values_list("pk", flat=True))
    in_corso = PassaggioPersona.objects.filter(
        passaggio__stato=StatoPassaggio.PREPARATO, passaggio__data__lt=giorno
    )
    escono = in_corso.filter(passaggio__unita_origine__in=unita).values("persona_id")
    ids = set(base.exclude(pk__in=escono).values_list("pk", flat=True))
    # Only into the whole unit: councils and patrols are made after the passage.
    if evento.livello != Livello.SQUADRIGLIA and evento.cerchia == Cerchia.TUTTI:
        ids |= set(
            in_corso.filter(passaggio__unita_destinazione__in=unita)
            .exclude(passaggio__unita_origine__in=unita)
            .values_list("persona_id", flat=True)
        )
    return Persona.objects.filter(pk__in=ids)


def _previsti_base(evento: Evento) -> QuerySet[Persona]:
    """By default the members of the units involved on the day the event starts (the
    whole group for a group event; the patrol for a patrol event; the CSQ (and who is treated
    as one, DEC-419), CSQ and VCSQ or the Alta Squadriglia of the reparti for their councils)."""
    giorno = giorno_evento(evento)
    if evento.livello == Livello.ESTERNO:
        return Persona.objects.none()  # who registered on BuonaCaccia, one by one
    if evento.cerchia == Cerchia.GENITORI:
        return _invitati_genitori(evento, giorno)
    if evento.cerchia == Cerchia.SOCI:
        return _invitati_assemblea(giorno)
    if evento.cerchia == Cerchia.STAFF:
        return _invitati_staff(evento, giorno)
    if evento.cerchia == Cerchia.SCELTI:
        # Who was chosen and is still a member, whatever the unit (DEC-430).
        return Persona.objects.filter(pk__in=evento.partecipazioni.values("persona_id")).filter(
            pk__in=Appartenenza.objects.attive(giorno).values("persona_id")
        )
    if evento.livello == Livello.SQUADRIGLIA:
        ids = (
            AppartenenzaSquadriglia.objects.filter(
                squadriglia=evento.squadriglia, data_inizio__lte=giorno
            )
            .filter(Q(data_fine__isnull=True) | Q(data_fine__gt=giorno))
            .values("persona_id")
        )
    elif evento.cerchia in (Cerchia.CONSIGLIO_CAPI, Cerchia.CONSIGLIO_CAPI_VICE):
        ruoli = {RuoloIncarico.CSQ}
        if evento.cerchia == Cerchia.CONSIGLIO_CAPI_VICE:
            ruoli.add(RuoloIncarico.VCSQ)
        reparti = unita_coinvolte(evento)
        guide = Incarico.objects.attivi(giorno).filter(
            ruolo__in=ruoli, squadriglia__unita__in=reparti
        )
        # Members the staff treats as CSQ sit in the Consiglio capi (DEC-419).
        equiparati = EquiparazioneCsq.objects.attive(giorno).filter(
            appartenenza__squadriglia__unita__in=reparti
        )
        return Persona.objects.filter(
            Q(pk__in=guide.values("persona_id"))
            | Q(pk__in=equiparati.values("appartenenza__persona_id"))
        )
    elif evento.cerchia == Cerchia.CONSIGLIO_ANZIANI:
        ids = (
            Incarico.objects.attivi(giorno)
            .filter(ruolo=RuoloIncarico.CONSIGLIO_ANZIANI, unita__in=unita_coinvolte(evento))
            .values("persona_id")
        )
    elif evento.cerchia == Cerchia.ALTA_SQUADRIGLIA:
        # Who is in on that day; the antechamber only if the staff invited it (DEC-439).
        unita = unita_coinvolte(evento)
        reparti = [*unita.values_list("pk", flat=True), *_collegate(unita)]
        membri = MembroAltaSquadriglia.objects.filter(reparto_id__in=reparti)
        scelti = Q(pk__in=membri.entrati(giorno).values("pk"))
        if evento.anticamera:
            scelti |= Q(pk__in=membri.in_anticamera().values("pk"))
        ids = membri.filter(scelti).values("persona_id")
    else:
        ids = (
            Appartenenza.objects.attive(giorno)
            .filter(unita__in=unita_coinvolte(evento))
            .values("persona_id")
        )
    return Persona.objects.filter(pk__in=ids)


def _invitati_genitori(evento: Evento, giorno: date) -> QuerySet[Persona]:
    """The parents and guardians of the members, both if there are two, and the staff (the
    whole Co.Ca. for the group); not the children. For an adult member the parents, unless
    they chose to come in their place (DEC-325)."""
    unita = unita_coinvolte(evento)
    figli = Appartenenza.objects.attive(giorno).filter(
        unita__in=unita, ruolo=RuoloAppartenenza.RAGAZZO
    )
    al_posto = [
        scelta.persona_id
        for scelta in VisibilitaGenitori.objects.filter(
            persona__in=figli.values("persona_id"), al_posto_dei_genitori=True
        ).select_related("persona")
        if not scelta.persona.e_minorenne()
    ]
    genitori = RelazioneTutela.objects.filter(
        minore__in=figli.values("persona_id"), responsabilita_genitoriale=True
    ).exclude(minore__in=al_posto)
    if evento.livello == Livello.GRUPPO:
        capi = Appartenenza.objects.attive(giorno).filter(ruolo=RuoloAppartenenza.CAPO)
    else:
        capi = Incarico.objects.attivi(giorno).filter(
            ruolo__in=STAFF_DI_UNITA,
            unita__in=[*unita.values_list("pk", flat=True), *_collegate(unita)],
        )
    return Persona.objects.filter(
        Q(pk__in=genitori.values("tutore_id"))
        | Q(pk__in=al_posto)
        | Q(pk__in=capi.values("persona_id"))
    )


def _invitati_staff(evento: Evento, giorno: date) -> QuerySet[Persona]:
    """The capi serving the units, linked ones included (DEC-279, DEC-401); not the
    capigruppo outside those staffs."""
    unita = unita_coinvolte(evento)
    capi = Incarico.objects.attivi(giorno).filter(
        ruolo__in=STAFF_DI_UNITA,
        unita__in=[*unita.values_list("pk", flat=True), *_collegate(unita)],
    )
    return Persona.objects.filter(pk__in=capi.values("persona_id"))


def _invitati_assemblea(giorno: date) -> QuerySet[Persona]:
    """The capi, the members of age and the parents and guardians of every member; the
    parents of an adult only come to be informed (DEC-326)."""
    attive = Appartenenza.objects.attive(giorno)
    ragazzi = attive.filter(ruolo=RuoloAppartenenza.RAGAZZO).select_related("persona")
    adulti = [a.persona_id for a in ragazzi if not a.persona.e_minorenne(giorno)]
    genitori = RelazioneTutela.objects.filter(
        minore__in=ragazzi.values("persona_id"), responsabilita_genitoriale=True
    )
    capi = attive.filter(ruolo=RuoloAppartenenza.CAPO)
    return Persona.objects.filter(
        Q(pk__in=capi.values("persona_id"))
        | Q(pk__in=adulti)
        | Q(pk__in=genitori.values("tutore_id"))
    )


def qualita_in_assemblea(persona: Persona, giorno: date) -> dict:
    """What the list of who is there says of a person, no child named: the votes themselves
    are cast outside the app (DEC-326). A member of age votes for themself, the parents of a
    minor for that minor."""
    attive = Appartenenza.objects.attive(giorno)
    socio = attive.filter(persona=persona).exists() and not persona.e_minorenne(giorno)
    figli_minori = [
        t.minore
        for t in RelazioneTutela.objects.filter(
            tutore=persona,
            responsabilita_genitoriale=True,
            minore__in=attive.filter(ruolo=RuoloAppartenenza.RAGAZZO).values("persona_id"),
        ).select_related("minore")
        if t.minore.e_minorenne(giorno)
    ]
    if socio and figli_minori:
        return {"qualita": "Socio e genitore", "voto": True}
    if socio:
        return {"qualita": "Socio", "voto": True}
    if figli_minori:
        return {"qualita": "Genitore", "voto": True}
    return {"qualita": "Genitore di un socio maggiorenne", "voto": False}


def _collegate(unita) -> list[int]:
    return [i for i in unita.values_list("collegata_a_id", flat=True) if i]


def riallinea_riunioni_genitori() -> None:
    """An adult member changed their mind: who comes changes for the meetings to come. Who
    has a mark of attendance stays."""
    for evento in Evento.objects.filter(
        cerchia=Cerchia.GENITORI, inizio__gte=timezone.now(), annullato_il__isnull=True
    ):
        allinea_partecipanti(evento)
        evento.partecipazioni.exclude(persona__in=previsti(evento)).exclude(
            persona__in=evento.presenze.values("persona_id")
        ).filter(stato=StatoPartecipazione.INVITATO).delete()


def allinea_partecipanti(evento: Evento) -> None:
    """Add who became a member of the units involved since the event was created. Who
    left stays: their record (and their fees) are history. In a closed year nothing changes
    (DEC-45)."""
    if anno_chiuso(evento.inizio):
        return
    gia = Partecipazione.objects.filter(evento=evento).values("persona_id")
    nuove = Partecipazione.objects.bulk_create(
        Partecipazione(evento=evento, persona=persona)
        for persona in previsti(evento).exclude(pk__in=gia)
    )
    if nuove:
        _allinea_quote(evento)


def _allinea_quote(evento: Evento) -> None:
    from apps.quote.servizi import allinea_quote_evento

    allinea_quote_evento(evento)


@transaction.atomic
def crea(evento: Evento, unita: list[Unita], utente, persone=()) -> Evento:
    """`persone`: who is invited, when chosen one by one (DEC-430)."""
    controlla_anno_aperto(evento.inizio)
    evento.creato_da = utente
    evento.full_clean()
    if evento.cerchia == Cerchia.SCELTI:
        if not persone:
            raise ValidationError("Scegli almeno un partecipante.")
        evento.save()
        Partecipazione.objects.bulk_create(
            Partecipazione(evento=evento, persona=persona) for persona in persone
        )
        return evento
    if evento.livello == Livello.UNITA:
        if not unita:
            raise ValidationError("Scegli almeno un'unità.")
        controlla_cerchia(evento.cerchia, unita)
    evento.save()
    if evento.livello == Livello.UNITA:
        evento.unita.set(unita)
    allinea_partecipanti(evento)
    return evento


@transaction.atomic
def cambia_scelti(evento: Evento, persone, utente) -> list[Persona]:
    """Exactly these people are invited (DEC-430); returns the new ones. Who is taken away
    leaves no trace, unless already marked present or absent."""
    controlla_anno_aperto(evento.inizio)
    persone = {p.pk: p for p in persone}
    if not persone:
        raise ValidationError("Scegli almeno un partecipante.")
    prima = {p.persona_id: p for p in evento.partecipazioni.select_related("persona")}
    tolti = [p for i, p in prima.items() if i not in persone]
    segnati = set(evento.presenze.values_list("persona_id", flat=True))
    hanno_pagato = _hanno_pagato(evento)
    for p in tolti:
        if p.persona_id in segnati:
            raise ValidationError(
                f"{p.persona.nome} {p.persona.cognome} ha già una presenza segnata: "
                "non si può togliere."
            )
        if p.persona_id in hanno_pagato:
            raise ValidationError(
                f"{p.persona.nome} {p.persona.cognome} ha già pagato la quota: "
                "non si può togliere."
            )
        p.delete()
        conferma_capo(evento, p.persona, utente, False)
    nuovi = [p for i, p in persone.items() if i not in prima]
    for persona in nuovi:
        Partecipazione.objects.create(evento=evento, persona=persona, cambiato_da=utente)
    if evento.di_scelti:
        _allinea_quote(evento)  # fees to the new ones, withdrawn from who went (DEC-531)
    return nuovi


def _hanno_pagato(evento: Evento) -> set[int]:
    """Who paid something on the event's fees, or reported a payment still to check."""
    from apps.quote.models import RipartizionePagamento, SegnalazionePagamento, StatoSegnalazione

    pagate = RipartizionePagamento.objects.filter(
        quota__tipo__evento=evento, pagamento__annullato_il__isnull=True
    ).values_list("quota__persona_id", flat=True)
    segnalate = SegnalazionePagamento.objects.filter(
        quote__tipo__evento=evento, stato=StatoSegnalazione.IN_VERIFICA
    ).values_list("quote__persona_id", flat=True)
    return set(pagate) | set(segnalate)


def con_soldi(evento: Evento) -> bool:
    """Payments or expenses recorded for the event: its cash no longer changes (DEC-531)."""
    from apps.cassa.models import Movimento, SpesaAnticipata
    from apps.quote.models import Pagamento, RipartizionePagamento

    return (
        Movimento.objects.filter(evento=evento).exists()
        or SpesaAnticipata.objects.filter(evento=evento).exists()
        or Pagamento.objects.filter(evento=evento).exists()
        or RipartizionePagamento.objects.filter(quota__tipo__evento=evento).exists()
    )


def miei(utente, eventi) -> set[int]:
    """Of these events, the user's own (DEC-432): they or a child of theirs are invited and did
    not say they are not coming, or it is of a unit they serve, its patrols, its branch."""
    from apps.permessi import policy

    persone = [p.pk for p in policy.figli_visibili(utente, "scheda")]
    propria = policy.persona_di(utente)
    if propria is not None:
        persone.append(propria.pk)
    ids = [e.pk for e in eventi]
    invitati = Partecipazione.objects.filter(
        evento__in=ids, persona__in=persone, stato=StatoPartecipazione.INVITATO
    )
    trovati = set(invitati.values_list("evento_id", flat=True))
    servite = policy._unita_servite(utente)
    if not servite:
        return trovati
    tipi = Unita.objects.filter(pk__in=servite).values_list("tipo", flat=True)
    branche = {BRANCA_DEL_TIPO[t] for t in tipi if t in BRANCA_DEL_TIPO}
    non_viene = Partecipazione.objects.filter(persona=propria).exclude(
        stato=StatoPartecipazione.INVITATO
    )
    delle_unita = (
        Evento.objects.filter(pk__in=ids)
        .filter(
            Q(unita__in=servite)
            | Q(squadriglia__unita__in=servite)
            | Q(livello=Livello.BRANCA, branca__in=branche)
        )
        .exclude(pk__in=non_viene.values("evento_id"))
    )
    return trovati | set(delle_unita.values_list("pk", flat=True))


LC = {TipoUnita.BRANCO, TipoUnita.CERCHIO, TipoUnita.BRANCO_CERCHIO}


def controlla_cerchia(cerchia: str, unita: list[Unita]) -> None:
    if cerchia in CERCHIE_DI_REPARTO and any(u.tipo != TipoUnita.REPARTO for u in unita):
        raise ValidationError("Consiglio Capi, Con.Ca.Vi. e Alta Squadriglia sono di reparto.")
    if cerchia == Cerchia.CONSIGLIO_ANZIANI and any(u.tipo not in LC for u in unita):
        raise ValidationError("Il Consiglio degli Anziani è di un branco o di un cerchio.")
    if cerchia == Cerchia.STAFF and any(u.tipo == TipoUnita.COMUNITA_CAPI for u in unita):
        raise ValidationError("La Co.Ca. si riunisce come Co.Ca., non come staff.")


def puo_essere_online(cerchia: str, unita: list[Unita]) -> bool:
    """The Co.Ca., the staffs, the parents (DEC-402) and people chosen (DEC-430); never the assembly, whose AGESCI
    templates want a place."""
    if cerchia in (Cerchia.STAFF, Cerchia.GENITORI, Cerchia.SCELTI):
        return True
    return (
        cerchia == Cerchia.TUTTI
        and bool(unita)
        and all(u.tipo == TipoUnita.COMUNITA_CAPI for u in unita)
    )


def controlla_modalita(modalita: str, cerchia: str, unita: list[Unita]) -> None:
    if modalita != Modalita.PRESENZA and not puo_essere_online(cerchia, unita):
        raise ValidationError(
            "Online o mista può essere solo una riunione della Co.Ca., di staff, dei genitori "
            "o con partecipanti selezionati."
        )


def annulla(evento: Evento, motivo: str) -> None:
    if evento.annullato_il:
        raise ValidationError("L'evento è già annullato.")
    controlla_anno_aperto(evento.inizio)
    if not motivo.strip():
        raise ValidationError("Indica il motivo.")
    evento.annullato_il = timezone.now()
    evento.motivo_annullamento = motivo.strip()
    evento.save()


def cosa_si_perde(evento: Evento) -> list[str]:
    """What deleting a meeting takes away with it, for the confirmation (DEC-413)."""
    from apps.verbali.models import Verbale, VerbaleCollegato

    perdite = []
    presenze = evento.presenze.count()
    if presenze:
        perdite.append(f"le presenze segnate ({presenze})")
    verbale = Verbale.objects.filter(evento=evento).first()
    if verbale is not None and (verbale.testo.strip() or verbale.definitivo):
        perdite.append("il verbale" + (" definitivo" if verbale.definitivo else ""))
    if VerbaleCollegato.objects.filter(evento=evento).exists():
        perdite.append("i verbali collegati")
    if verbale is not None and verbale.allegati.exists():
        perdite.append(f"gli allegati del verbale ({verbale.allegati.count()})")
    if evento.ordine_del_giorno.strip():
        perdite.append("l'ordine del giorno")
    return perdite


def ha_dati(evento: Evento) -> bool:
    """Attendance or minutes: deleted only by a capogruppo (DEC-413)."""
    from apps.verbali.models import Verbale, VerbaleCollegato

    return (
        evento.presenze.exists()
        or Verbale.objects.filter(evento=evento).exists()
        or VerbaleCollegato.objects.filter(evento=evento).exists()
    )


@transaction.atomic
def elimina_riunione(evento: Evento, avvisa: bool) -> None:
    """For good, with what hangs on it (DEC-413); the audit log keeps the trace. The files
    of the minutes leave the Drive after the commit, so a failure keeps them."""
    from apps.archivio import drive
    from apps.cassa.models import Movimento
    from apps.verbali.models import Verbale, VerbaleCollegato

    from . import avvisi

    if evento.tipo != TipoEvento.RIUNIONE:
        raise ValidationError("Si eliminano solo le riunioni.")
    controlla_anno_aperto(evento.inizio)
    if Movimento.objects.filter(evento=evento).exists():
        raise ValidationError(
            "La riunione ha dei movimenti di cassa, che non si cancellano mai: si può solo "
            "annullare."
        )
    if avvisa:
        avvisi.eliminata(evento)
    da_togliere = []
    for verbale in Verbale.objects.filter(evento=evento):
        for allegato in verbale.allegati.all():
            if allegato.drive_id:
                da_togliere.append(allegato.drive_id)
            if allegato.file:
                allegato.file.delete(save=False)
        verbale.delete()
    for collegato in VerbaleCollegato.objects.filter(evento=evento):
        collegato.delete()
    evento.delete()

    def dal_drive():
        for file_id in da_togliere:
            try:
                drive.cancella(file_id)
            except drive.ErroreDrive:
                logger.warning("Allegato di un verbale rimasto sul Drive: %s", file_id)

    transaction.on_commit(dal_drive)


# --- Recurring meetings (DEC-78) -------------------------------------------------------------


def titolo_riunione_genitori(unita: list[Unita]) -> str:
    if not unita:
        return "Riunione dei genitori"
    nomi = " e ".join(str(u) for u in unita)  # type, name and code (DEC-128)
    return f"Riunione dei genitori di {nomi}"


def titolo_riunione_staff(unita: list[Unita]) -> str:
    nomi = " e ".join(str(u) for u in unita)
    return f"Riunione di staff di {nomi}" if len(unita) == 1 else f"Riunione degli staff di {nomi}"


def titolo_riunione(serie: RiunioneRicorrente, unita: list[Unita] | None = None) -> str:
    if serie.titolo:
        return serie.titolo
    if serie.cerchia == Cerchia.STAFF:
        if unita is None:
            unita = unita_della_serie(serie) if serie.pk else [serie.unita]
        return titolo_riunione_staff(unita)
    if serie.squadriglia_id:
        return f"Riunione di squadriglia {serie.squadriglia.nome}"
    if serie.cerchia == Cerchia.ALTA_SQUADRIGLIA and serie.unita_id:
        # With its name (DEC-440).
        alta = alta_aperta(serie.unita)
        if alta is not None:
            return str(alta)
    if serie.cerchia == Cerchia.GRUPPO:
        return "Riunione di gruppo"
    if serie.cerchia != Cerchia.TUTTI:
        return serie.get_cerchia_display()
    return f"Riunione di {serie.unita}"


def livello_riunione(cerchia: str, squadriglia_id: int | None = None) -> str:
    """A group meeting is of the whole group (DEC-522), a patrol's of the patrol."""
    if cerchia == Cerchia.GRUPPO:
        return Livello.GRUPPO
    return Livello.SQUADRIGLIA if squadriglia_id else Livello.UNITA


def unita_della_serie(serie: RiunioneRicorrente) -> list[Unita]:
    if serie.unita_id is None:
        return []
    return [serie.unita, *serie.unita_insieme.exclude(pk=serie.unita_id)]


@transaction.atomic
def genera_riunioni(riunione: RiunioneRicorrente, utente, persone=()) -> list[Evento]:
    """One meeting per date, from `dal` to `al`, on the chosen weekday. Run again after a
    change: dates already there are kept (with their attendance). The dates of a closed year
    are left out; an error only when no other is left."""
    giorno = riunione.dal + timedelta(days=(riunione.giorno_settimana - riunione.dal.weekday()) % 7)
    esistenti = {giorno_evento(e) for e in riunione.eventi.all()}
    nuovi, chiusi = [], []
    zona = timezone.get_current_timezone()
    unita = unita_della_serie(riunione)
    while giorno <= riunione.al:
        if giorno not in esistenti and anno_chiuso(giorno):
            chiusi.append(giorno)
        elif giorno not in esistenti:
            evento = Evento(
                titolo=titolo_riunione(riunione),
                tipo=TipoEvento.RIUNIONE,
                livello=livello_riunione(riunione.cerchia, riunione.squadriglia_id),
                squadriglia=riunione.squadriglia,
                cerchia=riunione.cerchia,
                inizio=datetime.combine(giorno, riunione.ora_inizio, zona),
                fine=datetime.combine(giorno, riunione.ora_fine, zona),
                luogo=riunione.localita.nome_visibile if riunione.localita_id else riunione.luogo,
                localita=riunione.localita,
                riunione=riunione,
                anticamera=riunione.anticamera,
                modalita=riunione.modalita,
                link=riunione.link,
            )
            nuovi.append(crea(evento, [] if riunione.squadriglia_id else unita, utente, persone))
        giorno += timedelta(days=7)
    if chiusi and not nuovi and not esistenti:
        controlla_anno_aperto(*chiusi)
    return nuovi


def cambia_serie(
    serie: RiunioneRicorrente,
    *,
    uniforme: bool,
    localita,
    modalita: str = Modalita.PRESENZA,
    link: str = "",
    anticamera: bool | None = None,
) -> None:
    """The uniform follows by itself on the meetings that did not choose their own; the
    place, and how and where online (DEC-402), change on the future meetings that still had
    the series' ones."""
    prima = serie.localita_id
    prima_online = (serie.modalita, serie.link)
    serie.uniforme = uniforme
    serie.localita = None if modalita == Modalita.ONLINE else localita
    serie.modalita = modalita
    serie.link = link.strip() if modalita != Modalita.PRESENZA else ""
    serie.full_clean()
    serie.save()
    future = serie.eventi.filter(inizio__gte=timezone.now(), annullato_il__isnull=True)
    if prima != serie.localita_id:
        nuova = serie.localita
        future.filter(localita_id=prima).update(
            localita=nuova, luogo=nuova.nome_visibile if nuova else serie.luogo
        )
    if prima_online != (serie.modalita, serie.link):
        future.filter(modalita=prima_online[0], link=prima_online[1]).update(
            modalita=serie.modalita, link=serie.link
        )
    # The antechamber (DEC-439): on the meetings to come that still had the series' choice.
    alta = serie.cerchia == Cerchia.ALTA_SQUADRIGLIA
    if alta and anticamera is not None and anticamera != serie.anticamera:
        prima_anticamera = serie.anticamera
        serie.anticamera = anticamera
        serie.save(update_fields=["anticamera", "aggiornato_il"])
        future.filter(anticamera=prima_anticamera).update(anticamera=anticamera)
        from .allineamento import programma

        # Who is no longer invited goes, as when leaving the unit (DEC-414).
        programma(*[u.pk for u in unita_della_serie(serie)])


# --- Participants ------------------------------------------------------------------------------


@transaction.atomic
def non_partecipa(partecipazione: Partecipazione, utente, si: bool = True) -> None:
    """The family says the member will not take part (or will, after all)."""
    if partecipazione.stato == StatoPartecipazione.NON_INVITATO:
        raise ValidationError("Il socio non è invitato a questo evento.")
    controlla_anno_aperto(partecipazione.evento.inizio)
    partecipazione.stato = StatoPartecipazione.NON_PARTECIPA if si else StatoPartecipazione.INVITATO
    partecipazione.cambiato_da = utente
    partecipazione.save()
    if partecipazione.evento.livello == Livello.ESTERNO:
        from apps.buonacaccia.servizi import segui_partecipazione

        segui_partecipazione(partecipazione, utente)
    _allinea_quote(partecipazione.evento)


def non_invitare(partecipazione: Partecipazione, utente, motivo: str) -> None:
    """The staff (the Co.Ca. for a group event) decides not to invite: the reason is
    shown to the family."""
    if not motivo.strip():
        raise ValidationError("Indica il motivo: la famiglia lo leggerà.")
    controlla_anno_aperto(partecipazione.evento.inizio)
    partecipazione.stato = StatoPartecipazione.NON_INVITATO
    partecipazione.motivo = motivo.strip()
    partecipazione.cambiato_da = utente
    partecipazione.save()
    _allinea_quote(partecipazione.evento)


def reinvita(partecipazione: Partecipazione, utente) -> None:
    controlla_anno_aperto(partecipazione.evento.inizio)
    partecipazione.stato = StatoPartecipazione.INVITATO
    partecipazione.motivo = ""
    partecipazione.cambiato_da = utente
    partecipazione.save()
    _allinea_quote(partecipazione.evento)


# --- Attendance (DEC-78) ----------------------------------------------------------------------


def segna_presenze(evento: Evento, segni: dict[int, StatoPresenza | None], utente) -> int:
    """Upsert one record per member; only people involved in the event, and the capi of the
    Co.Ca., who are marked as the staff present (DEC-452). No state takes the mark away
    (a capo added by mistake)."""
    from apps.quote.servizi import capi_dell_evento

    if evento.annullato_il:
        raise ValidationError("L'evento è annullato.")
    controlla_anno_aperto(evento.inizio)  # DEC-45
    partecipanti = set(evento.partecipazioni.values_list("persona_id", flat=True))
    capi = capi_dell_evento(evento) if con_staff(evento) else set()
    estranei = set(segni) - partecipanti - capi
    if estranei:
        raise ValidationError("Alcune persone non sono tra i partecipanti dell'evento.")
    for persona_id, stato in segni.items():
        if stato is None:
            Presenza.objects.filter(evento=evento, persona_id=persona_id).delete()
            continue
        Presenza.objects.update_or_create(
            evento=evento,
            persona_id=persona_id,
            defaults={"stato": stato, "registrata_da": utente},
        )
    if set(segni) & (capi - partecipanti):
        _allinea_quote(evento)  # the capi's fee follows who was there (DEC-452)
    return len(segni)


@transaction.atomic
def riassumi_presenze(oggi: date | None = None) -> int:
    """Keep the detail for two associative years, then only the yearly totals per
    member (DEC-78, DEC-38). Returns how many records were summarised."""
    oggi = oggi or date.today()
    limite = AnnoAssociativo.da_data(oggi)
    for _ in range(ANNI_DETTAGLIO):
        limite = limite.precedente()
    vecchie = Presenza.objects.filter(evento__inizio__date__lte=limite.fine)
    totali = vecchie.values(
        "persona_id", "stato", "evento__inizio__year", "evento__inizio__month"
    ).annotate(n=Count("id"))
    conteggi: dict[tuple, dict[str, int]] = {}
    for riga in totali:
        anno = riga["evento__inizio__year"] + (1 if riga["evento__inizio__month"] >= 10 else 0)
        chiave = (riga["persona_id"], anno)
        conto = conteggi.setdefault(chiave, {"presenti": 0, "assenti": 0, "giustificati": 0})
        campo = {
            StatoPresenza.PRESENTE: "presenti",
            StatoPresenza.ASSENTE: "assenti",
            StatoPresenza.GIUSTIFICATO: "giustificati",
        }[riga["stato"]]
        conto[campo] += riga["n"]
    for (persona_id, anno), conto in conteggi.items():
        annue, _ = PresenzeAnnue.objects.get_or_create(persona_id=persona_id, anno=anno)
        for campo, valore in conto.items():
            setattr(annue, campo, getattr(annue, campo) + valore)
        annue.save()
    quante = vecchie.count()
    vecchie.delete()
    return quante


# --- Patrol delegate and Alta Squadriglia ------------------------------------------------


def delegato(squadriglia) -> DelegaSquadriglia | None:
    return DelegaSquadriglia.objects.filter(
        squadriglia=squadriglia, revocata_il__isnull=True
    ).first()


@transaction.atomic
def delega(squadriglia, persona: Persona, utente) -> DelegaSquadriglia:
    """The delegate must be a member of the patrol; a new one replaces the old one."""
    oggi = date.today()
    membro = (
        AppartenenzaSquadriglia.objects.filter(
            squadriglia=squadriglia, persona=persona, data_inizio__lte=oggi
        )
        .filter(Q(data_fine__isnull=True) | Q(data_fine__gt=oggi))
        .exists()
    )
    if not membro:
        raise ValidationError("Il delegato deve essere un membro della squadriglia.")
    revoca(squadriglia)
    return DelegaSquadriglia.objects.create(
        squadriglia=squadriglia, persona=persona, data_da=utente
    )


def revoca(squadriglia) -> None:
    DelegaSquadriglia.objects.filter(squadriglia=squadriglia, revocata_il__isnull=True).update(
        revocata_il=timezone.now()
    )


# --- The Alta Squadriglia and its antechamber (DEC-439) ------------------------------------


def ragazzi_per_alta(reparto: Unita) -> QuerySet[Persona]:
    """Who may be in this Alta Squadriglia: the ragazzi/e of the reparto and of the one linked
    to it, today."""
    reparti = [reparto.pk] + ([reparto.collegata_a_id] if reparto.collegata_a_id else [])
    attive = Appartenenza.objects.attive().filter(
        unita_id__in=reparti, ruolo=RuoloAppartenenza.RAGAZZO
    )
    return Persona.objects.filter(pk__in=attive.values("persona_id"))


def _reparto_della_persona(reparto: Unita, persona: Persona) -> Unita:
    """The reparto of the pair the person belongs to: the period is recorded there."""
    if reparto.collegata_a_id and (
        Appartenenza.objects.attive()
        .filter(persona=persona, unita_id=reparto.collegata_a_id, ruolo=RuoloAppartenenza.RAGAZZO)
        .exists()
    ):
        return reparto.collegata_a
    return reparto


def _aperto(persona: Persona) -> MembroAltaSquadriglia | None:
    return MembroAltaSquadriglia.objects.filter(persona=persona, data_fine__isnull=True).first()


def alta_aperta(reparto: Unita) -> AltaSquadriglia | None:
    """The Alta Squadriglia open now for this reparto, shared with the linked one (DEC-440)."""
    return AltaSquadriglia.objects.aperte_di(reparto).select_related("reparto").first()


def _alta_o_errore(reparto: Unita) -> AltaSquadriglia:
    alta = alta_aperta(reparto)
    if alta is None:
        raise ValidationError("Il reparto non ha un'Alta Squadriglia: creala prima.")
    return alta


def _controlla(reparto: Unita, persone: list[Persona]) -> None:
    possibili = set(ragazzi_per_alta(reparto).values_list("pk", flat=True))
    if any(p.pk not in possibili for p in persone):
        raise ValidationError("L'Alta Squadriglia si sceglie tra i ragazzi/e del reparto.")
    stessa = {reparto.pk, reparto.collegata_a_id}
    for persona in persone:
        aperto = _aperto(persona)
        if aperto is not None and aperto.reparto_id not in stessa:
            raise ValidationError(f"{persona} è nell'Alta Squadriglia di un altro reparto.")


def _nome(nome: str) -> str:
    nome = " ".join(nome.split())
    if not nome:
        raise ValidationError("Scrivi il nome dell'Alta Squadriglia.")
    if len(nome) > AltaSquadriglia._meta.get_field("nome").max_length:
        raise ValidationError("Il nome va scritto in breve: al massimo 120 caratteri.")
    return nome


@transaction.atomic
def crea_alta(reparto: Unita, nome: str, copia: list[int] = ()) -> AltaSquadriglia:
    """A new Alta Squadriglia, empty, when none is open (DEC-440); `copia`: entries of the book
    of the one closed last, copied into it (text, conditions, attachments; no register)."""
    if alta_aperta(reparto) is not None:
        raise ValidationError("Il reparto ha già un'Alta Squadriglia: chiudila prima.")
    precedente = AltaSquadriglia.objects.di(reparto).filter(chiusa_il__isnull=False).first()
    alta = AltaSquadriglia.objects.create(reparto=reparto, nome=_nome(nome))
    if copia:
        from apps.cerimonie.servizi import copia_voci

        if precedente is None:
            raise ValidationError("Non c'è un'Alta Squadriglia da cui copiare.")
        copia_voci(precedente, alta, copia)
    return alta


def rinomina_alta(alta: AltaSquadriglia, nome: str) -> AltaSquadriglia:
    alta.nome = _nome(nome)
    alta.save(update_fields=["nome", "aggiornato_il"])
    return alta


@transaction.atomic
def chiudi_alta(alta: AltaSquadriglia, giorno: date | None = None) -> None:
    """Closed for good (DEC-440): who is in leaves with their period, which stays in its
    history; the antechamber empties."""
    giorno = giorno or date.today()
    for membro in alta.membri.filter(data_fine__isnull=True):
        togli_dall_alta(membro, giorno)
    alta.chiusa_il = giorno
    alta.save(update_fields=["chiusa_il", "aggiornato_il"])


@transaction.atomic
def metti_in_anticamera(reparto: Unita, persone: list[Persona]) -> None:
    """About to enter (DEC-439); who is already in, or in the antechamber, stays as is."""
    alta = _alta_o_errore(reparto)
    _controlla(reparto, persone)
    for persona in persone:
        if _aperto(persona) is None:
            MembroAltaSquadriglia.objects.create(
                alta=alta,
                reparto=_reparto_della_persona(reparto, persona),
                persona=persona,
                in_anticamera_dal=date.today(),
            )


@transaction.atomic
def fai_entrare(reparto: Unita, persone: list[Persona], giorno: date) -> None:
    """In from that day, from the antechamber or directly, also a day of past years (DEC-439);
    who is already in gets the new day."""
    if giorno > date.today():
        raise ValidationError("Il giorno non può essere nel futuro.")
    alta = _alta_o_errore(reparto)
    _controlla(reparto, persone)
    for persona in persone:
        aperto = _aperto(persona)
        if aperto is None:
            aperto = MembroAltaSquadriglia(
                alta=alta, reparto=_reparto_della_persona(reparto, persona), persona=persona
            )
        aperto.data_inizio = giorno
        aperto.save()


@transaction.atomic
def rimetti_in_anticamera(membro: MembroAltaSquadriglia) -> None:
    """Back to the antechamber: the day of entry goes (DEC-439)."""
    membro.data_inizio = None
    membro.in_anticamera_dal = date.today()
    membro.save()


@transaction.atomic
def togli_dall_alta(membro: MembroAltaSquadriglia, giorno: date | None = None) -> None:
    """Out of the antechamber, or out of the Alta Squadriglia from that day: the period stays,
    closed, for the history (DEC-439); one that began that day never took effect."""
    giorno = giorno or date.today()
    if membro.data_inizio is None or membro.data_inizio >= giorno:
        membro.delete()
    else:
        membro.data_fine = giorno
        membro.save()


# --- Budget and accounts of an event (DEC-90, DEC-91) -----------------------------------------


def numero_partecipanti(evento: Evento) -> int:
    """Who is invited, and who is not in the registry and paid after the event (DEC-461).
    Of an event of people chosen, the capi chosen are its staff, not participants (DEC-531)."""
    invitati = evento.partecipazioni.filter(stato=StatoPartecipazione.INVITATO)
    if evento.di_scelti:
        invitati = invitati.exclude(persona_id__in=capi_scelti(evento))
    return invitati.count() + evento.quote_esterne.filter(annullato_il__isnull=True).count()


def capi_scelti(evento: Evento) -> set[int]:
    """The capi invited to an event of people chosen: its only staff (DEC-531)."""
    from apps.quote.servizi import capi_dell_evento

    invitati = set(
        evento.partecipazioni.filter(stato=StatoPartecipazione.INVITATO).values_list(
            "persona_id", flat=True
        )
    )
    return invitati & capi_dell_evento(evento)


def staff_al_campo(evento: Evento) -> int:
    """All the staff of the units involved (DEC-156); of an event of people chosen only the
    capi chosen (DEC-531)."""
    if evento.di_scelti:
        return len(capi_scelti(evento))
    giorno = giorno_evento(evento)
    return (
        Incarico.objects.attivi(giorno)
        .filter(
            ruolo__in={RuoloIncarico.STAFF, RuoloIncarico.CAPO_UNITA},
            unita__in=unita_coinvolte(evento),
        )
        .values("persona_id")
        .distinct()
        .count()
    )


def con_staff(evento: Evento) -> bool:
    """The staff present and the participants' table are for events only: not meetings
    (DEC-310), not BuonaCaccia (DEC-452)."""
    return evento.livello != Livello.ESTERNO and evento.tipo != TipoEvento.RIUNIONE


def staff_proposto(evento: Evento) -> set[int]:
    """The capi proposed as the event's staff when attendance is marked (DEC-452): the capi
    unità and staff of the units involved, as in the budget (DEC-156). An event of people
    chosen has no staff but the capi chosen, who are among its participants (DEC-531)."""
    if not con_staff(evento) or evento.di_scelti:
        return set()
    return set(
        Incarico.objects.attivi(giorno_evento(evento))
        .filter(
            ruolo__in={RuoloIncarico.STAFF, RuoloIncarico.CAPO_UNITA},
            unita__in=unita_coinvolte(evento),
        )
        .values_list("persona_id", flat=True)
    )


def staff_segnato(evento: Evento) -> dict[int, str]:
    """The capi who are not participants and have a mark: the staff as marked (DEC-452)."""
    from apps.quote.servizi import capi_dell_evento

    partecipanti = evento.partecipazioni.values("persona_id")
    return dict(
        evento.presenze.filter(persona_id__in=capi_dell_evento(evento))
        .exclude(persona_id__in=partecipanti)
        .values_list("persona_id", "stato")
    )


def staff_presente(evento: Evento) -> set[int] | None:
    """The staff present, once marked; None before (DEC-452)."""
    segnati = staff_segnato(evento)
    if not segnati:
        return None
    return {p for p, stato in segnati.items() if stato == StatoPresenza.PRESENTE}


# --- The capi who go to a camp or an outing (DEC-593) --------------------------------------------


def capi_coinvolti(evento: Evento) -> set[int]:
    """The capi expected: invited, of the staff proposed or added to it; not who does not take
    part or was marked absent."""
    from apps.quote.servizi import capi_dell_evento

    capi = capi_dell_evento(evento)
    stati = dict(evento.partecipazioni.values_list("persona_id", "stato"))
    segnati = dict(evento.presenze.values_list("persona_id", "stato"))
    fuori = {p for p, s in stati.items() if s != StatoPartecipazione.INVITATO}
    fuori |= {p for p, s in segnati.items() if s != StatoPresenza.PRESENTE}
    return ((set(stati) | staff_proposto(evento) | set(segnati)) & capi) - fuori


def capi_confermati(evento: Evento) -> set[int]:
    """Who confirmed and is still expected."""
    confermati = set(evento.conferme_capi.values_list("persona_id", flat=True))
    return confermati & capi_coinvolti(evento) if confermati else set()


def conferma_capo(evento: Evento, persona: Persona, utente, conferma: bool = True) -> None:
    """Who may: `policy.puo_confermare_capo`, asked by the caller."""
    if conferma:
        ConfermaCapo.objects.get_or_create(
            evento=evento, persona=persona, defaults={"confermata_da": utente}
        )
        return
    for riga in ConfermaCapo.objects.filter(evento=evento, persona=persona):
        riga.delete()


def fissa_budget(
    evento: Evento, quota=None, contributo=None, totale=None, quota_staff=None
) -> None:
    """Two of the three, the third is computed (DEC-91); the staff's contribution per
    head apart, zero when not given."""
    controlla_anno_aperto(evento.inizio)
    from decimal import Decimal

    dati = [v for v in (quota, contributo, totale) if v is not None]
    if len(dati) != 2:
        raise ValidationError("Indica due valori su tre: il terzo lo calcola l'app.")
    quota_staff = quota_staff if quota_staff is not None else Decimal("0")
    if any(v < 0 for v in [*dati, quota_staff]):
        raise ValidationError("I valori del budget non possono essere negativi.")
    evento.budget_quota, evento.budget_contributo, evento.budget_totale = quota, contributo, totale
    evento.budget_quota_staff = quota_staff
    evento.save(
        update_fields=[
            "budget_quota",
            "budget_contributo",
            "budget_totale",
            "budget_quota_staff",
            "aggiornato_il",
        ]
    )


def budget(evento: Evento) -> dict | None:
    """totale = quota × participants + quota_staff × staff + contributo, the missing one
    computed on today's numbers. The staff's contribution counts in the budget only
    (DEC-156)."""
    from decimal import ROUND_HALF_UP, Decimal

    quota, contributo, totale = evento.budget_quota, evento.budget_contributo, evento.budget_totale
    if [quota, contributo, totale].count(None) != 1:
        return None
    n = numero_partecipanti(evento)
    # The staff present once marked, before that the staff of the units (DEC-452).
    presente = staff_presente(evento)
    staff = len(presente) if presente is not None else staff_al_campo(evento)
    dello_staff = evento.budget_quota_staff * staff
    if totale is None:
        totale = quota * n + dello_staff + contributo
        calcolato = "totale"
    elif contributo is None:
        contributo = totale - quota * n - dello_staff
        calcolato = "contributo"
    else:
        resta = totale - contributo - dello_staff
        quota = (resta / n).quantize(Decimal("0.01"), ROUND_HALF_UP) if n else None
        calcolato = "quota"
    return {
        "partecipanti": n,
        "staff": staff,
        "quota_staff": evento.budget_quota_staff,
        "quota": quota,
        "contributo": contributo,
        "totale": totale,
        "calcolato": calcolato,
    }


def rendiconto(evento: Evento) -> dict:
    """What came in and went out for the event (its movements in the cash book,
    reversals included), and its fees: due, collected, covered by the group's cash
    (DEC-82: in a camp's budget the agevolazioni are a contribution from the cash)."""
    from decimal import Decimal

    from apps.cassa.models import TipoMovimento
    from apps.quote.models import Quota

    zero = Decimal("0")
    movimenti = evento.movimenti.all()
    entrate = sum(
        movimenti.filter(tipo=TipoMovimento.ENTRATA).values_list("importo", flat=True), zero
    )
    uscite = sum(
        movimenti.filter(tipo=TipoMovimento.USCITA).values_list("importo", flat=True), zero
    )
    quote = (
        Quota.objects.valide().filter(tipo__evento=evento).select_related("agevolazione", "tipo")
    )
    # Fees of people not in the registry: paid in full (DEC-461).
    esterne = list(
        evento.quote_esterne.filter(annullato_il__isnull=True).values_list("importo", flat=True)
    )
    return {
        "entrate": entrate,
        "uscite": uscite,
        "saldo": entrate - uscite,
        "quote_dovute": sum((q.dovuto for q in quote), zero) + sum(esterne, zero),
        "quote_incassate": sum((q.pagato for q in quote), zero) + sum(esterne, zero),
        "agevolazioni": sum((q.agevolata for q in quote), zero),
        "esterni": len(esterne),
    }


# --- The participants' table (DEC-452) ---------------------------------------------------------


def _unita_di(persone: set[int], capi: set[int], evento: Evento) -> dict[int, str]:
    """The unit next to each name: a ragazzo's, a capo's unit of service, those of the event
    first."""
    giorno = giorno_evento(evento)
    coinvolte = set(unita_coinvolte(evento).values_list("pk", flat=True))
    scelte: dict[int, tuple[bool, str]] = {}

    def proponi(persona_id: int, unita: Unita) -> None:
        candidata = (unita.pk in coinvolte, str(unita))
        if persona_id not in scelte or candidata[0] and not scelte[persona_id][0]:
            scelte[persona_id] = candidata

    for a in (
        Appartenenza.objects.attive(giorno)
        .filter(persona_id__in=persone - capi, ruolo=RuoloAppartenenza.RAGAZZO)
        .select_related("unita")
    ):
        proponi(a.persona_id, a.unita)
    for i in (
        Incarico.objects.attivi(giorno)
        .filter(
            persona_id__in=persone & capi,
            ruolo__in={RuoloIncarico.STAFF, RuoloIncarico.CAPO_UNITA},
            unita__isnull=False,
        )
        .select_related("unita")
    ):
        proponi(i.persona_id, i.unita)
    return {p: testo for p, (_, testo) in scelte.items()}


def tabella_partecipanti(evento: Evento) -> dict:
    """Who takes part, soci and capi of the staff, with their fee (DEC-452). Before attendance
    is marked: the invited who did not say no and the staff proposed, as a forecast; after,
    who is marked present."""
    from decimal import Decimal

    from apps.quote.models import Quota
    from apps.quote.servizi import capi_dell_evento

    capi = capi_dell_evento(evento)
    previsione = not evento.presenze.exists()
    if previsione:
        persone = set(
            evento.partecipazioni.filter(stato=StatoPartecipazione.INVITATO).values_list(
                "persona_id", flat=True
            )
        ) | (staff_proposto(evento) & capi)
    else:
        persone = set(
            evento.presenze.filter(stato=StatoPresenza.PRESENTE).values_list(
                "persona_id", flat=True
            )
        )
    tipo = getattr(evento, "quota", None)
    con_quota = tipo is not None and not tipo.provvisoria
    dovuto: dict[int, Decimal] = {}
    residuo: dict[int, Decimal] = {}
    if con_quota:
        for q in Quota.objects.valide().filter(tipo=tipo, persona_id__in=persone):
            dovuto[q.persona_id] = dovuto.get(q.persona_id, Decimal("0")) + q.dovuto
            residuo[q.persona_id] = residuo.get(q.persona_id, Decimal("0")) + q.residuo

    def quota(persona_id: int) -> str | None:
        if not con_quota:
            return None
        if not dovuto.get(persona_id):
            return "NON_PAGA"
        return "DA_PAGARE" if residuo[persona_id] > 0 else "PAGATA"

    unita = _unita_di(persone, capi, evento)
    righe = [
        {
            "persona_id": p.pk,
            "cognome": p.cognome,
            "nome": p.nome,
            "unita": unita.get(p.pk),
            "capo": p.pk in capi,
            "quota": quota(p.pk),
        }
        for p in Persona.objects.filter(pk__in=persone).order_by("cognome", "nome")
    ]
    righe.sort(key=lambda r: r["capo"])  # the soci first, the staff after
    pagano = sum(1 for r in righe if r["quota"] in ("PAGATA", "DA_PAGARE"))
    return {
        "previsione": previsione,
        "con_quota": con_quota,
        "righe": righe,
        "soci": sum(1 for r in righe if not r["capo"]),
        "capi": sum(1 for r in righe if r["capo"]),
        "pagano": pagano if con_quota else None,
        "non_pagano": len(righe) - pagano if con_quota else None,
    }
