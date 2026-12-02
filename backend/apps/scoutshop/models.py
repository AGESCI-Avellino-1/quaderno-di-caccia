"""Orders of uniforms and lost badges from the ScoutShop Campania (DEC-483…DEC-489).

- the catalog is read from the shop's public WooCommerce API, only the categories
  "Uniforme Scout AGESCI" and "Distintivi AGESCI": name, sizes, price, availability, link,
  no images nor descriptions; previewed, applied after a confirmation, correctable by hand;
- parents ask for their minor children, adult members for themselves; the unit's staff may
  write a request for a family; the staff confirms (also correcting the price), orders
  (the unit, or several units together as the group), marks it ready and delivered;
- the family pays back the cost with a fee of its own type, now or at delivery as the staff
  decides; the purchase is an outflow A.1, the fee an income A.3 (DEC-470).
"""

from django.conf import settings
from django.db import models

from apps.core.models import ModelloTracciato


def _euro(**campi) -> models.DecimalField:
    return models.DecimalField(max_digits=8, decimal_places=2, **campi)


class CategoriaShop(models.TextChoices):
    UNIFORME = "UNIFORME", "Uniforme"
    DISTINTIVI = "DISTINTIVI", "Distintivi"


class ArticoloShop(ModelloTracciato):
    """One product of the shop. `taglie`: [{"id": 123, "taglia": "XS", "prezzo": "25.90",
    "disponibile": true}], empty for a product without sizes (then `prezzo`)."""

    codice_sito = models.PositiveIntegerField(null=True, blank=True, unique=True)
    categoria = models.CharField(max_length=10, choices=CategoriaShop.choices)
    nome = models.CharField(max_length=200)
    link = models.URLField(max_length=500, blank=True)
    prezzo = _euro(null=True, blank=True)
    disponibile = models.BooleanField(default=True)
    taglie = models.JSONField(default=list, blank=True)
    # False: no longer on the site, or taken away by hand; requests keep their copy.
    attivo = models.BooleanField(default=True)
    corretto_a_mano_il = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "articolo dello ScoutShop"
        verbose_name_plural = "articoli dello ScoutShop"
        ordering = ["categoria", "nome"]

    def __str__(self) -> str:
        return self.nome


class AggiornamentoCatalogo(models.Model):
    """A reading of the site, done in the background (the site asks a pause between
    requests): its result waits here to be previewed and applied."""

    avviato_il = models.DateTimeField(auto_now_add=True)
    avviato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    finito_il = models.DateTimeField(null=True, blank=True)
    errore = models.CharField(max_length=300, blank=True)
    letti = models.JSONField(default=list, blank=True)
    applicato_il = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "lettura del catalogo dello ScoutShop"
        verbose_name_plural = "letture del catalogo dello ScoutShop"
        ordering = ["-avviato_il"]

    def __str__(self) -> str:
        return f"Lettura del catalogo del {self.avviato_il:%d/%m/%Y %H:%M}"


class StatoRichiesta(models.TextChoices):
    INVIATA = "INVIATA", "Inviata"
    CONFERMATA = "CONFERMATA", "Confermata"
    ORDINATA = "ORDINATA", "Ordinata"
    PRONTA = "PRONTA", "Pronta per il ritiro"
    CONSEGNATA = "CONSEGNATA", "Consegnata"
    ANNULLATA = "ANNULLATA", "Annullata"


class QuandoPagare(models.TextChoices):
    SUBITO = "SUBITO", "Prima dell'ordine"
    CONSEGNA = "CONSEGNA", "Alla consegna"


class OrdineShop(ModelloTracciato):
    """What was ordered from the shop at once: a unit's, or several units' as the group's.
    Its outflow is the amount really paid (DEC-488)."""

    unita = models.ForeignKey(
        "organizzazione.Unita", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    data = models.DateField()
    importo = _euro()
    uscita = models.OneToOneField(
        "cassa.Movimento", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    creato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "ordine allo ScoutShop"
        verbose_name_plural = "ordini allo ScoutShop"
        ordering = ["-data", "-pk"]

    def __str__(self) -> str:
        return f"Ordine ScoutShop del {self.data:%d/%m/%Y}"


class RichiestaShop(ModelloTracciato):
    """One item asked for one member. Name, size and price are copied: the catalog changes."""

    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.PROTECT, related_name="richieste_shop"
    )
    # The member's unit when asked: whose staff handles it.
    unita = models.ForeignKey(
        "organizzazione.Unita", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    articolo = models.ForeignKey(
        ArticoloShop, null=True, blank=True, on_delete=models.SET_NULL, related_name="richieste"
    )
    nome_articolo = models.CharField(max_length=200)
    taglia = models.CharField(max_length=60, blank=True)
    quantita = models.PositiveSmallIntegerField(default=1)
    prezzo = _euro()  # each, as asked or corrected by the staff
    stato = models.CharField(
        max_length=10, choices=StatoRichiesta.choices, default=StatoRichiesta.INVIATA
    )
    quando_pagare = models.CharField(max_length=8, choices=QuandoPagare.choices, blank=True)
    scadenza_quota = models.DateField(null=True, blank=True)
    quota = models.OneToOneField(
        "quote.Quota",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="richiesta_shop",
    )
    ordine = models.ForeignKey(
        OrdineShop, null=True, blank=True, on_delete=models.PROTECT, related_name="richieste"
    )
    note = models.CharField(max_length=300, blank=True)
    motivo_annullamento = models.CharField(max_length=300, blank=True)
    richiesta_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Written by the staff for the family (by voice, phone, paper).
    dallo_staff = models.BooleanField(default=False)
    confermata_il = models.DateTimeField(null=True, blank=True)
    pronta_il = models.DateField(null=True, blank=True)
    consegnata_il = models.DateField(null=True, blank=True)
    promemoria_il = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "richiesta allo ScoutShop"
        verbose_name_plural = "richieste allo ScoutShop"
        ordering = ["-creato_il"]

    def __str__(self) -> str:
        return f"{self.nome_articolo} per {self.persona}"

    @property
    def totale(self):
        return self.prezzo * self.quantita
