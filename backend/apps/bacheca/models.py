"""The notice board (DEC-03, DEC-218…DEC-220): notices only, no chat, no replies, no
read receipts.

- Prepared as a draft, published at once or at a chosen hour (DEC-545): until then every
  capo sees it, families and ragazzi never.
- Published by the unit staff for their unit and by the capigruppo for the whole group
  or any unit; a notice for the Co.Ca. by any capo. Changed or removed by the author and
  the capigruppo.
- Addressed to the families and ragazzi of a unit, of two linked units (DEC-546) or of the whole group, to the
  parents only or the ragazzi only, to everyone with the capi too (DEC-547), or to the capi
  (the Co.Ca.).
- Shown until the chosen day; past it only the capi see it, as an archive.
- On publishing, an optional email (a kind the reader may refuse, DEC-157) with a push
  notification.
- The text is formatted, with images where the author puts them (reduced, no metadata),
  inline in the email too; a public Google Drive video is shown in the notice (DEC-545).
- Attachments: PDF and images up to 10 MB, checked on their first bytes, random names.
- Images and attachments are served only by the API, to who reads the notice. Online only.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import ModelloTracciato
from apps.impostazioni.html import in_testo
from apps.organizzazione.models import Unita


class Destinatari(models.TextChoices):
    FAMIGLIE = "FAMIGLIE", "Famiglie e ragazzi/e"
    # Also the capi: every capo for the group, the staff for a unit (DEC-547).
    TUTTI = "TUTTI", "Tutti, capi compresi"
    GENITORI = "GENITORI", "Solo i genitori"
    RAGAZZI = "RAGAZZI", "Solo i ragazzi/e"
    CAPI = "CAPI", "Comunità capi"


class Stato(models.TextChoices):
    BOZZA = "BOZZA", "Bozza"
    PIANIFICATO = "PIANIFICATO", "Pianificato"
    PUBBLICATO = "PUBBLICATO", "Pubblicato"


def nome_insieme(unita: Unita, altra: Unita | None) -> str:
    return f"{unita} e {altra}" if altra else str(unita)


class Avviso(ModelloTracciato):
    # A draft may still lack both.
    titolo = models.CharField(max_length=160, blank=True)
    # HTML cleaned by `impostazioni.html.pulisci`, images only from `ImmagineAvviso`.
    testo = models.TextField(blank=True)
    # The public address on Google Drive, as `video.indirizzo` writes it.
    video = models.CharField(max_length=300, blank=True)
    # Empty: the whole group.
    unita = models.ForeignKey(
        Unita, null=True, blank=True, on_delete=models.CASCADE, related_name="avvisi"
    )
    # For two linked units together (DEC-546): the one `unita` was linked to when it was
    # chosen. Kept here, so that undoing the link takes the notice away from nobody.
    altra_unita = models.ForeignKey(
        Unita, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    destinatari = models.CharField(max_length=8, choices=Destinatari.choices)
    # The last day it is shown.
    scade_il = models.DateField()
    autore = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Empty: a draft, or scheduled for `pubblica_il`.
    pubblicato_il = models.DateTimeField(null=True, blank=True, db_index=True)
    pubblica_il = models.DateTimeField(null=True, blank=True, db_index=True)
    # Email and push when it is published.
    da_avvisare = models.BooleanField(default=False)
    email_inviata_il = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "avviso"
        verbose_name_plural = "avvisi"
        ordering = ["-creato_il"]

    def __str__(self) -> str:
        return self.titolo or "Senza titolo"

    @property
    def stato(self) -> Stato:
        if self.pubblicato_il is not None:
            return Stato.PUBBLICATO
        return Stato.BOZZA if self.pubblica_il is None else Stato.PIANIFICATO

    @property
    def dove(self) -> str:
        if self.unita_id is None:
            return "Tutto il gruppo"
        return nome_insieme(self.unita, self.altra_unita)

    def clean(self) -> None:
        if self.stato != Stato.BOZZA and not self.completo():
            raise ValidationError("Scrivi il titolo e il testo dell'avviso.")
        if self.destinatari == Destinatari.CAPI and self.unita_id is not None:
            raise ValidationError("Gli avvisi per i capi sono per tutta la Comunità capi.")

    def completo(self) -> bool:
        """With a title and something to read: words, an image or a video."""
        ha_testo = bool(in_testo(self.testo).strip()) or "<img" in self.testo or bool(self.video)
        return bool(self.titolo.strip()) and ha_testo


class ImmagineAvviso(ModelloTracciato):
    """An image in the text of a notice (DEC-545). Unlike `ImmagineEmail` it may be a photo
    of people: served only to who reads the notice."""

    avviso = models.ForeignKey(Avviso, on_delete=models.CASCADE, related_name="immagini")
    file = models.FileField(upload_to="bacheca-immagini/")
    tipo = models.CharField(max_length=20)
    peso = models.PositiveIntegerField()

    class Meta:
        verbose_name = "immagine di un avviso"
        verbose_name_plural = "immagini degli avvisi"

    def __str__(self) -> str:
        return self.nome

    @property
    def nome(self) -> str:
        return self.file.name.rsplit("/", 1)[-1]


class AllegatoAvviso(ModelloTracciato):
    avviso = models.ForeignKey(Avviso, on_delete=models.CASCADE, related_name="allegati")
    file = models.FileField(upload_to="bacheca/")
    tipo_file = models.CharField(max_length=30)
    # What it is, written by who uploads it (the original file name is not kept).
    titolo = models.CharField(max_length=120)

    class Meta:
        verbose_name = "allegato a un avviso"
        verbose_name_plural = "allegati agli avvisi"
        ordering = ["creato_il"]

    def __str__(self) -> str:
        return self.titolo
