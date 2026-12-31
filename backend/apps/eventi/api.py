"""Events, recurring meetings, participants and attendance (see models)."""

from datetime import date, datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from ninja import Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.anagrafica.models import Persona
from apps.buonacaccia.archivio import senza_archiviati
from apps.core.chiusura import controlla_anno_aperto
from apps.core.dataora import DataOra
from apps.core.limiti import limiti
from apps.organizzazione.animali import AnimaleBreve, breve
from apps.organizzazione.models import Branca, Squadriglia, Unita
from apps.permessi import policy

from . import avvisi, riepilogo_quote, servizi, turni_gruppo
from .models import (
    Cerchia,
    Evento,
    Livello,
    Partecipazione,
    StatoPartecipazione,
    StatoPresenza,
    TipoEvento,
)

router = Router(tags=["eventi"])


def _errore(errore: ValidationError) -> HttpError:
    return HttpError(400, " ".join(errore.messages))


# --- Events ----------------------------------------------------------------------------------


class EventoIn(Schema):
    titolo: str
    tipo: TipoEvento
    livello: Livello
    branca: Branca | None = None
    unita: list[int] = []
    squadriglia_id: int | None = None
    inizio: DataOra
    fine: DataOra
    luogo: str = ""
    descrizione: str = ""
    # A patrol's mission: notes for the parents and the capi, not the ragazzi.
    note_genitori: str = ""
    cerchia: Cerchia = Cerchia.TUTTI
    # An Alta Squadriglia's: its antechamber invited too (DEC-439). None: as it is.
    anticamera: bool | None = None
    # Of people chosen one by one (DEC-531): who is invited, when it is created (then through
    # /riunioni/{id}/partecipanti), and the unit whose cash it uses, None for the group's.
    persone: list[int] = []
    unita_cassa_id: int | None = None


class MiaPartecipazione(Schema):
    persona_id: int
    persona: str
    stato: StatoPartecipazione
    motivo: str
    puo_segnalare: bool


class RataIO(Schema):
    descrizione: str = ""
    importo: Decimal
    scadenza: date


class QuotaEvento(Schema):
    """The event's fee as everyone sees it (DEC-77): the instalments and the total."""

    nome: str
    rate: list[RataIO]
    totale: Decimal
    sconto_famiglia: Decimal
    # What the capi pay (DEC-428); None = nothing.
    importo_capi: Decimal | None = None
    # Not defined yet (DEC-444): shown «da confermare», never issued.
    provvisoria: bool = False


class LocalitaOut(Schema):
    id: int
    nome: str
    denominazione: str
    indirizzo: str
    civico: str
    indirizzo_completo: str
    mappa: str


class TurnoGruppoRiunione(Schema):
    turno: str
    unita: str


class TurnoOut(Schema):
    turno: str
    gruppo: str
    # The user's or their children's patrol or sestiglia.
    mio: bool
    cambiato: bool
    squadriglia_id: int | None
    sestiglia_id: int | None


class GruppoTurni(Schema):
    nome: str
    squadriglia_id: int | None
    sestiglia_id: int | None


class EventoOut(Schema):
    id: int
    titolo: str
    tipo: TipoEvento
    tipo_nome: str
    livello: Livello
    livello_nome: str
    branca: str
    unita: list[int]
    unita_nomi: list[str]
    # The type of an event on BuonaCaccia, in place of the units it has not (DEC-398).
    tipologia_bc: str = ""
    squadriglia_id: int | None
    squadriglia: str | None
    # Its image, next to the name (DEC-353).
    animale: AnimaleBreve | None = None
    inizio: datetime
    fine: datetime
    senza_ora_inizio: bool = False
    senza_ora_fine: bool = False
    luogo: str
    descrizione: str
    note_genitori: str | None  # None: not for this user
    cerchia: Cerchia
    cerchia_nome: str
    # An Alta Squadriglia's: its antechamber invited too (DEC-439).
    anticamera: bool = False
    riunione: bool
    # A meeting (DEC-310): its series, place, uniform and the staff's notes (HTML).
    serie_id: int | None = None
    localita: LocalitaOut | None = None
    uniforme: bool | None = None
    informazioni: str = ""
    # In person, online or mixed, and the link (DEC-402).
    modalita: str = "PRESENZA"
    link: str = ""
    puo_essere_online: bool = False
    # Whether the meeting has an agenda, read online from its own endpoint (DEC-365).
    con_ordine_del_giorno: bool = False
    # The turns of the meeting (DEC-312): all for the capi, one's own for the others.
    turni: list[TurnoOut] = []
    # The groups a turn may be given to, for who manages the turns.
    gruppi_turni: list[GruppoTurni] = []
    # The group's turns that fall on this meeting's unit (DEC-406): seen by all who see it.
    turni_gruppo: list[TurnoGruppoRiunione] = []
    annullato: bool
    motivo_annullamento: str
    # On BuonaCaccia, and nobody goes (DEC-567): only for the capi.
    archiviato: bool = False
    # The user's own and their children's participation (families).
    mie: list[MiaPartecipazione]
    # The user's own, apart from what they only see (DEC-432).
    mio: bool = True
    puo_gestire: bool
    # The event's fee and budget: capi only (DEC-585).
    puo_gestire_soldi: bool = False
    quota: QuotaEvento | None
    # Of an event of people chosen (DEC-531): its cash, the unit's or the group's (None), and
    # whether it may still change (no payments or expenses yet).
    unita_cassa_id: int | None = None
    cassa: str = ""
    cassa_modificabile: bool = False


def _nome_file(cosa: str, evento: Evento) -> str:
    """A download is named after the event's title (DEC-552); the meetings of a series share
    theirs, so they have the day too."""
    parti = [cosa, slugify(evento.titolo)[:80].strip("-") or str(evento.pk)]
    if evento.tipo == TipoEvento.RIUNIONE:
        parti.append(timezone.localdate(evento.inizio).isoformat())
    return "-".join(parti) + ".pdf"


def _mie(user, evento: Evento) -> list[dict]:
    persone = {p.pk for p in policy.figli_visibili(user, "scheda")}
    propria = policy.persona_di(user)
    if propria is not None:
        persone.add(propria.pk)
    return [
        {
            "persona_id": p.persona_id,
            "persona": f"{p.persona.nome} {p.persona.cognome}",
            "stato": p.stato,
            "motivo": p.motivo,
            "puo_segnalare": policy.puo_segnalare_assenza(user, p.persona, evento),
        }
        for p in evento.partecipazioni.select_related("persona").filter(persona_id__in=persone)
    ]


def _evento_out(user, evento: Evento, cache: dict | None = None) -> dict:
    from apps.verbali.servizi import ha_ordine_del_giorno

    unita = list(servizi.unita_coinvolte(evento))
    return {
        "id": evento.pk,
        "titolo": evento.titolo,
        "tipo": evento.tipo,
        "tipo_nome": evento.get_tipo_display(),
        "livello": evento.livello,
        "livello_nome": evento.get_livello_display(),
        "branca": evento.branca,
        "unita": [u.pk for u in unita],
        "unita_nomi": [str(u) for u in unita],
        "tipologia_bc": (
            str(evento.buonacaccia.tipologia)
            if evento.livello == Livello.ESTERNO and hasattr(evento, "buonacaccia")
            else ""
        ),
        "squadriglia_id": evento.squadriglia_id,
        "squadriglia": evento.squadriglia.nome if evento.squadriglia_id else None,
        "animale": breve(evento.squadriglia.animale) if evento.squadriglia_id else None,
        "inizio": evento.inizio,
        "fine": evento.fine,
        "senza_ora_inizio": evento.senza_ora_inizio,
        "senza_ora_fine": evento.senza_ora_fine,
        "luogo": evento.luogo,
        "descrizione": evento.descrizione,
        "note_genitori": (
            evento.note_genitori if policy.vede_note_genitori(user, evento) else None
        ),
        "cerchia": evento.cerchia,
        "cerchia_nome": evento.get_cerchia_display(),
        "anticamera": evento.anticamera,
        "riunione": evento.riunione_id is not None,
        "serie_id": evento.riunione_id,
        "localita": evento.localita,
        "uniforme": evento.con_uniforme(),
        "informazioni": evento.informazioni,
        "modalita": evento.modalita,
        "link": evento.link,
        "puo_essere_online": (
            evento.tipo == TipoEvento.RIUNIONE and servizi.puo_essere_online(evento.cerchia, unita)
        ),
        "con_ordine_del_giorno": ha_ordine_del_giorno(evento),
        "turni": _turni_out(user, evento, cache),
        "gruppi_turni": _gruppi_turni(user, evento, cache),
        "turni_gruppo": turni_gruppo.turni_della_riunione(evento, cache),
        "annullato": evento.annullato_il is not None,
        "motivo_annullamento": evento.motivo_annullamento,
        "archiviato": _archiviato(evento) and policy.e_capo(user),
        "mie": _mie(user, evento),
        "mio": evento.pk
        in (cache["miei"] if cache and "miei" in cache else servizi.miei(user, [evento])),
        "puo_gestire": policy.puo_gestire_evento(user, evento),
        "puo_gestire_soldi": evento.tipo != TipoEvento.RIUNIONE
        and policy.puo_gestire_soldi_evento(user, evento),
        "quota": _quota_evento(evento),
        **_cassa_out(user, evento),
    }


def _archiviato(evento: Evento) -> bool:
    return (
        evento.livello == Livello.ESTERNO
        and hasattr(evento, "buonacaccia")
        and evento.buonacaccia.archiviato_il is not None
    )


def _cassa_out(user, evento: Evento) -> dict:
    if not evento.di_scelti:
        return {}
    return {
        "unita_cassa_id": evento.unita_cassa_id,
        "cassa": str(evento.unita_cassa) if evento.unita_cassa_id else "Cassa del gruppo",
        "cassa_modificabile": policy.puo_gestire_evento(user, evento)
        and not servizi.con_soldi(evento),
    }


def _turni_out(user, evento: Evento, cache: dict | None = None) -> list[dict]:
    from apps.organizzazione.models import Squadriglia

    from . import turni

    if evento.tipo != TipoEvento.RIUNIONE:
        return []
    cache = {} if cache is None else cache
    assegnati = turni.assegnazioni(evento, cache=cache)
    if not assegnati:
        return []

    def persone():
        ids = [p.pk for p in policy.figli_visibili(user, "scheda")]
        propria = policy.persona_di(user)
        return [*ids, propria.pk] if propria is not None else ids

    giorno = timezone.localdate(evento.inizio)
    ids = turni._in_cache(cache, "persone", persone)
    miei = turni._in_cache(cache, ("miei", giorno), lambda: turni.gruppi_di(ids, giorno))
    tutti = turni._in_cache(cache, "capo", lambda: policy.e_capo(user))
    risultato = []
    for a in assegnati:
        gruppo = a["gruppo"]
        mio = turni.chiave(gruppo) in miei
        if not (tutti or mio):
            continue
        squadriglia = isinstance(gruppo, Squadriglia)
        risultato.append(
            {
                "turno": a["turno"],
                "gruppo": turni.nome_gruppo(gruppo),
                "mio": mio,
                "cambiato": a["cambiato"],
                "squadriglia_id": gruppo.pk if squadriglia else None,
                "sestiglia_id": None if squadriglia else gruppo.pk,
            }
        )
    return risultato


def _gruppi_turni(user, evento: Evento, cache: dict | None = None) -> list[dict]:
    from apps.organizzazione.models import Squadriglia

    from . import turni

    if evento.tipo != TipoEvento.RIUNIONE:
        return []
    cache = {} if cache is None else cache
    conf = turni.configurazione(evento, cache)
    if conf is None or not turni._in_cache(
        cache, ("gestisce", conf.pk), lambda: policy.puo_gestire_turni(user, conf.unita)
    ):
        return []
    return [
        {
            "nome": str(g),
            "squadriglia_id": g.pk if isinstance(g, Squadriglia) else None,
            "sestiglia_id": None if isinstance(g, Squadriglia) else g.pk,
        }
        for g in turni._in_cache(cache, ("gruppi", conf.pk), lambda: turni.gruppi(conf))
    ]


def _quota_evento(evento: Evento) -> dict | None:
    tipo = getattr(evento, "quota", None)
    if tipo is None:
        return None
    return {
        "nome": tipo.nome,
        "rate": tipo.rate_ordinate(),
        "totale": tipo.importo,
        "sconto_famiglia": tipo.sconto_famiglia,
        "importo_capi": tipo.importo_capi,
        "provvisoria": tipo.provvisoria,
    }


def _evento(request, evento_id: int) -> Evento:
    return get_object_or_404(policy.eventi_visibili(request.auth), pk=evento_id)


@router.get("/eventi", response=list[EventoOut])
def eventi(
    request,
    dal: date | None = None,
    al: date | None = None,
    unita: int | None = None,
    riunioni: bool = False,
    archiviati: bool = False,
):
    """The events; with `riunioni` the meetings instead, which are not events for who uses
    the app (DEC-310). The archived ones only when asked (DEC-567): a family still sees the
    event a child was not admitted to."""
    elenco = policy.eventi_visibili(request.auth).select_related(
        "squadriglia__animale", "localita", "riunione", "buonacaccia__tipologia"
    )
    if riunioni:
        elenco = elenco.filter(tipo=TipoEvento.RIUNIONE)
    else:
        elenco = elenco.exclude(tipo=TipoEvento.RIUNIONE)
    if not archiviati and policy.e_capo(request.auth):
        elenco = senza_archiviati(elenco)
    if dal:
        elenco = elenco.filter(fine__date__gte=dal)
    if al:
        elenco = elenco.filter(inizio__date__lte=al)
    risultato = []
    elenco = list(elenco.order_by("inizio").prefetch_related("unita"))
    cache: dict = {"miei": servizi.miei(request.auth, elenco)}
    for evento in elenco:
        if unita is not None and unita not in servizi.unita_coinvolte(evento).values_list(
            "pk", flat=True
        ):
            continue
        risultato.append(_evento_out(request.auth, evento, cache))
    return risultato


def _dati(request, evento: Evento, dati: EventoIn) -> list[Unita]:
    unita = list(Unita.objects.filter(pk__in=dati.unita))
    squadriglia = (
        get_object_or_404(Squadriglia, pk=dati.squadriglia_id) if dati.squadriglia_id else None
    )
    if not policy.puo_creare_evento(
        request.auth,
        dati.livello,
        unita_ids=[u.pk for u in unita],
        branca=dati.branca or "",
        squadriglia=squadriglia,
        tipo=dati.tipo,
        cerchia=dati.cerchia,
    ):
        raise HttpError(403, "Non puoi creare questo evento.")
    if TipoEvento.RIUNIONE in (dati.tipo, evento.tipo):
        raise HttpError(400, "Le riunioni si creano e si cambiano dalla pagina Riunioni.")
    evento.titolo = dati.titolo.strip()
    evento.tipo = dati.tipo
    evento.livello = dati.livello
    evento.branca = dati.branca or "" if dati.livello == Livello.BRANCA else ""
    evento.squadriglia = squadriglia if dati.livello == Livello.SQUADRIGLIA else None
    evento.inizio = dati.inizio
    evento.fine = dati.fine
    evento.luogo = dati.luogo.strip()
    evento.descrizione = dati.descrizione.strip()
    evento.note_genitori = dati.note_genitori.strip() if dati.tipo == TipoEvento.MISSIONE else ""
    evento.cerchia = dati.cerchia if dati.livello == Livello.UNITA else Cerchia.TUTTI
    if evento.cerchia == Cerchia.SCELTI:
        unita = []  # whoever is chosen, of any unit (DEC-531)
        # A change sent without the cash keeps it.
        if evento.pk is None or "unita_cassa_id" in dati.model_fields_set:
            _cassa(request, evento, dati.unita_cassa_id)
    if dati.anticamera is not None:
        evento.anticamera = dati.anticamera
    evento.anticamera = evento.anticamera and evento.cerchia == Cerchia.ALTA_SQUADRIGLIA
    return unita


def _cassa(request, evento: Evento, unita_id: int | None) -> None:
    """The cash of an event of people chosen (DEC-531): the staff's units or the group's, every
    unit's for the capigruppo; it changes only while no money was recorded."""
    if evento.pk and unita_id == evento.unita_cassa_id:
        return
    if evento.pk and servizi.con_soldi(evento):
        raise HttpError(400, "Ci sono già pagamenti o spese: la cassa non si cambia più.")
    if unita_id is None:
        evento.unita_cassa = None
        return
    unita = policy.unita_cassa_sceglibili(request.auth).filter(pk=unita_id).first()
    if unita is None:
        raise HttpError(403, "Non puoi usare la cassa di questa unità.")
    evento.unita_cassa = unita


class CassaSceglibile(Schema):
    id: int
    nome: str


@router.get("/eventi/casse", response=list[CassaSceglibile])
def casse_sceglibili(request):
    """The units whose cash an event of people chosen may use; the group's is always there
    (DEC-531)."""
    return [
        {"id": u.pk, "nome": str(u)}
        for u in policy.unita_cassa_sceglibili(request.auth).order_by("tipo", "nome")
    ]


def _anno_aperto(*giorni) -> None:
    """Nothing of an event of a closed year changes, nor does one move into it (DEC-45)."""
    try:
        controlla_anno_aperto(*giorni)
    except ValidationError as errore:
        raise _errore(errore) from errore


@router.post("/eventi", response={201: EventoOut})
def crea_evento(request, dati: EventoIn):
    evento = Evento()
    unita = _dati(request, evento, dati)
    persone = []
    if evento.cerchia == Cerchia.SCELTI:
        from .api_riunioni import _selezionate

        persone = _selezionate(request.auth, dati.persone)
    try:
        servizi.crea(evento, unita, request.auth, persone)
    except ValidationError as errore:
        raise _errore(errore) from errore
    _conferma_chi_va(request, evento, persone)
    transaction.on_commit(lambda: avvisi.nuovo(evento))
    return Status(201, _evento_out(request.auth, evento))


@router.put("/eventi/{evento_id}", response=EventoOut)
def modifica_evento(request, evento_id: int, dati: EventoIn):
    evento = _evento(request, evento_id)
    if not policy.puo_gestire_evento(request.auth, evento):
        raise HttpError(403, "Non puoi modificare questo evento.")
    if (dati.livello, dati.branca or "", dati.squadriglia_id, dati.cerchia) != (
        evento.livello,
        evento.branca,
        evento.squadriglia_id,
        evento.cerchia,
    ):
        raise HttpError(400, "Il livello dell'evento non si cambia: creane uno nuovo.")
    _anno_aperto(evento.inizio, dati.inizio)
    prima = (evento.inizio, evento.fine, evento.luogo)
    giorni = (evento.tipo, *policy.giorni_busta(evento))
    anticamera = evento.anticamera
    unita = _dati(request, evento, dati)
    try:
        evento.full_clean()
    except ValidationError as errore:
        raise _errore(errore) from errore
    evento.save()
    if evento.livello == Livello.UNITA and unita:
        evento.unita.set(unita)
    if giorni != (evento.tipo, *policy.giorni_busta(evento)):
        # The capi confirmed for other days: they are asked again (DEC-593).
        for conferma in evento.conferme_capi.all():
            conferma.delete()
    servizi.allinea_partecipanti(evento)
    if anticamera != evento.anticamera:
        from .allineamento import programma

        # The antechamber left out: its invitations go (DEC-414, DEC-439).
        programma(*evento.unita.values_list("pk", flat=True))
    if (evento.inizio, evento.fine, evento.luogo) != prima:
        transaction.on_commit(lambda: avvisi.modificato(evento))
    return _evento_out(request.auth, evento)


class Motivo(Schema):
    motivo: str


@router.post("/eventi/{evento_id}/annulla", response=EventoOut)
def annulla_evento(request, evento_id: int, dati: Motivo):
    evento = _evento(request, evento_id)
    if not policy.puo_gestire_evento(request.auth, evento):
        raise HttpError(403, "Non puoi annullare questo evento.")
    if not policy.puo_annullare_evento(request.auth, evento):
        raise HttpError(403, "L'evento ha una quota: lo annullano i capi.")
    try:
        servizi.annulla(evento, dati.motivo)
    except ValidationError as errore:
        raise _errore(errore) from errore
    transaction.on_commit(lambda: avvisi.annullato(evento))
    return _evento_out(request.auth, evento)


# --- Participants and attendance ------------------------------------------------------------


class PartecipanteOut(Schema):
    persona_id: int
    cognome: str
    nome: str
    stato: StatoPartecipazione
    motivo: str | None  # None: not for this user
    presenza: StatoPresenza | None


class CapoStaffOut(Schema):
    """A capo of the event's staff, proposed or marked (DEC-452)."""

    persona_id: int
    cognome: str
    nome: str
    presenza: StatoPresenza | None
    # Proposed: staff of a unit involved; the others were added when marking.
    proposto: bool


class CapoOut(Schema):
    persona_id: int
    cognome: str
    nome: str


class BustaEvento(Schema):
    """From when to when it may be downloaded, and whether today is among them."""

    dal: date
    al: date
    aperta: bool


def _busta(utente, evento: Evento) -> dict | None:
    if not policy.puo_preparare_busta(utente, evento):
        return None
    dal, al = policy.giorni_busta(evento)
    return {"dal": dal, "al": al, "aperta": policy.puo_scaricare_busta(utente, evento)}


class CapoUscita(CapoOut):
    """A capo expected at a camp or an outing: until they confirm, who manages it does not read
    their medical form (DEC-593)."""

    confermato: bool
    puo_confermare: bool


class DettaglioOut(EventoOut):
    partecipanti: list[PartecipanteOut]
    puo_presenze: bool
    # The staff (capi who are not participants), and the capi who may be added (DEC-452).
    staff: list[CapoStaffOut] = []
    altri_capi: list[CapoOut] = []
    puo_tabella: bool = False
    # The PDF of who paid, when there is something to print (DEC-550).
    puo_stampare_quote: bool = False
    # The participants' medical forms (DEC-195).
    puo_stampare_schede: bool = False
    # The envelope for the hospital (DEC-595), for who manages a camp or an outing.
    busta: BustaEvento | None = None
    # The capi expected, for who manages it, and who confirmed (DEC-593).
    capi: list[CapoUscita] = []
    # The user is a capo expected there: whether they confirmed; None otherwise.
    mia_conferma: bool | None = None
    # With a fee only the capi (DEC-585).
    puo_annullare: bool = False
    puo_non_invitare: bool
    # Of people chosen one by one, who is invited (DEC-430).
    puo_scegliere: bool = False
    # A meeting deleted for good, and what goes with it (DEC-413).
    puo_eliminare: bool = False
    si_perde: list[str] = []


def _capi(request, evento: Evento) -> dict:
    """Who confirmed that they go, for who manages the outing, and the user's own answer
    (DEC-593)."""
    utente = request.auth
    if not policy.e_uscita(evento) or evento.annullato_il or not policy.e_capo(utente):
        return {}
    coinvolti = servizi.capi_coinvolti(evento)
    confermati = servizi.capi_confermati(evento)
    propria = policy.persona_di(utente)
    mia = propria.pk in confermati if propria and propria.pk in coinvolti else None
    if not policy.puo_preparare_busta(utente, evento):
        return {"mia_conferma": mia}
    capi = Persona.objects.filter(pk__in=coinvolti).order_by("cognome", "nome")
    return {
        "mia_conferma": mia,
        "capi": [
            {
                "persona_id": p.pk,
                "cognome": p.cognome,
                "nome": p.nome,
                "confermato": p.pk in confermati,
                "puo_confermare": policy.puo_confermare_capo(request, evento, p),
            }
            for p in capi
        ],
    }


def _conferma_chi_va(request, evento: Evento, persone) -> None:
    """Of these people, the capi whose going this user may confirm: themself, or anyone for a
    capogruppo who invites them or marks them present (DEC-593)."""
    if not policy.e_uscita(evento):
        return
    for persona in persone:
        if policy.puo_confermare_capo(request, evento, persona):
            servizi.conferma_capo(evento, persona, request.auth)


def _dettaglio(request, evento: Evento) -> dict:
    utente = request.auth
    servizi.allinea_partecipanti(evento)
    partecipanti = []
    if policy.puo_vedere_partecipanti(utente, evento):
        presenze = dict(evento.presenze.values_list("persona_id", "stato"))
        partecipanti = [
            {
                "persona_id": p.persona_id,
                "cognome": p.persona.cognome,
                "nome": p.persona.nome,
                "stato": p.stato,
                "motivo": (
                    p.motivo
                    if p.motivo and policy.vede_motivo_partecipazione(utente, p.persona)
                    else None
                ),
                "presenza": presenze.get(p.persona_id),
            }
            for p in evento.partecipazioni.select_related("persona").order_by(
                "persona__cognome", "persona__nome"
            )
        ]
    puo_presenze = policy.puo_segnare_presenze(utente, evento)
    return {
        **_evento_out(utente, evento),
        "partecipanti": partecipanti,
        "puo_presenze": puo_presenze,
        **(_staff(evento, puo_presenze) if policy.puo_vedere_partecipanti(utente, evento) else {}),
        "puo_tabella": policy.puo_vedere_tabella_partecipanti(utente, evento),
        "puo_stampare_quote": policy.puo_stampare_quote_evento(utente, evento)
        and riepilogo_quote.ha_quote(evento),
        "puo_stampare_schede": policy.puo_stampare_schede_evento(utente, evento),
        "busta": _busta(utente, evento),
        **_capi(request, evento),
        "puo_annullare": policy.puo_annullare_evento(utente, evento),
        "puo_non_invitare": policy.puo_non_invitare(utente, evento),
        "puo_scegliere": evento.cerchia == Cerchia.SCELTI
        and policy.puo_gestire_evento(utente, evento),
        **(
            {"puo_eliminare": True, "si_perde": servizi.cosa_si_perde(evento)}
            if policy.puo_eliminare_riunione(utente, evento)
            else {}
        ),
    }


def _staff(evento: Evento, puo_presenze: bool) -> dict:
    """The capi proposed as staff and those marked; who marks also gets the other capi of the
    Co.Ca. to add, so it works offline too (DEC-452)."""
    from apps.quote.servizi import capi_dell_evento

    if not servizi.con_staff(evento) or evento.di_scelti:
        # Events only, not meetings (DEC-452); of people chosen, the capi chosen (DEC-531).
        return {}
    capi = capi_dell_evento(evento)
    partecipanti = set(evento.partecipazioni.values_list("persona_id", flat=True))
    proposti = servizi.staff_proposto(evento) & capi
    segnati = servizi.staff_segnato(evento)
    persone = Persona.objects.filter(pk__in=(proposti | set(segnati)) - partecipanti)
    staff = [
        {
            "persona_id": p.pk,
            "cognome": p.cognome,
            "nome": p.nome,
            "presenza": segnati.get(p.pk),
            "proposto": p.pk in proposti,
        }
        for p in persone.order_by("cognome", "nome")
    ]
    altri = []
    if puo_presenze:
        gia = {s["persona_id"] for s in staff} | partecipanti
        altri = [
            {"persona_id": p.pk, "cognome": p.cognome, "nome": p.nome}
            for p in Persona.objects.filter(pk__in=capi - gia).order_by("cognome", "nome")
        ]
    return {"staff": staff, "altri_capi": altri}


def _partecipazione(evento: Evento, persona_id: int) -> Partecipazione:
    return get_object_or_404(Partecipazione, evento=evento, persona_id=persona_id)


class Partecipa(Schema):
    partecipa: bool


@router.post("/eventi/{evento_id}/partecipanti/{persona_id}/partecipa", response=EventoOut)
def partecipa(request, evento_id: int, persona_id: int, dati: Partecipa):
    """The family says whether the member takes part."""
    evento = _evento(request, evento_id)
    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.puo_segnalare_assenza(request.auth, persona, evento):
        raise HttpError(403, "Non puoi cambiare la partecipazione di questa persona.")
    try:
        servizi.non_partecipa(_partecipazione(evento, persona_id), request.auth, not dati.partecipa)
    except ValidationError as errore:
        raise _errore(errore) from errore
    if dati.partecipa:
        _conferma_chi_va(request, evento, [persona])
    else:
        servizi.conferma_capo(evento, persona, request.auth, False)
    return _evento_out(request.auth, evento)


class ConfermaIn(Schema):
    conferma: bool


@router.put("/eventi/{evento_id}/capi/{persona_id}/conferma", response=DettaglioOut)
def conferma_capo(request, evento_id: int, persona_id: int, dati: ConfermaIn):
    """A capo says whether they go to the camp or the outing, or a capogruppo for them; from
    then on who manages it reads their medical form in those days (DEC-593)."""
    evento = _evento(request, evento_id)
    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.puo_confermare_capo(request, evento, persona):
        raise HttpError(403, "Lo conferma il capo dal suo account, o un capogruppo.")
    _anno_aperto(evento.inizio)
    servizi.conferma_capo(evento, persona, request.auth, dati.conferma)
    return _dettaglio(request, evento)


@router.post("/eventi/{evento_id}/partecipanti/{persona_id}/non-invitare", response=DettaglioOut)
def non_invitare(request, evento_id: int, persona_id: int, dati: Motivo):
    evento = _evento(request, evento_id)
    if not policy.puo_non_invitare(request.auth, evento):
        raise HttpError(403, "Lo decide lo staff dell'evento (la Co.Ca. per gli eventi di gruppo).")
    try:
        servizi.non_invitare(_partecipazione(evento, persona_id), request.auth, dati.motivo)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return _dettaglio(request, evento)


@router.post("/eventi/{evento_id}/partecipanti/{persona_id}/reinvita", response=DettaglioOut)
def reinvita(request, evento_id: int, persona_id: int):
    evento = _evento(request, evento_id)
    if not policy.puo_non_invitare(request.auth, evento):
        raise HttpError(403, "Lo decide lo staff dell'evento (la Co.Ca. per gli eventi di gruppo).")
    try:
        servizi.reinvita(_partecipazione(evento, persona_id), request.auth)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return _dettaglio(request, evento)


class Segno(Schema):
    persona_id: int
    # None takes the mark away: a capo added to the staff by mistake (DEC-452).
    stato: StatoPresenza | None


class PresenzeIn(Schema):
    segni: list[Segno]


class PresenzeOut(Schema):
    segnate: int


@router.put("/eventi/{evento_id}/presenze", response=PresenzeOut)
def presenze(request, evento_id: int, dati: PresenzeIn):
    """Also offline (queued, DEC-95, DEC-96): one record per member, the last wins."""
    evento = _evento(request, evento_id)
    if not policy.puo_segnare_presenze(request.auth, evento):
        raise HttpError(403, "Le presenze le segnano i capi.")
    try:
        segnate = servizi.segna_presenze(
            evento, {s.persona_id: s.stato for s in dati.segni}, request.auth
        )
    except ValidationError as errore:
        raise _errore(errore) from errore
    presenti = [s.persona_id for s in dati.segni if s.stato == StatoPresenza.PRESENTE]
    _conferma_chi_va(request, evento, Persona.objects.filter(pk__in=presenti))
    return {"segnate": segnate}


class RigaTabellaOut(Schema):
    persona_id: int
    cognome: str
    nome: str
    unita: str | None
    capo: bool
    # PAGATA, DA_PAGARE, NON_PAGA; None when the event has no fee.
    quota: str | None


class TabellaPartecipantiOut(Schema):
    previsione: bool
    con_quota: bool
    righe: list[RigaTabellaOut]
    soci: int
    capi: int
    pagano: int | None
    non_pagano: int | None


@router.get("/eventi/{evento_id}/tabella-partecipanti", response=TabellaPartecipantiOut)
def tabella_partecipanti(request, evento_id: int):
    """Soci and capi of the staff, with their fees (DEC-452). Online only."""
    evento = _evento(request, evento_id)
    if not policy.puo_vedere_tabella_partecipanti(request.auth, evento):
        raise HttpError(403, "La tabella la vedono i capi dell'evento e i capigruppo.")
    return servizi.tabella_partecipanti(evento)


@router.get("/eventi/{evento_id}", response=DettaglioOut)
def dettaglio_evento(request, evento_id: int):
    return _dettaglio(request, _evento(request, evento_id))


@router.get("/eventi/{evento_id}/foglio-presenze.pdf")
def foglio_presenze(request, evento_id: int):
    """A list to fill in by hand when the phone is not at hand, to copy later (DEC-78)."""
    from .stampa import foglio

    evento = _evento(request, evento_id)
    if not policy.puo_segnare_presenze(request.auth, evento):
        raise HttpError(403, "Le presenze le segnano i capi.")
    servizi.allinea_partecipanti(evento)
    risposta = HttpResponse(foglio(evento), content_type="application/pdf")
    risposta["Content-Disposition"] = f'attachment; filename="{_nome_file("presenze", evento)}"'
    return risposta


# --- Patrol delegate and Alta Squadriglia ------------------------------------------------


class DelegaIn(Schema):
    persona_id: int


class DelegaOut(Schema):
    persona_id: int | None
    persona: str | None
    puo_delegare: bool


def _delega_out(user, squadriglia) -> dict:
    attuale = servizi.delegato(squadriglia)
    return {
        "persona_id": attuale.persona_id if attuale else None,
        "persona": f"{attuale.persona.nome} {attuale.persona.cognome}" if attuale else None,
        "puo_delegare": policy.puo_delegare(user, squadriglia),
    }


@router.get("/squadriglie/{squadriglia_id}/delega", response=DelegaOut)
def delega(request, squadriglia_id: int):
    squadriglia = get_object_or_404(Squadriglia, pk=squadriglia_id)
    if not (
        policy.puo_delegare(request.auth, squadriglia)
        or policy.squadriglie_di(request.auth).filter(pk=squadriglia.pk).exists()
    ):
        raise HttpError(404, "Squadriglia non trovata.")
    return _delega_out(request.auth, squadriglia)


@router.put("/squadriglie/{squadriglia_id}/delega", response=DelegaOut)
def delega_a(request, squadriglia_id: int, dati: DelegaIn):
    """The member who may create the patrol's meetings besides the CSQ."""
    squadriglia = get_object_or_404(Squadriglia, pk=squadriglia_id)
    if not policy.puo_delegare(request.auth, squadriglia):
        raise HttpError(403, "La delega la dà il capo squadriglia.")
    try:
        servizi.delega(squadriglia, get_object_or_404(Persona, pk=dati.persona_id), request.auth)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return _delega_out(request.auth, squadriglia)


@router.delete("/squadriglie/{squadriglia_id}/delega", response=DelegaOut)
def revoca_delega(request, squadriglia_id: int):
    squadriglia = get_object_or_404(Squadriglia, pk=squadriglia_id)
    if not policy.puo_delegare(request.auth, squadriglia):
        raise HttpError(403, "La delega la revoca il capo squadriglia.")
    servizi.revoca(squadriglia)
    return _delega_out(request.auth, squadriglia)


class MembroAltaOut(Schema):
    id: int
    persona_id: int
    nome: str
    cognome: str
    unita: str
    # None: in the antechamber since `in_anticamera_dal`.
    dal: date | None
    in_anticamera_dal: date | None
    al: date | None


class AltaBreve(Schema):
    id: int
    # As written by the staff, and as it is shown («Alta Squadriglia «…»»).
    nome: str
    titolo: str
    aperta_il: date


class AltaChiusa(AltaBreve):
    chiusa_il: date
    membri: list[MembroAltaOut]


class VoceDaCopiare(Schema):
    id: int
    titolo: str
    cerimonia_ingresso_alta: bool


class AltaSquadrigliaOut(Schema):
    """The Alta Squadriglia of a reparto, shared with the linked one (DEC-439)."""

    entrati: list[MembroAltaOut]
    anticamera: list[MembroAltaOut]
    # Who was in and is out: the history, last first.
    usciti: list[MembroAltaOut]
    # The reparto's ragazzi/e not in nor in the antechamber.
    candidati: list[MembroAltaOut]
    puo_scegliere: bool
    # The entry ceremony in the book, if written and the book is on.
    cerimonia: int | None
    # The linked reparto it is shared with, if any.
    insieme_a: str = ""
    # The one open now, with its name (DEC-440); None: to be created.
    alta: AltaBreve | None = None
    # The closed ones, last first, with who was in them.
    chiuse: list[AltaChiusa] = []
    # Entries of the book of the one closed last, to copy into a new one.
    da_copiare: list[VoceDaCopiare] = []


class NomeAltaIn(Schema):
    nome: str


class NuovaAltaIn(Schema):
    nome: str
    # Entries of the book of the one closed last to copy (DEC-440).
    copia: list[int] = []


class PersoneAltaIn(Schema):
    persone: list[int]
    # For the entry: that day (today if none).
    data: date | None = None


def _reparto_alta(request, unita_id: int, scrivere: bool = False) -> Unita:
    if not policy.e_capo(request.auth):
        raise HttpError(403, "L'Alta Squadriglia la vedono i capi.")
    reparto = get_object_or_404(Unita, pk=unita_id)
    if scrivere and not policy.puo_scegliere_alta_squadriglia(request.auth, reparto):
        raise HttpError(403, "L'Alta Squadriglia la sceglie lo staff del reparto.")
    return reparto


def _membro_out(membro, unita: dict) -> dict:
    return {
        **_candidato_out(membro.persona, unita),
        "id": membro.pk,
        "dal": membro.data_inizio,
        "in_anticamera_dal": membro.in_anticamera_dal,
        "al": membro.data_fine,
    }


def _candidato_out(persona: Persona, unita: dict) -> dict:
    return {
        "id": 0,
        "persona_id": persona.pk,
        "nome": persona.nome,
        "cognome": persona.cognome,
        "unita": unita.get(persona.pk, ""),
        "dal": None,
        "in_anticamera_dal": None,
        "al": None,
    }


@router.get("/unita/{unita_id}/alta-squadriglia", response=AltaSquadrigliaOut)
def alta_squadriglia(request, unita_id: int):
    from apps.anagrafica.servizi import unita_delle_persone
    from apps.cerimonie.servizi import cerimonia_ingresso

    from .models import AltaSquadriglia, MembroAltaSquadriglia

    reparto = _reparto_alta(request, unita_id)
    alta = servizi.alta_aperta(reparto)
    membri = list(MembroAltaSquadriglia.objects.dell_alta(reparto).select_related("persona"))
    chiuse = list(
        AltaSquadriglia.objects.di(reparto)
        .filter(chiusa_il__isnull=False)
        .prefetch_related("membri__persona")
    )
    aperti = [m for m in membri if m.data_fine is None]
    dentro = {m.persona_id for m in aperti}
    candidati = list(
        servizi.ragazzi_per_alta(reparto).exclude(pk__in=dentro).order_by("cognome", "nome")
    )
    vecchi = [m for c in chiuse for m in c.membri.all() if m.data_inizio]
    unita = unita_delle_persone([m.persona for m in membri + vecchi] + candidati)
    per_nome = lambda m: (m.persona.cognome, m.persona.nome)  # noqa: E731
    return {
        "entrati": [_membro_out(m, unita) for m in sorted(aperti, key=per_nome) if m.data_inizio],
        "anticamera": [
            _membro_out(m, unita) for m in sorted(aperti, key=per_nome) if not m.data_inizio
        ],
        "usciti": [
            _membro_out(m, unita)
            for m in sorted(
                (m for m in membri if m.data_fine), key=lambda m: m.data_fine, reverse=True
            )
        ],
        # Nobody to choose while there is no Alta Squadriglia (DEC-440).
        "candidati": [_candidato_out(p, unita) for p in candidati] if alta else [],
        "puo_scegliere": policy.puo_scegliere_alta_squadriglia(request.auth, reparto),
        "cerimonia": cerimonia_ingresso(reparto),
        "insieme_a": str(reparto.collegata_a) if reparto.collegata_a_id else "",
        "alta": _alta_breve(alta) if alta else None,
        "chiuse": [
            {
                **_alta_breve(c),
                "chiusa_il": c.chiusa_il,
                "membri": [
                    _membro_out(m, unita)
                    for m in sorted(
                        (m for m in c.membri.all() if m.data_inizio), key=lambda m: m.data_inizio
                    )
                ],
            }
            for c in chiuse
        ],
        "da_copiare": _da_copiare(chiuse[0]) if chiuse and not alta else [],
    }


def _alta_breve(alta) -> dict:
    return {"id": alta.pk, "nome": alta.nome, "titolo": str(alta), "aperta_il": alta.aperta_il}


def _da_copiare(alta) -> list[dict]:
    from apps.cerimonie.models import VoceLibro

    return [
        {"id": v.pk, "titolo": v.titolo, "cerimonia_ingresso_alta": v.cerimonia_ingresso_alta}
        for v in VoceLibro.objects.filter(alta=alta).order_by("titolo")
    ]


@router.post("/unita/{unita_id}/alta-squadriglia", response=AltaSquadrigliaOut)
def crea_alta(request, unita_id: int, dati: NuovaAltaIn):
    """A new one, empty, when none is open; with copies of the old one's entries (DEC-440)."""
    reparto = _reparto_alta(request, unita_id, scrivere=True)
    try:
        servizi.crea_alta(reparto, dati.nome, dati.copia)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return alta_squadriglia(request, unita_id)


@router.put("/unita/{unita_id}/alta-squadriglia", response=AltaSquadrigliaOut)
def rinomina_alta(request, unita_id: int, dati: NomeAltaIn):
    reparto = _reparto_alta(request, unita_id, scrivere=True)
    alta = servizi.alta_aperta(reparto)
    if alta is None:
        raise HttpError(404, "Il reparto non ha un'Alta Squadriglia.")
    try:
        servizi.rinomina_alta(alta, dati.nome)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return alta_squadriglia(request, unita_id)


@router.post("/unita/{unita_id}/alta-squadriglia/chiudi", response=AltaSquadrigliaOut)
def chiudi_alta(request, unita_id: int):
    """Closed for good: who is in leaves, the history stays (DEC-440)."""
    reparto = _reparto_alta(request, unita_id, scrivere=True)
    alta = servizi.alta_aperta(reparto)
    if alta is None:
        raise HttpError(404, "Il reparto non ha un'Alta Squadriglia.")
    servizi.chiudi_alta(alta)
    return alta_squadriglia(request, unita_id)


def _persone_alta(dati: PersoneAltaIn) -> list[Persona]:
    persone = list(Persona.objects.filter(pk__in=dati.persone))
    if not persone:
        raise HttpError(400, "Scegli almeno un ragazzo o una ragazza.")
    return persone


@router.post("/unita/{unita_id}/alta-squadriglia/anticamera", response=AltaSquadrigliaOut)
def metti_in_anticamera(request, unita_id: int, dati: PersoneAltaIn):
    reparto = _reparto_alta(request, unita_id, scrivere=True)
    try:
        servizi.metti_in_anticamera(reparto, _persone_alta(dati))
    except ValidationError as errore:
        raise _errore(errore) from errore
    return alta_squadriglia(request, unita_id)


@router.post("/unita/{unita_id}/alta-squadriglia/ingresso", response=AltaSquadrigliaOut)
def fai_entrare(request, unita_id: int, dati: PersoneAltaIn):
    """In from a day, from the antechamber or directly (DEC-439)."""
    reparto = _reparto_alta(request, unita_id, scrivere=True)
    try:
        servizi.fai_entrare(reparto, _persone_alta(dati), dati.data or date.today())
    except ValidationError as errore:
        raise _errore(errore) from errore
    return alta_squadriglia(request, unita_id)


def _membro_alta(request, unita_id: int, membro_id: int):
    from .models import MembroAltaSquadriglia

    reparto = _reparto_alta(request, unita_id, scrivere=True)
    return get_object_or_404(
        MembroAltaSquadriglia.objects.dell_alta(reparto), pk=membro_id, data_fine__isnull=True
    )


@router.post(
    "/unita/{unita_id}/alta-squadriglia/{membro_id}/anticamera", response=AltaSquadrigliaOut
)
def rimetti_in_anticamera(request, unita_id: int, membro_id: int):
    servizi.rimetti_in_anticamera(_membro_alta(request, unita_id, membro_id))
    return alta_squadriglia(request, unita_id)


@router.delete("/unita/{unita_id}/alta-squadriglia/{membro_id}", response=AltaSquadrigliaOut)
def togli_dall_alta(request, unita_id: int, membro_id: int):
    servizi.togli_dall_alta(_membro_alta(request, unita_id, membro_id))
    return alta_squadriglia(request, unita_id)


# --- The event's fee, also in instalments (DEC-77) -----------------------------------------


class QuotaEventoIn(Schema):
    nome: str = ""
    rate: list[RataIO]
    sconto_famiglia: Decimal = Decimal("0")
    # What the capi pay (DEC-428); None or 0 = nothing.
    importo_capi: Decimal | None = None
    # Not defined yet (DEC-444): never issued; an issued fee comes back to it only when
    # nobody paid anything.
    provvisoria: bool = False


def _gestore_quote(request, evento: Evento) -> None:
    if not policy.puo_gestire_soldi_evento(request.auth, evento):
        raise HttpError(403, "Quote e budget li gestiscono i capi dell'evento.")
    if evento.tipo == TipoEvento.RIUNIONE:
        raise HttpError(400, "Le riunioni non hanno quote né budget.")


def _non_su_buonacaccia(evento: Evento) -> None:
    """There the fee belongs to each registration, managed by its own staff (DEC-585)."""
    if evento.livello == Livello.ESTERNO:
        raise HttpError(
            400,
            "Per un evento su BuonaCaccia la quota si segna nell'iscrizione di ogni partecipante.",
        )


@router.put("/eventi/{evento_id}/quota", response=EventoOut)
def fissa_quota(request, evento_id: int, dati: QuotaEventoIn):
    """Fees already issued keep their amount; a new instalment is issued to everyone,
    an instalment taken away withdraws the unpaid fees."""
    from django.db import transaction

    from apps.core.anno import AnnoAssociativo
    from apps.quote import servizi as quote
    from apps.quote.models import CategoriaQuota, Destinatari, Quota, TipoQuota

    evento = _evento(request, evento_id)
    _gestore_quote(request, evento)
    _non_su_buonacaccia(evento)
    _anno_aperto(evento.inizio)
    tipo = getattr(evento, "quota", None) or TipoQuota(
        evento=evento,
        categoria=CategoriaQuota.EVENTO,
        destinatari=Destinatari.TUTTI,
        anno=AnnoAssociativo.da_data(timezone.localdate(evento.inizio)).anno_fine,
    )
    tipo.nome = dati.nome.strip() or f"Quota {evento.titolo}"[:120]
    tipo.rate = [
        {
            "descrizione": r.descrizione.strip(),
            "importo": str(r.importo),
            "scadenza": r.scadenza.isoformat(),
        }
        for r in dati.rate
    ]
    tipo.importo = sum((r.importo for r in dati.rate), Decimal("0"))
    tipo.sconto_famiglia = dati.sconto_famiglia
    importo_capi_prima = tipo.importo_capi
    tipo.importo_capi = dati.importo_capi or None
    tipo.provvisoria = dati.provvisoria
    try:
        tipo.full_clean()
        with transaction.atomic():
            if tipo.provvisoria and tipo.pk:
                quote.ritira_quote_evento(tipo, request.auth)
            tipo.save()
            scadenze = {r.scadenza for r in dati.rate}
            for tolta in Quota.objects.valide().filter(tipo=tipo).exclude(periodo__in=scadenze):
                if not tolta.pagato:
                    quote.annulla_quota(tolta, request.auth, "Rata tolta dall'evento")
            quote.emetti_evento(tipo)
            quote.allinea_quote_capi(tipo, request.auth, importo_capi_prima)
            quote.allinea_quote_evento(evento)
    except ValidationError as errore:
        raise _errore(errore) from errore
    evento.refresh_from_db()
    return _evento_out(request.auth, evento)


@router.delete("/eventi/{evento_id}/quota", response=EventoOut)
def togli_quota(request, evento_id: int):
    """The event's fee goes, when nobody paid anything (DEC-444)."""
    from apps.quote import servizi as quote
    from apps.quote.models import CategoriaQuota

    evento = _evento(request, evento_id)
    _gestore_quote(request, evento)
    _non_su_buonacaccia(evento)
    _anno_aperto(evento.inizio)
    tipo = getattr(evento, "quota", None)
    if tipo is None or tipo.categoria != CategoriaQuota.EVENTO:
        raise HttpError(404, "L'evento non ha una quota da togliere.")
    try:
        quote.togli_quota_evento(tipo, request.auth)
    except ValidationError as errore:
        raise _errore(errore) from errore
    evento = Evento.objects.get(pk=evento.pk)
    return _evento_out(request.auth, evento)


class QuotaPersona(Schema):
    quota_id: int
    descrizione: str
    scadenza: date
    importo: Decimal
    dovuto: Decimal
    pagato: Decimal
    residuo: Decimal
    annullata: bool


class SituazioneQuote(Schema):
    persona_id: int
    persona: str
    quote: list[QuotaPersona]
    # The event's table of payments (DEC-442): fees of one family with the same data make
    # one receipt; who pays as proposed; whether this user may record the payment.
    famiglia: int
    versato_da: str
    puo_pagare: bool


@router.get("/eventi/{evento_id}/quote", response=list[SituazioneQuote])
def quote_evento(request, evento_id: int):
    """Who paid what: the Co.Ca. (DEC-92, DEC-585)."""
    from apps.quote import servizi as quote
    from apps.quote.models import Quota

    evento = _evento(request, evento_id)
    if not policy.puo_vedere_soldi_evento(request.auth, evento):
        raise HttpError(403, "Le quote dell'evento le vedono i capi.")
    tipo = getattr(evento, "quota", None)
    if tipo is None:
        return []
    righe: dict[int, dict] = {}
    for q in Quota.objects.filter(tipo=tipo).select_related("persona", "tipo", "agevolazione"):
        if q.persona_id not in righe:
            righe[q.persona_id] = {
                "persona_id": q.persona_id,
                "persona": f"{q.persona.cognome} {q.persona.nome}",
                "quote": [],
                "famiglia": quote.chiave_famiglia(q.persona),
                "versato_da": quote.versato_da_proposto(q.persona),
                "puo_pagare": policy.puo_registrare_pagamenti(request.auth, q.persona),
            }
        riga = righe[q.persona_id]
        riga["quote"].append(
            {
                "quota_id": q.pk,
                "descrizione": q.descrizione,
                "scadenza": q.scadenza,
                "importo": q.importo,
                "dovuto": q.dovuto,
                "pagato": q.pagato,
                "residuo": q.residuo,
                "annullata": q.annullata_il is not None,
            }
        )
    return sorted(righe.values(), key=lambda r: r["persona"])


@router.get("/eventi/{evento_id}/quote.pdf")
def quote_evento_pdf(request, evento_id: int):
    """Who paid, when and how, on the group's letterhead (DEC-550)."""
    evento = _evento(request, evento_id)
    if not policy.puo_stampare_quote_evento(request.auth, evento):
        raise HttpError(403, "Il riepilogo delle quote lo scaricano i capi dell'evento.")
    if not riepilogo_quote.ha_quote(evento):
        raise HttpError(404, "L'evento non ha quote da riepilogare.")
    risposta = HttpResponse(riepilogo_quote.pdf(evento), content_type="application/pdf")
    risposta["Content-Disposition"] = f'attachment; filename="{_nome_file("quote", evento)}"'
    return risposta


class RigaPagamentoIn(Schema):
    quota_id: int
    importo: Decimal
    data: date
    metodo: str
    versato_da: str
    # None: the default box for the method (the unit's cash for cash, else the bank).
    cassa_id: int | None = None


class PagamentiEventoIn(Schema):
    righe: list[RigaPagamentoIn]


class PagamentiEventoOut(Schema):
    ricevute: list[str]


@router.post("/eventi/{evento_id}/pagamenti", response={201: PagamentiEventoOut})
def paga_quote_evento(request, evento_id: int, dati: PagamentiEventoIn):
    """Several fees of the event marked paid together, all or none (DEC-442); one receipt
    per family and data, sent by email as every other one."""
    from apps.cassa.models import Cassa
    from apps.quote import servizi as quote
    from apps.quote.models import MetodoPagamento, Quota

    evento = _evento(request, evento_id)
    utente = request.auth
    trovate = {
        q.pk: q
        for q in Quota.objects.select_related("persona", "tipo").filter(
            pk__in=[r.quota_id for r in dati.righe], tipo__evento=evento
        )
    }
    casse = {
        c.pk: c for c in Cassa.objects.filter(pk__in={r.cassa_id for r in dati.righe if r.cassa_id})
    }
    righe = []
    for r in dati.righe:
        q = trovate.get(r.quota_id)
        if q is None:
            raise HttpError(404, "Quota non trovata.")
        if not policy.puo_registrare_pagamenti(utente, q.persona):
            # Never the name of who an id belongs to (DEC-587).
            raise HttpError(403, "Non puoi registrare pagamenti per una delle persone scelte.")
        if r.metodo not in MetodoPagamento.values:
            raise HttpError(400, "Modo di pagamento non valido.")
        cassa = None
        if r.cassa_id is not None:
            cassa = casse.get(r.cassa_id)
            if cassa is None:
                raise HttpError(404, "Cassa non trovata.")
            if not policy.puo_registrare_in_cassa(utente, cassa):
                raise HttpError(403, "Non puoi registrare incassi in quella cassa.")
        righe.append(
            quote.RigaConDati(
                quota=q,
                importo=r.importo,
                data=r.data,
                metodo=MetodoPagamento(r.metodo),
                versato_da=r.versato_da,
                cassa=cassa,
            )
        )
    try:
        pagamenti = quote.registra_pagamenti(righe, utente)
    except ValidationError as errore:
        raise _errore(errore) from errore
    for pagamento in pagamenti:
        transaction.on_commit(lambda p=pagamento: quote.invia_ricevuta(p))
    return Status(201, {"ricevute": [p.numero for p in pagamenti]})


class ImportoIn(Schema):
    importo: Decimal


@router.put("/eventi/{evento_id}/quote/{quota_id}", response=QuotaPersona)
def importo_persona(request, evento_id: int, quota_id: int, dati: ImportoIn):
    """DEC-77: one person's amount, down to zero."""
    from apps.quote import servizi as quote
    from apps.quote.models import Quota

    evento = _evento(request, evento_id)
    _gestore_quote(request, evento)
    _non_su_buonacaccia(evento)
    _anno_aperto(evento.inizio)
    q = get_object_or_404(Quota, pk=quota_id, tipo__evento=evento)
    try:
        quote.imposta_importo(q, dati.importo)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return {
        "quota_id": q.pk,
        "descrizione": q.descrizione,
        "scadenza": q.scadenza,
        "importo": q.importo,
        "dovuto": q.dovuto,
        "pagato": q.pagato,
        "residuo": q.residuo,
        "annullata": q.annullata_il is not None,
    }


# --- Personal calendar (DEC-79) ---------------------------------------------------------


class VistaCalendario(Schema):
    vista: str
    nome: str
    url: str


class CalendarioOut(Schema):
    url: str
    # A capo's three views (DEC-143); empty for everyone else.
    viste: list[VistaCalendario]
    # Whether the page shows the birthdays: ragazzi/e and capi (DEC-417).
    compleanni: bool


def _calendario_out(request, calendario) -> dict:
    from django.conf import settings

    from .calendario import VISTE

    base = f"{settings.FRONTEND_URL}/api/v1/calendario/{calendario.token}.ics"
    viste = (
        [{"vista": v, "nome": n, "url": f"{base}?vista={v}"} for v, n in VISTE.items()]
        if policy.e_capo(request.auth)
        else []
    )
    return {"url": base, "viste": viste, "compleanni": policy.riceve_compleanni(request.auth)}


@router.get("/calendario", response=CalendarioOut)
def mio_calendario(request):
    """The secret address to add to Google Calendar or the iPhone Calendar."""
    from .models import CalendarioPersonale

    calendario, _ = CalendarioPersonale.objects.get_or_create(utente=request.auth)
    return _calendario_out(request, calendario)


@router.post("/calendario/rigenera", response=CalendarioOut)
def rigenera_calendario(request):
    """A new address: the old one stops working (e.g. it was shared by mistake)."""
    from .models import CalendarioPersonale

    calendario, _ = CalendarioPersonale.objects.get_or_create(utente=request.auth)
    calendario.rigenera()
    return _calendario_out(request, calendario)


class EventoCalendario(Schema):
    id: int
    titolo: str
    tipo_nome: str
    inizio: datetime
    fine: datetime
    senza_ora_inizio: bool
    senza_ora_fine: bool
    luogo: str
    annullato: bool
    archiviato: bool = False
    # The user's own, apart from what they only see (DEC-432).
    mio: bool


def _vista(vista: str) -> str:
    from .calendario import VISTE

    if vista not in VISTE:
        raise HttpError(400, "Vista del calendario sconosciuta.")
    return vista


@router.get("/calendario/eventi", response=list[EventoCalendario])
def eventi_del_mio_calendario(
    request,
    vista: str = "unita",
    dal: date | None = None,
    al: date | None = None,
    archiviati: bool = False,
):
    """The calendar page (DEC-286): the same events as the personal feed, by view for a
    capo (DEC-143), as a month or as a list of the next ones."""
    from .calendario import eventi_del_calendario

    elenco = eventi_del_calendario(request.auth, _vista(vista), archiviati)
    if dal:
        elenco = elenco.filter(fine__date__gte=dal)
    if al:
        elenco = elenco.filter(inizio__date__lte=al)
    elenco = list(elenco.select_related("buonacaccia"))
    miei = servizi.miei(request.auth, elenco)
    return [
        {
            "id": e.pk,
            "titolo": e.titolo,
            "tipo_nome": e.get_tipo_display(),
            "inizio": e.inizio,
            "fine": e.fine,
            "senza_ora_inizio": e.senza_ora_inizio,
            "senza_ora_fine": e.senza_ora_fine,
            "luogo": e.luogo or ("Online" if e.modalita == "ONLINE" else ""),
            "annullato": e.annullato_il is not None,
            "archiviato": _archiviato(e),
            "mio": e.pk in miei,
        }
        for e in elenco
    ]


class CompleannoOut(Schema):
    persona_id: int
    nome: str
    cognome: str
    giorno: date
    anni: int
    unita: str
    # In the Co.Ca.: shown apart to the capi.
    coca: bool
    # Whether the name may link to the personal file (DEC-314).
    scheda: bool


GIORNI_COMPLEANNI = 30
# A month's grid is six weeks at most.
MASSIMO_GIORNI_COMPLEANNI = 42


@router.get("/calendario/compleanni", response=list[CompleannoOut])
def compleanni_del_calendario(request, dal: date | None = None, al: date | None = None):
    """The next birthdays (DEC-417): from today for 30 days by default, or a month's grid.
    Not in the iCal feed."""
    from datetime import timedelta

    from apps.anagrafica.compleanni import compleanni_tra, unita_e_coca

    dal = dal or timezone.localdate()
    al = al or dal + timedelta(days=GIORNI_COMPLEANNI - 1)
    if al < dal or (al - dal).days >= MASSIMO_GIORNI_COMPLEANNI:
        raise HttpError(400, "Scegli al massimo sei settimane di compleanni.")
    elenco = compleanni_tra(policy.compleanni_visibili(request.auth), dal, al)
    unita, coca = unita_e_coca({c.persona.pk for c in elenco})
    capo = policy.e_capo(request.auth)
    return [
        {
            "persona_id": c.persona.pk,
            "nome": c.persona.nome,
            "cognome": c.persona.cognome,
            "giorno": c.giorno,
            "anni": c.anni,
            "unita": unita.get(c.persona.pk, ""),
            "coca": capo and c.persona.pk in coca,
            "scheda": policy.scheda_apribile(request, c.persona.pk),
        }
        for c in elenco
    ]


def _file_ics(eventi, nome: str) -> HttpResponse:
    from .calendario import ics

    risposta = HttpResponse(ics(eventi), content_type="text/calendar; charset=utf-8")
    risposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    risposta["Cache-Control"] = "no-store"
    return risposta


@router.get("/calendario.ics")
def scarica_mio_calendario(request, vista: str = "unita"):
    """The calendar as a file, once, for who does not subscribe (DEC-286)."""
    from .calendario import eventi_del_calendario

    return _file_ics(eventi_del_calendario(request.auth, _vista(vista)), "calendario.ics")


@router.get("/eventi/{evento_id}/evento.ics")
def scarica_evento(request, evento_id: int):
    """One event as a file, to add it to the phone's calendar (DEC-286)."""
    return _file_ics([_evento(request, evento_id)], f"evento-{evento_id}.ics")


# Calendar apps check every few hours; guessing a 43-character token is hopeless.
LIMITI_CALENDARIO = limiti("calendario", "120/h")


@router.get("/calendario/{token}.ics", auth=None, throttle=LIMITI_CALENDARIO)
def feed_calendario(request, token: str, vista: str = "unita"):
    from .calendario import eventi_del_calendario, ics
    from .models import CalendarioPersonale

    calendario = CalendarioPersonale.objects.filter(token=token).select_related("utente").first()
    if (
        calendario is None
        or not calendario.utente.is_active
        or not policy.calendario_attivo(calendario.utente)
    ):
        raise HttpError(404, "Calendario non trovato.")
    risposta = HttpResponse(
        ics(eventi_del_calendario(calendario.utente, vista)),
        content_type="text/calendar; charset=utf-8",
    )
    risposta["Cache-Control"] = "private, max-age=900"
    return risposta


# --- Budget and accounts (DEC-90, DEC-91) ---------------------------------------------------


class BudgetIn(Schema):
    quota: Decimal | None = None
    contributo: Decimal | None = None
    totale: Decimal | None = None
    quota_staff: Decimal = Decimal("0")


class BudgetOut(Schema):
    partecipanti: int
    staff: int
    quota_staff: Decimal
    quota: Decimal | None
    contributo: Decimal
    totale: Decimal
    calcolato: str


class RendicontoOut(Schema):
    budget: BudgetOut | None
    entrate: Decimal
    uscite: Decimal
    saldo: Decimal
    quote_dovute: Decimal
    quote_incassate: Decimal
    agevolazioni: Decimal
    puo_gestire: bool
    # Fees of people not in the registry (DEC-461): how many, and whether the user adds them.
    esterni: int = 0
    puo_quote_esterne: bool = False


def _rendiconto(request, evento: Evento) -> dict:
    return {
        "budget": servizi.budget(evento),
        **servizi.rendiconto(evento),
        "puo_gestire": policy.puo_gestire_soldi_evento(request.auth, evento),
        "puo_quote_esterne": policy.puo_gestire_quote_esterne(request.auth),
    }


@router.get("/eventi/{evento_id}/rendiconto", response=RendicontoOut)
def rendiconto(request, evento_id: int):
    """The money of the group is the Co.Ca.'s (DEC-585)."""
    evento = _evento(request, evento_id)
    if not policy.puo_vedere_soldi_evento(request.auth, evento):
        raise HttpError(403, "Budget e rendiconto li vedono i capi.")
    return _rendiconto(request, evento)


@router.put("/eventi/{evento_id}/budget", response=RendicontoOut)
def fissa_budget(request, evento_id: int, dati: BudgetIn):
    evento = _evento(request, evento_id)
    _gestore_quote(request, evento)
    try:
        servizi.fissa_budget(evento, dati.quota, dati.contributo, dati.totale, dati.quota_staff)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return _rendiconto(request, evento)
