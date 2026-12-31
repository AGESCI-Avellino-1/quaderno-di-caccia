"""The page «Aggiornamenti» (DEC-446): technical administrators only."""

from datetime import datetime

from django.core.exceptions import ValidationError
from django.http import JsonResponse
from ninja import Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.accounts import conferma
from apps.impostazioni.versione import versione_server
from apps.permessi import policy

from . import servizi
from .models import RichiestaAggiornamento, UltimaRelease

router = Router(tags=["aggiornamenti"])
STORICO = 20


class ReleaseOut(Schema):
    versione: str
    nome: str
    note: str
    pubblicata_il: datetime | None
    url: str
    controllata_il: datetime | None
    errore: str


class RichiestaOut(Schema):
    id: int
    versione: str
    versione_partenza: str
    richiesta_da: str | None
    richiesta_il: datetime
    stato: str
    stato_nome: str
    fase: str
    messaggio: str
    percentuale: int | None
    log: str
    concluso_il: datetime | None
    # Not yet taken by the server: it may still be cancelled.
    annullabile: bool


class AggiornamentiOut(Schema):
    installata: str
    ultima: ReleaseOut | None
    disponibile: bool
    richiesta: RichiestaOut | None
    storico: list[RichiestaOut]


class RichiestaIn(Schema):
    versione: str


def _amministratore(request) -> None:
    if not policy.puo_aggiornare_server(request.auth):
        raise HttpError(403, "Aggiorna il server solo l'amministratore tecnico.")


def _richiesta_out(r: RichiestaAggiornamento) -> dict:
    return {
        "id": r.pk,
        "versione": r.versione,
        "versione_partenza": r.versione_partenza,
        "richiesta_da": r.richiesta_da.email if r.richiesta_da else None,
        "richiesta_il": r.creato_il,
        "stato": r.stato,
        "stato_nome": r.get_stato_display(),
        "fase": r.fase,
        "messaggio": r.messaggio,
        "percentuale": r.percentuale,
        "log": r.log,
        "concluso_il": r.concluso_il,
        "annullabile": r.stato == "IN_ATTESA"
        and not (servizi.cartella() / servizi.IN_CORSO).exists(),
    }


def _stato() -> dict:
    richiesta = servizi.sincronizza()
    release = UltimaRelease.objects.filter(pk=1).first()
    return {
        "installata": versione_server(),
        "ultima": release if release and release.controllata_il else None,
        "disponibile": servizi.disponibile(release) if release else False,
        "richiesta": _richiesta_out(richiesta) if richiesta else None,
        "storico": [_richiesta_out(r) for r in RichiestaAggiornamento.objects.all()[:STORICO]],
    }


@router.get("/aggiornamenti", response=AggiornamentiOut)
def aggiornamenti(request):
    _amministratore(request)
    return _stato()


@router.post("/aggiornamenti/controlla", response=AggiornamentiOut)
def controlla(request):
    """«Controlla ora»: the only way the app asks GitHub (DEC-446)."""
    _amministratore(request)
    servizi.controlla_ultima_release()
    return _stato()


@router.post("/aggiornamenti/richiesta", response={201: RichiestaOut})
def richiedi(request, dati: RichiestaIn):
    """To the latest release, after confirming one's identity within 5 minutes."""
    _amministratore(request)
    if not conferma.autenticazione_recente(request):
        return JsonResponse(
            {
                "detail": "Per aggiornare il server conferma che sei tu.",
                "riautenticazione_richiesta": True,
                "flussi": conferma.modi_di_conferma(request.auth),
            },
            status=401,
        )
    try:
        richiesta = servizi.richiedi(request.auth, dati.versione)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    except servizi.RichiestaGiaAperta as errore:
        raise HttpError(409, str(errore)) from errore
    except servizi.CartellaNonScrivibile as errore:
        raise HttpError(503, str(errore)) from errore
    return Status(201, _richiesta_out(richiesta))


@router.post("/aggiornamenti/richiesta/annulla", response=AggiornamentiOut)
def annulla(request):
    _amministratore(request)
    try:
        servizi.annulla(request.auth)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    except servizi.RichiestaGiaAperta as errore:
        raise HttpError(409, str(errore)) from errore
    return _stato()
