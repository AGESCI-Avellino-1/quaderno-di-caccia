"""Idempotency for writes replayed by the offline queue (DEC-96, PP-Q).

The PWA sends every queued write with an ``Idempotency-Key`` header (a UUID created
when the user acted, while offline). If the same user sends the same key again, the
write is NOT executed a second time: the answer has the status of the first one and an
empty body (DEC-583). The body is never stored: it may hold health data, it would outlive
an erasure, and a replay is answered before any permission check, so it must give nothing
back. The queue reads only the status (frontend/src/offline/outbox.ts).

The key is taken before the write is executed: a copy arriving meanwhile gets a 429, which
the queue tries again later, and then the first outcome. A write that failed frees its key;
one whose process died halfway frees it after INTERROTTA_DOPO.

Scope: /api/v1/ writes by session-authenticated users. The store app (X-Session-Token)
authenticates inside django-ninja, after middleware: extend this when that client
lands (see CLAUDE.md, roadmap).
"""

import uuid
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.utils import timezone

from .models import RichiestaIdempotente

INTESTAZIONE = "HTTP_IDEMPOTENCY_KEY"
METODI_SCRITTURA = {"POST", "PUT", "PATCH", "DELETE"}
PREFISSO_API = "/api/v1/"
# Well past the longest answer: the proxies give up after two minutes.
INTERROTTA_DOPO = timedelta(minutes=5)


class IdempotenzaMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        chiave = request.META.get(INTESTAZIONE)
        if (
            not chiave
            or request.method not in METODI_SCRITTURA
            or not request.path.startswith(PREFISSO_API)
            or not request.user.is_authenticated
        ):
            return self.get_response(request)
        try:
            chiave = str(uuid.UUID(chiave))
        except ValueError:
            return JsonResponse({"detail": "Idempotency-Key deve essere un UUID."}, status=400)

        prenotata = _prenota(request, chiave)
        if prenotata is None:
            return _gia_arrivata(request, chiave)
        riuscita = False
        try:
            risposta = self.get_response(request)
            riuscita = 200 <= risposta.status_code < 300 and not getattr(
                risposta, "streaming", False
            )
        finally:
            # By its date too: one taken over meanwhile is somebody else's.
            mia = RichiestaIdempotente.objects.filter(
                pk=prenotata.pk, creato_il=prenotata.creato_il
            )
            if riuscita:
                mia.update(stato_http=risposta.status_code)
            else:  # nothing done: the same key may try again
                mia.delete()
        return risposta


def _prenota(request, chiave: str) -> RichiestaIdempotente | None:
    """The key taken before executing, so that a copy arriving meanwhile finds it. None when
    it is already there; one left halfway is taken over."""
    try:
        with transaction.atomic():
            return RichiestaIdempotente.objects.create(
                utente=request.user, chiave=chiave, metodo=request.method, percorso=request.path
            )
    except IntegrityError:
        pass
    adesso = timezone.now()
    ripresa = RichiestaIdempotente.objects.filter(
        utente=request.user,
        chiave=chiave,
        metodo=request.method,
        percorso=request.path,
        stato_http=None,
        creato_il__lt=adesso - INTERROTTA_DOPO,
    )
    # A single UPDATE: of two copies only one gets it.
    if ripresa.update(creato_il=adesso):
        return RichiestaIdempotente.objects.filter(
            utente=request.user, chiave=chiave, creato_il=adesso
        ).first()
    return None


def _gia_arrivata(request, chiave: str) -> HttpResponse:
    precedente = RichiestaIdempotente.objects.filter(utente=request.user, chiave=chiave).first()
    if precedente is not None and (precedente.metodo, precedente.percorso) != (
        request.method,
        request.path,
    ):
        return JsonResponse(
            {"detail": "Idempotency-Key già usata per un'altra richiesta."}, status=422
        )
    if precedente is None or precedente.stato_http is None:
        # Still running, or just failed: the queue keeps the write and sends it again (429).
        risposta = JsonResponse(
            {"detail": "La stessa modifica è già in corso: riprova tra poco."}, status=429
        )
        risposta["Retry-After"] = "5"
        return risposta
    risposta = HttpResponse(
        b"" if precedente.stato_http == 204 else b"{}",
        status=precedente.stato_http,
        content_type="application/json",
    )
    risposta["Idempotent-Replayed"] = "true"
    return risposta
