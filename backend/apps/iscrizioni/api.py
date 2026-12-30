"""Joining from the app: codes, requests, approval (DEC-120…DEC-127)."""

import io
from dataclasses import asdict
from datetime import date, datetime

import segno
from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import File, Form, Router, Schema, Status
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja.throttling import AnonRateThrottle, AuthRateThrottle

from apps.anagrafica.models import RuoloAppartenenza
from apps.documenti import criteri
from apps.organizzazione.models import Unita
from apps.permessi import policy
from apps.permessi.models import Azione, Categoria, registra_accessi

from . import esportazione, servizi
from .models import (
    CAMPI_SOCIO,
    DA_COMPLETARE,
    AllegatoIscrizione,
    CodiceIscrizione,
    ModuloVuoto,
    RichiestaIscrizione,
    StatoIscrizione,
    TipoCodice,
    normalizza_codice,
    tipo_file,
)

router = Router(tags=["iscrizioni"])

# Codes can be guessed only by trying: few attempts per hour from the same address.
LIMITI = [AnonRateThrottle("30/h"), AuthRateThrottle("60/h")]
CHIAVE_SESSIONE_ISCRIZIONE = servizi.CHIAVE_SESSIONE_ISCRIZIONE
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _salva(oggetto) -> None:
    try:
        oggetto.full_clean()
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    oggetto.save()


def _errore(funzione, *args):
    try:
        return funzione(*args)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore


# --- Codes (capi) ---------------------------------------------------------------------


class CodiceOut(Schema):
    id: int
    codice: str
    link: str
    tipo: str
    tipo_nome: str
    scadenza: date
    usi: int
    valido: bool
    creato_il: datetime


class CodiceIn(Schema):
    tipo: TipoCodice
    scadenza: date


class CodiciUnita(Schema):
    puo_creare: bool
    codici: list[CodiceOut]


def _link(codice: CodiceIscrizione) -> str:
    return f"{settings.FRONTEND_URL}/iscrizione/{codice.codice}"


def _codice_out(c: CodiceIscrizione) -> dict:
    return {
        "id": c.pk,
        "codice": c.codice,
        "link": _link(c),
        "tipo": c.tipo,
        "tipo_nome": c.get_tipo_display(),
        "scadenza": c.scadenza,
        "usi": c.usi,
        "valido": c.valido,
        "creato_il": c.creato_il,
    }


@router.get("/unita/{unita_id}/codici-iscrizione", response=CodiciUnita)
def codici_unita(request, unita_id: int):
    unita = get_object_or_404(Unita, pk=unita_id)
    if not policy.puo_creare_codici(request.auth, unita):
        return {"puo_creare": False, "codici": []}
    codici = CodiceIscrizione.objects.filter(unita=unita).select_related("unita")[:50]
    return {"puo_creare": True, "codici": [_codice_out(c) for c in codici]}


@router.post("/unita/{unita_id}/codici-iscrizione", response={201: CodiceOut})
def crea_codice(request, unita_id: int, dati: CodiceIn):
    unita = get_object_or_404(Unita, pk=unita_id)
    if not policy.puo_creare_codici(request.auth, unita):
        raise HttpError(403, "Non puoi creare codici di iscrizione per questa unità.")
    codice = CodiceIscrizione(
        unita=unita, tipo=dati.tipo, scadenza=dati.scadenza, creato_da=request.auth
    )
    _salva(codice)
    return Status(201, _codice_out(codice))


def _codice_gestibile(request, codice_id: int) -> CodiceIscrizione:
    codice = get_object_or_404(CodiceIscrizione.objects.select_related("unita"), pk=codice_id)
    if not policy.puo_creare_codici(request.auth, codice.unita):
        raise HttpError(404, "Codice non trovato.")
    return codice


@router.post("/persone/{persona_id}/coca", response={204: None})
def porta_in_coca(request, persona_id: int):
    """A parent who becomes a capo, step 1 (DEC-307); step 2 is the ordinary invitation."""
    from apps.anagrafica.models import Persona

    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.puo_portare_in_coca(request.auth, persona):
        raise HttpError(403, "Solo i capigruppo portano un genitore in Comunità capi.")
    _errore(servizi.porta_in_coca, persona, request.auth)
    return Status(204, None)


@router.delete("/persone/{persona_id}/coca", response={204: None})
def annulla_coca(request, persona_id: int):
    from apps.anagrafica.models import Persona

    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.puo_annullare_passaggio_in_coca(request.auth, persona):
        raise HttpError(
            403,
            "Il passaggio in Comunità capi lo annulla un capogruppo, finché il codice socio "
            "è provvisorio.",
        )
    _errore(servizi.annulla_passaggio_in_coca, persona)
    return Status(204, None)


@router.post("/codici-iscrizione/{codice_id}/disattiva", response=CodiceOut)
def disattiva_codice(request, codice_id: int):
    codice = _codice_gestibile(request, codice_id)
    codice.attivo = False
    codice.save(update_fields=["attivo", "aggiornato_il"])
    return _codice_out(codice)


@router.get("/codici-iscrizione/{codice_id}/qr.svg")
def qr_codice(request, codice_id: int):
    """The QR code of the link, to print or show on a phone."""
    codice = _codice_gestibile(request, codice_id)
    svg = io.BytesIO()
    segno.make(_link(codice), error="m").save(svg, kind="svg", scale=8, border=2, xmldecl=False)
    return HttpResponse(svg.getvalue(), content_type="image/svg+xml")


# --- Using a code (public, then the account) -----------------------------------------


class InfoCodice(Schema):
    codice: str
    unita: str
    per_capi: bool
    # From the waiting list (DEC-261): to fill in the form.
    proposti: dict = {}


class DatiIscrizioneIn(Schema):
    nome: str
    cognome: str
    data_nascita: date
    codice_fiscale: str
    email: str = ""
    genitore_nome: str = ""
    genitore_cognome: str = ""
    genitore_codice_fiscale: str = ""
    # Since DEC-264, asked at once.
    sesso: str = ""
    luogo_nascita: str = ""
    responsabilita: str = ""
    genitore_cellulare: str = ""
    altro_nome: str = ""
    altro_cognome: str = ""
    altro_codice_fiscale: str = ""
    altro_cellulare: str = ""
    altro_email: str = ""


class EsitoRichiesta(Schema):
    # True: the request waits in this browser session until the account is created.
    serve_account: bool
    richiesta_id: int | None = None


def _codice_valido(testo: str) -> CodiceIscrizione:
    codice = (
        CodiceIscrizione.objects.select_related("unita")
        .filter(codice=normalizza_codice(testo))
        .first()
    )
    if codice is None or not codice.valido:
        raise HttpError(404, "Codice di iscrizione non valido o scaduto.")
    return codice


@router.get("/iscrizione/{codice}", response=InfoCodice, auth=None, throttle=LIMITI)
def info_codice(request, codice: str):
    c = _codice_valido(codice)
    proposti = c.dati_proposti
    return {
        "codice": c.codice,
        "unita": str(c.unita),
        "per_capi": c.per_capi,
        "proposti": {
            k: proposti[k]
            for k in (
                "nome",
                "cognome",
                "data_nascita",
                "sesso",
                "luogo_nascita",
                "codice_fiscale",
                "contatto_nome",
                "contatto_cognome",
                "telefono",
                "email",
                "da_se",
            )
            if k in proposti
        },
    }


@router.post("/iscrizione/{codice}", response=EsitoRichiesta, auth=None, throttle=LIMITI)
def chiedi_iscrizione(request, codice: str, dati: DatiIscrizioneIn):
    """With an account: the request is created now. Without: it is kept in this browser
    session and created when the account is (accounts.adapters)."""
    c = _codice_valido(codice)
    valori = servizi.DatiIscrizione(**dati.dict())
    utente = request.user
    if getattr(utente, "is_authenticated", False):
        richiesta = _errore(servizi.crea_richiesta, c, valori, utente)
        return {"serve_account": False, "richiesta_id": richiesta.pk}
    _errore(servizi.prepara, c, valori)
    dati_sessione = asdict(valori.pulisci())
    dati_sessione["data_nascita"] = valori.data_nascita.isoformat()
    request.session[CHIAVE_SESSIONE_ISCRIZIONE] = {"codice": c.codice, "dati": dati_sessione}
    return {"serve_account": True}


# --- Requests -------------------------------------------------------------------------


class PersonaTrovata(Schema):
    """Someone named in the request the app already has (DEC-573)."""

    ruolo: str
    persona_id: int
    nome: str
    cognome: str
    data_nascita: date | None
    capo: bool
    unita: list[str]
    genitori: list[str]
    # Name or birth date written in the request differ from the card's.
    dati_diversi: bool
    collegata: bool
    collegabile: bool


class RichiestaOut(Schema):
    id: int
    unita: str
    unita_id: int
    stato: str
    stato_nome: str
    nome: str
    cognome: str
    data_nascita: date
    codice_fiscale: str
    email: str
    per_minore: bool
    genitore: str | None
    richiesta_da: str | None
    creata_il: datetime
    scadenza_completamento: date | None
    motivo_rifiuto: str
    persona_id: int | None
    # The Co.Ca. meeting that decided it (DEC-480).
    delibera: str | None = None
    # What the family still has to complete, in words.
    mancanti: list[str]
    # For who decides a waiting request: days left, negative past the term (DEC-359); the
    # unit's ragazzi against its maximum, "" without one (DEC-358).
    giorni_per_decidere: int | None = None
    posti: str = ""
    al_completo: bool = False
    # Only for who decides.
    trovate: list[PersonaTrovata] = []
    # The member was already in the app: the capi complete the data, not the family.
    dati_dai_capi: bool = False


class Decisione(Schema):
    scadenza_completamento: date | None = None
    motivo: str = ""
    # The Co.Ca. meeting that decided it (DEC-480).
    delibera_id: int | None = None


class RiunioneCoca(Schema):
    id: int
    titolo: str
    inizio: datetime


@router.get("/iscrizioni/riunioni-coca", response=list[RiunioneCoca])
def riunioni_coca(request):
    """The Co.Ca. meetings, latest first, to say which one decided (DEC-480)."""
    if not policy.unita_da_approvare(request.auth).exists():
        raise HttpError(403, "Le iscrizioni le decide la Co.Ca.")
    return list(servizi.riunioni_coca()[:30])


class OrdineDelGiornoIn(Schema):
    riunione_id: int


@router.post("/iscrizioni/{richiesta_id}/ordine-del-giorno", response={204: None})
def in_ordine_del_giorno(request, richiesta_id: int, dati: OrdineDelGiornoIn):
    richiesta = _richiesta_decidibile(request, richiesta_id)
    riunione = get_object_or_404(servizi.riunioni_coca(), pk=dati.riunione_id)
    _errore(servizi.metti_in_ordine_del_giorno, richiesta, riunione)
    return Status(204, None)


def _trovata_out(t: servizi.PersonaTrovata) -> dict:
    p = t.persona
    attive = list(p.appartenenze.attive().select_related("unita"))
    return {
        "ruolo": t.ruolo,
        "persona_id": p.pk,
        "nome": p.nome,
        "cognome": p.cognome,
        "data_nascita": p.data_nascita,
        "capo": any(a.ruolo == RuoloAppartenenza.CAPO for a in attive),
        "unita": [str(a.unita) for a in attive],
        "genitori": (
            [f"{x.tutore.nome} {x.tutore.cognome}" for x in p.tutori.select_related("tutore")]
            if t.ruolo == "SOCIO"
            else []
        ),
        "dati_diversi": t.dati_diversi,
        "collegata": t.collegata,
        "collegabile": t.collegabile,
    }


def _richiesta_out(r: RichiestaIscrizione, per_chi_decide: bool = False) -> dict:
    decidere = {}
    if per_chi_decide and (r.stato == StatoIscrizione.IN_ATTESA or r.stato in DA_COMPLETARE):
        decidere["trovate"] = [_trovata_out(t) for t in servizi.persone_trovate(r)]
    if per_chi_decide and r.stato == StatoIscrizione.IN_ATTESA:
        massimo = criteri.massimo_di(r.unita)
        soci = criteri.soci_giovani(r.unita)
        decidere |= {
            "giorni_per_decidere": servizi.giorni_per_decidere(r),
            "posti": "" if massimo is None else f"{soci} su {massimo}",
            "al_completo": massimo is not None and soci >= massimo,
        }
    return {
        **decidere,
        "id": r.pk,
        "unita": str(r.unita),
        "unita_id": r.unita_id,
        "stato": r.stato,
        "stato_nome": r.get_stato_display(),
        "nome": r.nome,
        "cognome": r.cognome,
        "data_nascita": r.data_nascita,
        "codice_fiscale": r.codice_fiscale,
        "email": r.email,
        "per_minore": r.per_minore,
        "genitore": f"{r.genitore_nome} {r.genitore_cognome}".strip() or None,
        "richiesta_da": r.utente.email if r.utente else None,
        "creata_il": r.creato_il,
        "scadenza_completamento": r.scadenza_completamento,
        "motivo_rifiuto": r.motivo_rifiuto,
        # Not to the family when the card was there before this request.
        "persona_id": r.persona_id if per_chi_decide or not r.gia_socio else None,
        "dati_dai_capi": r.gia_socio,
        "delibera": (
            f"{r.delibera.titolo} del {timezone.localtime(r.delibera.inizio):%d/%m/%Y}"
            if r.delibera_id
            else None
        ),
        "mancanti": servizi.mancanti(r) if r.stato in DA_COMPLETARE else [],
    }


@router.get("/mie-iscrizioni", response=list[RichiestaOut])
def mie_iscrizioni(request):
    """The requests made from this account (the only thing a waiting account sees)."""
    richieste = RichiestaIscrizione.objects.filter(utente=request.auth).select_related(
        "unita", "utente"
    )
    return [_richiesta_out(r) for r in richieste]


@router.get("/iscrizioni", response=list[RichiestaOut])
def richieste_da_decidere(request, tutte: bool = False):
    unita = policy.unita_da_approvare(request.auth)
    richieste = RichiestaIscrizione.objects.filter(unita__in=unita).select_related(
        "unita", "utente"
    )
    if not tutte:
        richieste = richieste.filter(stato=StatoIscrizione.IN_ATTESA)
    return [_richiesta_out(r, per_chi_decide=True) for r in richieste[:200]]


def _richiesta_decidibile(request, richiesta_id: int) -> RichiestaIscrizione:
    richiesta = get_object_or_404(
        RichiestaIscrizione.objects.select_related("unita", "utente"), pk=richiesta_id
    )
    if not policy.puo_approvare_iscrizione(request.auth, richiesta.unita):
        raise HttpError(404, "Richiesta non trovata.")
    return richiesta


@router.post("/iscrizioni/{richiesta_id}/approva", response=RichiestaOut)
def approva(request, richiesta_id: int, dati: Decisione):
    richiesta = _richiesta_decidibile(request, richiesta_id)
    if dati.scadenza_completamento is None:
        raise HttpError(400, "Indica entro quando completare dati e moduli.")
    _errore(
        servizi.approva,
        richiesta,
        request.auth,
        dati.scadenza_completamento,
        _riunione(dati.delibera_id),
    )
    return _richiesta_out(richiesta, per_chi_decide=True)


class GenitoreDaCollegare(Schema):
    ruolo: str


@router.post("/iscrizioni/{richiesta_id}/collega-genitore", response=RichiestaOut)
def collega_genitore(request, richiesta_id: int, dati: GenitoreDaCollegare):
    """A parent the app already knew, confirmed by who decides the registrations (DEC-573)."""
    richiesta = _richiesta_decidibile(request, richiesta_id)
    _errore(servizi.collega_genitore, richiesta, dati.ruolo)
    return _richiesta_out(richiesta, per_chi_decide=True)


@router.post("/iscrizioni/{richiesta_id}/rifiuta", response=RichiestaOut)
def rifiuta(request, richiesta_id: int, dati: Decisione):
    richiesta = _richiesta_decidibile(request, richiesta_id)
    _errore(servizi.rifiuta, richiesta, request.auth, dati.motivo, _riunione(dati.delibera_id))
    return _richiesta_out(richiesta)


def _riunione(riunione_id: int | None):
    if riunione_id is None:
        return None
    return get_object_or_404(servizi.riunioni_coca(), pk=riunione_id)


# --- Completion -------------------------------------------------------------------------


class AltroGenitore(Schema):
    nome: str = ""
    cognome: str = ""
    codice_fiscale: str = ""
    cellulare: str = ""
    email: str = ""


class Completamento(Schema):
    sesso: str = ""
    luogo_nascita: str = ""
    indirizzo: str = ""
    civico: str = ""
    comune: str = ""
    provincia: str = ""
    cap: str = ""
    # The member's own: required for adults and minors in Clan/Fuoco or Noviziato.
    cellulare: str = ""
    email: str = ""
    contatti_obbligatori: bool = False
    # For a minor: the parent's mobile; None when the member is an adult.
    cellulare_genitore: str | None = None
    # For a minor: one parent with exclusive custody, or both (then the other one).
    genitore_unico: bool | None = None
    altro_genitore: AltroGenitore | None = None


class StatoCompletamento(Completamento):
    richiesta: RichiestaOut


def _richiesta_da_completare(request, richiesta_id: int) -> RichiestaIscrizione:
    richiesta = get_object_or_404(
        RichiestaIscrizione.objects.select_related("unita", "utente", "persona"),
        pk=richiesta_id,
    )
    if not policy.puo_completare_iscrizione(request.auth, richiesta):
        raise HttpError(404, "Iscrizione non trovata.")
    if richiesta.persona is None:
        raise HttpError(409, "La richiesta non è ancora stata accolta.")
    return richiesta


def _completamento(richiesta: RichiestaIscrizione) -> dict:
    r, socio = richiesta, richiesta.persona
    padre_o_madre = servizi.genitore(r)
    altro = servizi.altro_genitore(r)
    dati = {campo: "" if r.gia_socio else getattr(socio, campo) for campo in CAMPI_SOCIO}
    genitore_noto = r.gia_genitore or r.gia_socio
    scritto = {
        "nome": r.altro_nome,
        "cognome": r.altro_cognome,
        "codice_fiscale": r.altro_codice_fiscale,
        "cellulare": r.altro_cellulare,
        "email": r.altro_email,
    }
    if altro and not r.gia_altro:
        scritto = {c: getattr(altro, c) or "" for c in scritto}
    return dati | {
        "cellulare_genitore": (
            None
            if padre_o_madre is None
            # Of someone the app already knew, only what the family wrote.
            else r.genitore_cellulare if genitore_noto else padre_o_madre.cellulare
        ),
        "contatti_obbligatori": r.contatti_obbligatori,
        "genitore_unico": r.genitore_unico,
        "altro_genitore": scritto if altro else None,
        "richiesta": _richiesta_out(richiesta),
    }


@router.get("/iscrizioni/{richiesta_id}/completamento", response=StatoCompletamento)
def completamento(request, richiesta_id: int):
    return _completamento(_richiesta_da_completare(request, richiesta_id))


@router.put("/iscrizioni/{richiesta_id}/completamento", response=StatoCompletamento)
def completa(request, richiesta_id: int, dati: Completamento):
    """The family (or who approved) completes the data still missing."""
    richiesta = _richiesta_da_completare(request, richiesta_id)
    _errore(servizi.completa, richiesta, dati.dict(exclude_none=True))
    richiesta.refresh_from_db()
    return _completamento(richiesta)


# --- Blank forms (capigruppo) and signed forms -------------------------------------


class ModuloOut(Schema):
    id: int
    titolo: str
    attivo: bool


class Modulistica(Schema):
    puo_gestire: bool
    moduli: list[ModuloOut]


@router.get("/modulistica", response=Modulistica)
def modulistica(request):
    """Blank forms: every account may download them (they hold no personal data)."""
    gestisce = policy.puo_gestire_modulistica(request.auth)
    moduli = ModuloVuoto.objects.all() if gestisce else ModuloVuoto.objects.filter(attivo=True)
    return {"puo_gestire": gestisce, "moduli": list(moduli)}


@router.post("/modulistica", response={201: ModuloOut})
def carica_modulo(request, titolo: Form[str], file: File[UploadedFile]):
    if not policy.puo_gestire_modulistica(request.auth):
        raise HttpError(403, "La modulistica la curano i capigruppo.")
    if not titolo.strip():
        raise HttpError(400, "Scrivi il titolo del modulo.")
    if tipo_file(file.read(8)) != "application/pdf":
        raise HttpError(400, "Il modulo vuoto va caricato in PDF.")
    file.seek(0)
    modulo = ModuloVuoto.objects.create(titolo=titolo.strip(), file=file, caricato_da=request.auth)
    return Status(201, modulo)


class Attivo(Schema):
    attivo: bool


@router.post("/modulistica/{modulo_id}/attivo", response=ModuloOut)
def attiva_modulo(request, modulo_id: int, dati: Attivo):
    if not policy.puo_gestire_modulistica(request.auth):
        raise HttpError(403, "La modulistica la curano i capigruppo.")
    modulo = get_object_or_404(ModuloVuoto, pk=modulo_id)
    modulo.attivo = dati.attivo
    modulo.save(update_fields=["attivo", "aggiornato_il"])
    return modulo


@router.get("/modulistica/{modulo_id}/file")
def scarica_modulo(request, modulo_id: int):
    modulo = get_object_or_404(ModuloVuoto, pk=modulo_id, attivo=True)
    return FileResponse(modulo.file.open("rb"), as_attachment=True, filename=f"{modulo.titolo}.pdf")


class AllegatoOut(Schema):
    id: int
    nome_file: str
    tipo_contenuto: str
    caricato_il: datetime


class Moduli(Schema):
    allegati: list[AllegatoOut]
    verificati_il: datetime | None
    puo_verificare: bool


class Verifica(Schema):
    consenso_iscrizione: bool = False
    consenso_foto: bool = False
    consenso_commerciale: bool = False
    consenso_riviste: bool = False


def _moduli(request, richiesta: RichiestaIscrizione) -> dict:
    return {
        "allegati": [
            {
                "id": a.pk,
                "nome_file": a.nome_file,
                "tipo_contenuto": a.tipo_contenuto,
                "caricato_il": a.creato_il,
            }
            for a in richiesta.allegati.all()
        ],
        "verificati_il": richiesta.moduli_verificati_il,
        "puo_verificare": policy.puo_approvare_iscrizione(request.auth, richiesta.unita),
    }


@router.get("/iscrizioni/{richiesta_id}/moduli", response=Moduli)
def moduli_firmati(request, richiesta_id: int):
    return _moduli(request, _richiesta_da_completare(request, richiesta_id))


@router.post("/iscrizioni/{richiesta_id}/moduli", response=Moduli)
def carica_moduli(request, richiesta_id: int, file: File[UploadedFile]):
    richiesta = _richiesta_da_completare(request, richiesta_id)
    _errore(servizi.carica_allegato, richiesta, file, request.auth)
    return _moduli(request, richiesta)


def _allegato(request, allegato_id: int) -> AllegatoIscrizione:
    allegato = get_object_or_404(
        AllegatoIscrizione.objects.select_related("richiesta__unita", "richiesta__persona"),
        pk=allegato_id,
    )
    _richiesta_da_completare(request, allegato.richiesta_id)  # same rules as the request
    return allegato


@router.get("/moduli-firmati/{allegato_id}/file")
def scarica_modulo_firmato(request, allegato_id: int):
    """A signed scan: the family that uploaded it, who approves; capi reads go to the
    access log."""
    allegato = _allegato(request, allegato_id)
    if allegato.richiesta.utente_id != request.auth.pk:
        registra_accessi(request, [allegato.richiesta.persona], Categoria.MODULI, Azione.LETTURA)
    return FileResponse(
        allegato.file.open("rb"), content_type=allegato.tipo_contenuto, filename=allegato.nome_file
    )


@router.delete("/moduli-firmati/{allegato_id}", response=Moduli)
def togli_modulo_firmato(request, allegato_id: int):
    allegato = _allegato(request, allegato_id)
    richiesta = allegato.richiesta
    _errore(servizi.togli_allegato, allegato)
    return _moduli(request, richiesta)


@router.post("/iscrizioni/{richiesta_id}/verifica-moduli", response=RichiestaOut)
def verifica_moduli(request, richiesta_id: int, dati: Verifica):
    """A capo of the unit (or a capogruppo) checked the signed forms and reports the
    consents."""
    richiesta = _richiesta_decidibile(request, richiesta_id)
    _errore(servizi.verifica_moduli, richiesta, request.auth, dati.dict())
    registra_accessi(request, [richiesta.persona], Categoria.MODULI, Azione.MODIFICA)
    return _richiesta_out(richiesta)


# --- Into BuonaStrada (capigruppo) ----------------------------------------------------


class DaInserire(Schema):
    id: int
    colonne: list[str]
    valori: list[str]
    stato: str


def _da_inserire(request) -> list[RichiestaIscrizione]:
    if not policy.puo_gestire_iscrizioni_buonastrada(request.auth):
        raise HttpError(403, "L'inserimento in BuonaStrada lo curano i capigruppo.")
    return list(
        RichiestaIscrizione.objects.filter(
            stato__in=[StatoIscrizione.COMPLETATA, StatoIscrizione.INSERITA]
        )
        .select_related("unita", "persona")
        .order_by("stato", "cognome", "nome")
    )


@router.get("/iscrizioni-buonastrada", response=list[DaInserire])
def iscrizioni_buonastrada(request):
    richieste = _da_inserire(request)
    registra_accessi(request, [r.persona for r in richieste], Categoria.ISCRIZIONI, Azione.LETTURA)
    return [
        {
            "id": r.pk,
            "colonne": list(servizi.COLONNE),
            "valori": servizi.riga_per_buonastrada(r),
            "stato": r.stato,
        }
        for r in richieste
    ]


@router.get("/iscrizioni-buonastrada.{formato}")
def esporta_iscrizioni(request, formato: str):
    if formato not in {"xlsx", "pdf"}:
        raise HttpError(404, "Formato non disponibile.")
    richieste = _da_inserire(request)
    righe = [servizi.riga_per_buonastrada(r) for r in richieste]
    registra_accessi(
        request, [r.persona for r in richieste], Categoria.ISCRIZIONI, Azione.ESPORTAZIONE
    )
    contenuto, tipo = (
        (esportazione.xlsx(righe), XLSX)
        if formato == "xlsx"
        else (esportazione.pdf(righe), "application/pdf")
    )
    risposta = HttpResponse(contenuto, content_type=tipo)
    nome = f"iscrizioni-buonastrada-{date.today().isoformat()}.{formato}"
    risposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    return risposta


@router.post("/iscrizioni/{richiesta_id}/inserita", response=RichiestaOut)
def segna_inserita(request, richiesta_id: int):
    if not policy.puo_gestire_iscrizioni_buonastrada(request.auth):
        raise HttpError(403, "L'inserimento in BuonaStrada lo curano i capigruppo.")
    richiesta = get_object_or_404(
        RichiestaIscrizione.objects.select_related("unita"), pk=richiesta_id
    )
    _errore(servizi.segna_inserita, richiesta, request.auth)
    return _richiesta_out(richiesta)
