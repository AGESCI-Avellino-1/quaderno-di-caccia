"""Confirming who you are where a session left open is not enough: updating the server
(DEC-446) and the administration panel.

The panel opens with a login or a confirmation of the last five minutes, then stays open while
it is used: an hour without touching it, eight at most. The confirmation is allauth's
(password, passkey, authenticator app); who has no authenticator app may also ask for a code by
email without logging out, which would wipe the data kept on the device.
"""

import logging
import time
from typing import Any

from django.utils.crypto import constant_time_compare, salted_hmac

from .models import User

logger = logging.getLogger(__name__)

CHIAVE_PANNELLO = "qdc_pannello"
INATTIVITA = 60 * 60
DURATA_MASSIMA = 8 * 60 * 60
# How often its use is written in the session, not at every page.
PASSO = 60

CHIAVE_CODICE = "qdc_codice_conferma"
DURATA_CODICE = 3 * 60  # as the login code
TENTATIVI = 3


class CodiceNonValido(Exception):
    """Said as it is to who wrote the code."""


def autenticazione_recente(request) -> bool:
    """A login or a reauthentication of allauth within its 5 minutes. Unlike allauth's own
    check, a login counts too (DEC-446)."""
    from allauth.account import app_settings
    from allauth.account.authentication import get_authentication_records

    limite = app_settings.REAUTHENTICATION_TIMEOUT
    adesso = time.time()
    return any(
        isinstance(r, dict) and adesso - float(r.get("at") or 0) < limite
        for r in get_authentication_records(request)
    )


def modi_di_conferma(user) -> list[dict[str, Any]]:
    """The ways allauth offers to confirm one's identity, as in its own 401 answers."""
    from allauth.account.internal.flows.reauthentication import get_reauthentication_flows

    try:
        return [
            {k: (list(v) if isinstance(v, list | tuple) else v) for k, v in f.items()}
            for f in get_reauthentication_flows(user)
        ]
    except Exception:  # an internal API of allauth: it never blocks the answer
        logger.exception("Non riesco a elencare i modi di conferma dell'identità")
        return []


def pannello_aperto(request) -> bool:
    """Whether the administration panel is open for this session, keeping it open."""
    sessione = getattr(request, "session", None)
    if sessione is None:
        return False
    adesso = time.time()
    segno = sessione.get(CHIAVE_PANNELLO)
    if segno and adesso - segno["uso"] < INATTIVITA and adesso - segno["dal"] < DURATA_MASSIMA:
        if adesso - segno["uso"] > PASSO:
            sessione[CHIAVE_PANNELLO] = {**segno, "uso": adesso}
        return True
    if not autenticazione_recente(request):
        return False
    sessione[CHIAVE_PANNELLO] = {"dal": adesso, "uso": adesso}
    return True


# --- The code by email ------------------------------------------------------------------------


def codice_via_email(user) -> bool:
    """Not to who has the authenticator app: the email alone would do without it."""
    from allauth.mfa.models import Authenticator
    from allauth.mfa.utils import is_mfa_enabled

    from .senza_email import e_interno

    return not e_interno(user.email) and not is_mfa_enabled(user, [Authenticator.Type.TOTP])


def _impronta(codice: str) -> str:
    from allauth.core.internal.cryptokit import normalize_user_code

    return salted_hmac(CHIAVE_CODICE, normalize_user_code(codice)).hexdigest()


def manda_codice(request, user: User) -> None:
    from allauth.account.adapter import get_adapter

    from apps.impostazioni.email import invia

    codice = get_adapter().generate_login_code()
    request.session[CHIAVE_CODICE] = {
        "impronta": _impronta(codice),
        "utente": user.pk,
        "scade": time.time() + DURATA_CODICE,
        "tentativi": TENTATIVI,
    }
    invia("codice_accesso", {"Codice": codice}, [user.email])


def usa_codice(request, user: User, codice: str) -> None:
    from allauth.account.internal.flows.login import record_authentication

    atteso = request.session.pop(CHIAVE_CODICE, None)
    if atteso is None or atteso["utente"] != user.pk or atteso["scade"] < time.time():
        raise CodiceNonValido("Il codice è scaduto: chiedine un altro.")
    if not constant_time_compare(_impronta(codice), atteso["impronta"]):
        rimasti = atteso["tentativi"] - 1
        if not rimasti:
            raise CodiceNonValido("Il codice non è giusto: chiedine un altro.")
        request.session[CHIAVE_CODICE] = {**atteso, "tentativi": rimasti}
        raise CodiceNonValido("Il codice non è giusto: controllalo e riprova.")
    record_authentication(request, user, method="code", email=user.email, reauthenticated=True)
