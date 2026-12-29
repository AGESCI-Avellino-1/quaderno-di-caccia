"""Using the app as another user (see models). Who may: apps.permessi.policy."""

from datetime import datetime

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.accounts.models import User
from apps.anagrafica.models import Persona
from apps.permessi import policy

from . import servizi
from .models import Impersonazione, Visione

router = Router(tags=["impersonazione"])


class Candidato(Schema):
    utente_id: int
    persona_id: int | None
    nome: str
    email: str


def _candidato(utente) -> dict:
    persona = Persona.objects.filter(utente=utente).first()
    return {
        "utente_id": utente.pk,
        "persona_id": persona.pk if persona else None,
        "nome": f"{persona.cognome} {persona.nome}" if persona else "Account senza scheda",
        "email": utente.email,
    }


@router.get("/impersonazione/candidati", response=list[Candidato])
def candidati(request, cerca: str = ""):
    """Accounts the user may act as, by name or email (at least 2 letters)."""
    if not policy.puo_impersonare_qualcuno(request.auth):
        raise HttpError(403, "Non puoi usare l'app al posto di altri.")
    cerca = cerca.strip()
    if len(cerca) < 2:
        return []
    filtro = Q(email__icontains=cerca)
    for parola in cerca.split():
        filtro |= Q(persona__nome__icontains=parola) | Q(persona__cognome__icontains=parola)
    utenti = User.objects.filter(filtro, is_active=True).distinct().order_by("email")[:200]
    trovati = [_candidato(u) for u in utenti if policy.puo_impersonare(request.auth, u)]
    return sorted(trovati, key=lambda c: c["nome"])[:30]


class SenzaAccount(Schema):
    persona_id: int
    nome: str
    # The rest only for who may invite them.
    puo_invitare: bool
    invito_scadenza: datetime | None
    invito_valido: bool


def _senza_account(user, persona: Persona) -> dict:
    puo_invitare = policy.puo_invitare(user, persona)
    ultimo = persona.inviti.order_by("-creato_il").first() if puo_invitare else None
    return {
        "persona_id": persona.pk,
        "nome": f"{persona.cognome} {persona.nome}",
        "puo_invitare": puo_invitare,
        "invito_scadenza": ultimo.scadenza if ultimo else None,
        "invito_valido": ultimo is not None and ultimo.valido,
    }


@router.get("/impersonazione/senza-account", response=list[SenzaAccount])
def senza_account(request, cerca: str = ""):
    """Who matches the name but has no account to act as (DEC-572). Apart from the
    candidates: an app not updated yet would offer to impersonate them."""
    if not policy.puo_impersonare_qualcuno(request.auth):
        raise HttpError(403, "Non puoi usare l'app al posto di altri.")
    cerca = cerca.strip()
    if len(cerca) < 2:
        return []
    filtro = Q()
    for parola in cerca.split():
        filtro &= Q(nome__icontains=parola) | Q(cognome__icontains=parola)
    persone = policy.impersonabili_senza_account(request.auth).filter(filtro)
    return [_senza_account(request.auth, p) for p in persone.order_by("cognome", "nome")[:30]]


class Possibile(Schema):
    puo: bool


@router.get("/persone/{persona_id}/impersonabile", response=Possibile)
def impersonabile(request, persona_id: int):
    persona = get_object_or_404(Persona, pk=persona_id)
    return {
        "puo": persona.utente_id is not None
        and policy.puo_impersonare(request.auth, persona.utente)
    }


class InizioIn(Schema):
    utente_id: int | None = None
    persona_id: int | None = None
    motivo: str


class ImpersonazioneOut(Schema):
    id: int
    impersonatore: str
    impersonato: str
    motivo: str
    iniziata_il: datetime
    scade_il: datetime
    finita_il: datetime | None


def _out(i: Impersonazione) -> dict:
    return {
        "id": i.pk,
        "impersonatore": i.nome_impersonatore,
        "impersonato": servizi.nome(i.impersonato),
        "motivo": i.motivo,
        "iniziata_il": i.creato_il,
        "scade_il": i.scade_il,
        "finita_il": i.finita_il,
    }


@router.post("/impersonazione", response={201: ImpersonazioneOut})
def inizia(request, dati: InizioIn):
    if dati.persona_id is not None:
        bersaglio = get_object_or_404(Persona, pk=dati.persona_id).utente
    else:
        bersaglio = User.objects.filter(pk=dati.utente_id).first()
    if bersaglio is None:
        raise HttpError(404, "Questa persona non ha un account nell'app.")
    try:
        impersonazione = servizi.inizia(request, bersaglio, dati.motivo)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    except PermissionError as errore:
        raise HttpError(403, "Non puoi usare l'app al posto di questa persona.") from errore
    return Status(201, _out(impersonazione))


@router.post("/impersonazione/fine", response=dict)
def fine(request):
    """ "Torna a te": back to one's own account."""
    servizi.termina(request)
    return {"ok": True}


@router.get("/impersonazioni/mie", response=list[ImpersonazioneOut])
def mie(request):
    """Who used the app in my place, when and why."""
    return [
        _out(i)
        for i in Impersonazione.objects.filter(impersonato=request.auth).select_related(
            "impersonato"
        )[:200]
    ]


@router.get("/impersonazioni", response=list[ImpersonazioneOut])
def tutte(request):
    if not policy.puo_vedere_impersonazioni(request.auth):
        raise HttpError(403, "L'elenco lo vede la Co.Ca.")
    return [_out(i) for i in Impersonazione.objects.select_related("impersonato")[:500]]


# --- Looking at the app as someone else, view only (DEC-528) -------------------------------


def _capogruppo(request) -> None:
    if not policy.puo_vedere_come(request.auth):
        raise HttpError(403, "Guardare l'app come un altro possono solo i capigruppo.")


class PersonaVista(Schema):
    persona_id: int
    nome: str
    # Without an account the app is shown as it would be once they had one.
    account: bool


def _persona_vista(p: Persona) -> dict:
    return {"persona_id": p.pk, "nome": f"{p.cognome} {p.nome}", "account": p.utente_id is not None}


class RuoloVista(Schema):
    chiave: str
    nome: str
    # Examples to choose from: with an account first, then by name.
    esempi: list[PersonaVista]


@router.get("/visione/ruoli", response=list[RuoloVista])
def ruoli_visione(request):
    _capogruppo(request)
    propria = policy.persona_di(request.auth)
    risultato = []
    for chiave, nome, persone in servizi.ruoli():
        if propria is not None:
            persone = persone.exclude(pk=propria.pk)
        esempi = sorted(
            persone.order_by("cognome", "nome")[:200],
            key=lambda p: (p.utente_id is None, p.cognome.casefold(), p.nome.casefold()),
        )[:20]
        risultato.append(
            {"chiave": chiave, "nome": nome, "esempi": [_persona_vista(p) for p in esempi]}
        )
    return risultato


@router.get("/visione/persone", response=list[PersonaVista])
def persone_visione(request, cerca: str = ""):
    """Anyone in the registry, with or without an account (at least 2 letters)."""
    _capogruppo(request)
    cerca = cerca.strip()
    if len(cerca) < 2:
        return []
    filtro = Q()
    for parola in cerca.split():
        filtro &= Q(nome__icontains=parola) | Q(cognome__icontains=parola)
    propria = policy.persona_di(request.auth)
    trovate = Persona.objects.filter(filtro).order_by("cognome", "nome")
    if propria is not None:
        trovate = trovate.exclude(pk=propria.pk)
    return [_persona_vista(p) for p in trovate[:30]]


class VisioneIn(Schema):
    persona_id: int
    # The role's name, when the person came as its example.
    ruolo: str = ""


class VisioneOut(Schema):
    id: int
    capogruppo: str
    persona: str
    ruolo: str
    iniziata_il: datetime
    scade_il: datetime
    finita_il: datetime | None


def _visione_out(v: Visione) -> dict:
    return {
        "id": v.pk,
        "capogruppo": v.nome_capogruppo,
        "persona": v.nome_persona,
        "ruolo": v.ruolo,
        "iniziata_il": v.creato_il,
        "scade_il": v.scade_il,
        "finita_il": v.finita_il,
    }


@router.post("/visione", response={201: VisioneOut})
def inizia_visione(request, dati: VisioneIn):
    _capogruppo(request)
    persona = get_object_or_404(Persona, pk=dati.persona_id)
    nomi = {nome for _, nome, _ in servizi.ruoli()}
    try:
        visione = servizi.inizia_visione(request, persona, dati.ruolo if dati.ruolo in nomi else "")
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    except PermissionError as errore:
        raise HttpError(403, "Non puoi guardare l'app come questa persona.") from errore
    return Status(201, _visione_out(visione))


@router.get("/visioni", response=list[VisioneOut])
def visioni(request):
    """Who looked at the app as someone else: the Co.Ca. (DEC-528)."""
    if not policy.puo_vedere_impersonazioni(request.auth):
        raise HttpError(403, "L'elenco lo vede la Co.Ca.")
    return [_visione_out(v) for v in Visione.objects.all()[:500]]
