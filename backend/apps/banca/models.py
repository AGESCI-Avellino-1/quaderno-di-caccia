"""The bank statement (DEC-93, DEC-221…DEC-224).

The capigruppo and the group treasurer load the movements exported from the bank; each
line of the bank becomes, once confirmed, one or more movements of the cash book on the
bank account: linked to a movement already recorded by hand, a fee payment (with its
receipt), a new income or outflow, or a transfer to a unit's cash. Nothing enters the
cash book without a confirmation. The unit of a card is recognised by the last digits
of the card written in the bank's text.

The bank's text of a line holds personal data (who paid, the reason): it is kept for
matching, never logged, and stays out of the audit log. It is an accounting record of
the group: archiving or erasing a person leaves it (DEC-226).
"""

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

from apps.cassa.models import Cassa, Movimento
from apps.core.models import ModelloTracciato
from apps.organizzazione.models import Unita


def _euro(**campi):
    return models.DecimalField(max_digits=10, decimal_places=2, **campi)


class CartaUnita(ModelloTracciato):
    """The debit card of a unit on the group's account (DEC-85, DEC-224)."""

    unita = models.ForeignKey(Unita, on_delete=models.CASCADE, related_name="carte")
    ultime_cifre = models.CharField(
        max_length=4,
        unique=True,
        validators=[RegexValidator(r"^\d{4}$", "Le ultime quattro cifre della carta.")],
    )

    class Meta:
        verbose_name = "carta di unità"
        verbose_name_plural = "carte di unità"
        ordering = ["unita__tipo", "unita__nome"]

    def __str__(self) -> str:
        return f"Carta {self.ultime_cifre} ({self.unita})"


class EstrattoConto(ModelloTracciato):
    """One file loaded: its balances check that nothing is missing."""

    cassa = models.ForeignKey(Cassa, on_delete=models.PROTECT, related_name="estratti")
    data_iniziale = models.DateField(null=True, blank=True)
    saldo_iniziale = _euro()
    data_finale = models.DateField(null=True, blank=True)
    saldo_finale = _euro()
    righe_nuove = models.PositiveIntegerField(default=0)
    righe_gia_presenti = models.PositiveIntegerField(default=0)
    caricato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "estratto conto"
        verbose_name_plural = "estratti conto"
        ordering = ["-creato_il"]

    def __str__(self) -> str:
        return f"Estratto conto del {self.creato_il:%d/%m/%Y}"


class RigaBanca(ModelloTracciato):
    estratto = models.ForeignKey(EstrattoConto, on_delete=models.PROTECT, related_name="righe")
    cassa = models.ForeignKey(Cassa, on_delete=models.PROTECT, related_name="righe_banca")
    data = models.DateField()  # data contabile
    data_valuta = models.DateField(null=True, blank=True)
    # The bank's type of operation ("ACCREDITO BEU CON CONTABILE", "PAGAMENTO POS"…).
    operazione = models.CharField(max_length=200)
    # The bank's long text: personal data, see the module docstring.
    dettaglio = models.TextField(blank=True)
    # Positive for money in, negative for money out: what the line changes on the account.
    importo = _euro()
    # The fee kept before the money reached the account (negative or zero): PayPal's on a
    # payment received, Nexi's on a POS payout (DEC-494, DEC-495). The money moved was
    # `lordo`; confirming records the fee as an outflow of its own.
    commissione = _euro(default=0)
    # The treasurer changed which POS payments make this payout (DEC-495): the app no
    # longer matches it by itself.
    pos_a_mano_il = models.DateTimeField(null=True, blank=True)
    # Date, amount and long text (which carries the bank's code of the operation):
    # a line loaded twice is recognised.
    impronta = models.CharField(max_length=64, unique=True)
    movimenti = models.ManyToManyField(Movimento, blank=True, related_name="righe_banca")
    confermata_il = models.DateTimeField(null=True, blank=True)
    confermata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "riga dell'estratto conto"
        verbose_name_plural = "righe dell'estratto conto"
        ordering = ["-data", "-pk"]

    def __str__(self) -> str:
        return f"{self.data:%d/%m/%Y} {self.operazione} {self.importo}"

    @property
    def lordo(self):
        return self.importo - self.commissione


class TransazionePOS(ModelloTracciato):
    """One card payment taken by the group's POS, from Nexi's list (DEC-495). Nexi pays
    several of them into the bank account at once, without its fee: `riga` is that
    payout's line in the statement, proposed by the app and changeable by the treasurer
    until the line is confirmed. No card number is kept."""

    cassa = models.ForeignKey(Cassa, on_delete=models.PROTECT, related_name="transazioni_pos")
    data = models.DateField()
    # When Nexi accounted it: the payout comes on or after this day.
    data_contabile = models.DateField()
    importo = _euro()
    commissione = _euro()
    netto = _euro()
    circuito = models.CharField(max_length=60, blank=True)
    impronta = models.CharField(max_length=64, unique=True)
    riga = models.ForeignKey(
        RigaBanca, null=True, blank=True, on_delete=models.SET_NULL, related_name="transazioni_pos"
    )

    class Meta:
        verbose_name = "pagamento con il POS"
        verbose_name_plural = "pagamenti con il POS"
        ordering = ["data", "pk"]

    def __str__(self) -> str:
        return f"POS {self.data:%d/%m/%Y} {self.importo}"


class FormatoData(models.TextChoices):
    GG_MM_AAAA = "%d/%m/%Y", "gg/mm/aaaa"
    GG_MM_AA = "%d/%m/%y", "gg/mm/aa"
    GG_PUNTO = "%d.%m.%Y", "gg.mm.aaaa"
    GG_TRATTINO = "%d-%m-%Y", "gg-mm-aaaa"
    ISO = "%Y-%m-%d", "aaaa-mm-gg"
    MM_GG_AAAA = "%m/%d/%Y", "mm/gg/aaaa"


class FormatoEstratto(ModelloTracciato):
    """How to read the statement of a bank the app does not know (DEC-503): one per bank
    account, used for a file that is none of the ready formats. Columns are found by their
    header's text, so their order may change."""

    cassa = models.OneToOneField(Cassa, on_delete=models.CASCADE, related_name="formato_estratto")
    # 1 = the first line of the file.
    riga_intestazione = models.PositiveSmallIntegerField(default=1)
    colonna_data = models.CharField(max_length=100)
    colonna_descrizione = models.CharField(max_length=100)
    colonna_dettaglio = models.CharField(max_length=100, blank=True)
    # Either one signed amount, or money in and money out in two columns.
    colonna_importo = models.CharField(max_length=100, blank=True)
    colonna_accrediti = models.CharField(max_length=100, blank=True)
    colonna_addebiti = models.CharField(max_length=100, blank=True)
    colonna_data_valuta = models.CharField(max_length=100, blank=True)
    # The balance after each line: the balances are checked as for the ready formats.
    colonna_saldo = models.CharField(max_length=100, blank=True)
    formato_data = models.CharField(
        max_length=10, choices=FormatoData.choices, default=FormatoData.GG_MM_AAAA
    )
    separatore_decimali = models.CharField(
        max_length=1, choices=[(",", "virgola"), (".", "punto")], default=","
    )
    configurato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "formato dell'estratto conto"
        verbose_name_plural = "formati dell'estratto conto"

    def __str__(self) -> str:
        return f"Formato dell'estratto di {self.cassa}"


class VoceImparata(ModelloTracciato):
    """What the treasurer chose for a line of the bank, proposed again for the lines with
    the same text (DEC-513): never recorded by itself. The text is not kept, only a
    fingerprint of it without dates, amounts and numbers (`servizi.impronta_testo`)."""

    class Azione(models.TextChoices):
        MOVIMENTO = "movimento", "Entrata o uscita"
        GIROCONTO = "giroconto", "Giroconto"

    cassa = models.ForeignKey(Cassa, on_delete=models.CASCADE, related_name="voci_imparate")
    impronta = models.CharField(max_length=64)
    azione = models.CharField(max_length=10, choices=Azione.choices)
    voce_id = models.CharField(max_length=40, blank=True)
    unita = models.ForeignKey(Unita, null=True, blank=True, on_delete=models.SET_NULL)
    # The other box of a transfer: where the money goes, or where it comes from.
    altra_cassa = models.ForeignKey(
        Cassa, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    descrizione = models.CharField(max_length=300, blank=True)
    volte = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = "voce imparata dall'estratto conto"
        verbose_name_plural = "voci imparate dall'estratto conto"
        constraints = [
            models.UniqueConstraint(fields=["cassa", "impronta"], name="voce_imparata_unica")
        ]

    def __str__(self) -> str:
        return f"Voce imparata su {self.cassa}"
