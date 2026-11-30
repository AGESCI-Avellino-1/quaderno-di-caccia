"""The privacy of the members (DEC-447)."""

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError
from ninja.responses import Status

from apps.anagrafica.models import Persona
from apps.permessi import policy

from . import servizi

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
