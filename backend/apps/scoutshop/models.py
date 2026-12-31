"""Orders of uniforms and lost badges from the ScoutShop Campania (DEC-483…DEC-489).

- the catalog is read from the shop's public WooCommerce API, only the categories
  "Uniforme Scout AGESCI" and "Distintivi AGESCI": name, sizes, price, availability, link,
  no images nor descriptions; previewed, applied after a confirmation, correctable by hand;
- parents ask for their minor children, adult members for themselves; the unit's staff may
  write a request for a family; the staff confirms (also correcting the price), orders
  (the unit, or several units together as the group), marks it ready and delivered;
- the family pays back the cost with a fee of its own type, now or at delivery as the staff
  decides; the purchase is an outflow A.1, the fee an income A.3 (DEC-470);
- the pieces already bought wait in the group's or in a unit's stock, for every item of the
  catalog (DEC-543, `deposito.py`): a request may be served from there, and never says so to
  the family;
- the staff and the capigruppo also ask what a unit (or the group) needs, without a fee
  (DEC-497), prepare kits of what a member needs (DEC-498, DEC-499) and see the list of what
  to order (DEC-500).
"""

from django.conf import settings
from django.db import models

from apps.core.models import ModelloTracciato


def _euro(**campi) -> models.DecimalField:
    return models.DecimalField(max_digits=8, decimal_places=2, **campi)


class CategoriaShop(models.TextChoices):
    UNIFORME = "UNIFORME", "Uniforme"
    DISTINTIVI = "DISTINTIVI", "Distintivi"
    ABBIGLIAMENTO = "ABBIGLIAMENTO", "Abbigliamento"  # DEC-507
    ALTRO = "ALTRO", "Altro"  # DEC-509


class ArticoloShop(ModelloTracciato):
    """One product of the shop. `taglie`: [{"id": 123, "taglia": "XS", "prezzo": "25.90",
    "disponibile": true}], empty for a product without sizes (then `prezzo`)."""

    codice_sito = models.PositiveIntegerField(null=True, blank=True, unique=True)
    categoria = models.CharField(max_length=15, choices=CategoriaShop.choices)
    nome = models.CharField(max_length=200)
    link = models.URLField(max_length=500, blank=True)
    prezzo = _euro(null=True, blank=True)
    disponibile = models.BooleanField(default=True)
    taglie = models.JSONField(default=list, blank=True)
    # False: no longer on the site, or taken away by hand; requests keep their copy.
    attivo = models.BooleanField(default=True)
    corretto_a_mano_il = models.DateTimeField(null=True, blank=True)
    # The group's own item (DEC-506), written by hand: bought in bulk, sold from the stock.
    del_gruppo = models.BooleanField(default=False)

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
    # The nightly reading (DEC-501): prices and availability applied by itself, the new
    # items left to the preview.
    automatico = models.BooleanField(default=False)

    class Meta:
        verbose_name = "lettura del catalogo dello ScoutShop"
        verbose_name_plural = "letture del catalogo dello ScoutShop"
        ordering = ["-avviato_il"]

    def __str__(self) -> str:
        return f"Lettura del catalogo del {self.avviato_il:%d/%m/%Y %H:%M}"


class NovitaVistaShop(models.Model):
    """A piece of news of the site already seen (DEC-598): it stays in the preview, but no
    longer counts in the menu nor in the nightly email, until it changes (`sito.novita`)."""

    codice_sito = models.PositiveIntegerField(unique=True)
    valore = models.JSONField()
    vista_il = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "novità dello ScoutShop già vista"
        verbose_name_plural = "novità dello ScoutShop già viste"

    def __str__(self) -> str:
        return f"Articolo {self.codice_sito} del sito, visto"


class CategoriaSitoShop(models.Model):
    """A category of the shop's site (DEC-509): the list comes from the site, the group
    switches on the ones to read and says in which tab of the Negozio their items go.
    "Uniforme Scout AGESCI" and "Distintivi AGESCI" are always on (`sito.FISSE`)."""

    codice_sito = models.PositiveIntegerField(unique=True)
    nome = models.CharField(max_length=200)
    # The parent on the site, by its code; None at the top.
    genitore = models.PositiveIntegerField(null=True, blank=True)
    attiva = models.BooleanField(default=False)
    categoria = models.CharField(max_length=15, choices=CategoriaShop.choices)
    # False once the site no longer lists it.
    sul_sito = models.BooleanField(default=True)

    class Meta:
        verbose_name = "categoria del sito dello ScoutShop"
        verbose_name_plural = "categorie del sito dello ScoutShop"
        ordering = ["nome"]

    def __str__(self) -> str:
        return self.nome


class StatoRichiesta(models.TextChoices):
    INVIATA = "INVIATA", "Inviata"
    CONFERMATA = "CONFERMATA", "Confermata"
    ORDINATA = "ORDINATA", "Ordinata"
    PRONTA = "PRONTA", "Pronta per il ritiro"
    CONSEGNATA = "CONSEGNATA", "Consegnata"
    ANNULLATA = "ANNULLATA", "Annullata"


class SceltaMancante(models.TextChoices):
    """What to do with an item missing at the shop (DEC-502)."""

    ASPETTA = "ASPETTA", "Aspetta che torni disponibile"
    ANNULLA = "ANNULLA", "Annullare"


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
    # What the shop gave back for the items it did not have (DEC-502): a negative outflow in
    # the order's own category.
    rimborso = models.OneToOneField(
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
    """One item asked for one member, or for a unit or the group with no member (DEC-497).
    Name, size and price are copied: the catalog changes."""

    # None: what the unit (or, without a unit, the group) needs; no fee, no family (DEC-497).
    persona = models.ForeignKey(
        "anagrafica.Persona",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="richieste_shop",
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
    # The fee that pays it back (DEC-486), shared by the requests of one person confirmed
    # together, or delivered the same day (DEC-534).
    quota = models.ForeignKey(
        "quote.Quota",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="richieste_shop",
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
    # Missing at the shop (DEC-502): since when, what the family (or the staff) chose, the
    # order it was missing from, the reminder after 30 days.
    mancante_il = models.DateField(null=True, blank=True)
    scelta_mancante = models.CharField(max_length=8, choices=SceltaMancante.choices, blank=True)
    ordine_mancante = models.ForeignKey(
        OrdineShop, null=True, blank=True, on_delete=models.SET_NULL, related_name="mancanti"
    )
    promemoria_mancante_il = models.DateField(null=True, blank=True)
    # Served from the stock (DEC-543): booked from the confirmation to the delivery, in
    # `deposito`'s stock, None = the group's. Never told to the family.
    dal_deposito = models.BooleanField(default=False)
    deposito = models.ForeignKey(
        "organizzazione.Unita", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # A unit's (or the group's) request to fill its stock: its pieces go in once delivered.
    per_deposito = models.BooleanField(default=False)
    # Split between the stock and the order: the request it comes from. The family sees one.
    divisa_da = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE, related_name="parti"
    )

    class Meta:
        verbose_name = "richiesta allo ScoutShop"
        verbose_name_plural = "richieste allo ScoutShop"
        ordering = ["-creato_il"]

    def __str__(self) -> str:
        return f"{self.nome_articolo} per {self.per_chi}"

    @property
    def per_chi(self) -> str:
        """The member's name, or the unit's (the group's) for a request of its own."""
        if self.persona_id:
            return f"{self.persona.nome} {self.persona.cognome}"
        return str(self.unita) if self.unita_id else "Gruppo"

    @property
    def totale(self):
        return self.prezzo * self.quantita


class KitShop(ModelloTracciato):
    """What a member needs, for instance a new one (DEC-498): a list, never a discount.
    A unit's kit (`unita`), a branch's (`branca`) or, with neither, the group's."""

    nome = models.CharField(max_length=120)
    descrizione = models.CharField(max_length=300, blank=True)
    unita = models.ForeignKey(
        "organizzazione.Unita", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    branca = models.CharField(max_length=4, blank=True)  # organizzazione.Branca, not COCA
    # Shown first to the families of who entered the group this year (DEC-499).
    per_chi_entra = models.BooleanField(default=False)
    creato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "kit dello ScoutShop"
        verbose_name_plural = "kit dello ScoutShop"
        ordering = ["nome", "pk"]

    def __str__(self) -> str:
        return self.nome


class VoceShop(ModelloTracciato):
    """A generic item (DEC-505): «Camicia», whose versions are the shop's items (men,
    women, junior), each with its sizes. An item is in one generic item at most."""

    nome = models.CharField(max_length=120)
    categoria = models.CharField(max_length=15, choices=CategoriaShop.choices)
    articoli = models.ManyToManyField(ArticoloShop, related_name="voci", blank=True)
    # A version of text only, bought elsewhere: «Maglione di lana blu, comprato altrove»
    # (DEC-508); choosing it puts nothing in the cart.
    alternativa = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "voce generica dello ScoutShop"
        verbose_name_plural = "voci generiche dello ScoutShop"
        ordering = ["categoria", "nome"]

    def __str__(self) -> str:
        return self.nome


class RigaKitShop(models.Model):
    """One line of a kit: an item, or a generic item whose version the family chooses
    (DEC-505). Optional = not needed from the ScoutShop: it may be bought elsewhere, as the
    blue wool jumper (DEC-498)."""

    kit = models.ForeignKey(KitShop, on_delete=models.CASCADE, related_name="righe")
    articolo = models.ForeignKey(
        ArticoloShop, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    voce = models.ForeignKey(
        VoceShop, null=True, blank=True, on_delete=models.PROTECT, related_name="righe_kit"
    )
    # Or text only, what is needed but not on the shop (DEC-508): a reminder to tick.
    testo = models.CharField(max_length=200, blank=True)
    quantita = models.PositiveSmallIntegerField(default=1)
    facoltativo = models.BooleanField(default=False)
    posizione = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "articolo di un kit"
        verbose_name_plural = "articoli dei kit"
        ordering = ["posizione", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["kit", "articolo"], name="articolo_una_volta_nel_kit"),
            models.UniqueConstraint(fields=["kit", "voce"], name="voce_una_volta_nel_kit"),
            models.CheckConstraint(
                condition=models.Q(articolo__isnull=True, voce__isnull=False, testo="")
                | models.Q(articolo__isnull=False, voce__isnull=True, testo="")
                | (models.Q(articolo__isnull=True, voce__isnull=True) & ~models.Q(testo="")),
                name="riga_kit_articolo_voce_o_testo",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.articolo or self.voce or self.testo} nel kit {self.kit}"


class ChiusuraShop(models.Model):
    """The ScoutShop closed for an update (DEC-504): one row. Closed, who manages it uses it
    as always; families and adult members see a message, their own requests, nothing new."""

    chiuso = models.BooleanField(default=False)
    # What who closed adds to the fixed message (when it reopens, why).
    nota = models.CharField(max_length=300, blank=True)
    chiuso_il = models.DateTimeField(null=True, blank=True)
    chiuso_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "chiusura dello ScoutShop"
        verbose_name_plural = "chiusure dello ScoutShop"

    def __str__(self) -> str:
        return "ScoutShop chiuso" if self.chiuso else "ScoutShop aperto"

    @classmethod
    def carica(cls) -> ChiusuraShop:
        return cls.objects.get_or_create(pk=1)[0]


class MovimentoScorta(ModelloTracciato):
    """Pieces of an item in and out of a stock, the group's or a unit's (DEC-506, DEC-543): in
    with an order for the stock, out with each delivery, moved, or counted by hand. What a
    stock holds is their sum. The reason never names a member."""

    articolo = models.ForeignKey(ArticoloShop, on_delete=models.CASCADE, related_name="scorta")
    taglia = models.CharField(max_length=60, blank=True)
    # None: the group's stock. Two linked units of a branch have one (`deposito.deposito_di`).
    unita = models.ForeignKey(
        "organizzazione.Unita", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    quantita = models.IntegerField()
    motivo = models.CharField(max_length=300)
    richiesta = models.ForeignKey(
        RichiestaShop, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    registrato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "movimento della scorta"
        verbose_name_plural = "movimenti della scorta"
        ordering = ["-creato_il"]

    def __str__(self) -> str:
        return f"{self.quantita:+d} {self.articolo}"


class SogliaScorta(ModelloTracciato):
    """Below this many pieces in that stock, the item is to buy again (DEC-506, DEC-543)."""

    articolo = models.ForeignKey(ArticoloShop, on_delete=models.CASCADE, related_name="soglie")
    taglia = models.CharField(max_length=60, blank=True)
    unita = models.ForeignKey(
        "organizzazione.Unita", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    pezzi = models.PositiveIntegerField()

    class Meta:
        verbose_name = "soglia della scorta"
        verbose_name_plural = "soglie della scorta"
        constraints = [
            models.UniqueConstraint(
                fields=["articolo", "taglia", "unita"], name="soglia_unica_per_unita"
            ),
            models.UniqueConstraint(
                fields=["articolo", "taglia"],
                condition=models.Q(unita__isnull=True),
                name="soglia_unica_del_gruppo",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.articolo} {self.taglia}: sotto {self.pezzi}"
