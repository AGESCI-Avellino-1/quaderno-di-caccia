"""Registered on BuonaStrada in another unit than the app's (DEC-549)."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.anno import AnnoAssociativo
from apps.organizzazione.models import TipoUnita, Unita

from .models import Appartenenza, EccezioneUnita, Persona, RuoloAppartenenza


def aperta(persona: Persona) -> EccezioneUnita | None:
    return (
        EccezioneUnita.objects.filter(persona=persona, chiusa_il__isnull=True)
        .select_related("unita")
        .first()
    )


@transaction.atomic
def registra(persona: Persona, unita: Unita, motivo: str, utente) -> EccezioneUnita:
    """A new one, or the open one corrected."""
    motivo = motivo.strip()
    if not motivo:
        raise ValidationError("Scrivi il motivo.")
    if not unita.attiva or unita.archiviata_il or unita.tipo == TipoUnita.COMUNITA_CAPI:
        raise ValidationError("Scegli un'unità attiva del gruppo.")
    attuali = Appartenenza.objects.attive().filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO)
    if not attuali.exists():
        raise ValidationError("L'eccezione vale solo per un ragazzo/a che è in un'unità.")
    if attuali.filter(unita=unita).exists():
        raise ValidationError("È già la sua unità nell'app: non serve un'eccezione.")
    anno = AnnoAssociativo.corrente().anno_fine
    eccezione = aperta(persona) or EccezioneUnita(
        persona=persona, dal_anno=anno, registrata_da=utente
    )
    if eccezione.pk and eccezione.unita_id != unita.pk:
        eccezione.dal_anno = anno
    eccezione.unita, eccezione.motivo, eccezione.anno = unita, motivo, anno
    eccezione.full_clean()
    eccezione.save()
    return eccezione


def chiudi(eccezione: EccezioneUnita, utente=None) -> None:
    """By hand, or by the import (`utente` None)."""
    eccezione.chiusa_il = timezone.now()
    eccezione.chiusa_da = utente
    eccezione.save(update_fields=["chiusa_il", "chiusa_da", "aggiornato_il"])
