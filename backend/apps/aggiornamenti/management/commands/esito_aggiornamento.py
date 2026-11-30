"""Run by `scripts/esegui-aggiornamento.sh` at the end (DEC-446): the outcome written by
`aggiorna.sh` goes into the history and the technical administrators get the email, even
when nobody keeps the page open."""

from django.core.management.base import BaseCommand

from apps.aggiornamenti import servizi


class Command(BaseCommand):
    help = "Registra l'esito dell'aggiornamento del server e lo manda agli amministratori tecnici."

    def handle(self, *args, **options):
        richiesta = servizi.sincronizza()
        if richiesta is None:
            self.stdout.write("Nessun aggiornamento da registrare.")
        else:
            self.stdout.write(
                f"Aggiornamento a {richiesta.versione}: {richiesta.get_stato_display()}."
            )
