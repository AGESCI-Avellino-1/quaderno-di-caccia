"""Sign-up is open only through a valid invitation stored in the session (DEC-21). An account
that already exists without a person is linked by the same invitation (DEC-575)."""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.providers.base import AuthProcess
from django.contrib.auth import update_session_auth_hash
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpResponseRedirect
from django.utils import timezone

from .models import Invito
from .servizi import email_nella_scheda

CHIAVE_SESSIONE_INVITO = "qdc_invito_token"


def invito_in_sessione(request) -> Invito | None:
    token = request.session.get(CHIAVE_SESSIONE_INVITO) if request else None
    if not token:
        return None
    invito = Invito.objects.select_related("persona").filter(token=token).first()
    if invito is None or not invito.valido:
        return None
    return invito


@transaction.atomic
def collega_invito(request, user, nuovo: bool = False) -> bool:
    """Link the account to the invited Persona and consume the invitation. Never an account
    with another address, one that already has a person or one whose address still waits for
    its confirmation, nor a person who has an account (DEC-575). `nuovo`: created just now
    with this invitation. True: linked."""
    invito = invito_in_sessione(request)
    if invito is None or not _collegabile(invito, user):
        return False
    if not nuovo:
        _solo_chi_e_entrato(request, user)
    persona = invito.persona
    persona.utente = user
    persona.save(update_fields=["utente", "aggiornato_il"])
    email_nella_scheda(persona, user)
    invito.usato_il = timezone.now()
    invito.save(update_fields=["usato_il", "aggiornato_il"])
    request.session.pop(CHIAVE_SESSIONE_INVITO, None)
    if invito.da_link_id:
        # Asked through the ragazzo's personal link (DEC-309): spent, parents told.
        from .attivazione import avvisa_genitori

        invito.da_link.usato_il = invito.usato_il
        invito.da_link.save(update_fields=["usato_il", "aggiornato_il"])
        avvisa_genitori(persona)
    # The invitation reached this address: allauth then marks it verified (it asks
    # after save_user, when the invitation is already consumed), so no second
    # confirmation email and the new account is logged in at once.
    DefaultAccountAdapter().stash_verified_email(request, user.email)
    return True


def _solo_chi_e_entrato(request, user) -> None:
    """An account that was there before the invitation may have been prepared by somebody else
    with the address of the person invited: of the ways in, only the one used now stays. The
    password, passkeys, second factor, linked accounts, other addresses and sessions go
    (DEC-575). Who chose the password and used another way in sets a new one."""
    from allauth.account.authentication import get_authentication_records
    from allauth.account.models import EmailAddress
    from allauth.mfa.models import Authenticator
    from allauth.socialaccount.models import SocialAccount

    from apps.dispositivi.servizi import chiudi_sessioni

    usati = get_authentication_records(request)
    modi = {u["method"] for u in usati}
    mfa = [u["id"] for u in usati if u["method"] == "mfa" and "id" in u]
    esterni = {(u["provider"], u["uid"]) for u in usati if u["method"] == "socialaccount"}
    Authenticator.objects.filter(user=user).exclude(pk__in=mfa).delete()
    EmailAddress.objects.filter(user=user).exclude(email__iexact=user.email).delete()
    for account in SocialAccount.objects.filter(user=user):
        if (account.provider, account.uid) not in esterni:
            account.delete()
    if not modi & {"password", "password_reset"} and user.has_usable_password():
        user.set_unusable_password()
        user.save(update_fields=["password"])
        update_session_auth_hash(request, user)
    chiudi_sessioni(user, tranne=request.session.session_key)


def _collegabile(invito: Invito, user) -> bool:
    from allauth.account.models import EmailAddress

    from apps.anagrafica.models import Persona

    if invito.email.lower() != (user.email or "").lower() or not user.is_active:
        return False
    if invito.persona.utente_id is not None or Persona.objects.filter(utente=user).exists():
        return False
    # A new account is saved before its address is recorded: the invitation confirms it.
    return not EmailAddress.objects.filter(
        user=user, email__iexact=user.email, verified=False
    ).exists()


def collega_all_accesso(sender, request, user, **kwargs) -> None:
    """Logging in after opening the invitation, in any way (DEC-575)."""
    if request is not None and hasattr(request, "session"):
        collega_invito(request, user)


# allauth's emails that can be sent with our settings, and our template for each
# (DEC-250): the values come from allauth's context; any other prefix keeps allauth's own
# text. The notices of a change to the ways in are in `AVVISI`.
EMAIL_ALLAUTH = {
    "account/email/login_code": ("codice_accesso", {"Codice": "code"}),
    "account/email/password_reset_key": ("reimposta_password", {"Link": "password_reset_url"}),
    "account/email/email_confirmation_signup": (
        "verifica_email_registrazione",
        {"Link": "activate_url"},
    ),
    "account/email/email_confirmation": ("verifica_email", {"Link": "activate_url"}),
    "account/email/account_already_exists": (
        "account_esistente",
        {"Email": "email", "Link": "password_reset_url"},
    ),
}
# What changed in the ways in, told to who has the account (ACCOUNT_EMAIL_NOTIFICATIONS).
AVVISI = {
    "account/email/password_changed": "la password è stata cambiata",
    "account/email/password_set": "è stata scelta una password",
    "account/email/password_reset": "è stata scelta una nuova password",
    "account/email/email_changed": "l'indirizzo dell'account è diventato {to_email}",
    "account/email/email_deleted": "è stato tolto l'indirizzo {deleted_email}",
    "socialaccount/email/account_connected": "ora si entra anche con {provider}",
    "socialaccount/email/account_disconnected": "non si entra più con {provider}",
    "mfa/email/webauthn_added": "è stata aggiunta una passkey (l'accesso con impronta, volto o "
    "codice del dispositivo)",
    "mfa/email/webauthn_removed": "è stata tolta una passkey (l'accesso con impronta, volto o "
    "codice del dispositivo)",
    "mfa/email/totp_activated": "all'accesso ora serve anche il codice di un'app",
    "mfa/email/totp_deactivated": "all'accesso non serve più il codice di un'app",
}
# Made by allauth together with the first passkey, never by the person: already told.
SENZA_AVVISO = {"mfa/email/recovery_codes_generated"}


def _avvisa(template_prefix: str, email: str, context: dict) -> None:
    from django.conf import settings

    from apps.impostazioni.email import invia_comunque

    provider = getattr(context.get("provider"), "name", "")
    cosa = AVVISI[template_prefix].format_map(
        {
            "to_email": context.get("to_email", ""),
            "deleted_email": context.get("deleted_email", ""),
            "provider": provider,
        }
    )
    quando = timezone.localtime(context.get("timestamp"))
    invia_comunque(
        "avviso_account",
        {
            "Cosa": cosa,
            "Quando": f"{quando:%d/%m/%Y} alle {quando:%H:%M}",
            "Link": f"{settings.FRONTEND_URL}/account/reimposta-password",
        },
        [email],
    )


class AccountAdapter(DefaultAccountAdapter):
    def send_mail(self, template_prefix, email, context):
        """allauth's emails from the group's templates (DEC-250)."""
        if template_prefix in SENZA_AVVISO:
            return None
        if template_prefix in AVVISI:
            return _avvisa(template_prefix, email, context)
        if template_prefix not in EMAIL_ALLAUTH:
            return super().send_mail(template_prefix, email, context)
        from apps.impostazioni.email import messaggio

        modello, campi = EMAIL_ALLAUTH[template_prefix]
        valori = {
            nome: str({**context, "email": email}.get(campo, "")) for nome, campo in campi.items()
        }
        return messaggio(modello, valori, email).send()

    def render_mail(self, template_prefix, email, context, headers=None):
        """allauth's other emails (account notices) always go (DEC-276)."""
        from apps.impostazioni.posta import INTESTAZIONE_TIPO, TIPO_ACCOUNT

        return super().render_mail(
            template_prefix,
            email,
            context,
            headers={**(headers or {}), INTESTAZIONE_TIPO: TIPO_ACCOUNT},
        )

    def get_login_stages(self) -> list[str]:
        """Passkeys are a way in, not a second factor (DEC-240): see stages.py."""
        return [
            (
                "apps.accounts.stages.SecondoFattoreStage"
                if stage == "allauth.mfa.stages.AuthenticateStage"
                else stage
            )
            for stage in super().get_login_stages()
        ]

    def is_open_for_signup(self, request) -> bool:
        """An invitation, or a registration code from the app (DEC-120)."""
        from apps.iscrizioni.servizi import in_sessione

        return invito_in_sessione(request) is not None or in_sessione(request) is not None

    def clean_email(self, email):
        """Signing up with an invitation takes the invited address only (DEC-575): with
        another one an account without a person would be born. Not asked of the other
        forms with an email, nor of who also has a registration code in this session."""
        from apps.iscrizioni.servizi import in_sessione

        email = super().clean_email(email)
        if self.request is not None and self.request.path.endswith("/signup"):
            invito = invito_in_sessione(self.request)
            if (
                invito is not None
                and invito.email.lower() != email.lower()
                and in_sessione(self.request) is None
            ):
                raise ValidationError("Usa l'indirizzo a cui è arrivato l'invito.")
        return email

    def save_user(self, request, user, form, commit=True):
        from apps.iscrizioni.servizi import richiesta_da_sessione

        user = super().save_user(request, user, form, commit=commit)
        if commit and not collega_invito(request, user, nuovo=True):
            richiesta_da_sessione(request, user)
        return user


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin) -> None:
        """Google and Apple are each person's own: never while using the app as someone else
        (DEC-167). The middleware already refuses these addresses; this holds if they change."""
        if getattr(request, "impersonatore", None) is not None:
            raise ImmediateHttpResponse(HttpResponseRedirect("/"))
        # The app only logs in with them: it never adds one to the account of who is inside.
        if sociallogin.state.get("process") == AuthProcess.CONNECT:
            raise ImmediateHttpResponse(HttpResponseRedirect("/"))

    def is_open_for_signup(self, request, sociallogin) -> bool:
        """Only with the invited address, as for the sign-up with a password (DEC-575)."""
        invito = invito_in_sessione(request)
        return invito is not None and (
            invito.email.lower() == (sociallogin.user.email or "").lower()
        )

    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form=form)
        collega_invito(request, user, nuovo=True)
        return user
