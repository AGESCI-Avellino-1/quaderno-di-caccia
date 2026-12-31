"""The envelope for the hospital (DEC-595): who manages a camp or an outing takes on their
protected device the complete medical forms of the participants and the scans of the
ragazzi's health card and identity document. The scans are read from the group's Drive only
while they are downloaded: the server keeps no other copy."""

from dataclasses import dataclass

import requests
from django.conf import settings
from django.utils import timezone

from apps.anagrafica.models import Persona
from apps.archivio import drive
from apps.permessi import policy

from .allegati import nome_sul_drive
from .models import AllegatoSanitario, SalvatoSu, TipoAllegatoSanitario

# The hospital asks for these two; never the parent's document nor the signed form.
TIPI = (TipoAllegatoSanitario.TESSERA, TipoAllegatoSanitario.DOCUMENTO)


class ScansioneMancante(Exception):
    """Why a scan cannot go in the envelope, in Italian."""


@dataclass
class Scansione:
    persona: Persona
    tipo: TipoAllegatoSanitario
    allegato: AllegatoSanitario | None
    # Why it is missing; empty when `allegato` may be read.
    motivo: str = ""


def persone(user, evento) -> list[Persona]:
    """The participants, the capi marked present as staff and those who confirmed that they go,
    whose form this user may read now (DEC-593)."""
    from apps.eventi.models import StatoPartecipazione
    from apps.eventi.servizi import capi_confermati, staff_presente

    ids = set(
        evento.partecipazioni.filter(stato=StatoPartecipazione.INVITATO).values_list(
            "persona_id", flat=True
        )
    )
    ids |= (staff_presente(evento) or set()) | capi_confermati(evento)
    tutte = Persona.objects.filter(pk__in=ids).order_by("cognome", "nome")
    return policy.schede_stampabili(user, evento, list(tutte))


def capi_senza_scheda(evento, presenti: list[Persona]) -> list[Persona]:
    """The capi expected at the event whose form is not in the envelope: nobody said yet that
    they go (DEC-593)."""
    from apps.eventi.servizi import capi_coinvolti

    mancanti = capi_coinvolti(evento) - {p.pk for p in presenti}
    return list(Persona.objects.filter(pk__in=mancanti).order_by("cognome", "nome"))


def scansioni(ragazzi: list[Persona]) -> list[Scansione]:
    """For each ragazzo/a and document, the newest scan still readable, or why there is none:
    the family is asked for it again."""
    per_documento: dict[tuple[int, str], list[AllegatoSanitario]] = {}
    for a in AllegatoSanitario.objects.filter(persona__in=ragazzi, tipo__in=TIPI).order_by(
        "-creato_il", "-pk"
    ):
        per_documento.setdefault((a.persona_id, a.tipo), []).append(a)
    collegato = drive.configurato()
    risultato = []
    for persona in ragazzi:
        for tipo in TIPI:
            allegati = per_documento.get((persona.pk, tipo.value), [])
            scelto = next(
                (a for a in allegati if a.file or (collegato and a.salvato_su == SalvatoSu.DRIVE)),
                None,
            )
            motivo = ""
            if scelto is None:
                if not allegati:
                    motivo = "Mai caricato nell'app."
                elif any(a.salvato_su == SalvatoSu.DRIVE for a in allegati):
                    motivo = "È sul Drive del gruppo, che ora non è collegato."
                else:
                    motivo = "È stato salvato sul computer di un capo."
            risultato.append(Scansione(persona, tipo, scelto, motivo))
    return risultato


def _stesso_nome(allegato: AllegatoSanitario) -> bool:
    """Another member with the same name and surname had the same document saved on the same
    day: on the Drive the two files have one name, and the wrong one must never go to a
    hospital."""
    p = allegato.persona
    giorno = timezone.localdate(allegato.verificato_il)
    altri = AllegatoSanitario.objects.filter(
        tipo=allegato.tipo,
        salvato_su=SalvatoSu.DRIVE,
        nome_drive="",
        persona__nome__iexact=p.nome,
        persona__cognome__iexact=p.cognome,
        verificato_il__isnull=False,
    ).exclude(persona=p)
    return any(timezone.localdate(a.verificato_il) == giorno for a in altri)


def _id_drive(allegato: AllegatoSanitario) -> str:
    """The id kept when it was saved; of one saved before, found by its exact name once."""
    if allegato.id_drive:
        return allegato.id_drive
    if _stesso_nome(allegato):
        raise ScansioneMancante("Due soci hanno lo stesso nome: il file non si riconosce.")
    # They were all saved in the main folder, where they stay.
    trovati = drive.trova(nome_sul_drive(allegato), settings.QDC_DRIVE_CARTELLA)
    presi = set(
        AllegatoSanitario.objects.filter(id_drive__in=trovati).values_list("id_drive", flat=True)
    )
    libero = next((i for i in trovati if i not in presi), None)
    if libero is None:
        raise ScansioneMancante("Non si trova sul Drive del gruppo.")
    allegato.id_drive = libero
    allegato.save(update_fields=["id_drive", "aggiornato_il"])
    return libero


def leggi(allegato: AllegatoSanitario) -> bytes:
    """The scan (at most 10 MB, as uploaded), whole: an answer cut halfway would look like a
    good file on the device."""
    if allegato.file:
        try:
            with allegato.file.open("rb") as f:
                return f.read()
        except OSError as errore:
            raise ScansioneMancante("Il file non si legge.") from errore
    if allegato.salvato_su != SalvatoSu.DRIVE or not drive.configurato():
        raise ScansioneMancante("Il documento non è più sul server.")
    try:
        return b"".join(drive.leggi(_id_drive(allegato)))
    except drive.ErroreDrive as errore:
        raise ScansioneMancante(str(errore)) from errore
    except (requests.RequestException, ValueError) as errore:
        raise ScansioneMancante("Il Drive del gruppo non risponde: riprova più tardi.") from errore
