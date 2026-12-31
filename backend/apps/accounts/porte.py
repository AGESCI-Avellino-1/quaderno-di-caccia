"""The addresses of allauth the app uses (frontend/src/api/allauth.ts). allauth has many more,
to change the email, the password, the linked accounts: a page the app does not offer answers
nothing, and what it offers starts from here. A new call of the PWA is added to `APERTE`."""

import re

from django.http import JsonResponse

APERTE = (
    "config",
    "auth/session",
    "auth/login",
    "auth/code/request",
    "auth/code/confirm",
    "auth/signup",
    "auth/email/verify",
    "auth/password/request",
    "auth/password/reset",
    "auth/provider/redirect",
    "auth/2fa/authenticate",
    "auth/webauthn/login",
    # Confirming who you are.
    "auth/reauthenticate",
    "auth/2fa/reauthenticate",
    "auth/webauthn/reauthenticate",
    # The passkeys of the Dispositivi page.
    "account/authenticators",
    "account/authenticators/webauthn",
)
# For `re_path`, before allauth's own urls. The specification (openapi) is served in
# development only.
CHIUSE = rf"^_allauth/(?!openapi|browser/v1/(?:{'|'.join(map(re.escape, APERTE))})$)"


def non_offerta(request) -> JsonResponse:
    return JsonResponse({"detail": "Questa pagina non c'è."}, status=404)
