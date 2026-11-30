"""The privacy of the members (DEC-447)."""

from datetime import datetime

from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from ninja import File, Router, Schema
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja.responses import Status

from apps.anagrafica.models import Persona
from apps.permessi import policy

from . import servizi
from .models import ModuloPrivacy, TipoModulo

router = Router(tags=["privacy"])


def _da_gestire(request, persona_id: int) -> Persona:
    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.puo_gestire_privacy(request.auth, persona):
        if policy.livello_accesso(request.auth, persona) == policy.LivelloAccesso.NESSUNO:
            raise HttpError(404, "Persona non trovata.")
        raise HttpError(403, "La privacy la segnano lo staff dell'unità e i capigruppo.")
    return persona


@router.post("/persone/{persona_id}/privacy-buonastrada", response={204: None})
def segna_su_buonastrada(request, persona_id: int):
    """«Privacy compilata su BuonaStrada», when the export does not say (DEC-447)."""
    persona = _da_gestire(request, persona_id)
    try:
        servizi.segna_su_buonastrada(persona, policy.persona_di(request.auth))
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return Status(204, None)


@router.delete("/persone/{persona_id}/privacy-buonastrada", response={204: None})
def togli_segno(request, persona_id: int):
    servizi.togli_segno(_da_gestire(request, persona_id))
    return Status(204, None)


# --- The forms in Modulistica (block 2) ------------------------------------------------------


class ModuloOut(Schema):
    tipo: str
    nome: str
    # A group's form instead of the app's: given blank, not filled in.
    del_gruppo: bool
    caricato_il: datetime | None


def _modulo_out(tipo: str) -> dict:
    del_gruppo = ModuloPrivacy.objects.filter(tipo=tipo).first()
    return {
        "tipo": tipo,
        "nome": TipoModulo(tipo).label,
        "del_gruppo": del_gruppo is not None,
        "caricato_il": del_gruppo.creato_il if del_gruppo else None,
    }


def _tipo(tipo: str) -> str:
    if tipo not in TipoModulo.values:
        raise HttpError(404, "Modulo non trovato.")
    return tipo


def _pdf(contenuto: bytes, nome: str) -> HttpResponse:
    risposta = HttpResponse(contenuto, content_type="application/pdf")
    risposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    return risposta


@router.get("/privacy/moduli", response=list[ModuloOut])
def moduli(request):
    if not policy.puo_vedere_modulistica_privacy(request.auth):
        raise HttpError(403, "I moduli privacy li vedono i capi.")
    return [_modulo_out(t) for t in TipoModulo.values]


@router.get("/privacy/moduli/{tipo}/vuoto")
def modulo_vuoto(request, tipo: str):
    """The blank form: the group's, or the app's own."""
    if not policy.puo_vedere_modulistica_privacy(request.auth):
        raise HttpError(403, "I moduli privacy li vedono i capi.")
    return _pdf(servizi.modulo_vuoto(_tipo(tipo)), f"privacy-{tipo.lower()}.pdf")


@router.post("/privacy/moduli/{tipo}", response=ModuloOut)
def carica_modulo(request, tipo: str, file: File[UploadedFile]):
    """A newer AGESCI revision out before the release (DEC-447): given blank."""
    if not policy.puo_cambiare_moduli_privacy(request.auth):
        raise HttpError(403, "I moduli privacy li cambiano i capigruppo.")
    try:
        servizi.carica_modulo(_tipo(tipo), file.read(), request.auth)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return _modulo_out(tipo)


@router.delete("/privacy/moduli/{tipo}", response=ModuloOut)
def torna_al_modulo_dell_app(request, tipo: str):
    if not policy.puo_cambiare_moduli_privacy(request.auth):
        raise HttpError(403, "I moduli privacy li cambiano i capigruppo.")
    servizi.togli_modulo_del_gruppo(_tipo(tipo))
    return _modulo_out(tipo)


@router.get("/persone/{persona_id}/privacy/modulo")
def modulo_da_compilare(request, persona_id: int):
    """The form the member needs, already filled in with what the app knows (DEC-447)."""
    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.compila_privacy(request.auth, persona):
        raise HttpError(404, "Persona non trovata.")
    if not persona.codice_socio:
        raise HttpError(400, "Il modulo privacy è dei soci.")
    tipo = servizi.tipo_richiesto(persona)
    return _pdf(servizi.modulo_compilato(tipo, persona), f"privacy-{persona.cognome.lower()}.pdf")
