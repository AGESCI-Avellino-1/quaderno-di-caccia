"""The mailing lists on Google follow the app (DEC-558): every quarter of an hour where something
changed, once a night all of them (`--tutto`), looking at Google too. Off, it does nothing."""

from django.core.management.base import BaseCommand

from apps.gruppi_google.nuovo_indirizzo import pulisci_scadute
from apps.gruppi_google.servizi import aggiorna_tutte


class Command(BaseCommand):
    help = "Aggiorna i gruppi Google delle mailing list."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--tutto", action="store_true", help="Controlla ogni gruppo anche su Google."
        )

    def handle(self, *args, **options) -> None:
        pulisci_scadute()
        aggiornate, ferme = aggiorna_tutte(completo=options["tutto"])
        if aggiornate or ferme:
            self.stdout.write(f"Mailing list aggiornate: {aggiornate}, ferme: {ferme}")
