"""Who has the privacy in order (DEC-447): filled in on BuonaStrada (GESTIONE DIGITALE, or
marked by hand when the export does not say), or a signed form of the right kind checked
valid: the parents' form decays at 18 and the member's own is needed."""

from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.anagrafica.models import Persona

from .models import ModuloPrivacy, PrivacyFirmata, StatoFirmata, TipoModulo

LIMITE = 10 * 1024 * 1024


@dataclass(frozen=True)
class StatoPrivacy:
    # DIGITALE, SEGNATA, VALIDA (in order); DA_VERIFICARE, MANCANTE (not yet).
    stato: str
    a_posto: bool
    # The form the member needs: the adult's own, or the parents' for a minor.
    tipo: str
    testo: str


def tipo_richiesto(persona: Persona) -> str:
    return TipoModulo.MINORI if persona.e_minorenne() else TipoModulo.MAGGIORENNI


def stato(persona: Persona) -> StatoPrivacy:
    tipo = tipo_richiesto(persona)
    if persona.gestione_digitale:
        return StatoPrivacy("DIGITALE", True, tipo, "a posto: compilata su BuonaStrada")
    if persona.privacy_su_buonastrada_il is not None:
        return StatoPrivacy("SEGNATA", True, tipo, "a posto: segnata come compilata su BuonaStrada")
    firmate = persona.privacy_firmate.filter(tipo=tipo)
    if firmate.filter(stato=StatoFirmata.VALIDA).exists():
        return StatoPrivacy("VALIDA", True, tipo, "a posto: modulo firmato e verificato")
    if firmate.filter(stato=StatoFirmata.DA_VERIFICARE).exists():
        return StatoPrivacy("DA_VERIFICARE", False, tipo, "modulo firmato da verificare")
    return StatoPrivacy("MANCANTE", False, tipo, "manca il modulo firmato")


def segna_su_buonastrada(persona: Persona, chi: Persona | None) -> None:
    """Only while the export does not say: with a GESTIONE DIGITALE of BuonaStrada, that one
    counts (DEC-447)."""
    if persona.gestione_digitale is not None:
        raise ValidationError(
            "BuonaStrada dice già se la privacy è stata compilata lì: vale quello."
        )
    persona.privacy_su_buonastrada_il = timezone.now()
    persona.privacy_su_buonastrada_da = chi
    persona.save(
        update_fields=["privacy_su_buonastrada_il", "privacy_su_buonastrada_da", "aggiornato_il"]
    )


def togli_segno(persona: Persona) -> None:
    persona.privacy_su_buonastrada_il = None
    persona.privacy_su_buonastrada_da = None
    persona.save(
        update_fields=["privacy_su_buonastrada_il", "privacy_su_buonastrada_da", "aggiornato_il"]
    )


def ultima_firmata(persona: Persona) -> PrivacyFirmata | None:
    return persona.privacy_firmate.filter(tipo=tipo_richiesto(persona)).first()


# --- The blank forms (block 2) ---------------------------------------------------------------


def _e_pdf(contenuto: bytes) -> bool:
    return contenuto[:5] == b"%PDF-"


def modulo_vuoto(tipo: str) -> bytes:
    """The group's form, if a capogruppo uploaded one; otherwise the app's own."""
    from .precompila import FILE

    del_gruppo = ModuloPrivacy.objects.filter(tipo=tipo).first()
    if del_gruppo is not None:
        with del_gruppo.file.open("rb") as file:
            return file.read()
    return FILE[tipo].read_bytes()


def modulo_compilato(tipo: str, persona: Persona) -> bytes:
    """Filled in only on the app's own form, whose positions are known (DEC-447)."""
    from .precompila import compila

    if ModuloPrivacy.objects.filter(tipo=tipo).exists():
        return modulo_vuoto(tipo)
    return compila(tipo, persona)


def carica_modulo(tipo: str, contenuto: bytes, utente) -> ModuloPrivacy:
    from django.core.files.base import ContentFile

    if not _e_pdf(contenuto):
        raise ValidationError("Il modulo deve essere un PDF.")
    if len(contenuto) > LIMITE:
        raise ValidationError("Il modulo è troppo grande: il massimo è 10 MB.")
    togli_modulo_del_gruppo(tipo)
    modulo = ModuloPrivacy(tipo=tipo, caricato_da=utente)
    modulo.file.save("modulo.pdf", ContentFile(contenuto), save=False)
    modulo.save()
    return modulo


def togli_modulo_del_gruppo(tipo: str) -> None:
    for modulo in ModuloPrivacy.objects.filter(tipo=tipo):
        modulo.file.delete(save=False)
        modulo.delete()
