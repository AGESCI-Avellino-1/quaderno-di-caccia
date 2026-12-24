"""The privacy forms of the members (DEC-447)."""

import uuid

from django.conf import settings
from django.db import models

from apps.core.models import ModelloTracciato


class TipoModulo(models.TextChoices):
    """AGESCI's two forms: the adult fills in their own, the parents a minor's."""

    MAGGIORENNI = "MAGGIORENNI", "Soci maggiorenni"
    MINORI = "MINORI", "Soci minorenni"


def _percorso_modulo(_istanza, nome: str) -> str:
    return f"privacy/moduli/{uuid.uuid4().hex}.pdf"


def _percorso_firmata(_istanza, nome: str) -> str:
    # A random name: the file says nothing about whose it is.
    return f"privacy/firmate/{uuid.uuid4().hex}.pdf"


class ModuloPrivacy(ModelloTracciato):
    """A blank form a capogruppo uploaded instead of the app's own (a newer AGESCI revision
    out before the release): given blank, the app fills in only its own. None = the app's."""

    tipo = models.CharField(max_length=12, choices=TipoModulo.choices, unique=True)
    file = models.FileField(upload_to=_percorso_modulo)
    caricato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "modulo privacy del gruppo"
        verbose_name_plural = "moduli privacy del gruppo"

    def __str__(self) -> str:
        return self.get_tipo_display()


class StatoFirmata(models.TextChoices):
    DA_VERIFICARE = "DA_VERIFICARE", "Da verificare"
    VALIDA = "VALIDA", "Valida"
    RIFIUTATA = "RIFIUTATA", "Rifiutata"


class PrivacyFirmata(ModelloTracciato):
    """A signed form, as a PDF (photos of the pages are joined into one). Kept while the
    member is in the group, the replaced ones too; archived with the file (DEC-209)."""

    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="privacy_firmate"
    )
    tipo = models.CharField(max_length=12, choices=TipoModulo.choices)
    file = models.FileField(upload_to=_percorso_firmata)
    caricata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    stato = models.CharField(
        max_length=14, choices=StatoFirmata.choices, default=StatoFirmata.DA_VERIFICARE
    )
    verificata_da = models.ForeignKey(
        "anagrafica.Persona", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    verificata_il = models.DateTimeField(null=True, blank=True)
    motivo_rifiuto = models.CharField(max_length=300, blank=True)
    # The consents of points b (photos) and c (commercial) ticked at the check.
    consenso_foto = models.BooleanField(null=True, blank=True)
    consenso_commerciale = models.BooleanField(null=True, blank=True)

    class Meta:
        verbose_name = "privacy firmata"
        verbose_name_plural = "privacy firmate"
        ordering = ["-creato_il", "-pk"]

    def __str__(self) -> str:
        return f"{self.get_tipo_display()} ({self.get_stato_display()})"


class ScadenzaPrivacy(ModelloTracciato):
    """The day by which the privacy is due, one per associative year (DEC-455), set by the
    capigruppo: for who on that day still needs it; reminders a week before and on the day."""

    # The associative year by its end year, as BuonaStrada (2025/26 = 2026).
    anno = models.PositiveSmallIntegerField(unique=True)
    data = models.DateField()
    fissata_da = models.ForeignKey(
        "anagrafica.Persona", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "scadenza della privacy"
        verbose_name_plural = "scadenze della privacy"

    def __str__(self) -> str:
        return f"Privacy entro il {self.data:%d/%m/%Y}"


class ModoPrivacy(models.TextChoices):
    """How a member's privacy goes to BuonaStrada in a year (DEC-458)."""

    DIGITALE = "DIGITALE", "Gestione digitale"
    CARTACEA = "CARTACEA", "Gestione cartacea"


class CensimentoSocio(ModelloTracciato):
    """A member's census of one associative year (DEC-458), as marked in the census table by
    the capigruppo or the census delegate. The capi have the digital way only."""

    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="censimenti"
    )
    # The associative year by its end year, as BuonaStrada (2025/26 = 2026).
    anno = models.PositiveSmallIntegerField()
    modo = models.CharField(max_length=8, choices=ModoPrivacy.choices, blank=True)
    # Digital: filled in on BuonaStrada (GESTIONE DIGITALE = True from an export counts too).
    digitale_completata = models.BooleanField(default=False)
    # Paper: the form verified in the app, then entered on BuonaStrada.
    caricato_su_buonastrada = models.BooleanField(default=False)
    # The member's data entered on BuonaStrada for this year (DEC-548), marked by hand; an
    # import that brings them as registered this year counts too (`Persona.censito_nel`).
    inserito_su_buonastrada = models.BooleanField(default=False)
    aggiornato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "censimento di un socio"
        verbose_name_plural = "censimenti dei soci"
        constraints = [
            models.UniqueConstraint(fields=["persona", "anno"], name="censimento_unico_per_anno")
        ]

    def __str__(self) -> str:
        return f"Censimento {self.anno} di {self.persona}"
