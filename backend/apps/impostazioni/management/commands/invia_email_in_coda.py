"""Sends the queued emails a block at a time (DEC-311). With --continua it never stops:
the "posta" service of compose.prod.yml runs it so. It also publishes the notices whose hour
has come (DEC-545), before the queue so that their emails go with it.

There it is the container's first process, which Linux does not stop on SIGTERM unless it
asks to: without the handler below Docker waits, then kills it in the middle of a block, and
the emails already sent are sent again (their transaction is lost)."""

import logging
import signal
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

from apps.bacheca import servizi as bacheca
from apps.impostazioni import coda
from apps.notifiche import servizi as notifiche

logger = logging.getLogger(__name__)

# How often the queue is looked at; the pause between blocks is in the settings.
OGNI_SECONDI = 15


class Command(BaseCommand):
    help = "Pubblica gli avvisi pianificati e manda le email in coda, un blocco alla volta."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--continua", action="store_true", help="Non si ferma: guarda la coda ogni 15 secondi."
        )

    def handle(self, *args, **options) -> None:
        fermo = []
        inviate = 0

        def email() -> None:
            nonlocal inviate
            inviate += coda.smaltisci(fermati=lambda: bool(fermo))

        lavori = {
            "avvisi pianificati": bacheca.pubblica_pianificati,
            "email": email,
            "notifiche": notifiche.smaltisci,
        }
        if not options["continua"]:
            falliti = [nome for nome, lavoro in lavori.items() if not self._esegui(nome, lavoro)]
            self.stdout.write(f"Email inviate: {inviate}.")
            if falliti:
                raise CommandError(f"Non riuscito: {', '.join(falliti)}.")
            return

        def fermati(*_) -> None:
            fermo.append(True)

        prima = {s: signal.signal(s, fermati) for s in (signal.SIGTERM, signal.SIGINT)}
        try:
            while not fermo:
                close_old_connections()
                for nome, lavoro in lavori.items():
                    if not fermo:
                        self._esegui(nome, lavoro)
                for _ in range(OGNI_SECONDI):
                    if fermo:
                        break
                    time.sleep(1)
        finally:
            for segnale, gestore in prima.items():
                signal.signal(segnale, gestore)

    def _esegui(self, nome: str, lavoro) -> bool:
        """Each job on its own: one that fails is tried again at the next turn and does not
        stop the others. Only the kind of error in the log: its text may hold an address."""
        try:
            lavoro()
        except Exception as errore:
            logger.error("Servizio posta, %s: %s", nome, type(errore).__name__)
            return False
        return True
