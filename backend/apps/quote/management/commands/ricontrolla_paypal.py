"""PayPal payments left halfway (DEC-533): approved but never taken, waiting for PayPal, or
whose answer got lost; every quarter of an hour (cron). Does nothing without open ones."""

from django.core.management.base import BaseCommand

from apps.quote.pagamenti_paypal import ricontrolla


class Command(BaseCommand):
    help = "Ricontrolla con PayPal i pagamenti e le restituzioni ancora aperti."

    def handle(self, *args, **options) -> None:
        self.stdout.write(f"Pagamenti PayPal ricontrollati: {ricontrolla()}")
