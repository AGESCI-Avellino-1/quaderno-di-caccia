# allauth's own admin must be registered before it is replaced here.
import allauth.account.admin  # noqa: F401
import allauth.mfa.admin  # noqa: F401
import allauth.socialaccount.admin  # noqa: F401
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.socialaccount.models import SocialAccount, SocialApp, SocialToken
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group

from .amministrazione import SolaLettura
from .models import Invito, User

# Ways into someone's account, or the secrets behind them (DEC-577): the addresses and the
# Google and Apple accounts are only looked at, the rest is not there at all.
for modello in (EmailAddress, SocialAccount, Authenticator, SocialApp, SocialToken, Group):
    if admin.site.is_registered(modello):
        admin.site.unregister(modello)


@admin.register(User)
class UserAdmin(SolaLettura, BaseUserAdmin):
    """Read only (DEC-577); never the password's hash."""

    ordering = ["email"]
    list_display = ["email", "is_active", "amministratore_tecnico", "is_staff", "last_login"]
    search_fields = ["email"]
    fieldsets = (
        (None, {"fields": ("email",)}),
        ("Ruolo tecnico", {"fields": ("amministratore_tecnico",)}),
        ("Permessi Django", {"fields": ("is_active", "is_staff", "is_superuser")}),
        ("Date", {"fields": ("last_login", "date_joined")}),
    )


@admin.register(EmailAddress)
class IndirizzoAdmin(SolaLettura, admin.ModelAdmin):
    list_display = ["email", "user", "primary", "verified"]
    search_fields = ["email"]


@admin.register(SocialAccount)
class AccountEsternoAdmin(SolaLettura, admin.ModelAdmin):
    list_display = ["user", "provider", "last_login"]
    fields = ["user", "provider", "last_login", "date_joined"]
    search_fields = ["user__email"]


@admin.register(Invito)
class InvitoAdmin(SolaLettura, admin.ModelAdmin):
    """Read only and without the token: whoever has it can take the account (DEC-577)."""

    list_display = ["email", "persona", "scadenza", "usato_il", "creato_da"]
    search_fields = ["email", "persona__cognome", "persona__nome"]
    exclude = ["token"]
