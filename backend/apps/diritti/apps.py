from django.apps import AppConfig


class DirittiConfig(AppConfig):
    name = "apps.diritti"
    verbose_name = "Diritti degli interessati"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from apps.core.storico import campi_riservati

        from . import models

        auditlog.register(
            models.RichiestaDiritti, **campi_riservati(models.RichiestaDiritti, solo=("note",))
        )
