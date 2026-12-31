"""Events on BuonaCaccia (see models). Who may do what: apps.permessi.policy."""

import io
from datetime import date, datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Field, File, Router, Schema
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja.responses import Status

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.anagrafica.servizi import con_unita
from apps.core.anno import AnnoAssociativo
from apps.core.dataora import DataOra
from apps.core.excel import aggiungi
from apps.eventi import avvisi as avvisi_eventi
from apps.eventi.models import Evento, Livello, StatoPartecipazione, TipoEvento
from apps.organizzazione.models import Branca, TipoUnita
from apps.permessi import policy
from apps.permessi.models import Categoria, registra_letture

from . import archivio, avvisi, da_iscrivere, servizi
from .models import (
    ATTIVE,
    CategoriaBuonaCaccia,
    DaIscrivere,
    EsitoIscrizione,
    EsitoLiberatoria,
    EventoBuonaCaccia,
    IscrizioneBuonaCaccia,
    ModelloScheda,
    ModoLiberatoria,
    StatoIscrizione,
    TipoDomanda,
    TipologiaBuonaCaccia,
    Vincoli,
)

router = Router(tags=["buonacaccia"])

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _esegui(funzione, *args, **kwargs):
    try:
        return funzione(*args, **kwargs)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore


def _nome(persona: Persona) -> str:
    return f"{persona.nome} {persona.cognome}"


# --- Event forms (DEC-161) -------------------------------------------------------------------


class DomandaIO(Schema):
    id: str = ""
    tipo: TipoDomanda
    testo: str
    opzioni: list[str] = []
    obbligatoria: bool = False


class VersioneOut(Schema):
    id: int
    modello_id: int
    nome: str
    numero: int
    domande: list[DomandaIO]
    chiede_foto: bool


class SchedaOut(Schema):
    id: int
    nome: str
    ultima: VersioneOut
    versioni: int
    usata: int  # events using one of its versions


class SchedaIn(Schema):
    nome: str
    domande: list[DomandaIO]


def _versione_out(versione) -> dict:
    return {
        "id": versione.pk,
        "modello_id": versione.modello_id,
        "nome": versione.modello.nome,
        "numero": versione.numero,
        "domande": versione.domande,
        "chiede_foto": versione.chiede_foto,
    }


def _scheda_out(modello: ModelloScheda) -> dict:
    return {
        "id": modello.pk,
        "nome": modello.nome,
        "ultima": _versione_out(modello.ultima()),
        "versioni": modello.versioni.count(),
        "usata": EventoBuonaCaccia.objects.filter(scheda__modello=modello).count(),
    }


def _gestore_schede(request) -> None:
    if not policy.puo_gestire_schede_buonacaccia(request.auth):
        raise HttpError(403, "Le schede degli eventi le preparano i capi.")


@router.get("/buonacaccia/schede", response=list[SchedaOut])
def schede(request):
    _gestore_schede(request)
    return [_scheda_out(m) for m in ModelloScheda.objects.filter(versioni__isnull=False).distinct()]


@router.post("/buonacaccia/schede", response={201: SchedaOut})
def crea_scheda(request, dati: SchedaIn):
    _gestore_schede(request)
    modello = ModelloScheda(nome=dati.nome)
    with transaction.atomic():
        _esegui(servizi.salva_scheda, modello, [d.dict() for d in dati.domande], request.auth)
    return Status(201, _scheda_out(modello))


@router.put("/buonacaccia/schede/{scheda_id}", response=SchedaOut)
def nuova_versione(request, scheda_id: int, dati: SchedaIn):
    """A change saves a new version: the events that used the old one keep it."""
    _gestore_schede(request)
    modello = get_object_or_404(ModelloScheda, pk=scheda_id)
    modello.nome = dati.nome
    with transaction.atomic():
        _esegui(servizi.salva_scheda, modello, [d.dict() for d in dati.domande], request.auth)
    return _scheda_out(modello)


# --- Events ----------------------------------------------------------------------------------


class EventoBCIn(Schema):
    titolo: str
    tipo: TipoEvento = TipoEvento.CAMPO
    inizio: DataOra
    fine: DataOra
    # Only the day: the hour sent is ignored (DEC-391).
    senza_ora_inizio: bool = False
    senza_ora_fine: bool = False
    luogo: str = ""
    descrizione: str = ""
    link: str = ""
    # The type, always (DEC-398), and its constraints as written for this event.
    tipologia_id: int
    branche: list[Branca] = []
    eta_minima: int | None = None
    eta_massima: int | None = None
    livello_minimo: int | None = None
    massimo_per_unita: int | None = None
    massimo_per_gruppo: int | None = None
    # Only these members, instead of the branches (DEC-520); None leaves them as they are.
    soci: list[int] | None = None
    # BuonaCaccia's window, always at 09:00 there (DEC-521).
    apertura_iscrizioni: date | None = None
    chiusura_iscrizioni: date | None = None


class EventoTrovato(Schema):
    id: int
    titolo: str
    inizio: datetime
    fine: datetime
    luogo: str
    formazione_capi: bool
    piccole_orme: bool
    tipologia: str
    archiviato: bool = False


def _eventi_trovati(elenco) -> list[dict]:
    return [
        {
            "id": e.pk,
            "titolo": e.titolo,
            "inizio": e.inizio,
            "fine": e.fine,
            "luogo": e.luogo,
            "tipologia": str(getattr(getattr(e, "buonacaccia", None), "tipologia", "")),
            "formazione_capi": getattr(getattr(e, "buonacaccia", None), "formazione_capi", False),
            "piccole_orme": getattr(getattr(e, "buonacaccia", None), "piccole_orme", False),
            "archiviato": bool(getattr(getattr(e, "buonacaccia", None), "archiviato_il", None)),
        }
        for e in elenco
    ]


@router.get("/buonacaccia/eventi", response=list[EventoTrovato])
def cerca_eventi(request, cerca: str = ""):
    """Before creating one: the event may already be there (DEC-158)."""
    if not policy.puo_creare_evento_buonacaccia(request.auth):
        raise HttpError(403, "Non puoi registrare eventi su BuonaCaccia.")
    return _eventi_trovati(servizi.cerca_eventi(cerca)[:30])


def _alle(momento: datetime, ore: int, minuti: int) -> datetime:
    locale = timezone.localtime(momento)
    return locale.replace(hour=ore, minute=minuti, second=0, microsecond=0)


def _compila(evento: Evento, dettagli: EventoBuonaCaccia, dati: EventoBCIn) -> None:
    evento.titolo = dati.titolo.strip()
    evento.tipo = dati.tipo
    evento.inizio = dati.inizio
    evento.fine = dati.fine
    evento.senza_ora_inizio = dati.senza_ora_inizio
    evento.senza_ora_fine = dati.senza_ora_fine
    if dati.senza_ora_inizio:
        evento.inizio = _alle(dati.inizio, 0, 0)
    if dati.senza_ora_fine:
        evento.fine = _alle(dati.fine, 23, 59)
    evento.luogo = dati.luogo.strip()
    evento.descrizione = dati.descrizione.strip()
    dettagli.link = dati.link.strip()
    tipologia = get_object_or_404(TipologiaBuonaCaccia, pk=dati.tipologia_id)
    if not tipologia.attiva and tipologia.pk != dettagli.tipologia_id:
        raise HttpError(400, "Questo tipo di evento non è più attivo: scegline un altro.")
    servizi.applica_tipologia(dettagli, tipologia)
    for campo in Vincoli.CAMPI_VINCOLI:
        setattr(dettagli, campo, getattr(dati, campo))
    dettagli.apertura_iscrizioni = dati.apertura_iscrizioni
    dettagli.chiusura_iscrizioni = dati.chiusura_iscrizioni


def _soci(request, dati: EventoBCIn) -> list[Persona] | None:
    """The members chosen (DEC-520): only a capo chooses them, among the group's members."""
    if dati.soci is None:
        return None
    if not policy.puo_scegliere_soci_buonacaccia(request.auth):
        raise HttpError(403, "Solo i capi scelgono i soci che possono iscriversi.")
    scelti = list(servizi.soci_del_gruppo().filter(pk__in=set(dati.soci)))
    if len(scelti) != len(set(dati.soci)):
        raise HttpError(400, "Si possono scegliere solo i soci del gruppo.")
    return scelti


@router.post("/buonacaccia/eventi", response={201: EventoTrovato})
def crea_evento(request, dati: EventoBCIn):
    if not policy.puo_creare_evento_buonacaccia(request.auth):
        raise HttpError(403, "Non puoi registrare eventi su BuonaCaccia.")
    evento, dettagli = Evento(), EventoBuonaCaccia()
    _compila(evento, dettagli, dati)
    _esegui(servizi.salva_evento, evento, dettagli, request.auth, _soci(request, dati))
    return Status(201, _eventi_trovati([evento])[0])


def _evento(request, evento_id: int) -> Evento:
    """An external event the user may see, or one they could join."""
    evento = get_object_or_404(Evento, pk=evento_id, livello=Livello.ESTERNO)
    if policy.eventi_visibili(request.auth).filter(pk=evento.pk).exists():
        return evento
    if policy.puo_creare_evento_buonacaccia(request.auth):
        return evento
    raise HttpError(404, "Evento non trovato.")


def _gestore_evento(request, evento: Evento) -> None:
    if not policy.puo_gestire_evento_buonacaccia(request.auth, evento):
        raise HttpError(403, "L'evento lo gestisce chi ha iscritto i partecipanti.")


def _solo_titolo_date_e_pagina(
    evento: Evento, dettagli: EventoBuonaCaccia, dati: EventoBCIn
) -> None:
    """Who created the event and is not a capo (DEC-585): kind, type and constraints decide who
    of the others may take part, so they stay as they are. Place, notes and the days the
    registrations open and close count as the page's data [da verificare]."""
    attuali = {campo: getattr(dettagli, campo) for campo in Vincoli.CAMPI_VINCOLI}
    chiesti = {campo: getattr(dati, campo) for campo in Vincoli.CAMPI_VINCOLI}
    if (
        dati.tipo != evento.tipo
        or dati.tipologia_id != dettagli.tipologia_id
        or sorted(chiesti.pop("branche")) != sorted(attuali.pop("branche"))
        or chiesti != attuali
    ):
        raise HttpError(403, "Il tipo di evento e chi può iscriversi li cambiano i capi.")


@router.put("/buonacaccia/eventi/{evento_id}", response=EventoTrovato)
def modifica_evento(request, evento_id: int, dati: EventoBCIn):
    evento = _evento(request, evento_id)
    if not policy.puo_modificare_evento_buonacaccia(request.auth, evento):
        raise HttpError(403, "L'evento lo gestisce chi ha iscritto i partecipanti.")
    dettagli = servizi.dettagli(evento)
    if not policy.puo_gestire_evento_buonacaccia(request.auth, evento):
        _solo_titolo_date_e_pagina(evento, dettagli, dati)

    def quando() -> tuple:
        return (
            evento.inizio,
            evento.fine,
            evento.senza_ora_inizio,
            evento.senza_ora_fine,
            evento.luogo,
        )

    prima = quando()
    _compila(evento, dettagli, dati)
    _esegui(servizi.salva_evento, evento, dettagli, request.auth, _soci(request, dati))
    if quando() != prima:
        transaction.on_commit(lambda: avvisi_eventi.modificato(evento))
    return _eventi_trovati([evento])[0]


class SocioScelto(Schema):
    id: int
    nome: str
    cognome: str
    unita: str


@router.get("/buonacaccia/soci", response=list[SocioScelto])
def soci_selezionabili(request):
    """Who may be chosen for an event open only to some members (DEC-520)."""
    if not policy.puo_scegliere_soci_buonacaccia(request.auth):
        raise HttpError(403, "Solo i capi scelgono i soci che possono iscriversi.")
    return con_unita(servizi.soci_del_gruppo().order_by("cognome", "nome"))


# --- Types of event and their constraints (DEC-398) ----------------------------------------


class TipologiaOut(Schema):
    id: int
    codice: str
    nome: str
    categoria: str
    categoria_nome: str
    attiva: bool
    altro: bool
    branche: list[str]
    eta_minima: int | None
    eta_massima: int | None
    livello_minimo: int | None
    massimo_per_unita: int | None
    massimo_per_gruppo: int | None
    eventi: int


class TipologiaIn(Schema):
    nome: str
    categoria: CategoriaBuonaCaccia
    attiva: bool = True
    branche: list[Branca] = []
    eta_minima: int | None = None
    eta_massima: int | None = None
    livello_minimo: int | None = None
    massimo_per_unita: int | None = None
    massimo_per_gruppo: int | None = None


def _tipologia_out(t: TipologiaBuonaCaccia) -> dict:
    return {
        "id": t.pk,
        "codice": t.codice,
        "nome": t.nome,
        "categoria": t.categoria,
        "categoria_nome": t.get_categoria_display(),
        "attiva": t.attiva,
        "altro": t.altro,
        **{campo: getattr(t, campo) for campo in Vincoli.CAMPI_VINCOLI},
        "eventi": t.eventi.count(),
    }


def _gestore_tipologie(request) -> None:
    if not policy.puo_gestire_tipologie_buonacaccia(request.auth):
        raise HttpError(403, "I tipi di evento li gestiscono i capi.")


@router.get("/buonacaccia/tipologie", response=list[TipologiaOut])
def tipologie(request, tutte: bool = False):
    """For an event, the active types of the group's branches; `tutte` for the capi who
    manage them."""
    if tutte:
        _gestore_tipologie(request)
        elenco = TipologiaBuonaCaccia.objects.all()
    elif policy.puo_creare_evento_buonacaccia(request.auth):
        elenco = servizi.tipologie_proponibili()
    else:
        raise HttpError(403, "Non puoi registrare eventi su BuonaCaccia.")
    return [_tipologia_out(t) for t in elenco]


def _compila_tipologia(tipologia: TipologiaBuonaCaccia, dati: TipologiaIn) -> None:
    if dati.categoria == CategoriaBuonaCaccia.ALTRO and not tipologia.altro:
        raise HttpError(400, "Scegli la categoria: «Altro» c'è già.")
    if tipologia.altro and dati.categoria != CategoriaBuonaCaccia.ALTRO:
        raise HttpError(400, "«Altro» resta nella sua categoria.")
    if tipologia.altro and not dati.attiva:
        raise HttpError(400, "«Altro» serve per gli eventi senza un tipo: resta attivo.")
    tipologia.nome = dati.nome.strip()
    tipologia.categoria = dati.categoria
    tipologia.attiva = dati.attiva
    for campo in Vincoli.CAMPI_VINCOLI:
        setattr(tipologia, campo, getattr(dati, campo))


@router.post("/buonacaccia/tipologie", response={201: TipologiaOut})
def crea_tipologia(request, dati: TipologiaIn):
    _gestore_tipologie(request)
    tipologia = TipologiaBuonaCaccia()
    _compila_tipologia(tipologia, dati)
    _esegui(servizi.salva_tipologia, tipologia)
    return Status(201, _tipologia_out(tipologia))


@router.put("/buonacaccia/tipologie/{tipologia_id}", response=TipologiaOut)
def modifica_tipologia(request, tipologia_id: int, dati: TipologiaIn):
    """New constraints apply to the events created afterwards: those already there keep
    theirs."""
    _gestore_tipologie(request)
    tipologia = get_object_or_404(TipologiaBuonaCaccia, pk=tipologia_id)
    _compila_tipologia(tipologia, dati)
    _esegui(servizi.salva_tipologia, tipologia)
    return _tipologia_out(tipologia)


@router.delete("/buonacaccia/tipologie/{tipologia_id}", response={204: None})
def elimina_tipologia(request, tipologia_id: int):
    _gestore_tipologie(request)
    _esegui(servizi.elimina_tipologia, get_object_or_404(TipologiaBuonaCaccia, pk=tipologia_id))
    return Status(204, None)


# --- One event with its registrations ------------------------------------------------------


class QuotaIscrizione(Schema):
    id: int
    importo: Decimal
    scadenza: date
    dovuto: Decimal
    pagato: Decimal
    residuo: Decimal
    annullata: bool


class IscrizioneOut(Schema):
    id: int
    evento_id: int
    evento: str
    inizio: datetime
    persona_id: int
    persona: str
    stato: StatoIscrizione
    stato_nome: str
    attiva: bool
    iscritto_il: date
    scadenza: date
    limite_cancellazione: date
    cancellata_il: date | None
    link_gestione: str | None  # None: not for this user (DEC-159)
    modo_liberatoria: ModoLiberatoria
    scadenza_liberatoria: date
    scadenza_liberatoria_fissata: bool
    liberatoria_da_firmare: bool
    liberatoria_firmata: bool
    liberatoria_ricevuta_il: date | None
    liberatoria_caricata_il: date | None
    esito_liberatoria: str
    motivo_rigetto: str
    risposte: dict
    risposte_il: datetime | None
    risposte_mancanti: list[str]
    # What is still to do on BuonaCaccia: liberatoria, scheda, pagamento (DEC-394).
    mancanti: list[str]
    foto: bool
    # None: capi only, and not in the list of the registrations to follow, which does not
    # show it: every reading goes to the access log (DEC-592).
    presentazione: str | None
    # Piccole Orme: what does not fit (lived before, not in Responsabilità, too short).
    avvisi: list[str]
    scheda_inviata_il: date | None
    # The filled-in form in PDF took the place of the answers (DEC-597); who may read it.
    scheda_pdf: bool
    vede_scheda_pdf: bool
    pagata_il: date | None
    quota: QuotaIscrizione | None
    puo_gestire: bool
    puo_rispondere: bool  # the family: release form, answers
    puo_scrivere_scheda: bool  # answers and photo: the family or who manages it
    puo_togliere_quota: bool


def _quota_out(quota) -> dict | None:
    if quota is None:
        return None
    return {
        "id": quota.pk,
        "importo": quota.importo,
        "scadenza": quota.scadenza,
        "dovuto": quota.dovuto,
        "pagato": quota.pagato,
        "residuo": quota.residuo,
        "annullata": quota.annullata_il is not None,
    }


def _iscrizione_out(request, i: IscrizioneBuonaCaccia, con_presentazione: bool = True) -> dict:
    user = request.auth
    persona = i.partecipazione.persona
    con_presentazione = con_presentazione and policy.vede_presentazione_buonacaccia(user)
    if con_presentazione and i.presentazione:
        registra_letture(request, [persona], Categoria.BUONACACCIA)  # DEC-592
    evento = i.partecipazione.evento
    gestisce = policy.puo_gestire_iscrizione_buonacaccia(user, persona)
    return {
        "id": i.pk,
        "evento_id": evento.pk,
        "evento": evento.titolo,
        "inizio": evento.inizio,
        "persona_id": persona.pk,
        "persona": _nome(persona),
        "stato": i.stato,
        "stato_nome": i.get_stato_display(),
        "attiva": i.attiva,
        "iscritto_il": i.iscritto_il,
        "scadenza": i.scadenza,
        "limite_cancellazione": i.limite_cancellazione,
        "cancellata_il": i.cancellata_il,
        "link_gestione": i.link_gestione if gestisce else None,
        "modo_liberatoria": i.modo_liberatoria,
        "scadenza_liberatoria": i.scadenza_della_liberatoria,
        "scadenza_liberatoria_fissata": i.scadenza_liberatoria is not None,
        "liberatoria_da_firmare": bool(i.liberatoria_da_firmare),
        "liberatoria_firmata": bool(i.liberatoria_firmata),
        "liberatoria_ricevuta_il": i.liberatoria_ricevuta_il,
        "liberatoria_caricata_il": i.liberatoria_caricata_il,
        "esito_liberatoria": i.esito_liberatoria,
        "motivo_rigetto": i.motivo_rigetto,
        "risposte": i.risposte,
        "risposte_il": i.risposte_il,
        "risposte_mancanti": servizi.risposte_mancanti(i),
        "mancanti": servizi.mancanti(i),
        "foto": bool(i.foto),
        "presentazione": i.presentazione if con_presentazione else None,
        "scheda_inviata_il": i.scheda_inviata_il,
        "scheda_pdf": bool(i.scheda_pdf),
        "vede_scheda_pdf": bool(i.scheda_pdf) and policy.vede_presentazione_buonacaccia(user),
        "pagata_il": i.pagata_il,
        "quota": _quota_out(i.quota),
        "puo_gestire": gestisce,
        "puo_rispondere": policy.puo_rispondere_scheda(user, persona),
        "puo_scrivere_scheda": policy.puo_scrivere_scheda(user, persona),
        "puo_togliere_quota": gestisce and servizi.puo_togliere_quota(i),
        "avvisi": servizi.avvisi_piccole_orme(i) if gestisce else [],
    }


class AdultoOut(Schema):
    persona_id: int
    persona: str
    partecipa: bool
    quota_versata: Decimal | None
    # Paid by the group, an outflow in the cash book (DEC-474).
    pagata_dal_gruppo: bool = False
    puo_far_pagare_al_gruppo: bool = False
    puo_modificare: bool
    # A training level missing from BuonaStrada (DEC-398).
    avvisi: list[str] = []


class CapoUnitaBC(Schema):
    id: int
    nome: str


class VoceDaIscrivere(Schema):
    """One person to register on BuonaCaccia, or registered, with how it went (DEC-565)."""

    id: int
    persona_id: int
    persona: str
    unita: str
    e_capo: bool
    minorenne: bool
    codice_socio: str
    # Who is not a capo: whose codice socio BuonaCaccia asks, and who else it may be.
    capo_unita_id: int | None
    capo_unita: str
    capo_unita_codice: str
    capi_unita: list[CapoUnitaBC]
    esito: str
    esito_nome: str
    esito_il: date | None
    # The problem met and what is being done (DEC-568).
    nota: str
    avvisi: list[str]


class DettaglioBC(Schema):
    id: int
    titolo: str
    tipo: TipoEvento
    inizio: datetime
    fine: datetime
    senza_ora_inizio: bool
    senza_ora_fine: bool
    luogo: str
    descrizione: str
    link: str
    annullato: bool
    formazione_capi: bool
    piccole_orme: bool
    tipo_campo: str
    tipo_campo_nome: str
    specifica: str
    tipologia_id: int
    tipologia: str
    branche: list[str]
    branche_nomi: list[str]
    eta_minima: int | None
    eta_massima: int | None
    livello_minimo: int | None
    massimo_per_unita: int | None
    massimo_per_gruppo: int | None
    # Open only to some members (DEC-520); their names only to who may choose them.
    solo_soci_scelti: bool
    soci: list[SocioScelto]
    apertura_iscrizioni: date | None
    chiusura_iscrizioni: date | None
    # Registering today is outside BuonaCaccia's window: only a warning (DEC-521).
    fuori_dalle_iscrizioni: str | None
    # Past a maximum: a warning, never a refusal (DEC-398).
    avvisi: list[str]
    # Why the user may not add themself, when the constraints say no.
    non_puoi_partecipare: str | None
    scheda: VersioneOut | None
    iscrizioni: list[IscrizioneOut]
    adulti: list[AdultoOut]
    puo_gestire: bool
    puo_modificare: bool  # title, dates and page, also who created it (DEC-585)
    puo_iscrivere: bool
    puo_partecipare: bool  # an adult may add themself
    # Who is to be registered and who gets the reminders (DEC-565): capi only.
    da_iscrivere: list[VoceDaIscrivere] = []
    destinatari_promemoria: list[SocioScelto] = []
    puo_gestire_da_iscrivere: bool = False
    # Out of the capi's calendar and lists: nobody goes (DEC-567).
    archiviato: bool = False
    puo_archiviare: bool = False


def _iscrizioni_visibili(user, evento: Evento):
    elenco = IscrizioneBuonaCaccia.objects.filter(partecipazione__evento=evento).select_related(
        "partecipazione__persona", "partecipazione__evento", "quota__tipo"
    )
    return [
        i
        for i in elenco.order_by("partecipazione__persona__cognome")
        if policy.puo_vedere_iscrizione_buonacaccia(user, i.partecipazione.persona)
    ]


def _dettaglio(request, evento: Evento) -> dict:
    user = request.auth
    dettagli = servizi.dettagli(evento)
    con_iscrizione = IscrizioneBuonaCaccia.objects.filter(partecipazione__evento=evento).values(
        "partecipazione_id"
    )
    adulti = []
    for p in (
        evento.partecipazioni.exclude(pk__in=con_iscrizione)
        .select_related("persona")
        .order_by("persona__cognome")
    ):
        propria = policy.persona_di(user)
        if not (policy.e_capo(user) or (propria is not None and propria.pk == p.persona_id)):
            continue
        quota = getattr(p, "quota_formazione", None)
        adulti.append(
            {
                "persona_id": p.persona_id,
                "persona": _nome(p.persona),
                "partecipa": p.stato == StatoPartecipazione.INVITATO,
                # Not what others paid, for a capo in attesa (DEC-149) [da verificare].
                "quota_versata": (
                    quota.importo if quota and policy.puo_vedere_quote(user, p.persona) else None
                ),
                "pagata_dal_gruppo": bool(quota and quota.uscita_id),
                "puo_far_pagare_al_gruppo": policy.puo_gestire_casse(user),
                "puo_modificare": policy.puo_segnare_partecipazione_esterna(user, p.persona),
                "avvisi": servizi.avvisi_persona(evento, p.persona),
            }
        )
    propria = policy.persona_di(user)
    prepara = policy.puo_gestire_da_iscrivere(user)
    return {
        "id": evento.pk,
        "titolo": evento.titolo,
        "tipo": evento.tipo,
        "inizio": evento.inizio,
        "fine": evento.fine,
        "senza_ora_inizio": evento.senza_ora_inizio,
        "senza_ora_fine": evento.senza_ora_fine,
        "luogo": evento.luogo,
        "descrizione": evento.descrizione,
        "link": dettagli.link,
        "annullato": evento.annullato_il is not None,
        "formazione_capi": dettagli.formazione_capi,
        "piccole_orme": dettagli.piccole_orme,
        "tipo_campo": dettagli.tipo_campo,
        "tipo_campo_nome": dettagli.tipo_campo_testo if dettagli.tipo_campo else "",
        "specifica": dettagli.specifica,
        "tipologia_id": dettagli.tipologia_id,
        "tipologia": str(dettagli.tipologia),
        **{campo: getattr(dettagli, campo) for campo in Vincoli.CAMPI_VINCOLI},
        "branche_nomi": [Branca(b).label for b in dettagli.branche],
        "solo_soci_scelti": dettagli.soci.exists(),
        "soci": (
            con_unita(dettagli.soci.order_by("cognome", "nome"))
            if policy.puo_scegliere_soci_buonacaccia(user)
            else []
        ),
        "apertura_iscrizioni": dettagli.apertura_iscrizioni,
        "chiusura_iscrizioni": dettagli.chiusura_iscrizioni,
        "fuori_dalle_iscrizioni": servizi.fuori_dalle_iscrizioni(evento, servizi.oggi()),
        "avvisi": servizi.avvisi_massimi(evento) if policy.e_capo(user) else [],
        "non_puoi_partecipare": (
            servizi.motivo_esclusione(evento, propria) if propria is not None else None
        ),
        "scheda": _versione_out(dettagli.scheda) if dettagli.scheda else None,
        "iscrizioni": [_iscrizione_out(request, i) for i in _iscrizioni_visibili(user, evento)],
        "adulti": adulti,
        "puo_gestire": policy.puo_gestire_evento_buonacaccia(user, evento),
        "puo_modificare": policy.puo_modificare_evento_buonacaccia(user, evento),
        "puo_iscrivere": policy.puo_registrare_iscrizioni_buonacaccia(user),
        "puo_partecipare": (
            propria is not None and policy.puo_segnare_partecipazione_esterna(user, propria)
        ),
        "da_iscrivere": da_iscrivere.voci_evento(evento) if prepara else [],
        "destinatari_promemoria": (
            con_unita(dettagli.destinatari_promemoria.order_by("cognome", "nome"))
            if prepara
            else []
        ),
        "puo_gestire_da_iscrivere": prepara,
        "archiviato": prepara and dettagli.archiviato_il is not None,
        "puo_archiviare": (
            prepara and dettagli.archiviato_il is None and archivio.si_puo_archiviare(evento)
        ),
    }


@router.get("/buonacaccia/eventi/{evento_id}", response=DettaglioBC)
def dettaglio(request, evento_id: int):
    return _dettaglio(request, _evento(request, evento_id))


class SchedaEventoIn(Schema):
    versione_id: int | None


@router.put("/buonacaccia/eventi/{evento_id}/scheda", response=DettaglioBC)
def scheda_evento(request, evento_id: int, dati: SchedaEventoIn):
    """The form of the event: a saved version, the same for every participant."""
    from .models import VersioneScheda

    evento = _evento(request, evento_id)
    _gestore_evento(request, evento)
    dettagli = servizi.dettagli(evento)
    dettagli.scheda = (
        get_object_or_404(VersioneScheda, pk=dati.versione_id) if dati.versione_id else None
    )
    dettagli.save()
    return _dettaglio(request, evento)


# --- Who is to be registered (DEC-565) -----------------------------------------------------


class EventoDaIscrivere(Schema):
    id: int
    titolo: str
    inizio: datetime
    fine: datetime
    luogo: str
    tipologia: str
    link: str
    apertura_iscrizioni: date | None
    chiusura_iscrizioni: date | None
    avvisi: list[str]
    persone: list[VoceDaIscrivere]


class CandidatoOut(Schema):
    id: int
    nome: str
    cognome: str
    unita: str
    e_capo: bool
    # Empty for a capo, and for who is in a unit without one in office.
    capi_unita: list[CapoUnitaBC]


class EsclusoOut(Schema):
    id: int
    nome: str
    cognome: str
    unita: str
    motivo: str


class SceltaDaIscrivere(Schema):
    persona_id: int
    capo_unita_id: int | None = None


class DaIscrivereIn(Schema):
    persone: list[SceltaDaIscrivere]


class CambiaCapoUnitaIn(Schema):
    capo_unita_id: int


class EsitoIscrizioneIn(Schema):
    esito: EsitoIscrizione
    # The day of the registration on BuonaCaccia; today when left out.
    il: date | None = None
    # Required with «Problemi con l'iscrizione» (DEC-568).
    nota: str = Field("", max_length=1000)


class DestinatariIn(Schema):
    persone: list[int]


def _prepara_iscrizioni(request) -> None:
    if not policy.puo_gestire_da_iscrivere(request.auth):
        raise HttpError(403, "Chi è da iscrivere su BuonaCaccia lo preparano i capi.")


def _voce(voce_id: int) -> DaIscrivere:
    return get_object_or_404(DaIscrivere.objects.select_related("evento", "persona"), pk=voce_id)


@router.get("/buonacaccia/da-iscrivere", response=list[EventoDaIscrivere])
def elenco_da_iscrivere(request):
    """Every event with someone to register, the first to open first."""
    _prepara_iscrizioni(request)
    return da_iscrivere.elenco()


@router.get("/buonacaccia/da-iscrivere.pdf")
def elenco_da_iscrivere_pdf(request, evento: int | None = None):
    """The same list on the group's letterhead, all the events or one; never stored."""
    from . import stampa_da_iscrivere

    _prepara_iscrizioni(request)
    if evento is not None:
        get_object_or_404(Evento, pk=evento, livello=Livello.ESTERNO)
    risposta = HttpResponse(
        stampa_da_iscrivere.pdf(da_iscrivere.elenco(evento)), content_type="application/pdf"
    )
    risposta["Content-Disposition"] = 'attachment; filename="da-iscrivere-su-buonacaccia.pdf"'
    risposta["Cache-Control"] = "no-store"
    return risposta


@router.get("/buonacaccia/eventi/{evento_id}/da-iscrivere/candidati", response=list[CandidatoOut])
def candidati_da_iscrivere(request, evento_id: int):
    _prepara_iscrizioni(request)
    return da_iscrivere.candidati_con_capi(_evento(request, evento_id))


@router.get("/buonacaccia/eventi/{evento_id}/da-iscrivere/esclusi", response=list[EsclusoOut])
def esclusi_da_iscrivere(request, evento_id: int):
    """The members who may not be added, each with the reason (DEC-566)."""
    _prepara_iscrizioni(request)
    return da_iscrivere.esclusi(_evento(request, evento_id))


@router.post("/buonacaccia/eventi/{evento_id}/da-iscrivere", response={201: DettaglioBC})
def aggiungi_da_iscrivere(request, evento_id: int, dati: DaIscrivereIn):
    """All or none."""
    _prepara_iscrizioni(request)
    evento = _evento(request, evento_id)
    scelte = [(s.persona_id, s.capo_unita_id) for s in dati.persone]
    _esegui(da_iscrivere.aggiungi, evento, scelte, request.auth)
    return Status(201, _dettaglio(request, evento))


@router.put("/buonacaccia/da-iscrivere/{voce_id}", response=DettaglioBC)
def cambia_capo_unita(request, voce_id: int, dati: CambiaCapoUnitaIn):
    _prepara_iscrizioni(request)
    voce = _voce(voce_id)
    _esegui(da_iscrivere.cambia_capo_unita, voce, dati.capo_unita_id)
    return _dettaglio(request, voce.evento)


@router.delete("/buonacaccia/da-iscrivere/{voce_id}", response={204: None})
def togli_da_iscrivere(request, voce_id: int):
    _prepara_iscrizioni(request)
    _esegui(da_iscrivere.togli, _voce(voce_id))
    return Status(204, None)


@router.post("/buonacaccia/da-iscrivere/{voce_id}/esito", response=DettaglioBC)
def esito_da_iscrivere(request, voce_id: int, dati: EsitoIscrizioneIn):
    """For a minor admitted or on the waiting list the registration is born here, whoever
    the capo is; the family is told, as when the staff records it."""
    _prepara_iscrizioni(request)
    voce = _voce(voce_id)
    with transaction.atomic():
        iscrizione = _esegui(
            da_iscrivere.registra_esito,
            voce,
            dati.esito,
            dati.il or servizi.oggi(),
            request.auth,
            dati.nota,
        )
        if iscrizione is not None:
            transaction.on_commit(lambda: avvisi.iscritto(iscrizione))
    return _dettaglio(request, voce.evento)


@router.post("/buonacaccia/eventi/{evento_id}/archivia", response=DettaglioBC)
def archivia_evento(request, evento_id: int):
    """Nobody goes: out of the calendar and the lists, by hand (DEC-567)."""
    _prepara_iscrizioni(request)
    evento = _evento(request, evento_id)
    servizi.dettagli(evento)
    _esegui(archivio.archivia, evento)
    return _dettaglio(request, evento)


@router.post("/buonacaccia/eventi/{evento_id}/rimetti", response=DettaglioBC)
def rimetti_evento(request, evento_id: int):
    _prepara_iscrizioni(request)
    evento = _evento(request, evento_id)
    servizi.dettagli(evento)
    _esegui(archivio.rimetti, evento)
    return _dettaglio(request, evento)


@router.put("/buonacaccia/eventi/{evento_id}/destinatari-promemoria", response=DettaglioBC)
def destinatari_promemoria(request, evento_id: int, dati: DestinatariIn):
    _prepara_iscrizioni(request)
    evento = _evento(request, evento_id)
    _esegui(da_iscrivere.imposta_destinatari, evento, dati.persone)
    return _dettaglio(request, evento)


# --- Registrations of minors (DEC-158, DEC-159) --------------------------------------------


class IscrizioneIn(Schema):
    persona_id: int
    iscritto_il: date
    stato: StatoIscrizione = StatoIscrizione.AMMESSO
    link_gestione: str = ""
    modo_liberatoria: ModoLiberatoria = ModoLiberatoria.APP
    scadenza_liberatoria: date | None = None
    importo: Decimal | None = None
    scadenza_quota: date | None = None


class Iscrivibile(Schema):
    id: int
    nome: str
    cognome: str
    unita: str


@router.get("/buonacaccia/eventi/{evento_id}/iscrivibili", response=list[Iscrivibile])
def iscrivibili(request, evento_id: int):
    """Who the user may register (DEC-396): the minors of the units they manage, not
    already registered to the event, with their unit (DEC-395)."""
    evento = _evento(request, evento_id)
    if not policy.puo_registrare_iscrizioni_buonacaccia(request.auth):
        return []
    unita = policy.unita_da_approvare(request.auth).exclude(tipo=TipoUnita.COMUNITA_CAPI)
    membri = Appartenenza.objects.attive().filter(unita__in=unita, ruolo=RuoloAppartenenza.RAGAZZO)
    gia = IscrizioneBuonaCaccia.objects.filter(
        partecipazione__evento=evento, stato__in=ATTIVE
    ).values("partecipazione__persona_id")
    persone = (
        Persona.objects.filter(pk__in=membri.values("persona_id"))
        .exclude(pk__in=gia)
        .order_by("cognome", "nome")
    )
    # Who does not fit the branches, the age or the level is not offered (DEC-398).
    return con_unita(
        p
        for p in persone
        if p.e_minorenne()
        and policy.puo_gestire_iscrizione_buonacaccia(request.auth, p)
        and servizi.motivo_esclusione(evento, p) is None
    )


class IscrizioniIn(Schema):
    """Several registrations with the same data (DEC-396); the management link of each is
    added afterwards, as it differs for each."""

    persone: list[int]
    iscritto_il: date
    stato: StatoIscrizione = StatoIscrizione.AMMESSO
    modo_liberatoria: ModoLiberatoria = ModoLiberatoria.APP
    scadenza_liberatoria: date | None = None
    importo: Decimal | None = None
    scadenza_quota: date | None = None


@router.post(
    "/buonacaccia/eventi/{evento_id}/iscrizioni-insieme", response={201: list[IscrizioneOut]}
)
def iscrivi_insieme(request, evento_id: int, dati: IscrizioniIn):
    """All or none: who is already registered is named, and nothing is saved."""
    evento = _evento(request, evento_id)
    rifiuto = "L'iscrizione la registra lo staff dell'unità del socio."
    if not policy.puo_registrare_iscrizioni_buonacaccia(request.auth):
        raise HttpError(403, rifiuto)
    if not dati.persone:
        raise HttpError(400, "Scegli almeno una persona.")
    persone = list(Persona.objects.filter(pk__in=set(dati.persone)).order_by("cognome", "nome"))
    if len(persone) != len(set(dati.persone)):
        raise HttpError(404, "Persona non trovata.")
    visibili = policy.persone_visibili(request.auth)
    for persona in persone:
        if not policy.puo_gestire_iscrizione_buonacaccia(request.auth, persona):
            # Never the name of someone the caller may not see.
            vista = visibili.filter(pk=persona.pk).exists()
            raise HttpError(403, f"{_nome(persona)}: {rifiuto}" if vista else rifiuto)
    gia = [
        _nome(p)
        for p in persone
        if IscrizioneBuonaCaccia.objects.filter(
            partecipazione__evento=evento, partecipazione__persona=p, stato__in=ATTIVE
        ).exists()
    ]
    if gia:
        raise HttpError(400, f"Già iscritti a questo evento: {', '.join(gia)}.")
    comuni = dati.dict(exclude={"persone"})
    fatte = []
    with transaction.atomic():
        for persona in persone:
            try:
                fatte.append(servizi.iscrivi(evento, persona, request.auth, **comuni))
            except ValidationError as errore:
                raise HttpError(400, f"{_nome(persona)}: {' '.join(errore.messages)}") from errore
    for iscrizione in fatte:
        transaction.on_commit(lambda i=iscrizione: avvisi.iscritto(i))
    return Status(201, [_iscrizione_out(request, i) for i in fatte])


@router.post("/buonacaccia/eventi/{evento_id}/iscrizioni", response={201: IscrizioneOut})
def iscrivi(request, evento_id: int, dati: IscrizioneIn):
    evento = _evento(request, evento_id)
    persona = get_object_or_404(Persona, pk=dati.persona_id)
    if not policy.puo_gestire_iscrizione_buonacaccia(request.auth, persona):
        raise HttpError(403, "L'iscrizione la registra lo staff dell'unità del socio.")
    with transaction.atomic():
        iscrizione = _esegui(
            servizi.iscrivi,
            evento,
            persona,
            request.auth,
            **dati.dict(exclude={"persona_id"}),
        )
    transaction.on_commit(lambda: avvisi.iscritto(iscrizione))
    return Status(201, _iscrizione_out(request, iscrizione))


def _iscrizione(request, iscrizione_id: int) -> IscrizioneBuonaCaccia:
    iscrizione = get_object_or_404(
        IscrizioneBuonaCaccia.objects.select_related(
            "partecipazione__persona", "partecipazione__evento", "quota__tipo"
        ),
        pk=iscrizione_id,
    )
    if not policy.puo_vedere_iscrizione_buonacaccia(
        request.auth, iscrizione.partecipazione.persona
    ):
        raise HttpError(404, "Iscrizione non trovata.")
    return iscrizione


def _da_gestire(request, iscrizione_id: int) -> IscrizioneBuonaCaccia:
    iscrizione = _iscrizione(request, iscrizione_id)
    if not policy.puo_gestire_iscrizione_buonacaccia(
        request.auth, iscrizione.partecipazione.persona
    ):
        raise HttpError(403, "L'iscrizione la gestisce lo staff dell'unità del socio.")
    return iscrizione


@router.get("/buonacaccia/iscrizioni", response=list[IscrizioneOut])
def da_seguire(request, tutte: bool = False):
    """The registrations the user manages, open ones first by nearest deadline."""
    if not policy.e_capo(request.auth):
        raise HttpError(403, "Le iscrizioni su BuonaCaccia le seguono i capi.")
    elenco = IscrizioneBuonaCaccia.objects.select_related(
        "partecipazione__persona", "partecipazione__evento", "quota__tipo"
    )
    if not tutte:
        elenco = elenco.filter(
            stato__in=[StatoIscrizione.AMMESSO, StatoIscrizione.IN_ATTESA],
            partecipazione__evento__fine__gte=timezone.now(),
        )
    risultato = [
        _iscrizione_out(request, i, con_presentazione=False)
        for i in elenco
        if policy.puo_gestire_iscrizione_buonacaccia(request.auth, i.partecipazione.persona)
    ]
    return sorted(risultato, key=lambda r: (not r["attiva"], r["scadenza"]))


class AggiornaIn(Schema):
    iscritto_il: date | None = None
    stato: StatoIscrizione | None = None
    link_gestione: str | None = None
    modo_liberatoria: ModoLiberatoria | None = None
    scadenza_liberatoria: date | None = None
    # True: back to the default (2 days before the registration's deadline).
    scadenza_liberatoria_predefinita: bool = False


@router.put("/buonacaccia/iscrizioni/{iscrizione_id}", response=IscrizioneOut)
def aggiorna(request, iscrizione_id: int, dati: AggiornaIn):
    iscrizione = _da_gestire(request, iscrizione_id)
    campi = dati.dict(exclude={"scadenza_liberatoria_predefinita"})
    _esegui(servizi.aggiorna, iscrizione, **campi)
    if dati.scadenza_liberatoria_predefinita:
        iscrizione.scadenza_liberatoria = None
        iscrizione.save(update_fields=["scadenza_liberatoria", "aggiornato_il"])
    return _iscrizione_out(request, iscrizione)


class ChiudiIn(Schema):
    stato: StatoIscrizione
    il: date


@router.post("/buonacaccia/iscrizioni/{iscrizione_id}/chiudi", response=IscrizioneOut)
def chiudi(request, iscrizione_id: int, dati: ChiudiIn):
    """Cancelled on BuonaCaccia, or not admitted."""
    iscrizione = _da_gestire(request, iscrizione_id)
    _esegui(servizi.chiudi, iscrizione, dati.stato, dati.il, request.auth)
    return _iscrizione_out(request, iscrizione)


class QuotaIn(Schema):
    importo: Decimal
    scadenza: date


@router.put("/buonacaccia/iscrizioni/{iscrizione_id}/quota", response=IscrizioneOut)
def quota(request, iscrizione_id: int, dati: QuotaIn):
    iscrizione = _da_gestire(request, iscrizione_id)
    _esegui(servizi.imposta_quota, iscrizione, dati.importo, dati.scadenza, request.auth)
    return _iscrizione_out(request, iscrizione)


@router.post("/buonacaccia/iscrizioni/{iscrizione_id}/togli-quota", response=IscrizioneOut)
def togli_quota(request, iscrizione_id: int):
    iscrizione = _da_gestire(request, iscrizione_id)
    _esegui(servizi.togli_quota, iscrizione, request.auth)
    iscrizione.quota.refresh_from_db()
    return _iscrizione_out(request, iscrizione)


class PassiIn(Schema):
    """Only the fields sent change; null clears a tick."""

    liberatoria_ricevuta_il: date | None = None
    liberatoria_caricata_il: date | None = None
    scheda_inviata_il: date | None = None
    pagata_il: date | None = None
    # Where the money paid to BuonaCaccia leaves (DEC-473); default PayPal, else the bank.
    cassa_id: int | None = None


def _cassa_di_gruppo(cassa_id: int | None):
    from apps.cassa.models import CASSE_DI_GRUPPO, Cassa

    if cassa_id is None:
        return None
    return get_object_or_404(Cassa, pk=cassa_id, attiva=True, tipo__in=CASSE_DI_GRUPPO)


@router.put("/buonacaccia/iscrizioni/{iscrizione_id}/passi", response=IscrizioneOut)
def passi(request, iscrizione_id: int, dati: PassiIn):
    iscrizione = _da_gestire(request, iscrizione_id)
    date_ = dati.dict(exclude_unset=True)
    cassa = _cassa_di_gruppo(date_.pop("cassa_id", None))
    _esegui(servizi.segna_passi, iscrizione, request.auth, cassa, **date_)
    return _iscrizione_out(request, iscrizione)


class EsitoIn(Schema):
    esito: EsitoLiberatoria
    motivo: str = ""


@router.post("/buonacaccia/iscrizioni/{iscrizione_id}/esito-liberatoria", response=IscrizioneOut)
def esito(request, iscrizione_id: int, dati: EsitoIn):
    iscrizione = _da_gestire(request, iscrizione_id)
    _esegui(servizi.esito_liberatoria, iscrizione, dati.esito, dati.motivo)
    if dati.esito == EsitoLiberatoria.RIGETTATA:
        transaction.on_commit(lambda: avvisi.liberatoria_rigettata(iscrizione))
    return _iscrizione_out(request, iscrizione)


# --- Release form files (DEC-160) ----------------------------------------------------------


@router.post("/buonacaccia/iscrizioni/{iscrizione_id}/liberatoria", response=IscrizioneOut)
def carica_da_firmare(request, iscrizione_id: int, file: File[UploadedFile]):
    """The staff uploads the PDF BuonaCaccia sent; the family is told."""
    iscrizione = _da_gestire(request, iscrizione_id)
    _esegui(servizi.carica_da_firmare, iscrizione, file)
    transaction.on_commit(lambda: avvisi.liberatoria_da_firmare(iscrizione))
    return _iscrizione_out(request, iscrizione)


@router.post("/buonacaccia/iscrizioni/{iscrizione_id}/liberatoria-firmata", response=IscrizioneOut)
def carica_firmata(request, iscrizione_id: int, file: File[UploadedFile]):
    iscrizione = _iscrizione(request, iscrizione_id)
    persona = iscrizione.partecipazione.persona
    if not (
        policy.puo_rispondere_scheda(request.auth, persona)
        or policy.puo_gestire_iscrizione_buonacaccia(request.auth, persona)
    ):
        raise HttpError(403, "La liberatoria firmata la carica la famiglia.")
    _esegui(servizi.carica_firmata, iscrizione, file)
    return _iscrizione_out(request, iscrizione)


def _scarica(request, iscrizione: IscrizioneBuonaCaccia, campo: str, nome: str, tipo: str):
    persona = iscrizione.partecipazione.persona
    famiglia = policy.puo_rispondere_scheda(request.auth, persona)
    if not (famiglia or policy.puo_gestire_iscrizione_buonacaccia(request.auth, persona)):
        raise HttpError(403, "La liberatoria la vedono la famiglia e chi gestisce l'iscrizione.")
    file = getattr(iscrizione, campo)
    if not file:
        raise HttpError(404, "Nessun file.")
    registra_letture(request, [persona], Categoria.MODULI)  # DEC-592
    return FileResponse(file.open("rb"), content_type=tipo, filename=nome)


@router.get("/buonacaccia/iscrizioni/{iscrizione_id}/liberatoria")
def scarica_da_firmare(request, iscrizione_id: int):
    iscrizione = _iscrizione(request, iscrizione_id)
    return _scarica(
        request, iscrizione, "liberatoria_da_firmare", "liberatoria.pdf", "application/pdf"
    )


@router.get("/buonacaccia/iscrizioni/{iscrizione_id}/liberatoria-firmata")
def scarica_firmata(request, iscrizione_id: int):
    iscrizione = _iscrizione(request, iscrizione_id)
    estensione = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}.get(
        iscrizione.tipo_firmata, "pdf"
    )
    return _scarica(
        request,
        iscrizione,
        "liberatoria_firmata",
        f"liberatoria-firmata.{estensione}",
        iscrizione.tipo_firmata or "application/pdf",
    )


# --- Answers, photo, presentation (DEC-161, DEC-162) --------------------------------------


class RisposteIn(Schema):
    risposte: dict


def _famiglia(request, iscrizione: IscrizioneBuonaCaccia) -> None:
    if not policy.puo_scrivere_scheda(request.auth, iscrizione.partecipazione.persona):
        raise HttpError(
            403, "Alla scheda rispondono il socio, i genitori o chi gestisce l'iscrizione."
        )


@router.put("/buonacaccia/iscrizioni/{iscrizione_id}/risposte", response=IscrizioneOut)
def risposte(request, iscrizione_id: int, dati: RisposteIn):
    iscrizione = _iscrizione(request, iscrizione_id)
    _famiglia(request, iscrizione)
    _esegui(servizi.rispondi, iscrizione, dati.risposte, request.auth)
    return _iscrizione_out(request, iscrizione)


@router.post("/buonacaccia/iscrizioni/{iscrizione_id}/foto", response=IscrizioneOut)
def carica_foto(request, iscrizione_id: int, file: File[UploadedFile]):
    iscrizione = _iscrizione(request, iscrizione_id)
    _famiglia(request, iscrizione)
    _esegui(servizi.carica_foto, iscrizione, file, request.auth)
    return _iscrizione_out(request, iscrizione)


@router.post("/buonacaccia/iscrizioni/{iscrizione_id}/foto-profilo", response=IscrizioneOut)
def usa_foto_profilo(request, iscrizione_id: int):
    """The profile photo, if there is one, instead of a new one (DEC-162)."""
    iscrizione = _iscrizione(request, iscrizione_id)
    _famiglia(request, iscrizione)
    attuale = iscrizione.partecipazione.persona.foto_profilo.first()
    if attuale is None:
        raise HttpError(400, "Non c'è ancora una foto profilo.")
    attuale.file.open("rb")
    try:
        _esegui(servizi.carica_foto, iscrizione, attuale.file, request.auth)
    finally:
        attuale.file.close()
    return _iscrizione_out(request, iscrizione)


@router.get("/buonacaccia/iscrizioni/{iscrizione_id}/foto")
def scarica_foto(request, iscrizione_id: int):
    """The JPEG ready for BuonaCaccia."""
    iscrizione = _iscrizione(request, iscrizione_id)
    if not iscrizione.foto:
        raise HttpError(404, "Nessuna foto.")
    persona = iscrizione.partecipazione.persona
    registra_letture(request, [persona], Categoria.BUONACACCIA)  # DEC-592
    nome = f"foto-{persona.cognome}-{persona.nome}.jpg".replace(" ", "-").lower()
    return FileResponse(iscrizione.foto.open("rb"), content_type="image/jpeg", filename=nome)


class TestoIn(Schema):
    testo: str


@router.put("/buonacaccia/iscrizioni/{iscrizione_id}/presentazione", response=IscrizioneOut)
def presentazione(request, iscrizione_id: int, dati: TestoIn):
    iscrizione = _da_gestire(request, iscrizione_id)
    iscrizione.presentazione = dati.testo.strip()
    iscrizione.save(update_fields=["presentazione", "aggiornato_il"])
    return _iscrizione_out(request, iscrizione)


@router.post("/buonacaccia/iscrizioni/{iscrizione_id}/scheda-pdf", response=IscrizioneOut)
def carica_scheda_pdf(request, iscrizione_id: int, file: File[UploadedFile]):
    iscrizione = _da_gestire(request, iscrizione_id)
    _esegui(servizi.carica_scheda_pdf, iscrizione, file)
    return _iscrizione_out(request, iscrizione)


@router.delete("/buonacaccia/iscrizioni/{iscrizione_id}/scheda-pdf", response=IscrizioneOut)
def togli_scheda_pdf(request, iscrizione_id: int):
    iscrizione = _da_gestire(request, iscrizione_id)
    _esegui(servizi.togli_scheda_pdf, iscrizione)
    return _iscrizione_out(request, iscrizione)


@router.get("/buonacaccia/iscrizioni/{iscrizione_id}/scheda-pdf")
def scarica_scheda_pdf(request, iscrizione_id: int):
    """Read like the staff's presentation, which may be in it (DEC-597)."""
    iscrizione = _iscrizione(request, iscrizione_id)
    if not policy.vede_presentazione_buonacaccia(request.auth):
        raise HttpError(403, "La scheda in PDF la vedono solo i capi.")
    if not iscrizione.scheda_pdf:
        raise HttpError(404, "Nessun file.")
    persona = iscrizione.partecipazione.persona
    registra_letture(request, [persona], Categoria.BUONACACCIA)
    return FileResponse(
        iscrizione.scheda_pdf.open("rb"), content_type="application/pdf", filename="scheda.pdf"
    )


class RigaRiepilogo(Schema):
    domanda: str
    tipo: TipoDomanda
    risposta: str


class RiepilogoOut(Schema):
    persona: str
    righe: list[RigaRiepilogo]
    presentazione: str
    foto: bool


@router.get("/buonacaccia/iscrizioni/{iscrizione_id}/riepilogo", response=RiepilogoOut)
def riepilogo(request, iscrizione_id: int):
    """Answers and presentation to copy on BuonaCaccia in one go (DEC-161)."""
    iscrizione = _da_gestire(request, iscrizione_id)
    if iscrizione.presentazione:
        registra_letture(request, [iscrizione.partecipazione.persona], Categoria.BUONACACCIA)
    return {
        "persona": _nome(iscrizione.partecipazione.persona),
        "righe": servizi.riepilogo(iscrizione),
        "presentazione": iscrizione.presentazione,
        "foto": bool(iscrizione.foto),
    }


# --- Adults and capi training (DEC-164) ---------------------------------------------------


class PartecipazioneIn(Schema):
    persona_id: int
    partecipa: bool = True
    quota_versata: Decimal | None = None
    # The group pays the training fee (DEC-474): who keeps the group's cash; None = as it is.
    pagata_dal_gruppo: bool | None = None
    cassa_id: int | None = None


@router.put("/buonacaccia/eventi/{evento_id}/partecipanti", response=DettaglioBC)
def partecipante(request, evento_id: int, dati: PartecipazioneIn):
    """An adult records their own participation (or the staff for them), and for a
    capi training camp the fee they paid."""
    evento = _evento(request, evento_id)
    persona = get_object_or_404(Persona, pk=dati.persona_id)
    if not policy.puo_segnare_partecipazione_esterna(request.auth, persona):
        raise HttpError(403, "Non puoi segnare la partecipazione di questa persona.")
    if dati.pagata_dal_gruppo is not None and not policy.puo_gestire_casse(request.auth):
        raise HttpError(403, "Se paga il gruppo lo segnano i capigruppo e il tesoriere di gruppo.")
    with transaction.atomic():
        if dati.partecipa:
            _esegui(
                servizi.segna_partecipazione,
                evento,
                persona,
                request.auth,
                dati.quota_versata,
                dati.pagata_dal_gruppo,
                _cassa_di_gruppo(dati.cassa_id),
            )
        else:
            _esegui(servizi.togli_partecipazione, evento, persona)
    return _dettaglio(request, evento)


class FormazioneOut(Schema):
    persona_id: int
    persona: str
    evento_id: int
    evento: str
    dal: date
    al: date
    luogo: str
    tipo_campo: str
    quota_versata: Decimal | None


def _anno(anno: int | None) -> int:
    return anno or AnnoAssociativo.corrente().anno_fine


@router.get("/buonacaccia/formazione", response=list[FormazioneOut])
def formazione(request, anno: int | None = None):
    if not policy.puo_vedere_formazione_capi(request.auth):
        raise HttpError(403, "L'elenco per la Zona lo vedono i capigruppo.")
    return servizi.formazione_capi(_anno(anno))


@router.get("/buonacaccia/formazione.xlsx")
def formazione_xlsx(request, anno: int | None = None):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    if not policy.puo_vedere_formazione_capi(request.auth):
        raise HttpError(403, "L'elenco per la Zona lo vedono i capigruppo.")
    anno = _anno(anno)
    libro = Workbook()
    foglio = libro.active
    foglio.title = "Formazione capi"
    aggiungi(foglio, ["Capo", "Evento", "Dal", "Al", "Località", "Tipo di campo", "Quota versata"])
    for cella in foglio[1]:
        cella.font = Font(bold=True)
    for r in servizi.formazione_capi(anno):
        aggiungi(
            foglio,
            [
                r["persona"],
                r["evento"],
                r["dal"],
                r["al"],
                r["luogo"],
                r["tipo_campo"],
                r["quota_versata"],
            ],
        )
    for colonna in foglio.columns:
        larghezza = max(len(str(c.value or "")) for c in colonna)
        foglio.column_dimensions[colonna[0].column_letter].width = min(larghezza + 2, 50)
    uscita = io.BytesIO()
    libro.save(uscita)
    risposta = HttpResponse(uscita.getvalue(), content_type=XLSX)
    nome = f"formazione-capi-{AnnoAssociativo(anno).etichetta.replace('/', '-')}.xlsx"
    risposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    return risposta
