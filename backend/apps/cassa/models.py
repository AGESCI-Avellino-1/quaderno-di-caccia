"""Cash book by cash box (DEC-85…DEC-88).

- one bank account for the group, every movement says which unit it belongs to (the
  units' debit cards included); a cash box for each unit's cash (DEC-150);
- fee payments enter by themselves (cash in the member's unit box, transfers in the
  bank); cancelling a payment reverses its movements (DEC-152);
- a movement is never edited: a mistake is reversed (storno) with a reason, and a
  new one recorded; records made offline never conflict (DEC-96, DEC-153). The one
  exception is a movement in the wrong cash box or unit: only those change, with a
  reason kept in the audit log (DEC-462);
- an initial balance per box, then cash checks: a difference becomes an adjustment
  (DEC-154);
- a capo records an expense paid out of pocket, which becomes an outflow when the
  treasurer refunds it (DEC-86, DEC-155);
- the receipt photo is optional; outflows without it are flagged (DEC-155).
"""

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q, Sum

from apps.core.models import ModelloTracciato

from .catalogo import QUOTA_PAYPAL, TRATTENUTA_PAYPAL

ZERO = Decimal("0.00")


def _euro(**campi) -> models.DecimalField:
    return models.DecimalField(max_digits=10, decimal_places=2, **campi)


class TipoCassa(models.TextChoices):
    BANCA = "BANCA", "Conto bancario"
    CONTANTI = "CONTANTI", "Contanti"
    # The group's PayPal account (DEC-254): like the bank account, of the whole group;
    # its transfers to the bank are giroconti.
    PAYPAL = "PAYPAL", "Conto PayPal"


# Accounts of the whole group: no unit on the box, the unit is on each movement.
CASSE_DI_GRUPPO = (TipoCassa.BANCA, TipoCassa.PAYPAL)


class Cassa(ModelloTracciato):
    nome = models.CharField(max_length=120)
    tipo = models.CharField(max_length=10, choices=TipoCassa.choices)
    # Cash belongs to a unit (or to the group when empty); the bank account is shared.
    unita = models.ForeignKey(
        "organizzazione.Unita",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="casse",
    )
    saldo_iniziale = _euro(default=ZERO)
    data_saldo_iniziale = models.DateField()
    # Why the initial balance was corrected after the first movements (DEC-491); the change
    # itself, with this reason, is in the audit log.
    motivo_saldo_iniziale = models.CharField(max_length=300, blank=True)
    attiva = models.BooleanField(default=True)

    class Meta:
        verbose_name = "cassa"
        verbose_name_plural = "casse"
        ordering = ["tipo", "nome"]

    def __str__(self) -> str:
        return self.nome

    def clean(self) -> None:
        if self.tipo in CASSE_DI_GRUPPO and self.unita_id:
            raise ValidationError(
                f"Il {self.get_tipo_display().lower()} è del gruppo: le unità si indicano sui "
                "movimenti."
            )

    def saldo(self, al_giorno=None) -> Decimal:
        """Initial balance plus every movement from its date on (outflows, transfers out
        and reversals carry their sign in `effetto`)."""
        movimenti = Movimento.objects.filter(data__gte=self.data_saldo_iniziale)
        if al_giorno is not None:
            movimenti = movimenti.filter(data__lte=al_giorno)
        entrate = movimenti.filter(cassa=self).aggregate(t=Sum("effetto"))["t"] or ZERO
        giroconti = (
            movimenti.filter(cassa_destinazione=self).aggregate(t=Sum("importo"))["t"] or ZERO
        )
        return self.saldo_iniziale + entrate + giroconti


class TipoMovimento(models.TextChoices):
    ENTRATA = "ENTRATA", "Entrata"
    USCITA = "USCITA", "Uscita"
    GIROCONTO = "GIROCONTO", "Giroconto"  # DEC-88: neither income nor expense
    RETTIFICA = "RETTIFICA", "Rettifica dopo verifica di cassa"


class Movimento(ModelloTracciato):
    """One line of the cash book. Never edited: reversed by a movement with
    `storno_di` and the opposite amount."""

    cassa = models.ForeignKey(Cassa, on_delete=models.PROTECT, related_name="movimenti")
    data = models.DateField()
    tipo = models.CharField(max_length=10, choices=TipoMovimento.choices)
    # Positive for a movement, negative for its reversal and for a cash shortfall.
    importo = _euro()
    # The change on `cassa`: +importo for an income, −importo for an outflow or a
    # transfer out. Stored so balances are one SUM.
    effetto = _euro(editable=False)
    descrizione = models.CharField(max_length=300)
    # Modello D category (DEC-87), copied: the catalog may change in later years.
    voce_id = models.CharField(max_length=20, blank=True)
    voce_riga = models.CharField(max_length=6, blank=True)
    voce_nome = models.CharField(max_length=300, blank=True)
    unita = models.ForeignKey(
        "organizzazione.Unita",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="movimenti",
    )
    cassa_destinazione = models.ForeignKey(
        Cassa, null=True, blank=True, on_delete=models.PROTECT, related_name="giroconti_ricevuti"
    )
    giustificativo = models.FileField(upload_to="giustificativi/%Y/", blank=True)
    storno_di = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="storno"
    )
    motivo_storno = models.CharField(max_length=300, blank=True)
    # Why it was moved to another box or unit (DEC-462); the change itself, with this
    # reason, is in the audit log.
    motivo_spostamento = models.CharField(max_length=300, blank=True)
    # The event it belongs to: a fundraising's income and costs (DEC-90), a camp's
    # expenses and fees (DEC-91).
    evento = models.ForeignKey(
        "eventi.Evento",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="movimenti",
    )
    pagamento = models.ForeignKey(
        "quote.Pagamento",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="movimenti",
    )
    # Money of a fee given back to the family (DEC-472): a negative income.
    restituzione = models.OneToOneField(
        "quote.Restituzione",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="movimento",
    )
    # A family's credit (DEC-553): positive when the money is set aside for it, negative when it
    # pays a fee or is handed back. In the category of the fee, of no event.
    credito = models.ForeignKey(
        "quote.Credito",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="movimenti",
    )
    # Money a supplier gave back for what it did not deliver: a negative outflow in the
    # purchase's own category, so the purchase costs less (the ScoutShop, DEC-502).
    rimborso_fornitore = models.BooleanField(default=False)
    registrato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "movimento"
        verbose_name_plural = "movimenti"
        ordering = ["-data", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(cassa=models.F("cassa_destinazione")), name="giroconto_tra_casse"
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_tipo_display()} {self.importo} € — {self.descrizione}"

    def save(self, *args, **kwargs) -> None:
        segno = 1 if self.tipo in (TipoMovimento.ENTRATA, TipoMovimento.RETTIFICA) else -1
        self.effetto = segno * self.importo
        super().save(*args, **kwargs)

    def clean(self) -> None:
        errori = []
        if self.importo == 0:
            errori.append("L'importo non può essere zero.")
        storno = self.storno_di_id is not None
        if (
            self.importo is not None
            and self.importo < 0
            and not storno
            and self.restituzione_id is None
            and self.credito_id is None
            and self.tipo != TipoMovimento.RETTIFICA
            and not (self.rimborso_fornitore and self.tipo == TipoMovimento.USCITA)
            # PayPal's extra given back with the whole payment (DEC-538).
            and not (self.voce_id == QUOTA_PAYPAL and self.tipo == TipoMovimento.ENTRATA)
        ):
            errori.append("L'importo deve essere positivo.")
        if self.tipo == TipoMovimento.GIROCONTO:
            if self.cassa_destinazione_id is None:
                errori.append("Indica la cassa che riceve il giroconto.")
        elif self.cassa_destinazione_id is not None:
            errori.append("Solo un giroconto ha una cassa che lo riceve.")
        if self.tipo in (TipoMovimento.ENTRATA, TipoMovimento.USCITA) and not self.voce_id:
            errori.append("Scegli la voce del Modello D.")
        if errori:
            raise ValidationError(errori)

    @property
    def senza_giustificativo(self) -> bool:
        """An outflow without the receipt photo: allowed, flagged. PayPal's fee has none:
        its proof is the payment itself (DEC-462)."""
        return (
            self.tipo == TipoMovimento.USCITA
            and self.storno_di_id is None
            and not self.giustificativo
            and self.voce_id != TRATTENUTA_PAYPAL
        )


class VerificaCassa(ModelloTracciato):
    """The cash counted by the treasurer or the capo unità, who have the last word on
    the balance (DEC-11). A difference is recorded as an adjustment."""

    cassa = models.ForeignKey(Cassa, on_delete=models.PROTECT, related_name="verifiche")
    data = models.DateField()
    saldo_contato = _euro()
    saldo_app = _euro()
    motivo = models.CharField(max_length=300, blank=True)
    rettifica = models.OneToOneField(
        Movimento, null=True, blank=True, on_delete=models.PROTECT, related_name="verifica"
    )
    registrata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "verifica di cassa"
        verbose_name_plural = "verifiche di cassa"
        ordering = ["-data", "-pk"]

    def __str__(self) -> str:
        return f"Verifica di {self.cassa} del {self.data}"

    @property
    def differenza(self) -> Decimal:
        return self.saldo_contato - self.saldo_app


class SpesaAnticipata(ModelloTracciato):
    """An expense a capo paid out of pocket (DEC-86). It touches no cash box until it is
    refunded: then it becomes an outflow under "Rimborsi spese volontari"."""

    capo = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.PROTECT, related_name="spese_anticipate"
    )
    data = models.DateField()
    importo = _euro()
    descrizione = models.CharField(max_length=300)
    unita = models.ForeignKey(
        "organizzazione.Unita", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # The event it was for: its refund enters the event's accounts (DEC-471).
    evento = models.ForeignKey(
        "eventi.Evento", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    giustificativo = models.FileField(upload_to="giustificativi/%Y/", blank=True)
    registrata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    rimborso = models.OneToOneField(
        Movimento, null=True, blank=True, on_delete=models.PROTECT, related_name="spesa_anticipata"
    )
    respinta_il = models.DateTimeField(null=True, blank=True)
    motivo_rifiuto = models.CharField(max_length=300, blank=True)

    class Meta:
        verbose_name = "spesa anticipata"
        verbose_name_plural = "spese anticipate"
        ordering = ["-data", "-pk"]

    def __str__(self) -> str:
        return f"Spesa di {self.importo} € anticipata da {self.capo}"


class AssegnazioneConto(ModelloTracciato):
    """A part of the group's money in the bank or PayPal account given to a unit, or given
    back (DEC-463): no money moves, only whose it is. Never edited: a mistake is undone by
    one the other way."""

    conto = models.ForeignKey(Cassa, on_delete=models.PROTECT, related_name="assegnazioni")
    data = models.DateField()
    importo = _euro()
    # One unit; for two linked units with their cash united, either of them (DEC-288).
    unita = models.ForeignKey(
        "organizzazione.Unita", on_delete=models.PROTECT, related_name="assegnazioni_conto"
    )
    # True: from the group to the unit; False: from the unit back to the group.
    al_unita = models.BooleanField(default=True)
    motivo = models.CharField(max_length=300)
    registrata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "assegnazione di una parte del conto"
        verbose_name_plural = "assegnazioni di parti del conto"
        ordering = ["-data", "-pk"]

    def __str__(self) -> str:
        verso = "al" if self.al_unita else "dal"
        return f"{self.importo} € del {self.conto} {verso}l'unità {self.unita}"


class AnnoFuoriPrimaNota(ModelloTracciato):
    """The totals of a balance year kept outside the app, written once by hand (DEC-478): the
    year before the first one in the cash book, for the "previous year" column of the
    Modello D. Copied from the form of the AGESCI balance tool."""

    anno = models.PositiveSmallIntegerField(unique=True)  # end year, as AnnoAssociativo
    # {"E:A.1": "1234.56", "U:A.2": "…"}: side and line of the Modello D.
    righe = models.JSONField(default=dict)
    cassa = _euro(default=ZERO)  # at the end of the year
    depositi = _euro(default=ZERO)  # bank and PayPal, at the end of the year
    scritto_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "anno fuori dalla prima nota"
        verbose_name_plural = "anni fuori dalla prima nota"

    def __str__(self) -> str:
        return f"Modello D {self.anno - 1}/{str(self.anno)[-2:]} scritto a mano"
