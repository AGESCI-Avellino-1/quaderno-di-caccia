import uuid
from datetime import datetime, timedelta

from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.errors import HttpError

from apps.impostazioni.versione import numeri, versione_app, versione_server
from apps.permessi import policy

from .middleware import CODICE_REVOCATO
from .models import CHIAVE_SESSIONE_DISPOSITIVO, Dispositivo
from .servizi import chiudi_sessioni, revoca

router = Router(tags=["dispositivi"])

# A device that has not called for longer is not counted by version.
GIORNI_VERSIONI = 30


class NuovoDispositivo(Schema):
    nome: str
    # Sent again after a new login on the same phone, to keep the same device.
    id: uuid.UUID | None = None
    # The app keeps nothing here: no PIN, no offline window.
    solo_online: bool = False


class DispositivoOut(Schema):
    id: uuid.UUID
    nome: str
    utente: str
    ultimo_contatto: datetime
    revocato_il: datetime | None
    corrente: bool
    offline_fino_al: datetime
    solo_online: bool


def _out(dispositivo: Dispositivo, request) -> dict:
    return {
        "id": dispositivo.pk,
        "nome": dispositivo.nome,
        "utente": dispositivo.utente.email,
        "ultimo_contatto": dispositivo.ultimo_contatto,
        "revocato_il": dispositivo.revocato_il,
        "corrente": str(dispositivo.pk) == request.session.get(CHIAVE_SESSIONE_DISPOSITIVO),
        "offline_fino_al": dispositivo.offline_fino_al(),
        "solo_online": dispositivo.solo_online,
    }


@router.post("/dispositivi", response={201: DispositivoOut})
def registra(request, dati: NuovoDispositivo):
    """Register this browser as a device that keeps data offline (or, from now on, no
    longer), and bind it to the session (DEC-97). Only possible online and logged in."""
    if not request.session.session_key:
        request.session.save()
    dispositivo = None
    if dati.id is not None:
        dispositivo = Dispositivo.objects.filter(pk=dati.id, utente=request.auth).first()
        if dispositivo is not None and dispositivo.revocato:
            raise HttpError(403, CODICE_REVOCATO)
    # The one of this session, registered at the start before the choice, becomes this device.
    # With another one to take back it leaves the list; not deleted, or a request already on
    # its way would find an unknown device and close the session.
    corrente = request.dispositivo
    if dispositivo is None or dati.solo_online:
        dispositivo = corrente or dispositivo
    elif corrente is not None and corrente.solo_online and corrente != dispositivo:
        Dispositivo.objects.filter(pk=corrente.pk).update(chiave_sessione="")
    nome = dati.nome.strip()[:80] or "Dispositivo"
    if dispositivo is None:
        dispositivo = Dispositivo(utente=request.auth)
    dispositivo.nome = nome
    dispositivo.solo_online = dati.solo_online
    dispositivo.user_agent = request.headers.get("User-Agent", "")[:300]
    dispositivo.chiave_sessione = request.session.session_key
    dispositivo.versione_app = versione_app(request) or dispositivo.versione_app
    dispositivo.ultimo_contatto = timezone.now()
    dispositivo.save()
    request.session[CHIAVE_SESSIONE_DISPOSITIVO] = str(dispositivo.pk)
    request.dispositivo = dispositivo
    return Status(201, _out(dispositivo, request))


@router.get("/dispositivi", response=list[DispositivoOut])
def elenco(request, tutti: bool = False):
    """Own devices, the browsers with no PIN too; with ?tutti=true a capogruppo sees every
    device (DEC-23)."""
    dispositivi = Dispositivo.objects.in_elenco().select_related("utente")
    if tutti:
        if not policy.puo_revocare_dispositivi_altrui(request.auth):
            raise HttpError(403, "Solo i capigruppo vedono i dispositivi di tutti.")
    else:
        dispositivi = dispositivi.filter(utente=request.auth)
    return [_out(d, request) for d in dispositivi]


class VersioneOut(Schema):
    # Empty: an app too old to say it.
    versione: str
    dispositivi: int


class VersioniOut(Schema):
    giorni: int
    versione_server: str
    voci: list[VersioneOut]


# Before the routes with `{dispositivo_id}`.
@router.get("/dispositivi/versioni", response=VersioniOut)
def versioni(request):
    """How many devices run each version of the app (DEC-611): counts only, of those that
    called in the last days."""
    if not policy.puo_vedere_versioni_dispositivi(request.auth):
        raise HttpError(403, "Le versioni dei dispositivi le vede l'amministratore tecnico.")
    conteggi = (
        Dispositivo.objects.attivi()
        .in_elenco()
        .filter(ultimo_contatto__gte=timezone.now() - timedelta(days=GIORNI_VERSIONI))
        # Without the model's ordering, which would split the groups.
        .order_by()
        .values("versione_app")
        .annotate(quanti=Count("pk"))
    )
    # Newest first, the unknown last.
    ordinati = sorted(
        conteggi,
        key=lambda c: numeri(c["versione_app"]) if c["versione_app"] else (),
        reverse=True,
    )
    return {
        "giorni": GIORNI_VERSIONI,
        "versione_server": versione_server(),
        "voci": [{"versione": c["versione_app"], "dispositivi": c["quanti"]} for c in ordinati],
    }


@router.post("/dispositivi/{dispositivo_id}/revoca", response=DispositivoOut)
def revoca_dispositivo(request, dispositivo_id: uuid.UUID):
    dispositivo = get_object_or_404(Dispositivo.objects.select_related("utente"), pk=dispositivo_id)
    if dispositivo.utente_id != request.auth.pk and not policy.puo_revocare_dispositivi_altrui(
        request.auth
    ):
        raise HttpError(404, "Dispositivo non trovato.")
    revoca(dispositivo, da=request.auth)
    return _out(dispositivo, request)


@router.post("/dispositivi/esci-dagli-altri", response=list[DispositivoOut])
def esci_dagli_altri(request):
    """Everywhere but here: one's other devices are revoked, and any other session is closed."""
    corrente = request.session.get(CHIAVE_SESSIONE_DISPOSITIVO)
    for dispositivo in Dispositivo.objects.attivi().in_elenco().filter(utente=request.auth):
        if str(dispositivo.pk) != corrente:
            revoca(dispositivo, da=request.auth)
    chiudi_sessioni(request.auth, tranne=request.session.session_key)
    return elenco(request)


class StatoDispositivo(Schema):
    revocato: bool


@router.get("/dispositivi/{dispositivo_id}/stato", response=StatoDispositivo, auth=None)
def stato_dispositivo(request, dispositivo_id: uuid.UUID):
    """Checked by the app at start-up, before the PIN and without a session: revoking a
    device deletes its session, so this is how a lost phone learns it must wipe itself
    (DEC-97). The id is a random UUID; an unknown id counts as revoked."""
    dispositivo = Dispositivo.objects.filter(pk=dispositivo_id).first()
    return {"revocato": dispositivo is None or dispositivo.revocato}
