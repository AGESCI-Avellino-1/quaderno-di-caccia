"""The envelope for the hospital (DEC-595): one answer for the medical forms, then one request
for each scan, so that no answer passes the proxies' limit."""

from datetime import date, datetime, time, timedelta

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError

from apps.dispositivi.models import protetto
from apps.permessi import policy
from apps.permessi.models import AccessoDatoSensibile, Azione, Categoria, registra_accessi

from . import busta
from .api import SanitarieOut, _con_permessi
from .models import AllegatoSanitario, InformazioniSanitarie, ReperibilitaEvento

router = Router(tags=["sanitaria"])


class ReperibilitaBusta(Schema):
    nome: str
    telefono: str


class SchedaBusta(Schema):
    id: int
    nome: str
    cognome: str
    data_nascita: date | None
    luogo_nascita: str
    codice_fiscale: str
    cellulare: str
    capo: bool
    # The whole form, the parents with their phones included.
    sanitarie: SanitarieOut
    # The contact given for this event only (DEC-53).
    reperibilita_evento: ReperibilitaBusta | None


class ScansioneBusta(Schema):
    persona_id: int
    tipo: str
    tipo_nome: str
    # None: missing, `motivo` says why.
    id: int | None
    tipo_contenuto: str
    motivo: str


class CapoSenzaScheda(Schema):
    nome: str
    cognome: str
    motivo: str


class BustaOut(Schema):
    evento_id: int
    titolo: str
    scaricata_il: datetime
    # From this moment the device deletes it.
    scade_il: datetime
    persone: list[SchedaBusta]
    scansioni: list[ScansioneBusta]
    # The capi expected whose form is not here, and why (DEC-593).
    capi_senza_scheda: list[CapoSenzaScheda] = []


class StatoBusta(Schema):
    valida: bool
    scade_il: datetime | None


def _evento(request, evento_id: int):
    """The event, for who may download its envelope today, on a registered device."""
    evento = get_object_or_404(policy.eventi_visibili(request.auth), pk=evento_id)
    if getattr(request, "impersonatore", None) is not None:
        raise HttpError(403, "Mentre usi l'app al posto di un'altra persona non puoi scaricarla.")
    if not policy.puo_preparare_busta(request.auth, evento):
        raise HttpError(403, "La busta per l'ospedale la scarica chi gestisce il campo o l'uscita.")
    if not policy.puo_scaricare_busta(request.auth, evento):
        dal, al = policy.giorni_busta(evento)
        raise HttpError(
            403, f"La busta per l'ospedale si scarica dal {dal:%d/%m/%Y} al {al:%d/%m/%Y}."
        )
    if protetto(request) is None:
        raise HttpError(
            403, "Per tenere questi dati sul dispositivo attiva prima la protezione con PIN."
        )
    return evento


def _scade_il(evento) -> datetime:
    """The first moment of the day after the end."""
    _, al = policy.giorni_busta(evento)
    return timezone.make_aware(datetime.combine(al + timedelta(days=1), time.min))


@router.get("/eventi/{evento_id}/busta", response=BustaOut)
def scarica_busta(request, evento_id: int):
    """The complete forms and the list of the scans, those missing too."""
    evento = _evento(request, evento_id)
    persone = busta.persone(request.auth, evento)
    if not persone:
        raise HttpError(400, "Nessun partecipante.")
    registra_accessi(request, persone, Categoria.SANITARIE, Azione.SCARICO_OFFLINE)
    schede = {
        i.persona_id: i
        for i in InformazioniSanitarie.objects.filter(persona__in=persone).prefetch_related(
            "allergie", "farmaci"
        )
    }
    recapiti = {
        r.persona_id: {"nome": r.nome, "telefono": r.telefono}
        for r in ReperibilitaEvento.objects.filter(evento=evento, persona__in=persone)
    }
    capi = {p.pk for p in persone if policy.e_capo_persona(p)}
    return {
        "evento_id": evento.pk,
        "titolo": evento.titolo,
        "scaricata_il": timezone.now(),
        "scade_il": _scade_il(evento),
        "persone": [
            {
                "id": p.pk,
                "nome": p.nome,
                "cognome": p.cognome,
                "data_nascita": p.data_nascita,
                "luogo_nascita": p.luogo_nascita,
                "codice_fiscale": p.codice_fiscale or "",
                "cellulare": p.cellulare,
                "capo": p.pk in capi,
                "sanitarie": _con_permessi(request, p, schede.get(p.pk)),
                "reperibilita_evento": recapiti.get(p.pk),
            }
            for p in persone
        ],
        "scansioni": [
            {
                "persona_id": s.persona.pk,
                "tipo": s.tipo.value,
                "tipo_nome": s.tipo.label,
                "id": s.allegato.pk if s.allegato else None,
                "tipo_contenuto": s.allegato.tipo_contenuto if s.allegato else "",
                "motivo": s.motivo,
            }
            for s in busta.scansioni([p for p in persone if p.pk not in capi])
        ],
        "capi_senza_scheda": [
            {
                "nome": p.nome,
                "cognome": p.cognome,
                "motivo": "Non ha ancora confermato che partecipa.",
            }
            for p in busta.capi_senza_scheda(evento, persone)
        ],
    }


@router.get("/eventi/{evento_id}/busta/stato", response=StatoBusta)
def stato_busta(request, evento_id: int):
    """Asked by a device that holds the envelope: not `valida` any more (the role ended, the
    event was cancelled or moved), it deletes it. An answer of its own, not a 403, which may
    mean other things."""
    from apps.eventi.models import Evento

    evento = Evento.objects.filter(pk=evento_id).first()
    if evento is None or not policy.puo_scaricare_busta(request.auth, evento):
        return {"valida": False, "scade_il": None}
    return {"valida": True, "scade_il": _scade_il(evento)}


@router.get("/eventi/{evento_id}/busta/scansioni/{allegato_id}")
def scarica_scansione(request, evento_id: int, allegato_id: int):
    evento = _evento(request, evento_id)
    allegato = get_object_or_404(
        AllegatoSanitario.objects.select_related("persona"), pk=allegato_id, tipo__in=busta.TIPI
    )
    persona = allegato.persona
    if policy.e_capo_persona(persona) or persona not in busta.persone(request.auth, evento):
        raise HttpError(404, "Documento non trovato.")
    # One row per person for each download (DEC-595): the forms, just before, wrote it. A
    # scan asked on its own writes its own.
    if not AccessoDatoSensibile.objects.filter(
        utente=request.auth,
        persona=persona,
        dispositivo=request.dispositivo,
        azione=Azione.SCARICO_OFFLINE,
        categoria=Categoria.SANITARIE,
        creato_il__gte=timezone.now() - timedelta(hours=1),
    ).exists():
        registra_accessi(request, [persona], Categoria.SANITARIE, Azione.SCARICO_OFFLINE)
    try:
        contenuto = busta.leggi(allegato)
    except busta.ScansioneMancante as errore:
        # Not a 502: the proxies and the app take that for a server that does not answer.
        raise HttpError(424, str(errore)) from errore
    risposta = HttpResponse(contenuto, content_type=allegato.tipo_contenuto)
    risposta["Content-Disposition"] = f'attachment; filename="documento-{allegato.pk}"'
    risposta["Cache-Control"] = "no-store"
    return risposta
