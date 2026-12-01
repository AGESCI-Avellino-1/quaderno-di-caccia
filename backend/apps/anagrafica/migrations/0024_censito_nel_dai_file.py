"""The year of the census again, read from the imports' files (DEC-455).

0023 gave everyone the `anno_scout` of the latest applied import, but that field held the
year of the export's first row, the oldest of a multi-year export (1990, 1995 on the first
installation): nobody was censito. Here every applied import's file is read again with the
import's own parser (pure, no database) and each member gets the latest year a row brings them
as active (N, R, I), as `importazione.servizi._censito` does from now on.
"""

import logging

from django.db import migrations

logger = logging.getLogger(__name__)
STATI_ATTIVI = {"N", "R", "I"}


def dai_file(apps, schema_editor):
    from apps.importazione.buonastrada import leggi_ricerca_soci

    Importazione = apps.get_model("importazione", "ImportazioneBuonaStrada")
    Persona = apps.get_model("anagrafica", "Persona")
    anni: dict[str, int] = {}
    for importazione in Importazione.objects.filter(stato="APPLICATA").order_by("applicata_il"):
        try:
            with importazione.file.open("rb") as file:
                risultato = leggi_ricerca_soci(file.read())
        except Exception as errore:  # noqa: BLE001 - a file gone or unreadable: the next import fixes it
            logger.warning(
                "Importazione %s non riletta: %s", importazione.pk, type(errore).__name__
            )
            continue
        massimo = None
        for riga in risultato.righe:
            if riga.anno_scout and (massimo is None or riga.anno_scout > massimo):
                massimo = riga.anno_scout
            if riga.stato in STATI_ATTIVI and riga.anno_scout and riga.codice_socio:
                anni[riga.codice_socio] = max(anni.get(riga.codice_socio, 0), riga.anno_scout)
        if massimo and importazione.anno_scout != massimo:
            importazione.anno_scout = massimo
            importazione.save(update_fields=["anno_scout"])
    Persona.objects.exclude(censito_nel=None).update(censito_nel=None)
    for codice, anno in anni.items():
        Persona.objects.filter(codice_socio=codice).update(censito_nel=anno)


class Migration(migrations.Migration):
    dependencies = [
        ("anagrafica", "0023_censito_nel"),
        ("importazione", "0002_dati_aggiornati_al"),
    ]

    operations = [migrations.RunPython(dai_file, migrations.RunPython.noop)]
