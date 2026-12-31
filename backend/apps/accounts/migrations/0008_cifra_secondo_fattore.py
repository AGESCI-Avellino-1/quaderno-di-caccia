"""The secrets of the authenticator apps saved before are encrypted too (apps.accounts.mfa)."""

from django.db import migrations

CAMPI = ("secret", "seed")


def cifra(apps, schema_editor):
    from apps.accounts.mfa import PREFISSO, MFAAdapter
    from apps.impostazioni import segreti

    if not segreti.disponibile():
        return
    adattatore = MFAAdapter()
    for riga in apps.get_model("mfa", "Authenticator").objects.filter(
        type__in=("totp", "recovery_codes")
    ):
        nuovi = {
            campo: adattatore.encrypt(valore)
            for campo in CAMPI
            if (valore := riga.data.get(campo)) and not valore.startswith(PREFISSO)
        }
        # Codes imported from elsewhere, one by one.
        if riga.data.get("migrated_codes"):
            nuovi["migrated_codes"] = [
                c if c.startswith(PREFISSO) else adattatore.encrypt(c)
                for c in riga.data["migrated_codes"]
            ]
        if nuovi:
            riga.data = {**riga.data, **nuovi}
            riga.save(update_fields=["data"])


def decifra(apps, schema_editor):
    from apps.accounts.mfa import MFAAdapter

    adattatore = MFAAdapter()
    for riga in apps.get_model("mfa", "Authenticator").objects.filter(
        type__in=("totp", "recovery_codes")
    ):
        dati = {c: adattatore.decrypt(riga.data[c]) for c in CAMPI if riga.data.get(c)}
        if riga.data.get("migrated_codes"):
            dati["migrated_codes"] = [adattatore.decrypt(c) for c in riga.data["migrated_codes"]]
        riga.data = {**riga.data, **dati}
        riga.save(update_fields=["data"])


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0007_azioni_permessi"),
        ("mfa", "0003_authenticator_type_uniq"),
    ]

    operations = [migrations.RunPython(cifra, decifra)]
