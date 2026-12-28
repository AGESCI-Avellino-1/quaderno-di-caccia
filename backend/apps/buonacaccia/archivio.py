"""Events on BuonaCaccia nobody of the group goes to (DEC-567): archived, they leave the capi's
calendar and lists and send no more reminders. The page and the outcomes stay, and the event
comes back by itself as soon as someone may take part again."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.eventi.models import Evento, Partecipazione, StatoPartecipazione

from .models import ATTIVE, ESITI_APERTI, EsitoIscrizione, EventoBuonaCaccia, IscrizioneBuonaCaccia


def senza_archiviati(eventi: QuerySet[Evento]) -> QuerySet[Evento]:
    return eventi.exclude(
        pk__in=EventoBuonaCaccia.objects.filter(archiviato_il__isnull=False).values("evento_id")
    )


def _esiti(evento: Evento) -> set[str]:
    """How it went for each one: a minor's registration tells it, not the entry it was born
    from."""
    esiti = dict(evento.da_iscrivere.values_list("persona_id", "esito"))
    registrate = IscrizioneBuonaCaccia.objects.filter(partecipazione__evento=evento)
    for persona_id, stato in registrate.values_list("partecipazione__persona_id", "stato"):
        # An entry opened again after a registration that is over counts by itself.
        if esiti.get(persona_id, EsitoIscrizione.AMMESSO) in ATTIVE:
            esiti[persona_id] = stato
    return set(esiti.values())


def _qualcuno(evento: Evento, esiti: set[str]) -> bool:
    """Someone takes part, is on the waiting list or is still to be registered."""
    return (
        bool(esiti & {*ESITI_APERTI, EsitoIscrizione.IN_ATTESA})
        or Partecipazione.objects.filter(evento=evento, stato=StatoPartecipazione.INVITATO).exists()
    )


@transaction.atomic
def aggiorna(evento: Evento) -> None:
    """After every change of who goes: archived when the last one was not admitted, back when
    someone may take part again."""
    # Two outcomes written at the same moment wait for each other: the last one archives.
    dettagli = EventoBuonaCaccia.objects.select_for_update().filter(evento=evento).first()
    if dettagli is None:
        return
    esiti = _esiti(evento)
    if _qualcuno(evento, esiti):
        _scrivi(dettagli, None)
    elif (
        esiti == {EsitoIscrizione.NON_AMMESSO}
        and dettagli.archiviato_il is None
        and evento.annullato_il is None
    ):
        _scrivi(dettagli, timezone.now())


def _scrivi(dettagli: EventoBuonaCaccia, quando) -> None:
    if dettagli.archiviato_il != quando:
        dettagli.archiviato_il = quando
        dettagli.save(update_fields=["archiviato_il", "aggiornato_il"])


@transaction.atomic
def archivia(evento: Evento) -> None:
    """By hand: who was admitted gave up, or nobody registered."""
    dettagli = EventoBuonaCaccia.objects.select_for_update().get(evento=evento)
    if evento.annullato_il:
        raise ValidationError("L'evento è annullato.")
    if _qualcuno(evento, _esiti(evento)):
        raise ValidationError(
            "C'è ancora qualcuno che partecipa, in lista d'attesa o da iscrivere: l'evento resta "
            "nel calendario."
        )
    if dettagli.archiviato_il is None:
        _scrivi(dettagli, timezone.now())


@transaction.atomic
def rimetti(evento: Evento) -> None:
    _scrivi(EventoBuonaCaccia.objects.select_for_update().get(evento=evento), None)


def si_puo_archiviare(evento: Evento) -> bool:
    return evento.annullato_il is None and not _qualcuno(evento, _esiti(evento))
