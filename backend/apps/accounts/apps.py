from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "apps.accounts"
    verbose_name = "Account"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from . import models

        auditlog.register(models.User, exclude_fields=["password", "last_login"])
        auditlog.register(models.Invito, exclude_fields=["token"])
        auditlog.register(models.AzioneAccount)
        auditlog.register(models.LinkAttivazione, exclude_fields=["impronta"])

        from allauth.account.signals import email_confirmed

        from .senza_email import email_confermata

        email_confirmed.connect(email_confermata, dispatch_uid="qdc_senza_email")

        from django.contrib.auth.signals import user_logged_in

        from .adapters import collega_all_accesso

        user_logged_in.connect(collega_all_accesso, dispatch_uid="qdc_collega_invito")
