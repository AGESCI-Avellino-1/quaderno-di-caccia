"""A week before the privacy deadline of the year, and on the day (DEC-455): an email to who
still has to hand the privacy form in (the adult member, the parents of a minor).

Run once a day from the host's scheduler, e.g.:

    55 7 * * *  cd /srv/qdc && docker compose exec -T web python manage.py promemoria_privacy
"""

from django.core.management.base import BaseCommand

from apps.privacy.servizi import promemoria_scadenza


class Command(BaseCommand):
    help = "Promemoria della scadenza della privacy: una settimana prima e il giorno stesso."

    def handle(self, *args, **options):
        inviate = promemoria_scadenza()
        self.stdout.write(f"Promemoria della privacy inviati: {inviate}.")
