from django.db import migrations


def promesse_gia_consegnate(apps, schema_editor):
    """The Promesse registered until now count as handed over (DEC-556)."""
    apps.get_model("progressione", "Promessa").objects.update(distintivo_pregresso=True)


class Migration(migrations.Migration):

    dependencies = [("progressione", "0016_distintivi_da_consegnare")]

    operations = [migrations.RunPython(promesse_gia_consegnate, migrations.RunPython.noop)]
