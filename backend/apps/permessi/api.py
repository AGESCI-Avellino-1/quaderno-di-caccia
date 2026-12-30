"""Who reads and who changes what, for the capigruppo (DEC-596). Read only, no personal data."""

from ninja import Router, Schema
from ninja.errors import HttpError

from . import chi_vede, policy

router = Router(tags=["permessi"])


class VoceOut(Schema):
    nome: str
    nota: str
    legge: list[str]
    # Empty when nobody changes it.
    cambia: list[str]


class SezioneOut(Schema):
    titolo: str
    nota: str
    voci: list[VoceOut]


@router.get("/chi-vede-cosa", response=list[SezioneOut])
def chi_vede_cosa(request):
    if not policy.puo_vedere_chi_vede_cosa(request.auth):
        raise HttpError(403, "Questa pagina è per i capigruppo e l'amministratore tecnico.")
    return chi_vede.pagina()
