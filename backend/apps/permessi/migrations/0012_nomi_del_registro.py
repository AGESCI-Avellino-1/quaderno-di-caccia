"""The name of who read, for the entries already there whose account still exists (DEC-583)."""

from django.db import migrations


def scrivi_i_nomi(apps, schema_editor):
    Accesso = apps.get_model("permessi", "AccessoDatoSensibile")
    Persona = apps.get_model("anagrafica", "Persona")
    User = apps.get_model("accounts", "User")
    persone = {
        utente: f"{nome} {cognome}"[:200]
        for utente, nome, cognome in Persona.objects.filter(utente__isnull=False).values_list(
            "utente_id", "nome", "cognome"
        )
    }
    for campo in ("utente", "per_conto_di"):
        presenti = Accesso.objects.filter(**{f"{campo}__isnull": False}).order_by()
        for pk in list(presenti.values_list(f"{campo}_id", flat=True).distinct()):
            nome = persone.get(pk) or User.objects.get(pk=pk).email[:200]
            Accesso.objects.filter(**{f"{campo}_id": pk, f"nome_{campo}": ""}).update(
                **{f"nome_{campo}": nome}
            )


class Migration(migrations.Migration):
    dependencies = [("permessi", "0011_nome_di_chi_ha_letto")]

    operations = [migrations.RunPython(scrivi_i_nomi, migrations.RunPython.noop)]
