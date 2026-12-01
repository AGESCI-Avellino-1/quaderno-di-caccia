from django.apps import AppConfig


class PrivacyConfig(AppConfig):
    """The privacy forms of the members (DEC-447): who has it in order, the AGESCI forms filled
    in by the app, the signed ones uploaded and checked. Signed forms are personal data with
    signatures: never in the admin, read only through the API and the access log."""

    name = "apps.privacy"
    verbose_name = "Privacy dei soci"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from . import models

        auditlog.register(models.ModuloPrivacy)
        auditlog.register(models.PrivacyFirmata, exclude_fields=["file"])
        auditlog.register(models.ScadenzaPrivacy)
        auditlog.register(models.CensimentoSocio)
