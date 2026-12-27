"""The images of the badges (DEC-557): served to who is logged in, updated from the settings
by the capigruppo and the technical administrator. See `distintivi`."""

from pathlib import Path

from django.http import FileResponse
from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.permessi import policy

from . import distintivi
from .models import DistintivoPP, LetturaDistintivi

router = Router(tags=["progressione"])


@router.get("/progressione/immagini/{nome}")
def immagine(request, nome: str):
    """No personal data, under a random name: it stays in the device's cache. The name is
    looked for in the database, never joined to a path."""
    distintivo = DistintivoPP.objects.filter(immagine=f"distintivi/{Path(nome).name}").first()
    if distintivo is None:
        raise HttpError(404, "Immagine non trovata.")
    risposta = FileResponse(distintivo.immagine.open("rb"), content_type="image/webp")
    risposta["Content-Disposition"] = "inline"
    risposta["X-Content-Type-Options"] = "nosniff"
    risposta["Cache-Control"] = "private, max-age=31536000, immutable"
    return risposta


class ImmagineSito(Schema):
    origine: str
    piccola: str


class DistintivoSito(Schema):
    codice_sito: int
    nome: str
    immagini: list[ImmagineSito]


class VoceImmagine(Schema):
    chiave: str
    gruppo: str
    nome: str
    # nuova, cambiata, uguale, resta (no longer on the site) or manca.
    stato: str
    codice_sito: int | None
    nome_sito: str
    origine: str
    a_mano: bool
    # The image shown today.
    attuale: str


class LetturaOut(Schema):
    id: int
    avviata_il: str
    finita: bool
    errore: str
    in_applicazione: bool
    da_scaricare: int
    scaricate: int
    non_scaricate: list[str]
    applicata: bool
    # Only while there is something to preview.
    voci: list[VoceImmagine] = []
    distintivi: list[DistintivoSito] = []


class ImmaginiOut(Schema):
    con_immagine: int
    totale: int
    lettura: LetturaOut | None


def _gestore(request) -> None:
    if not policy.puo_aggiornare_immagini_progressione(request.auth):
        raise HttpError(403, "Le immagini le aggiornano i capigruppo e l'amministratore tecnico.")


def _lettura_out(lettura: LetturaDistintivi | None) -> dict | None:
    if lettura is None:
        return None
    uscita = {
        "id": lettura.pk,
        "avviata_il": lettura.avviata_il.isoformat(),
        "finita": lettura.finita_il is not None,
        "errore": lettura.errore,
        "in_applicazione": bool(lettura.applicazione_il and not lettura.applicata_il),
        "da_scaricare": lettura.da_scaricare,
        "scaricate": lettura.scaricate,
        "non_scaricate": lettura.non_scaricate,
        "applicata": lettura.applicata_il is not None,
    }
    if lettura.finita_il and not lettura.errore and not lettura.applicazione_il:
        uscita["distintivi"] = lettura.letti
        uscita["voci"] = [
            {
                "chiave": a.chiave.chiave,
                "gruppo": a.chiave.gruppo,
                "nome": a.chiave.nome,
                "stato": a.stato,
                "codice_sito": a.prodotto["codice_sito"] if a.prodotto else None,
                "nome_sito": a.prodotto["nome"] if a.prodotto else "",
                "origine": a.origine,
                "a_mano": a.a_mano,
                "attuale": distintivi.percorso(a.attuale) if a.attuale else "",
            }
            for a in distintivi.abbina(lettura.letti, {})
        ]
    return uscita


def _out(lettura: LetturaDistintivi | None) -> dict:
    presenti = distintivi.immagini()
    tutte = distintivi.chiavi()
    return {
        "con_immagine": sum(c.chiave in presenti for c in tutte),
        "totale": len(tutte),
        "lettura": _lettura_out(lettura),
    }


@router.get("/progressione/distintivi/lettura", response=ImmaginiOut)
def ultima_lettura(request):
    _gestore(request)
    distintivi.chiudi_abbandonate()
    return _out(LetturaDistintivi.objects.first())


@router.post("/progressione/distintivi/lettura", response={202: ImmaginiOut})
def leggi_dal_sito(request):
    """Reads the site in the background: ask again for the preview."""
    _gestore(request)
    return Status(202, _out(distintivi.avvia(request.auth)))


class SceltaIn(Schema):
    chiave: str
    # None: back to the badge found by its name.
    codice_sito: int | None = None
    origine: str = ""


class ApplicaIn(Schema):
    scelte: list[SceltaIn] = []
    tutte: bool = False


@router.post("/progressione/distintivi/lettura/{lettura_id}/applica", response=ImmaginiOut)
def applica(request, lettura_id: int, dati: ApplicaIn):
    _gestore(request)
    lettura = get_object_or_404(LetturaDistintivi, pk=lettura_id)
    if lettura.finita_il is None or lettura.errore or lettura.applicazione_il:
        raise HttpError(400, "Questa lettura del sito non si può applicare: ripetila.")
    if lettura.pk != LetturaDistintivi.objects.values_list("pk", flat=True).first():
        raise HttpError(400, "C'è una lettura più recente: ricarica la pagina.")
    note = {c.chiave for c in distintivi.chiavi()}
    codici = {p["codice_sito"] for p in lettura.letti}
    for scelta in dati.scelte:
        if scelta.chiave not in note or (
            scelta.codice_sito is not None and scelta.codice_sito not in codici
        ):
            raise HttpError(400, "Una scelta non è più valida: ricarica la pagina.")
    distintivi.applica(
        lettura, {s.chiave: (s.codice_sito, s.origine) for s in dati.scelte}, tutte=dati.tutte
    )
    return _out(lettura)
