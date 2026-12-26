"""Issue the fees whose period has started (daily, cron), then use the families' credits on
what is due and tell who keeps the fees of those to hand back (DEC-553). Idempotent."""

from django.core.management.base import BaseCommand

from apps.quote import crediti
from apps.quote.servizi import emetti_tutte


class Command(BaseCommand):
    help = "Emette le quote dell'anno associativo il cui periodo è iniziato."

    def handle(self, *args, **options) -> None:
        self.stdout.write(f"Quote emesse: {emetti_tutte()}")
        self.stdout.write(f"Crediti usati: {crediti.applica()}")
        self.stdout.write(f"Crediti da rimborsare segnalati: {crediti.avvisa_da_rimborsare()}")
