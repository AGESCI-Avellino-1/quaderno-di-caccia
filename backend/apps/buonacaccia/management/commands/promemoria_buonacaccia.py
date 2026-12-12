"""Daily (cron, before 09:00): reminders of the BuonaCaccia deadlines to the staff and the
families (DEC-158, DEC-160), and of the registration windows (DEC-521)."""

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.buonacaccia.avvisi import promemoria, promemoria_iscrizioni


class Command(BaseCommand):
    help = "Manda i promemoria delle scadenze delle iscrizioni su BuonaCaccia."

    def handle(self, *args, **options) -> None:
        oggi = timezone.localdate()
        inviati = promemoria(oggi) + promemoria_iscrizioni(oggi)
        self.stdout.write(f"Promemoria inviati: {inviati}")
