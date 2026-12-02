"""A reported payment linked to one or more receipts (DEC-464)."""

from django.db import migrations, models


def copia(apps, schema_editor):
    Segnalazione = apps.get_model("quote", "SegnalazionePagamento")
    for segnalazione in Segnalazione.objects.exclude(pagamento=None):
        segnalazione.pagamenti.add(segnalazione.pagamento_id)


def ripristina(apps, schema_editor):
    Segnalazione = apps.get_model("quote", "SegnalazionePagamento")
    for segnalazione in Segnalazione.objects.all():
        primo = segnalazione.pagamenti.order_by("pk").first()
        if primo is not None:
            segnalazione.pagamento = primo
            segnalazione.save(update_fields=["pagamento"])


class Migration(migrations.Migration):
    dependencies = [("quote", "0010_metodo_carta")]

    operations = [
        migrations.AddField(
            model_name="segnalazionepagamento",
            name="pagamenti",
            field=models.ManyToManyField(
                blank=True, related_name="segnalazioni", to="quote.pagamento"
            ),
        ),
        migrations.RunPython(copia, ripristina),
        migrations.RemoveField(model_name="segnalazionepagamento", name="pagamento"),
    ]
