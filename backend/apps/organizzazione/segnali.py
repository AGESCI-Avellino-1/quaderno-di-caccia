"""Roles end with the membership they come from, whoever closes it (DEC-591)."""

from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.anagrafica.models import Appartenenza


@receiver(
    [post_save, post_delete], sender=Appartenenza, dispatch_uid="incarichi_senza_appartenenza"
)
def chiudi_incarichi(sender, instance, raw=False, **kwargs) -> None:
    """At the end of the transaction, once everything that goes together is saved (an import,
    a passage, an exit undone): nothing to do when who closed the membership has already
    closed the roles; the Django admin and the undoing of an entrance into the Co.Ca. do not."""
    if raw:
        return
    from .servizi import chiudi_incarichi_senza_titolo

    persona_id = instance.persona_id
    transaction.on_commit(lambda: chiudi_incarichi_senza_titolo(persona_id))
