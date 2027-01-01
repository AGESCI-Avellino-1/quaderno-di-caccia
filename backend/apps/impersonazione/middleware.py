"""Swaps `request.user` for the impersonated account (see models).

It runs after auditlog's middleware, so the author of the changes in the audit log stays
the real user, and after the device middleware, so revocation still applies to the
real user's device. `request.impersonatore` is the real user, None otherwise.
"""

import re

from django.contrib.auth import logout
from django.http import JsonResponse
from django.utils import timezone

from .models import Impersonazione, Visione

CHIAVE_SESSIONE = "qdc_impersonazione"
CODICE_BLOCCATA = "impersonazione"
# Looking at the app as someone else, view only (DEC-528).
CHIAVE_VISIONE = "qdc_visione"
CODICE_SOLO_VISIONE = "solo_visione"
# "Torna a te": the one write a capogruppo may make while looking.
FINE = re.compile(r"^/api/v1/impersonazione/fine$")

# The account and the person's own choices: never while acting as someone else.
BLOCCATE = [
    (None, re.compile(r"^/admin/")),
    (None, re.compile(r"^/mailpit(/|$)")),  # everyone's login codes (DEC-249)
    ("scrittura", re.compile(r"^/api/v1/inviti/accetta$")),  # links an account (DEC-575)
    # Someone else's ways in, not even to read.
    (None, re.compile(r"^/_allauth/[^/]+/v1/(account|auth/(webauthn|2fa))(/|$)")),
    ("scrittura", re.compile(r"^/_allauth/")),
    (None, re.compile(r"^/accounts/")),  # the way back from Google and Apple (DEC-22)
    (None, re.compile(r"^/api/v1/dispositivi(?!/[^/]+/stato$)")),  # devices, PIN
    (None, re.compile(r"^/api/v1/calendario(/rigenera)?$")),  # the secret feed address
    ("scrittura", re.compile(r"^/api/v1/persone/\d+/visibilita-genitori$")),  # DEC-26
    ("scrittura", re.compile(r"^/api/v1/io/email$")),  # DEC-157
    ("scrittura", re.compile(r"^/api/v1/io/messaggi/")),  # what one has read (DEC-610)
    ("scrittura", re.compile(r"^/api/v1/io/gruppi-google")),  # DEC-558
    ("scrittura", re.compile(r"^/api/v1/io/telefono$")),  # one's own choice (DEC-301)
    ("scrittura", re.compile(r"^/api/v1/io/email-propria$")),  # one's own address (DEC-530)
    ("scrittura", re.compile(r"^/api/v1/persone/\d+/nuova-password$")),  # DEC-535
    (None, re.compile(r"^/api/v1/io/passkey$")),  # someone else's passkeys (DEC-295)
    ("scrittura", re.compile(r"^/api/v1/persone/\d+/progetto-capo$")),  # DEC-335
    ("scrittura", re.compile(r"^/api/v1/progetti-capo/")),
    ("scrittura", re.compile(r"^/api/v1/pagamenti-paypal")),  # someone's money (DEC-533)
    ("scrittura", re.compile(r"^/api/v1/quote/paypal$")),  # the group's PayPal account
    ("scrittura", re.compile(r"^/api/v1/push")),  # one's own phone (DEC-345)
    (None, re.compile(r"^/api/v1/richieste-diritti")),  # DEC-102
    (None, re.compile(r"^/api/v1/persone/\d+/fascicolo$")),
    (None, re.compile(r"^/api/v1/campo/")),  # offline downloads: nothing is saved
    (None, re.compile(r"^/api/v1/cerimonie/testi$")),  # the book's copy on the device
    (None, re.compile(r"^/api/v1/eventi/\d+/busta")),  # the envelope, on a device (DEC-595)
    (None, re.compile(r"^/api/v1/rubrica$")),  # a file saved on the device (DEC-302)
    (None, re.compile(r"^/api/v1/aggiornamenti")),  # updating the server (DEC-446)
    (None, re.compile(r"^/api/v1/impersonazion(e|i)(?!/fine$)")),  # never nested
    (None, re.compile(r"^/api/v1/amministrazione/")),  # DEC-313
    # The technical administrator's own settings: mail server, maintenance, unlocking logins.
    (
        "scrittura",
        re.compile(
            r"^/api/v1/impostazioni/(smtp|gmail|email-di-prova|manutenzione|blocchi-accesso)"
        ),
    ),
]
LETTURE = {"GET", "HEAD", "OPTIONS"}
USCITA = re.compile(r"^/_allauth/[^/]+/v1/auth/session$")


def bloccata(metodo: str, percorso: str) -> bool:
    return any(
        regola.match(percorso) and (tipo is None or metodo not in LETTURE)
        for tipo, regola in BLOCCATE
    )


class ImpersonazioneMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.impersonatore = None
        request.impersonazione = None
        request.visione = None
        if hasattr(request, "session") and request.session.get(CHIAVE_VISIONE) is not None:
            return self._visione(request)
        pk = request.session.get(CHIAVE_SESSIONE) if hasattr(request, "session") else None
        if pk is None or not request.user.is_authenticated:
            return self.get_response(request)
        impersonazione = (
            Impersonazione.objects.in_corso()
            .filter(pk=pk, impersonatore=request.user)
            .select_related("impersonato")
            .first()
        )
        if impersonazione is None or not _ancora_ammessa(request.user, impersonazione):
            Impersonazione.objects.filter(pk=pk, finita_il__isnull=True).update(
                finita_il=timezone.now()
            )
            request.session.pop(CHIAVE_SESSIONE, None)
            return self.get_response(request)
        if request.method == "DELETE" and USCITA.match(request.path):
            # Logging out ends everything: the real user goes too.
            impersonazione.termina()
            logout(request)
            return self.get_response(request)
        # The PWA never replays its queue meanwhile: these are the real user's own writes, sent
        # before it knew of the impersonation. They must not be done as someone else.
        in_coda = "Idempotency-Key" in request.headers and request.method not in LETTURE
        if in_coda or bloccata(request.method, request.path):
            return JsonResponse(
                {
                    "detail": "Mentre usi l'app al posto di un'altra persona non puoi "
                    "cambiare il suo account né le sue scelte personali.",
                    "codice": CODICE_BLOCCATA,
                },
                status=403,
            )
        request.impersonatore = request.user
        request.impersonazione = impersonazione
        request.user = impersonazione.impersonato
        return self.get_response(request)

    def _visione(self, request):
        """View only (DEC-528): reads as the person, every write refused by the server."""
        from apps.permessi.policy import puo_vedere_come

        from .servizi import utente_per

        pk = request.session.get(CHIAVE_VISIONE)
        visione = (
            Visione.objects.in_corso()
            .filter(pk=pk, capogruppo=request.user)
            .select_related("persona__utente")
            .first()
            if request.user.is_authenticated
            else None
        )
        if (
            visione is None
            or visione.persona is None
            or not puo_vedere_come(request.user, visione.persona)
        ):
            Visione.objects.filter(pk=pk, finita_il__isnull=True).update(finita_il=timezone.now())
            request.session.pop(CHIAVE_VISIONE, None)
            return self.get_response(request)
        if request.method == "DELETE" and USCITA.match(request.path):
            visione.termina()
            logout(request)
            return self.get_response(request)
        if request.method == "POST" and FINE.match(request.path):
            request.visione = visione
            return self.get_response(request)
        if request.method not in LETTURE or bloccata(request.method, request.path):
            return JsonResponse(
                {
                    "detail": "Stai solo guardando l'app come un'altra persona: qui non si "
                    "salva niente. Torna a te per lavorare.",
                    "codice": CODICE_SOLO_VISIONE,
                },
                status=403,
            )
        request.impersonatore = request.user
        request.visione = visione
        request.user = utente_per(visione.persona)
        return self.get_response(request)


def _ancora_ammessa(utente, impersonazione: Impersonazione) -> bool:
    """Roles change: checked again on every request."""
    from apps.permessi.policy import puo_impersonare

    return puo_impersonare(utente, impersonazione.impersonato)
