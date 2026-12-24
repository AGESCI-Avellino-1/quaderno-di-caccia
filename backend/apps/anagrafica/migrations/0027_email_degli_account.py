"""The accounts already there: their email in the registry, as a correction to take to
BuonaStrada (DEC-548), as `accounts.servizi.email_nella_scheda` does from now on."""

from django.db import migrations

INTERNO = "@senza-email.qdc.invalid"  # accounts.senza_email.DOMINIO: nobody receives it


def email_degli_account(apps, schema_editor):
    Persona = apps.get_model("anagrafica", "Persona")
    Correzione = apps.get_model("anagrafica", "CorrezioneAnagrafica")
    for persona in Persona.objects.filter(utente__isnull=False).select_related("utente"):
        email = persona.utente.email
        if (
            not email
            or email.lower().endswith(INTERNO)
            or email.casefold() == persona.email.casefold()
            or Persona.objects.exclude(pk=persona.pk).filter(email__iexact=email).exists()
        ):
            continue
        aperta = Correzione.objects.filter(
            persona=persona, campo="email", stato__in=["IN_ATTESA", "INOLTRATA"]
        ).first()
        if aperta is None:
            Correzione.objects.create(
                persona=persona,
                campo="email",
                valore_precedente=persona.email,
                valore_corretto=email,
            )
        elif aperta.valore_precedente.casefold() == email.casefold():
            aperta.delete()  # back to what BuonaStrada has
        else:
            aperta.valore_corretto = email
            aperta.stato = "IN_ATTESA"
            aperta.inoltrata_il = aperta.inoltrata_da = aperta.segnalata_il = None
            aperta.save()
        persona.email = email
        persona.save(update_fields=["email", "aggiornato_il"])


class Migration(migrations.Migration):
    dependencies = [
        ("anagrafica", "0026_eccezione_unita"),
        ("accounts", "0006_nuova_password"),
    ]

    operations = [migrations.RunPython(email_degli_account, migrations.RunPython.noop)]
