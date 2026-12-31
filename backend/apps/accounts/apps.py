from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "apps.accounts"
    verbose_name = "Account"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from apps.core.storico import campi_riservati

        from . import models

        auditlog.register(models.User, exclude_fields=["password", "last_login"])
        auditlog.register(models.Invito, exclude_fields=["token"])
        auditlog.register(models.AzioneAccount)
        auditlog.register(models.LinkAttivazione, exclude_fields=["impronta"])

        # The ways in, of allauth: who changed what, never the keys nor what a provider says.
        from allauth.account.models import EmailAddress
        from allauth.mfa.models import Authenticator
        from allauth.socialaccount.models import SocialAccount

        auditlog.register(EmailAddress)
        auditlog.register(Authenticator, exclude_fields=["data", "last_used_at"])
        auditlog.register(
            SocialAccount,
            exclude_fields=["extra_data", "last_login"],
            **campi_riservati(SocialAccount, solo=("uid",)),
        )

        from allauth.account.signals import email_confirmed

        from .senza_email import email_confermata

        email_confirmed.connect(email_confermata, dispatch_uid="qdc_senza_email")

        from django.contrib.auth.signals import user_logged_in

        from .adapters import collega_all_accesso

        user_logged_in.connect(collega_all_accesso, dispatch_uid="qdc_collega_invito")
