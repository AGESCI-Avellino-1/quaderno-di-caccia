"""Who is to be registered on BuonaCaccia (DEC-565): the capi prepare the names before the
registrations open, then record how it went. The app never talks to BuonaCaccia.

A minor admitted or on the waiting list becomes an `IscrizioneBuonaCaccia`, which from then on
tells how things are; for an adult the outcome stays here, and only who is admitted takes part.
"""

from collections import defaultdict
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.anagrafica.servizi import e_codice_provvisorio, unita_delle_persone
from apps.eventi.models import Evento, Livello, Partecipazione, StatoPartecipazione
from apps.organizzazione.models import Incarico, RuoloIncarico

from . import archivio, servizi
from .models import (
    ATTIVE,
    ESITI_APERTI,
    DaIscrivere,
    EsitoIscrizione,
    IscrizioneBuonaCaccia,
    QuotaFormazione,
)


def nome(persona: Persona) -> str:
    return f"{persona.cognome} {persona.nome}"


# --- Capi and capi unità ---------------------------------------------------------------------


def capi_del_gruppo():
    return Persona.objects.filter(
        pk__in=Appartenenza.objects.attive()
        .filter(ruolo=RuoloAppartenenza.CAPO)
        .values("persona_id")
    )


def capi_tra(persone) -> set[int]:
    return set(
        capi_del_gruppo().filter(pk__in=[p.pk for p in persone]).values_list("pk", flat=True)
    )


def capi_unita(persone) -> dict[int, list[Persona]]:
    """The capi unità in office of each one's own unit: neither its staff nor the capi of the
    unit linked to it, so not `policy._unita_servite`."""
    unita_di = defaultdict(set)
    for a in Appartenenza.objects.attive().filter(
        persona_id__in=[p.pk for p in persone], ruolo=RuoloAppartenenza.RAGAZZO
    ):
        unita_di[a.persona_id].add(a.unita_id)
    tutte = set().union(*unita_di.values()) if unita_di else set()
    per_unita = defaultdict(list)
    for i in (
        Incarico.objects.attivi()
        .filter(ruolo=RuoloIncarico.CAPO_UNITA, unita_id__in=tutte)
        .select_related("persona")
        .order_by("persona__cognome", "persona__nome")
    ):
        per_unita[i.unita_id].append(i.persona)
    return {
        pk: list({c.pk: c for u in sorted(unita) for c in per_unita[u]}.values())
        for pk, unita in unita_di.items()
    }


# --- Who may be added ------------------------------------------------------------------------


def _in_corso(evento: Evento) -> None:
    if evento.annullato_il:
        raise ValidationError("L'evento è annullato.")
    if evento.fine < timezone.now():
        raise ValidationError("L'evento è finito.")


def _con_iscrizione(evento: Evento) -> set[int]:
    return set(
        IscrizioneBuonaCaccia.objects.filter(partecipazione__evento=evento).values_list(
            "partecipazione__persona_id", flat=True
        )
    )


def _superata(voce: DaIscrivere, con_iscrizione: set[int]) -> bool:
    """The minor's registration tells how things are, not the entry it was born from."""
    return voce.esito in ATTIVE and voce.persona_id in con_iscrizione


def _impegnate(evento: Evento) -> dict[int, DaIscrivere]:
    """The entries still open, or on the waiting list."""
    con_iscrizione = _con_iscrizione(evento)
    return {
        v.persona_id: v
        for v in evento.da_iscrivere.filter(esito__in=(*ESITI_APERTI, EsitoIscrizione.IN_ATTESA))
        if not _superata(v, con_iscrizione)
    }


def candidati(evento: Evento) -> list[Persona]:
    impegnate = _impegnate(evento)
    return [p for p in servizi.possono_iscriversi(evento) if p.pk not in impegnate]


def candidati_con_capi(evento: Evento) -> list[dict]:
    try:
        _in_corso(evento)
    except ValidationError:
        return []
    persone = candidati(evento)
    unita, capi, possibili = unita_delle_persone(persone), capi_tra(persone), capi_unita(persone)
    return [
        {
            "id": p.pk,
            "nome": p.nome,
            "cognome": p.cognome,
            "unita": unita.get(p.pk, ""),
            "e_capo": p.pk in capi,
            "capi_unita": _scelte(possibili.get(p.pk, [])) if p.pk not in capi else [],
        }
        for p in persone
    ]


def esclusi(evento: Evento) -> list[dict]:
    """Every other member, with why they may not be added (DEC-566): who looks for one of them
    reads the reason, not that nobody has that name."""
    try:
        _in_corso(evento)
    except ValidationError:
        return []
    impegnate = _impegnate(evento)
    ammessi = {p.pk for p in servizi.possono_iscriversi(evento)} - impegnate.keys()
    persone = list(
        servizi.soci_del_gruppo().exclude(pk__in=ammessi).order_by("cognome", "nome", "pk")
    )
    unita = unita_delle_persone(persone)
    return [
        {
            "id": p.pk,
            "nome": p.nome,
            "cognome": p.cognome,
            "unita": unita.get(p.pk, ""),
            "motivo": _motivo_rifiuto(evento, p, impegnate),
        }
        for p in persone
    ]


def _scelte(capi: list[Persona]) -> list[dict]:
    return [{"id": c.pk, "nome": nome(c)} for c in capi]


def _motivo_rifiuto(evento: Evento, persona: Persona, impegnate: dict) -> str:
    if (voce := impegnate.get(persona.pk)) is not None:
        return "è già tra le persone da iscrivere." if voce.aperta else "è in lista d'attesa."
    if motivo := servizi.motivo_esclusione(evento, persona):
        return motivo
    if not servizi.soci_del_gruppo().filter(pk=persona.pk).exists():
        return "non è un socio del gruppo."
    return "è già iscritto a questo evento."


# --- Changing the list -----------------------------------------------------------------------


def _capo_unita_valido(persona: Persona, capo_id: int | None, possibili: list[Persona]) -> Persona:
    if not possibili:
        raise ValidationError(
            f"{nome(persona)}: la sua unità non ha capi unità in carica. Prima va nominato un "
            "capo unità."
        )
    if capo_id is None:
        raise ValidationError(f"{nome(persona)}: scegli il capo unità.")
    scelto = next((c for c in possibili if c.pk == capo_id), None)
    if scelto is None:
        raise ValidationError(
            f"{nome(persona)}: il capo unità va scelto tra quelli in carica della sua unità."
        )
    return scelto


@transaction.atomic
def aggiungi(evento: Evento, scelte: list[tuple[int, int | None]], utente) -> None:
    """People to register, each with their capo unità (none for a capo): all or none. An old
    outcome of who is no longer registered opens again."""
    # Two capi adding the same person at the same moment wait for each other.
    evento = Evento.objects.select_for_update().get(pk=evento.pk)
    _in_corso(evento)
    if not scelte:
        raise ValidationError("Scegli almeno una persona.")
    ids = [persona_id for persona_id, _ in scelte]
    if len(set(ids)) != len(ids):
        raise ValidationError("La stessa persona è scelta due volte.")
    persone = Persona.objects.in_bulk(ids)
    if len(persone) != len(ids):
        raise ValidationError("Persona non trovata.")
    ammesse = {p.pk for p in candidati(evento)}
    impegnate = _impegnate(evento)
    capi, possibili = capi_tra(persone.values()), capi_unita(persone.values())
    vecchie = {v.persona_id: v for v in evento.da_iscrivere.select_for_update()}
    for persona_id, capo_id in scelte:
        persona = persone[persona_id]
        if persona_id not in ammesse:
            raise ValidationError(f"{nome(persona)}: {_motivo_rifiuto(evento, persona, impegnate)}")
        voce = vecchie.get(persona_id) or DaIscrivere(evento=evento, persona=persona)
        voce.capo_unita = (
            None
            if persona_id in capi
            else _capo_unita_valido(persona, capo_id, possibili.get(persona_id, []))
        )
        voce.aggiunta_da = utente
        voce.esito, voce.esito_il, voce.esito_di, voce.nota = "", None, None, ""
        voce.full_clean()
        voce.save()
    archivio.aggiorna(evento)


def _aperta(voce: DaIscrivere) -> DaIscrivere:
    """The entry as it is now, locked, still to be registered."""
    attuale = DaIscrivere.objects.select_for_update().filter(pk=voce.pk).first()
    if attuale is None:
        raise ValidationError("Non è più tra le persone da iscrivere.")
    if not attuale.aperta:
        raise ValidationError("L'esito è già inserito.")
    return attuale


@transaction.atomic
def cambia_capo_unita(voce: DaIscrivere, capo_id: int) -> None:
    voce = _aperta(voce)
    persona = voce.persona
    if capi_tra([persona]):
        raise ValidationError("Per un capo non serve il capo unità.")
    voce.capo_unita = _capo_unita_valido(
        persona, capo_id, capi_unita([persona]).get(persona.pk, [])
    )
    voce.save()


@transaction.atomic
def togli(voce: DaIscrivere) -> None:
    voce = _aperta(voce)
    voce.delete()
    archivio.aggiorna(voce.evento)


@transaction.atomic
def imposta_destinatari(evento: Evento, persone: list[int]) -> None:
    """The capi who get the reminders besides the capi unità and who is to be registered."""
    scelti = list(capi_del_gruppo().filter(pk__in=set(persone)))
    if len(scelti) != len(set(persone)):
        raise ValidationError("Il promemoria si manda solo ai capi del gruppo.")
    servizi.dettagli(evento).destinatari_promemoria.set(scelti)


# --- The outcome -----------------------------------------------------------------------------


@transaction.atomic
def registra_esito(
    voce: DaIscrivere, esito: str, il: date, utente, nota: str = ""
) -> IscrizioneBuonaCaccia | None:
    """How it went on BuonaCaccia. Returns the registration born for a minor, whose family is
    still to be told. A problem needs a note, and the person stays to be registered (DEC-568)."""
    nota = nota.strip() if esito == EsitoIscrizione.PROBLEMI else ""
    if esito == EsitoIscrizione.PROBLEMI and not nota:
        raise ValidationError("Scrivi il problema avuto e cosa state facendo per risolverlo.")
    attuale = DaIscrivere.objects.select_for_update().filter(pk=voce.pk).first()
    if attuale is None:
        raise ValidationError("Non è più tra le persone da iscrivere.")
    voce, evento, persona = attuale, attuale.evento, attuale.persona
    if evento.annullato_il:
        raise ValidationError("L'evento è annullato.")
    if il > servizi.oggi():
        raise ValidationError("La data dell'iscrizione non può essere nel futuro.")
    if _superata(voce, _con_iscrizione(evento)):
        raise ValidationError(
            "L'iscrizione è già registrata: gli aggiornamenti si fanno nella sua scheda."
        )
    # Of age on the day of the registration (DEC-164).
    if persona.e_minorenne(il):
        if esito in ATTIVE:
            return servizi.iscrivi(evento, persona, utente, iscritto_il=il, stato=esito)
    else:
        _partecipa_se_ammesso(evento, persona, esito, utente)
    voce.esito, voce.esito_il, voce.esito_di, voce.nota = esito, il, utente, nota
    voce.full_clean()
    voce.save()
    archivio.aggiorna(evento)
    return None


def _partecipa_se_ammesso(evento: Evento, persona: Persona, esito: str, utente) -> None:
    partecipa = Partecipazione.objects.filter(
        evento=evento, persona=persona, stato=StatoPartecipazione.INVITATO
    )
    if esito == EsitoIscrizione.AMMESSO:
        # Without a fee `segna_partecipazione` takes away the one already there.
        if not partecipa.exists():
            # A cancelled registration of when they were a minor would hide them.
            for vecchia in IscrizioneBuonaCaccia.objects.filter(
                partecipazione__evento=evento, partecipazione__persona=persona
            ):
                servizi.elimina(vecchia)
            servizi.segna_partecipazione(evento, persona, utente)
        return
    if QuotaFormazione.objects.filter(partecipazione__in=partecipa).exists():
        raise ValidationError(
            "C'è una quota di formazione segnata: prima togli la quota, poi cambia l'esito."
        )
    partecipa.delete()


# --- The list, for the pages and the PDF -----------------------------------------------------


def _avvisi_codice(persona: Persona, di_chi: str) -> list[str]:
    if not persona.codice_socio:
        return [f"Manca il codice socio {di_chi}."]
    if e_codice_provvisorio(persona.codice_socio):
        return [f"Il codice socio {di_chi} è provvisorio: BuonaCaccia non lo riconosce."]
    return []


def _avvisi(voce: DaIscrivere, e_capo: bool, possibili: list[Persona]) -> list[str]:
    avvisi = _avvisi_codice(voce.persona, f"di {nome(voce.persona)}")
    if e_capo:
        return avvisi
    capo = voce.capo_unita
    if capo is None:
        avvisi.append(
            "Manca il capo unità: sceglilo."
            if possibili
            else "Manca il capo unità, e la sua unità non ne ha uno in carica."
        )
        return avvisi
    if capo.pk not in {c.pk for c in possibili}:
        avvisi.append(f"{nome(capo)} non è più capo unità della sua unità: scegline un altro.")
    return avvisi + _avvisi_codice(capo, f"del capo unità {nome(capo)}")


def _righe(voci: list[DaIscrivere]) -> dict[int, dict]:
    persone = [v.persona for v in voci]
    unita, capi, possibili = unita_delle_persone(persone), capi_tra(persone), capi_unita(persone)
    righe = {}
    for v in voci:
        e_capo = v.persona_id in capi
        scelte = [] if e_capo else possibili.get(v.persona_id, [])
        capo = None if e_capo else v.capo_unita
        righe[v.pk] = {
            "id": v.pk,
            "persona_id": v.persona_id,
            "persona": nome(v.persona),
            "unita": unita.get(v.persona_id, ""),
            "e_capo": e_capo,
            "minorenne": v.persona.e_minorenne(),
            "codice_socio": v.persona.codice_socio or "",
            "capo_unita_id": capo.pk if capo else None,
            "capo_unita": nome(capo) if capo else "",
            "capo_unita_codice": (capo.codice_socio or "") if capo else "",
            "capi_unita": _scelte(scelte),
            "esito": v.esito,
            "esito_nome": v.get_esito_display() if v.esito else "",
            "esito_il": v.esito_il,
            "nota": v.nota,
            "avvisi": _avvisi(v, e_capo, scelte) if v.aperta else [],
        }
    return righe


def _ordinate(voci):
    return voci.select_related("persona", "capo_unita").order_by(
        "persona__cognome", "persona__nome", "pk"
    )


def voci_evento(evento: Evento) -> list[dict]:
    """For the event's page: who is to be registered and the outcomes no registration tells."""
    con_iscrizione = _con_iscrizione(evento)
    voci = [v for v in _ordinate(evento.da_iscrivere) if not _superata(v, con_iscrizione)]
    return list(_righe(voci).values())


def elenco(evento_id: int | None = None) -> list[dict]:
    """Every event with someone still to register, or only one: by the day the registrations
    open, the ones without it last, then by the first day."""
    voci = DaIscrivere.objects.filter(
        esito__in=ESITI_APERTI,
        evento__livello=Livello.ESTERNO,
        evento__annullato_il__isnull=True,
        evento__fine__gte=timezone.now(),
    )
    if evento_id is not None:
        voci = voci.filter(evento_id=evento_id)
    voci = list(_ordinate(voci).select_related("persona", "capo_unita", "evento"))
    righe = _righe(voci)
    eventi: dict[int, Evento] = {v.evento_id: v.evento for v in voci}
    uscita = []
    for evento in eventi.values():
        d = servizi.dettagli(evento)
        uscita.append(
            {
                "id": evento.pk,
                "titolo": evento.titolo,
                "inizio": evento.inizio,
                "fine": evento.fine,
                "luogo": evento.luogo,
                "tipologia": str(d.tipologia),
                "link": d.link,
                "apertura_iscrizioni": d.apertura_iscrizioni,
                "chiusura_iscrizioni": d.chiusura_iscrizioni,
                "avvisi": [] if d.link else ["Manca il link alla pagina su BuonaCaccia."],
                "persone": [righe[v.pk] for v in voci if v.evento_id == evento.pk],
            }
        )
    return sorted(
        uscita,
        key=lambda e: (
            e["apertura_iscrizioni"] is None,
            e["apertura_iscrizioni"] or date.max,
            e["inizio"],
            e["id"],
        ),
    )
