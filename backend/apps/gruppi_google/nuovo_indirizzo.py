"""A new address for the mailing lists counts only once its mailbox has confirmed it.

It waits next to the one in use, which stays meanwhile, whoever wrote it: the person or, for
assistance, who manages the lists. The link opens a page of the app and only its button
confirms: a mail scanner that opens the link does nothing. It works once, for `VALIDITA`; the
server keeps only the fingerprint of its secret."""

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.impostazioni.email import invia

from .models import SceltaPersona

VALIDITA = timedelta(days=3)


def _impronta(segreto: str) -> str:
    return hashlib.sha256(segreto.encode()).hexdigest()


def chiedi(scelta: SceltaPersona, indirizzo: str, user, per_assistenza: bool) -> None:
    """The link goes to the new address; a previous one stops working. Saves the choice."""
    segreto = secrets.token_urlsafe(32)
    scelta.in_attesa = indirizzo
    scelta.in_attesa_impronta = _impronta(segreto)
    scelta.in_attesa_fino_al = timezone.now() + VALIDITA
    scelta.in_attesa_da = user
    scelta.in_attesa_assistenza = per_assistenza
    scelta.save()
    valori = {
        "Link": f"{settings.FRONTEND_URL}/mailing-list/conferma/{segreto}",
        "Scadenza": timezone.localtime(scelta.in_attesa_fino_al).strftime("%d/%m/%Y"),
    }
    invia("conferma_mailing_list", valori, [indirizzo])


def annulla(scelta: SceltaPersona) -> None:
    """Nothing waits any more: the caller saves."""
    scelta.in_attesa = scelta.in_attesa_impronta = ""
    scelta.in_attesa_fino_al = scelta.in_attesa_da = None
    scelta.in_attesa_assistenza = False


def in_attesa(scelta: SceltaPersona | None) -> str:
    """The address still to be confirmed, while its link works."""
    if scelta is None or not scelta.in_attesa or scelta.in_attesa_fino_al <= timezone.now():
        return ""
    return scelta.in_attesa


@transaction.atomic
def conferma(segreto: str) -> bool:
    """The address takes the place of the one in use. False: used, replaced or expired."""
    scelta = (
        SceltaPersona.objects.select_for_update()
        .filter(in_attesa_impronta=_impronta(segreto))
        .first()
    )
    if scelta is None or not in_attesa(scelta):
        return False
    scelta.indirizzo = scelta.in_attesa
    scelta.per_assistenza = scelta.in_attesa_assistenza
    scelta.modificata_da = scelta.in_attesa_da
    annulla(scelta)
    scelta.save()
    return True


def pulisci_scadute() -> None:
    """An address nobody confirmed is not kept: it may be a stranger's, mistyped."""
    for scelta in SceltaPersona.objects.filter(in_attesa_fino_al__lte=timezone.now()):
        annulla(scelta)
        scelta.save()
