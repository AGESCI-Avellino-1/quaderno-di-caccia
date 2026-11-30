from django.apps import AppConfig


class AggiornamentiConfig(AppConfig):
    """Updating the server from the administration (DEC-446): the latest release on GitHub
    and the requests, run on the host by an unit of systemd, never by the container."""

    name = "apps.aggiornamenti"
    verbose_name = "Aggiornamenti del server"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from . import models

        auditlog.register(models.RichiestaAggiornamento, exclude_fields=["log"])
