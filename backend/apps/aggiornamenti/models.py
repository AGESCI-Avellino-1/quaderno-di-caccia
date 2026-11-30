"""The latest release read from GitHub and the history of the update requests (DEC-446)."""

from django.conf import settings
from django.db import models

from apps.core.models import ModelloTracciato


class UltimaRelease(models.Model):
    """The latest release published on GitHub, read only with «Controlla ora». One row."""

    versione = models.CharField(max_length=40, blank=True)
    nome = models.CharField(max_length=200, blank=True)
    note = models.TextField(blank=True)
    pubblicata_il = models.DateTimeField(null=True, blank=True)
    url = models.URLField(max_length=500, blank=True)
    controllata_il = models.DateTimeField(null=True, blank=True)
    # What went wrong with the last check, empty when it worked.
    errore = models.CharField(max_length=500, blank=True)

    class Meta:
        verbose_name = "ultima release"
        verbose_name_plural = "ultima release"

    def __str__(self) -> str:
        return self.versione or "(nessuna)"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def carica(cls) -> UltimaRelease:
        return cls.objects.get_or_create(pk=1)[0]


class StatoRichiesta(models.TextChoices):
    IN_ATTESA = "IN_ATTESA", "In attesa"
    IN_CORSO = "IN_CORSO", "In corso"
    RIUSCITO = "RIUSCITO", "Riuscito"
    NON_RIUSCITO = "NON_RIUSCITO", "Non riuscito"
    ANNULLATO = "ANNULLATO", "Annullato"


APERTE = (StatoRichiesta.IN_ATTESA, StatoRichiesta.IN_CORSO)


class RichiestaAggiornamento(ModelloTracciato):
    """An update asked from the page by a technical administrator."""

    versione = models.CharField(max_length=40)
    versione_partenza = models.CharField(max_length=40, blank=True)
    richiesta_da = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    stato = models.CharField(
        max_length=12, choices=StatoRichiesta.choices, default=StatoRichiesta.IN_ATTESA
    )
    # What the script on the host says (`stato.json`).
    fase = models.CharField(max_length=40, blank=True)
    messaggio = models.CharField(max_length=500, blank=True)
    percentuale = models.PositiveSmallIntegerField(null=True, blank=True)
    log = models.TextField(blank=True)
    concluso_il = models.DateTimeField(null=True, blank=True)
    # The email with the outcome to the technical administrators, once.
    email_inviata_il = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "richiesta di aggiornamento"
        verbose_name_plural = "richieste di aggiornamento"
        ordering = ["-creato_il", "-pk"]

    def __str__(self) -> str:
        return f"{self.versione} ({self.get_stato_display()})"

    @property
    def aperta(self) -> bool:
        return self.stato in APERTE
