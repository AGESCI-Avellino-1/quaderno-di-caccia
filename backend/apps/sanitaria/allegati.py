"""The documents of the medical form and the signed form (DEC-290): uploaded in the app,
verified by a capo who saves them on the group's Drive (when linked) or on their
computer; at the confirmation the file is deleted from the server. Only the dates and
who did it stay, and for the signed form the date of the signature."""

import uuid
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.iscrizioni.models import DIMENSIONE_MASSIMA, tipo_file

from .models import AllegatoSanitario, InformazioniSanitarie, SalvatoSu, TipoAllegatoSanitario

ESTENSIONI = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png"}


def carica(persona, tipo: str, file, utente) -> AllegatoSanitario:
    """PDF, JPEG or PNG up to 10 MB, checked on its first bytes; random file name."""
    if tipo not in TipoAllegatoSanitario.values:
        raise ValidationError("Scegli quale documento stai caricando.")
    if file.size > DIMENSIONE_MASSIMA:
        raise ValidationError("Il file è troppo grande: al massimo 10 MB.")
    contenuto = tipo_file(file.read(8))
    file.seek(0)
    if contenuto is None:
        raise ValidationError("Carica un PDF o una foto (JPEG o PNG).")
    nome_originale = (file.name or "documento")[-200:]
    file.name = f"{uuid.uuid4().hex}{ESTENSIONI[contenuto]}"
    return AllegatoSanitario.objects.create(
        persona=persona,
        tipo=tipo,
        file=file,
        nome_file=nome_originale,
        tipo_contenuto=contenuto,
        caricato_da=utente,
    )


def togli(allegato: AllegatoSanitario) -> None:
    if allegato.verificato_il is not None:
        raise ValidationError("Un documento già verificato non si toglie.")
    allegato.file.delete(save=False)
    allegato.delete()


def rifiuta(allegato: AllegatoSanitario, utente, motivo: str) -> None:
    """Not good (DEC-516): the file and the row go, as when it is taken away, and who uploaded
    it gets the reason by email to upload it again. Nothing about the health data in it."""
    from django.conf import settings

    from apps.impostazioni.email import invia

    if allegato.verificato_il is not None:
        raise ValidationError("Questo documento è già stato verificato.")
    motivo = motivo.strip()[:300]
    if not motivo:
        raise ValidationError("Scrivi perché il documento non va bene: arriva a chi l'ha caricato.")
    caricato_da = allegato.caricato_da
    persona = allegato.persona
    documento = allegato.get_tipo_display()
    togli(allegato)
    if caricato_da is None or not caricato_da.email or caricato_da == utente:
        return
    invia(
        "documento_sanitario_rifiutato",
        {
            "Persona": f"{persona.nome} {persona.cognome}",
            "Documento": documento,
            "Motivo": motivo,
            "Link": f"{settings.FRONTEND_URL}/persone/{persona.pk}",
        },
        [caricato_da.email],
    )


def nome_neutro(allegato: AllegatoSanitario) -> str:
    """The name on the Drive: neither whose it is nor which document. The app knows."""
    return f"documento-{allegato.pk}{ESTENSIONI.get(allegato.tipo_contenuto, '')}"


def nome_sul_drive(allegato: AllegatoSanitario) -> str:
    """The name of a document already saved there. Before the neutral ones it told the person,
    the document and the day."""
    if allegato.nome_drive:
        return allegato.nome_drive
    p = allegato.persona
    estensione = ESTENSIONI.get(allegato.tipo_contenuto, "")
    giorno = timezone.localdate(allegato.verificato_il or timezone.now())
    return f"{p.cognome} {p.nome} - {allegato.get_tipo_display()} - {giorno:%Y-%m-%d}{estensione}"


SCHEDA_NON_IN_APP = (
    "La scheda medica non è ancora nell'app: trascrivi i dati dal modulo firmato, "
    "poi conferma la firma."
)


def _controlla_firma(allegato: AllegatoSanitario, firmata_il: date | None):
    """The signed form needs the day of the signature and a medical form in the app to carry
    it: when the family filled in only the paper, a capo transcribes it first (DEC-517)."""
    if allegato.tipo != TipoAllegatoSanitario.SCHEDA_FIRMATA:
        return None
    if firmata_il is None:
        raise ValidationError("Indica la data in cui la scheda è stata firmata.")
    if firmata_il > timezone.localdate():
        raise ValidationError("La data della firma non può essere nel futuro.")
    info = InformazioniSanitarie.objects.filter(persona=allegato.persona).first()
    if info is None:
        raise ValidationError(SCHEDA_NON_IN_APP)
    return info


@transaction.atomic
def conferma(
    allegato: AllegatoSanitario,
    utente,
    salvato_su: str,
    firmata_il: date | None = None,
    id_drive: str = "",
    nome_drive: str = "",
) -> AllegatoSanitario:
    """The capo saved the document: the server forgets the file. For the signed form the
    date of the signature goes on the medical form (DEC-52)."""
    if allegato.verificato_il is not None:
        raise ValidationError("Questo documento è già stato verificato.")
    info = _controlla_firma(allegato, firmata_il)
    if info is not None:
        info.firmata_il = firmata_il
        info.firma_registrata_da = utente
        info.save(update_fields=["firmata_il", "firma_registrata_da", "aggiornato_il"])
    allegato.file.delete(save=False)
    allegato.file = ""
    allegato.verificato_il = timezone.now()
    allegato.verificato_da = utente
    allegato.salvato_su = salvato_su
    allegato.id_drive = id_drive
    allegato.nome_drive = nome_drive
    allegato.save()
    return allegato


def salva_sul_drive(allegato: AllegatoSanitario, utente, firmata_il: date | None = None):
    """Upload to the group's Drive, checked by Google's checksum, then confirm."""
    from apps.archivio import drive

    if allegato.verificato_il is not None:
        raise ValidationError("Questo documento è già stato verificato.")
    # Checked before the upload: a refused confirmation would leave a copy on the Drive.
    _controlla_firma(allegato, firmata_il)
    with allegato.file.open("rb") as f:
        contenuto = f.read()
    try:
        salvato = drive.carica(
            nome_neutro(allegato),
            contenuto,
            allegato.tipo_contenuto,
            sottocartella=drive.CARTELLA_SANITARI,
        )
    except drive.ErroreDrive as errore:
        raise ValidationError(str(errore)) from errore
    return conferma(
        allegato, utente, SalvatoSu.DRIVE, firmata_il, salvato["id"], nome_neutro(allegato)
    )
