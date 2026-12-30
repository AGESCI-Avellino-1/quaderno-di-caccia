"""Close the roles left open by who is no longer a capo (DEC-591): they end with the last
membership in the Co.Ca. From now on `servizi.chiudi_incarichi_senza_titolo` does it."""

from datetime import date, timedelta

from django.db import migrations
from django.db.models import Q

# Of the ragazzi: they do not come from the Co.Ca.
DEI_RAGAZZI = [
    "CSQ",
    "VCSQ",
    "CASSIERE",
    "CICALA",
    "CRONISTA",
    "GUARDIANO_ANGOLO",
    "GUARDIANO_STILE",
    "GUARDIANO_TEMPO",
    "INFERMIERE",
    "LITURGISTA",
    "MAGAZZINIERE",
    "AIUTO_MAGAZZINIERE",
    "MERCURIO",
    "CONSIGLIO_ANZIANI",
]


def chiudi(apps, schema_editor):
    Incarico = apps.get_model("organizzazione", "Incarico")
    Appartenenza = apps.get_model("anagrafica", "Appartenenza")
    oggi = date.today()
    in_corso = Q(data_fine__isnull=True) | Q(data_fine__gt=oggi)
    aperti = Incarico.objects.filter(in_corso).exclude(ruolo__in=DEI_RAGAZZI)
    for incarico in aperti.iterator():
        da_capo = Appartenenza.objects.filter(persona_id=incarico.persona_id, ruolo="CAPO")
        # Also a membership starting later keeps the role; who never was a capo is left alone.
        if not da_capo.exists() or da_capo.filter(in_corso).exists():
            continue
        # The treasurer of an R/S unit may be one of its ragazzi.
        if (
            incarico.ruolo == "TESORIERE_UNITA"
            and Appartenenza.objects.filter(
                in_corso,
                persona_id=incarico.persona_id,
                ruolo="RAGAZZO",
                unita_id=incarico.unita_id,
            ).exists()
        ):
            continue
        fine = max(da_capo.values_list("data_fine", flat=True))
        # Given after the end: kept in the history for one day, the shortest period allowed.
        incarico.data_fine = max(fine, incarico.data_inizio + timedelta(days=1))
        incarico.save(update_fields=["data_fine"])


class Migration(migrations.Migration):
    dependencies = [
        ("organizzazione", "0036_paypal_commissione_esatta"),
        ("anagrafica", "0027_email_degli_account"),
    ]

    operations = [migrations.RunPython(chiudi, migrations.RunPython.noop)]
