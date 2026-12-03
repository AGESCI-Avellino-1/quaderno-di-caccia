"""Every night: the ScoutShop catalog follows the site's prices and availability (DEC-501)."""

from django.core.management.base import BaseCommand

from apps.impostazioni import funzioni
from apps.scoutshop.sito import aggiorna_di_notte


class Command(BaseCommand):
    help = "Legge il catalogo dal sito dello ScoutShop e aggiorna prezzi e disponibilità."

    def handle(self, *args, **opzioni):
        if not funzioni.attiva(funzioni.SCOUTSHOP):
            return
        aggiornamento = aggiorna_di_notte()
        if aggiornamento is None:
            self.stdout.write("Una lettura del sito è già in corso.")
        elif aggiornamento.errore:
            self.stdout.write(f"Sito non letto: {aggiornamento.errore}")
        else:
            self.stdout.write(f"Articoli letti: {len(aggiornamento.letti)}")
