"""The notice board (see models). Who reads and who writes: apps.permessi.policy.
Online only."""

from datetime import date, datetime

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import File, Form, Router, Schema, Status
from ninja.errors import HttpError
from ninja.files import UploadedFile

from apps.impostazioni.html import IMMAGINI_AVVISO
from apps.organizzazione.models import TipoUnita, Unita
from apps.permessi import policy

from . import servizi
from . import video as video_drive
from .models import AllegatoAvviso, Avviso, Destinatari, ImmagineAvviso, Stato, nome_insieme

router = Router(tags=["bacheca"])

TIPI_ALLEGATO = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png"}


class AllegatoOut(Schema):
    id: int
    titolo: str
    tipo_file: str


class AvvisoOut(Schema):
    id: int
    titolo: str
    # HTML cleaned by the server.
    testo: str
    # The public link on Google Drive and the address of its player; empty: no video.
    video: str
    video_riquadro: str
    unita_id: int | None
    # For the unit linked to it too (DEC-546).
    con_collegata: bool
    # "Tutto il gruppo" when for the whole group.
    dove: str
    destinatari: Destinatari
    destinatari_nome: str
    scade_il: date
    stato: Stato
    pubblicato_il: datetime | None
    # When it will come out, if scheduled.
    pubblica_il: datetime | None
    # Whether publishing it sends the email and the notification.
    invia_email: bool
    autore: str
    email_inviata: bool
    scaduto: bool
    puo_modificare: bool
    allegati: list[AllegatoOut]


class DoveOut(Schema):
    unita_id: int | None
    nome: str
    # To whom the user may address a notice there.
    destinatari: list[Destinatari]


class BachecaOut(Schema):
    avvisi: list[AvvisoOut]
    # Where the user may publish; empty: nowhere.
    pubblica_in: list[DoveOut]
    # The linked units together, by the first of the two (DEC-546). Apart from `pubblica_in`:
    # an app not yet updated would take a pair for that unit alone.
    coppie: list[DoveOut]
    # The capi may also see the expired notices.
    vede_archivio: bool


def _autore(avviso: Avviso) -> str:
    persona = getattr(avviso.autore, "persona", None) if avviso.autore_id else None
    return f"{persona.nome} {persona.cognome}" if persona else ""


def _out(user, avviso: Avviso) -> dict:
    return {
        "id": avviso.pk,
        "titolo": avviso.titolo,
        "testo": avviso.testo,
        "video": avviso.video,
        "video_riquadro": video_drive.riquadro(avviso.video),
        "unita_id": avviso.unita_id,
        "con_collegata": avviso.altra_unita_id is not None,
        "dove": avviso.dove,
        "destinatari": avviso.destinatari,
        "destinatari_nome": avviso.get_destinatari_display(),
        "scade_il": avviso.scade_il,
        "stato": avviso.stato,
        "pubblicato_il": avviso.pubblicato_il,
        "pubblica_il": avviso.pubblica_il,
        "invia_email": avviso.da_avvisare,
        "autore": _autore(avviso),
        "email_inviata": avviso.email_inviata_il is not None,
        "scaduto": avviso.scade_il < date.today(),
        "puo_modificare": policy.puo_modificare_avviso(user, avviso),
        "allegati": [
            {"id": a.pk, "titolo": a.titolo, "tipo_file": a.tipo_file}
            for a in avviso.allegati.all()
        ],
    }


def _pubblica_in(user) -> list[dict]:
    luoghi = [(None, None), *((u, None) for u in _unita_aperte())]
    return _dove(user, luoghi)


def _coppie(user) -> list[dict]:
    viste: set[int] = set()
    coppie = []
    for unita in _unita_aperte().filter(collegata_a__isnull=False).select_related("collegata_a"):
        if unita.pk not in viste:
            viste |= {unita.pk, unita.collegata_a_id}
            coppie.append((unita, unita.collegata_a))
    return _dove(user, coppie)


def _unita_aperte():
    return Unita.objects.filter(attiva=True, archiviata_il__isnull=True).exclude(
        tipo=TipoUnita.COMUNITA_CAPI
    )


def _dove(user, luoghi: list[tuple[Unita | None, Unita | None]]) -> list[dict]:
    dove = []
    for unita, altra in luoghi:
        destinatari = [
            d for d in Destinatari if policy.puo_pubblicare_avviso(user, unita, d, altra=altra)
        ]
        if destinatari:
            nome = nome_insieme(unita, altra) if unita else "Tutto il gruppo"
            dove.append(
                {"unita_id": unita.pk if unita else None, "nome": nome, "destinatari": destinatari}
            )
    return dove


@router.get("/avvisi", response=BachecaOut)
def bacheca(request, scaduti: bool = False):
    user = request.auth
    avvisi = (
        policy.avvisi_visibili(user, scaduti=scaduti)
        .select_related("unita", "altra_unita", "autore__persona")
        .prefetch_related("allegati")
        # What is not out yet first (only the capi get it).
        .order_by(F("pubblicato_il").desc(nulls_first=True), "-creato_il")
    )
    return {
        "avvisi": [_out(user, a) for a in avvisi],
        "pubblica_in": _pubblica_in(user),
        "coppie": _coppie(user),
        "vede_archivio": policy.e_capo(user),
    }


class AvvisoIn(Schema):
    titolo: str
    testo: str
    video: str = ""
    unita_id: int | None = None
    # For the unit linked to `unita_id` too (DEC-546).
    con_collegata: bool = False
    destinatari: Destinatari
    scade_il: date
    # The email and the notification, on publishing; no effect on a published one.
    invia_email: bool = False
    # Only for what is not out yet: when to publish it. Empty: a draft.
    pubblica_il: datetime | None = None


class AvvisoNuovoIn(AvvisoIn):
    # False and no `pubblica_il`: published at once.
    bozza: bool = False


class AnteprimaIn(Schema):
    testo: str
    video: str = ""


class AnteprimaOut(Schema):
    testo: str
    video: str
    video_riquadro: str


def _unita(unita_id: int | None) -> Unita | None:
    if unita_id is None:
        return None
    return get_object_or_404(Unita, pk=unita_id)


def _altra(unita: Unita | None, dati: AvvisoIn, avviso: Avviso | None = None) -> Unita | None:
    """The other unit of the pair; a notice already for two keeps them if the link is gone."""
    if unita is None or not dati.con_collegata:
        return None
    if avviso is not None and avviso.unita_id == unita.pk and avviso.altra_unita_id:
        return avviso.altra_unita
    if unita.collegata_a is None:
        raise HttpError(400, f"{unita} non è collegata a un'altra unità.")
    return unita.collegata_a


def _in_italiano(errore: ValidationError) -> HttpError:
    return HttpError(400, " ".join(errore.messages))


def _controlla_giorni(avviso: Avviso) -> None:
    """The days of what is about to come out, now or later."""
    if avviso.pubblica_il is not None:
        if avviso.pubblica_il <= timezone.now():
            raise HttpError(
                400, "L'ora scelta è già passata: scegline una futura, o pubblica subito."
            )
        if avviso.scade_il < timezone.localdate(avviso.pubblica_il):
            raise HttpError(400, "L'avviso scade prima di uscire: cambia uno dei due giorni.")
    elif avviso.scade_il < timezone.localdate():
        raise HttpError(400, "Scegli fino a quando mostrarlo: oggi o un giorno dopo.")


def _scrivi(avviso: Avviso, dati: AvvisoIn, unita: Unita | None, altra: Unita | None) -> None:
    """The contents, checked but not saved."""
    avviso.titolo = dati.titolo.strip()
    avviso.unita, avviso.altra_unita = unita, altra
    avviso.destinatari = dati.destinatari
    avviso.scade_il = dati.scade_il
    if avviso.pubblicato_il is None:
        avviso.da_avvisare = dati.invia_email
        ora = dati.pubblica_il
        avviso.pubblica_il = timezone.make_aware(ora) if ora and timezone.is_naive(ora) else ora
    try:
        avviso.video = video_drive.indirizzo(dati.video)
        servizi.scrivi_testo(avviso, dati.testo)
        avviso.full_clean()
    except ValidationError as errore:
        raise _in_italiano(errore) from errore


@router.post("/avvisi/anteprima", response=AnteprimaOut)
def anteprima(request, dati: AnteprimaIn):
    """The text as the readers will see it; nothing is saved."""
    if not policy.e_capo(request.auth):
        raise HttpError(403, "Gli avvisi li scrivono i capi.")
    try:
        link = video_drive.indirizzo(dati.video)
    except ValidationError as errore:
        raise _in_italiano(errore) from errore
    return {
        "testo": servizi.testo_pulito(dati.testo),
        "video": link,
        "video_riquadro": video_drive.riquadro(link),
    }


NON_PUBBLICA = (
    "Gli avvisi li pubblicano lo staff per la sua unità e i capigruppo; "
    "quelli per la Comunità capi ogni capo."
)


@router.post("/avvisi", response={201: AvvisoOut})
def crea(request, dati: AvvisoNuovoIn):
    user = request.auth
    unita = _unita(dati.unita_id)
    altra = _altra(unita, dati)
    if not policy.puo_pubblicare_avviso(user, unita, dati.destinatari, altra=altra):
        raise HttpError(403, NON_PUBBLICA)
    avviso = Avviso(autore=user)
    _scrivi(avviso, dati, unita, altra)
    if avviso.pubblica_il is None and not dati.bozza:
        _pubblica(avviso)
    else:
        if avviso.pubblica_il is not None:
            _controlla_giorni(avviso)
        avviso.save()
    return Status(201, _out(user, avviso))


def _pubblica(avviso: Avviso) -> None:
    avviso.pubblica_il = None
    _controlla_giorni(avviso)
    try:
        servizi.pubblica(avviso)
    except ValidationError as errore:
        raise _in_italiano(errore) from errore


def _avviso(request, avviso_id: int) -> Avviso:
    avviso = (
        policy.avvisi_visibili(request.auth, scaduti=True)
        .select_related("unita", "altra_unita", "autore__persona")
        .filter(pk=avviso_id)
        .first()
    )
    if avviso is None:
        raise HttpError(404, "Avviso non trovato.")
    return avviso


def _modificabile(request, avviso_id: int) -> Avviso:
    avviso = _avviso(request, avviso_id)
    if not policy.puo_modificare_avviso(request.auth, avviso):
        raise HttpError(403, "L'avviso lo modificano chi l'ha pubblicato e i capigruppo.")
    return avviso


def _bloccato(request, avviso_id: int) -> Avviso:
    """To be changed: locked, so that it does not come out in the meantime with the old text
    (call it in a transaction)."""
    avviso = _modificabile(request, avviso_id)
    Avviso.objects.select_for_update().get(pk=avviso.pk)
    avviso.refresh_from_db()
    return avviso


@router.put("/avvisi/{avviso_id}", response=AvvisoOut)
@transaction.atomic
def modifica(request, avviso_id: int, dati: AvvisoIn):
    """No new email: who wants one publishes a new notice. What is not out yet stays a draft,
    or comes out at `pubblica_il`."""
    avviso = _bloccato(request, avviso_id)
    unita = _unita(dati.unita_id)
    altra = _altra(unita, dati, avviso)
    prima = (avviso.unita, avviso.altra_unita, avviso.destinatari)
    if (unita, altra, dati.destinatari) != prima and not policy.puo_pubblicare_avviso(
        request.auth, unita, dati.destinatari, altra=altra
    ):
        raise HttpError(403, "Non puoi pubblicare avvisi per questa unità o per questi lettori.")
    _scrivi(avviso, dati, unita, altra)
    if avviso.stato == Stato.PIANIFICATO:
        _controlla_giorni(avviso)
    avviso.save()
    servizi.togli_immagini_non_usate(avviso)
    return _out(request.auth, avviso)


@router.post("/avvisi/{avviso_id}/pubblica", response=AvvisoOut)
@transaction.atomic
def pubblica(request, avviso_id: int):
    """A draft or a scheduled notice, at once."""
    avviso = _bloccato(request, avviso_id)
    if avviso.stato == Stato.PUBBLICATO:
        raise HttpError(400, "L'avviso è già pubblicato.")
    if not policy.puo_pubblicare_avviso(
        request.auth, avviso.unita, avviso.destinatari, altra=avviso.altra_unita
    ):
        raise HttpError(403, NON_PUBBLICA)
    _pubblica(avviso)
    return _out(request.auth, avviso)


@router.delete("/avvisi/{avviso_id}", response={204: None})
def togli(request, avviso_id: int):
    servizi.togli(_modificabile(request, avviso_id))
    return Status(204, None)


class ImmagineOut(Schema):
    url: str


@router.post("/avvisi/{avviso_id}/immagini", response={201: ImmagineOut})
def carica_immagine(request, avviso_id: int, file: File[UploadedFile]):
    """An image for the text; the ones left out of it go when the notice is saved."""
    avviso = _modificabile(request, avviso_id)
    try:
        immagine = servizi.aggiungi_immagine(avviso, file)
    except ValidationError as errore:
        raise _in_italiano(errore) from errore
    return Status(201, {"url": f"{IMMAGINI_AVVISO}{immagine.nome}"})


@router.get("/immagini-avviso/{nome}")
def immagine(request, nome: str):
    """Served only here, to who reads the notice: it may be a photo of people."""
    trovata = ImmagineAvviso.objects.filter(file=f"bacheca-immagini/{nome}").first()
    if trovata is None:
        raise HttpError(404, "Immagine non trovata.")
    _avviso(request, trovata.avviso_id)
    risposta = FileResponse(trovata.file.open("rb"), content_type=trovata.tipo)
    risposta["Cache-Control"] = "private, no-store"
    risposta["X-Content-Type-Options"] = "nosniff"
    return risposta


@router.post("/avvisi/{avviso_id}/allegati", response={201: AvvisoOut})
def carica_allegato(request, avviso_id: int, titolo: Form[str], file: File[UploadedFile]):
    from apps.buonacaccia.servizi import _file_con_nome_casuale

    avviso = _modificabile(request, avviso_id)
    if not titolo.strip():
        raise HttpError(400, "Scrivi cos'è l'allegato.")
    try:
        salvato, tipo_file = _file_con_nome_casuale(
            file, TIPI_ALLEGATO, "Carica un PDF o un'immagine (JPEG o PNG)."
        )
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    AllegatoAvviso.objects.create(
        avviso=avviso, titolo=titolo.strip()[:120], tipo_file=tipo_file, file=salvato
    )
    return Status(201, _out(request.auth, avviso))


def _allegato(request, allegato_id: int) -> AllegatoAvviso:
    allegato = get_object_or_404(AllegatoAvviso, pk=allegato_id)
    _avviso(request, allegato.avviso_id)
    return allegato


@router.get("/allegati-avviso/{allegato_id}")
def scarica_allegato(request, allegato_id: int):
    """Served only here, to who reads the notice."""
    allegato = _allegato(request, allegato_id)
    estensione = TIPI_ALLEGATO.get(allegato.tipo_file, ".bin")
    risposta = HttpResponse(allegato.file.read(), content_type=allegato.tipo_file)
    risposta["Content-Disposition"] = f'inline; filename="allegato-{allegato.pk}{estensione}"'
    risposta["Cache-Control"] = "private, no-store"
    risposta["X-Content-Type-Options"] = "nosniff"
    return risposta


@router.delete("/allegati-avviso/{allegato_id}", response=AvvisoOut)
def togli_allegato(request, allegato_id: int):
    allegato = _allegato(request, allegato_id)
    avviso = _modificabile(request, allegato.avviso_id)
    allegato.file.delete(save=False)
    allegato.delete()
    return _out(request.auth, avviso)
