"""Daily: the ScoutShop requests the staff has not confirmed after a week (DEC-487)."""

from django.core.management.base import BaseCommand

from apps.impostazioni import funzioni
from apps.scoutshop.servizi import promemoria


class Command(BaseCommand):
    help = "Ricorda allo staff le richieste allo ScoutShop da confermare da più di 7 giorni."

    def handle(self, *args, **opzioni):
        if not funzioni.attiva(funzioni.SCOUTSHOP):
            return
        self.stdout.write(f"Promemoria inviati: {promemoria()}")
