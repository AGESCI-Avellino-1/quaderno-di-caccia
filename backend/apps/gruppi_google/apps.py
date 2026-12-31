from django.apps import AppConfig


class GruppiGoogleConfig(AppConfig):
    """The group's mailing lists as Google Groups (DEC-558), a feature the group may switch off
    (DEC-421)."""

    name = "apps.gruppi_google"
    verbose_name = "Mailing list con i gruppi Google"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from . import models

        auditlog.register(models.Configurazione, exclude_fields=["in_corso_dal"])
        auditlog.register(models.Prefisso)
        auditlog.register(
            models.Lista, exclude_fields=["aggiornata_il", "problema", "da_impostare"]
        )
        # Whoever changes an address, also for someone else: only here, nobody is told.
        auditlog.register(models.SceltaPersona, exclude_fields=["in_attesa_impronta"])
        auditlog.register(models.Uscita)
