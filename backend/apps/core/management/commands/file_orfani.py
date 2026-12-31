from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

from apps.core import file_su_disco


class Command(BaseCommand):
    help = "Conta i file su disco che nessun dato usa più; con --applica li cancella."

    def add_arguments(self, parser):
        parser.add_argument("--applica", action="store_true", help="Cancella i file contati.")

    def handle(self, *args, applica: bool, **options):
        orfani = file_su_disco.orfani()
        if not applica:
            self.stdout.write(f"File non più usati: {len(orfani)}. Nessuno è stato cancellato.")
            return
        for nome in orfani:
            default_storage.delete(nome)
        self.stdout.write(f"File non più usati cancellati: {len(orfani)}.")
