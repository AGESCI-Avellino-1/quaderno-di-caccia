"""The Django admin for the technical administrators (DEC-12, DEC-166).

The way in is the app: no login page here, and a recent confirmation of who is asking
(`conferma.py`). Who holds the AMMINISTRATORE role, or the flag set at installation, enters the admin
and has every model permission there, checked on every request: the role's dates count,
and nothing is copied onto the account (`is_staff`, `is_superuser` stay as they are).
What gives powers is read only there (DEC-577, `SolaLettura`): roles, memberships, whose an
account is, its password, email, flags and ways in, the invitations. They change in the app,
where the reason is asked and the capigruppo are told (`gestione.py`).
Health data is not registered in the admin (DEC-12); acting as another user never
reaches it (apps.impersonazione).
"""

from urllib.parse import urlencode

from django.conf import settings
from django.contrib.admin.sites import AdminSite
from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponseRedirect
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from . import conferma


def _amministratore(user) -> bool:
    """Cached on the user for the request: the admin asks for many permissions."""
    if not hasattr(user, "_qdc_amministratore"):
        from apps.permessi.policy import e_amministratore

        user._qdc_amministratore = e_amministratore(user)
    return user._qdc_amministratore


class SolaLettura:
    """Mixin of the admin classes: to look at, never to add, change or delete."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


def _nell_app(percorso: str, **query) -> HttpResponseRedirect:
    coda = f"?{urlencode(query)}" if query else ""
    return HttpResponseRedirect(f"{settings.FRONTEND_URL}{percorso}{coda}")


class AmministrazioneQdc(AdminSite):
    site_header = "Quaderno di Caccia — amministrazione"
    site_title = "QdC"

    def has_permission(self, request):
        """Who may, and only after confirming who they are (`conferma.pannello_aperto`)."""
        user = request.user
        return (
            user.is_active
            and (user.is_staff or _amministratore(user))
            and conferma.pannello_aperto(request)
        )

    @method_decorator(login_not_required)
    @method_decorator(never_cache)
    def login(self, request, extra_context=None):
        """No login here: the app's page does it, with every way in and its second factor, and
        asks to confirm who is already logged in; then it comes back."""
        prossima = request.GET.get("next", "")
        if not prossima.startswith("/admin/") or prossima.startswith("/admin/login"):
            prossima = "/admin/"
        if self.has_permission(request):
            return HttpResponseRedirect(prossima)
        return _nell_app("/amministrazione/pannello", prossima=prossima)

    def password_change(self, request, extra_context=None):
        """In the app, where the account's address is told."""
        return _nell_app("/account/reimposta-password")


class PermessiAmministratore:
    """Authentication backend that only grants permissions: every model permission to
    the technical administrators. It never logs anyone in."""

    def authenticate(self, request, **credenziali):
        return None

    def get_user(self, user_id):
        return None

    def has_perm(self, user_obj, perm, obj=None):
        return user_obj.is_active and _amministratore(user_obj)

    def has_module_perms(self, user_obj, app_label):
        return user_obj.is_active and _amministratore(user_obj)
