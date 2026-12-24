"""Sends the queued emails a block at a time (DEC-311). With --continua it never stops:
the "posta" service of compose.prod.yml runs it so. It also publishes the notices whose hour
has come (DEC-545), before the queue so that their emails go with it.

There it is the container's first process, which Linux does not stop on SIGTERM unless it
asks to: without the handler below Docker waits, then kills it in the middle of a block, and
the emails already sent are sent again (their transaction is lost)."""

import signal
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from apps.bacheca import servizi as bacheca
from apps.impostazioni import coda
from apps.notifiche import servizi as notifiche

# How often the queue is looked at; the pause between blocks is in the settings.
OGNI_SECONDI = 15


class Command(BaseCommand):
    help = "Pubblica gli avvisi pianificati e manda le email in coda, un blocco alla volta."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--continua", action="store_true", help="Non si ferma: guarda la coda ogni 15 secondi."
        )

    def handle(self, *args, **options) -> None:
        if not options["continua"]:
            bacheca.pubblica_pianificati()
            inviate = coda.smaltisci()
            notifiche.smaltisci()
            self.stdout.write(f"Email inviate: {inviate}.")
            return
        fermo = []

        def fermati(*_) -> None:
            fermo.append(True)

        prima = {s: signal.signal(s, fermati) for s in (signal.SIGTERM, signal.SIGINT)}
        try:
            while not fermo:
                close_old_connections()
                bacheca.pubblica_pianificati()
                coda.smaltisci(fermati=lambda: bool(fermo))
                if not fermo:
                    notifiche.smaltisci()
                for _ in range(OGNI_SECONDI):
                    if fermo:
                        break
                    time.sleep(1)
        finally:
            for segnale, gestore in prima.items():
                signal.signal(segnale, gestore)
