"""The stock of the group's own items (DEC-506) becomes the group's stock (DEC-543): its
thresholds, the requests served from it, the bulk purchases that fill it. In a migration of
its own: PostgreSQL does not alter a table whose rows were just changed."""

from django.db import migrations


def avanti(apps, schema_editor):
    Articolo = apps.get_model("scoutshop", "ArticoloShop")
    Soglia = apps.get_model("scoutshop", "SogliaScorta")
    Richiesta = apps.get_model("scoutshop", "RichiestaShop")
    Movimento = apps.get_model("scoutshop", "MovimentoScorta")
    for articolo in Articolo.objects.filter(del_gruppo=True, soglia_scorta__gt=0):
        Soglia.objects.create(articolo=articolo, pezzi=articolo.soglia_scorta)
    proprie = Richiesta.objects.filter(articolo__del_gruppo=True)
    proprie.filter(persona=None, unita=None).update(per_deposito=True)
    proprie.filter(
        per_deposito=False, ordine=None, stato__in=["CONFERMATA", "CONSEGNATA"]
    ).update(dal_deposito=True)
    # The reason no longer names who received the pieces.
    Movimento.objects.filter(motivo__startswith="Consegnato a ").update(
        motivo="Consegna di una richiesta"
    )


def indietro(apps, schema_editor):
    Soglia = apps.get_model("scoutshop", "SogliaScorta")
    for soglia in Soglia.objects.filter(unita=None, taglia="", articolo__del_gruppo=True):
        soglia.articolo.soglia_scorta = soglia.pezzi
        soglia.articolo.save(update_fields=["soglia_scorta"])


class Migration(migrations.Migration):

    dependencies = [("scoutshop", "0011_deposito")]

    operations = [migrations.RunPython(avanti, indietro)]
