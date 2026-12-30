"""The retention table at work (DEC-584, `apps.core.conservazione`). By default it only counts
what is past its term: numbers, never names. With --applica it removes it, for good.

On a server already in use, read the count before the first --applica and before adding the
line of deploy/cron/qdc.crontab."""

from django.core.management.base import BaseCommand

from apps.core import conservazione


class Command(BaseCommand):
    help = (
        "Conta i dati oltre il termine di conservazione, senza toccarli. "
        "Con --applica li cancella: non si può annullare."
    )

    def add_arguments(self, parser) -> None:
        parser.add_argument("--applica", action="store_true", help="Cancella davvero.")
        parser.add_argument(
            "--tabella", action="store_true", help="Mostra la tabella dei termini e basta."
        )

    def handle(self, *args, applica: bool = False, tabella: bool = False, **options) -> None:
        if tabella:
            self.stdout.write(conservazione.tabella())
            return
        esito = conservazione.applica() if applica else conservazione.conta()
        for regola, quanti in esito:
            self.stdout.write(f"{quanti:>7}  {regola.dato} [{regola.quanto}]")
        self.stdout.write(
            "Cancellati." if applica else "Solo contati: non è stato cancellato niente."
        )
