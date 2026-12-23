from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [("scoutshop", "0012_dalla_scorta_al_deposito")]

    operations = [migrations.RemoveField(model_name="articoloshop", name="soglia_scorta")]
