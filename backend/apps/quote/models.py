"""Fees, family discount, agevolazioni, payments and receipts (DEC-80…DEC-84, DEC-92).

- only the group sets the fee types (capigruppo and group treasurer), each type says
  who owes it (all members, ragazzi, capi, given units) (DEC-145);
- the monthly unit fee is one fee per chosen month (DEC-145);
- the family discount is a fixed amount per fee type, taken off the fee of every
  member of the family when at least two members of the family are in the group
  (siblings, a parent with their children, spouses), never on the national fee
  (DEC-146);
- a payment may cover several fees of the same family, also in part (deposits), with
  one receipt per payment (DEC-148);
- camp, outing and external event fees come with the events (phase 3): set by the
  capi of the event, also in instalments (e.g. two deposits on fixed dates and the
  balance before leaving), each instalment a fee with its due date
  (DEC-141).
"""

import uuid
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from apps.core.anno import AnnoAssociativo
from apps.core.models import ModelloTracciato

ZERO = Decimal("0.00")
CENTESIMO = Decimal("0.01")

NOMI_MESI = (
    "gennaio",
    "febbraio",
    "marzo",
    "aprile",
    "maggio",
    "giugno",
    "luglio",
    "agosto",
    "settembre",
    "ottobre",
    "novembre",
    "dicembre",
)
# Months in the order of the associative year (October first).
MESI_ANNO = (10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9)


def _euro(**campi) -> models.DecimalField:
    return models.DecimalField(max_digits=8, decimal_places=2, **campi)


class CategoriaQuota(models.TextChoices):
    """DEC-80, DEC-77, DEC-163."""

    CENSIMENTO = "CENSIMENTO", "Censimento (quota nazionale)"
    GRUPPO = "GRUPPO", "Quota di gruppo"
    MENSILE = "MENSILE", "Quota mensile di unità"
    EVENTO = "EVENTO", "Quota di un evento"  # DEC-77
    # DEC-163: one fee per registration, amount and due date set by who registered the
    # member, no family discount; issued by apps.buonacaccia, never by `emetti`.
    BUONACACCIA = "BUONACACCIA", "Quota di un evento su BuonaCaccia"
    # DEC-486: one per ScoutShop request, the cost paid back, no family discount; issued by
    # apps.scoutshop, never by `emetti`; reminded as the others.
    SCOUTSHOP = "SCOUTSHOP", "Ordine ScoutShop"


class Destinatari(models.TextChoices):
    TUTTI = "TUTTI", "Tutti i soci"
    RAGAZZI = "RAGAZZI", "Solo i ragazzi/e"
    CAPI = "CAPI", "Solo i capi"
    UNITA = "UNITA", "Le unità indicate"


class TipoQuota(ModelloTracciato):
    """A fee of an associative year, set by the group."""

    nome = models.CharField(max_length=120)
    categoria = models.CharField(max_length=12, choices=CategoriaQuota.choices)
    anno = models.PositiveSmallIntegerField(help_text="Anno associativo (anno in cui finisce).")
    importo = _euro(validators=[MinValueValidator(CENTESIMO)])
    # DEC-81: off every member's fee when the family has two or more members; 0 = none.
    sconto_famiglia = _euro(default=ZERO, validators=[MinValueValidator(ZERO)])
    destinatari = models.CharField(max_length=8, choices=Destinatari.choices)
    unita = models.ManyToManyField("organizzazione.Unita", blank=True, related_name="tipi_quota")
    # One due date for the year, or (monthly fee) the months and the day of the month.
    scadenza = models.DateField(null=True, blank=True)
    mesi = models.JSONField(default=list, blank=True)
    giorno_scadenza = models.PositiveSmallIntegerField(null=True, blank=True)
    # An event's fee (DEC-77): owed by its participants, in one or more instalments
    # [{"descrizione": "Primo acconto", "importo": "50.00", "scadenza": "2026-05-01"}].
    evento = models.OneToOneField(
        "eventi.Evento", null=True, blank=True, on_delete=models.CASCADE, related_name="quota"
    )
    rate = models.JSONField(default=list, blank=True)
    # What the capi pay for the event (DEC-428): None = nothing, the usual case; otherwise less
    # than the ragazzi, once, with the last instalment, no family discount.
    importo_capi = _euro(null=True, blank=True, validators=[MinValueValidator(CENTESIMO)])
    # An event's fee not yet defined (DEC-444): shown on the event as «da confermare», never
    # issued, so nobody pays it, reports it or is reminded of it.
    provvisoria = models.BooleanField(default=False)

    class Meta:
        verbose_name = "tipo di quota"
        verbose_name_plural = "tipi di quota"
        ordering = ["-anno", "categoria", "nome"]

    def __str__(self) -> str:
        return f"{self.nome} {AnnoAssociativo(self.anno).etichetta}"

    @property
    def anno_associativo(self) -> AnnoAssociativo:
        return AnnoAssociativo(self.anno)

    def clean(self) -> None:
        errori = []
        if self.categoria == CategoriaQuota.CENSIMENTO and self.sconto_famiglia:
            errori.append("La quota nazionale non ha lo sconto per la famiglia.")
        if self.importo is not None and self.sconto_famiglia > self.importo:
            errori.append("Lo sconto per la famiglia non può superare l'importo.")
        if self.categoria == CategoriaQuota.SCOUTSHOP and self.sconto_famiglia:
            errori.append("Le quote degli ordini ScoutShop non hanno lo sconto famiglia.")
        if self.categoria == CategoriaQuota.BUONACACCIA:
            if self.evento_id is None:
                errori.append("La quota di un evento va collegata all'evento.")
            if self.sconto_famiglia:
                errori.append("Le quote degli eventi su BuonaCaccia non hanno lo sconto famiglia.")
        elif self.categoria == CategoriaQuota.EVENTO:
            errori += self._errori_rate()
            if (
                self.importo_capi is not None
                and self.importo is not None
                and self.importo_capi >= self.importo
            ):
                errori.append("La quota per i capi deve essere più bassa di quella dei ragazzi/e.")
        elif self.categoria == CategoriaQuota.MENSILE:
            if not self.mesi or any(m not in MESI_ANNO for m in self.mesi):
                errori.append("Indica i mesi della quota mensile.")
            if not self.giorno_scadenza or not 1 <= self.giorno_scadenza <= 28:
                errori.append("Indica il giorno del mese entro cui pagare (da 1 a 28).")
        else:
            if self.scadenza is None:
                errori.append("Indica la scadenza.")
            elif not self.anno_associativo.contiene(self.scadenza):
                errori.append("La scadenza deve cadere nell'anno associativo della quota.")
        if errori:
            raise ValidationError(errori)

    def _errori_rate(self) -> list[str]:
        if self.evento_id is None:
            return ["La quota di un evento va collegata all'evento."]
        if not self.rate:
            return ["Indica almeno una rata."]
        errori, scadenze = [], set()
        for rata in self.rate:
            try:
                importo = Decimal(str(rata["importo"]))
                scadenza = date.fromisoformat(str(rata["scadenza"]))
            except KeyError, ValueError, ArithmeticError:
                return ["Ogni rata ha un importo e una scadenza."]
            if importo <= 0:
                errori.append("Gli importi delle rate devono essere positivi.")
            if scadenza in scadenze:
                errori.append("Due rate non possono scadere lo stesso giorno.")
            scadenze.add(scadenza)
        if not errori and self.sconto_famiglia > Decimal(str(self.rate_ordinate()[-1]["importo"])):
            errori.append("Lo sconto per la famiglia non può superare l'ultima rata.")
        return errori

    def rate_ordinate(self) -> list[dict]:
        return sorted(self.rate, key=lambda r: str(r["scadenza"]))

    def importo_del_periodo(self, periodo: date) -> Decimal:
        if self.categoria == CategoriaQuota.EVENTO:
            for rata in self.rate:
                if date.fromisoformat(str(rata["scadenza"])) == periodo:
                    return Decimal(str(rata["importo"]))
        return self.importo

    def periodi(self) -> list[tuple[date, date]]:
        """(period, due date) pairs. A yearly fee has one period, the start of the year;
        a monthly fee one per month, in the order of the year; an event's fee one per
        instalment, the period being its due date."""
        anno = self.anno_associativo
        if self.categoria == CategoriaQuota.EVENTO:
            return [(date.fromisoformat(str(r["scadenza"])),) * 2 for r in self.rate_ordinate()]
        if self.categoria != CategoriaQuota.MENSILE:
            return [(anno.inizio, self.scadenza)]
        periodi = []
        for mese in MESI_ANNO:
            if mese in self.mesi:
                anno_solare = anno.anno_fine - 1 if mese >= 10 else anno.anno_fine
                periodi.append(
                    (date(anno_solare, mese, 1), date(anno_solare, mese, self.giorno_scadenza))
                )
        return periodi


class QuotaQuerySet(models.QuerySet):
    def valide(self):
        return self.filter(annullata_il__isnull=True)


class Quota(ModelloTracciato):
    """What one member owes for one fee type and period. Amount and discount are
    copied at issue: later changes of the type do not touch issued fees."""

    tipo = models.ForeignKey(TipoQuota, on_delete=models.PROTECT, related_name="quote")
    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.PROTECT, related_name="quote"
    )
    periodo = models.DateField()  # first day of the month, or of the year
    scadenza = models.DateField()
    importo = _euro()
    sconto = _euro(default=ZERO)
    annullata_il = models.DateTimeField(null=True, blank=True)
    annullata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    motivo_annullamento = models.CharField(max_length=300, blank=True)
    # The reminder before the due date (DEC-79), sent once.
    promemoria_il = models.DateField(null=True, blank=True)

    objects = QuotaQuerySet.as_manager()

    class Meta:
        verbose_name = "quota"
        verbose_name_plural = "quote"
        ordering = ["periodo", "tipo__nome"]
        constraints = [
            models.UniqueConstraint(fields=["tipo", "persona", "periodo"], name="quota_unica")
        ]

    def __str__(self) -> str:
        return f"{self.descrizione} — {self.persona}"

    @property
    def descrizione(self) -> str:
        if self.tipo.categoria == CategoriaQuota.MENSILE:
            return f"{self.tipo.nome}, {NOMI_MESI[self.periodo.month - 1]} {self.periodo.year}"
        if self.tipo.categoria == CategoriaQuota.EVENTO:
            rata = next(
                (
                    r
                    for r in self.tipo.rate
                    if date.fromisoformat(str(r["scadenza"])) == self.periodo
                ),
                None,
            )
            if rata and len(self.tipo.rate) > 1:
                return f"{self.tipo.nome}, {rata.get('descrizione') or 'rata'}"
            return self.tipo.nome
        return str(self.tipo)

    @property
    def agevolata(self) -> Decimal:
        agevolazione = getattr(self, "agevolazione", None)
        return agevolazione.importo if agevolazione else ZERO

    @property
    def dovuto(self) -> Decimal:
        """What the family pays: amount less discount and agevolazione (DEC-82: the part
        covered by the group's cash is not an income)."""
        return self.importo - self.sconto - self.agevolata

    @property
    def pagato(self) -> Decimal:
        """Paid by valid payments, less what was given back to the family (DEC-472)."""
        totale = self.pagamenti.filter(pagamento__annullato_il__isnull=True).aggregate(
            totale=Sum("importo")
        )["totale"]
        restituito = Restituzione.objects.filter(
            riga__quota=self, riga__pagamento__annullato_il__isnull=True
        ).aggregate(totale=Sum("importo"))["totale"]
        return (totale or ZERO) - (restituito or ZERO)

    @property
    def residuo(self) -> Decimal:
        return self.dovuto - self.pagato


class Agevolazione(ModelloTracciato):
    """The group's cash covers all or part of a fee (DEC-82). Decided by the Co.Ca.,
    recorded by a capogruppo or the group treasurer; the family sees the amount, the
    note stays with the Co.Ca."""

    quota = models.OneToOneField(Quota, on_delete=models.CASCADE, related_name="agevolazione")
    importo = _euro(validators=[MinValueValidator(CENTESIMO)])
    decisa_il = models.DateField(help_text="Data della decisione della Co.Ca.")
    nota = models.CharField(max_length=300, blank=True)
    registrata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "agevolazione"
        verbose_name_plural = "agevolazioni"

    def __str__(self) -> str:
        return f"Agevolazione di {self.importo} € su {self.quota}"

    def clean(self) -> None:
        if self.importo and self.importo > self.quota.importo - self.quota.sconto:
            raise ValidationError("L'agevolazione non può superare la quota.")


class LegameConiugale(ModelloTracciato):
    """Two spouses, both members, for the family discount when the app does not link
    them through a common child (DEC-81)."""

    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="legami_coniugali"
    )
    coniuge = models.ForeignKey("anagrafica.Persona", on_delete=models.CASCADE, related_name="+")

    class Meta:
        verbose_name = "legame coniugale"
        verbose_name_plural = "legami coniugali"
        constraints = [
            models.UniqueConstraint(fields=["persona", "coniuge"], name="coniugi_unici"),
            models.CheckConstraint(
                condition=Q(persona__lt=models.F("coniuge")), name="coniugi_in_ordine"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.persona} e {self.coniuge}"


class MetodoPagamento(models.TextChoices):
    """DEC-83: no payment inside the app, only the record of one made outside."""

    CONTANTI = "CONTANTI", "Contanti"
    BONIFICO = "BONIFICO", "Bonifico"
    PAYPAL = "PAYPAL", "PayPal"
    # Credit or debit card, POS (DEC-462): collected in the bank account, like a transfer.
    CARTA = "CARTA", "Carta"
    ALTRO = "ALTRO", "Altro"
    # A family's credit used on a fee (DEC-553): never chosen by hand, no new money.
    CREDITO = "CREDITO", "Credito"


class Pagamento(ModelloTracciato):
    """Money received from a family, spread over one or more of its fees. Never edited:
    a mistake is fixed by cancelling it (its receipt number stays, marked cancelled)."""

    data = models.DateField()
    importo = _euro(validators=[MinValueValidator(CENTESIMO)])
    metodo = models.CharField(max_length=10, choices=MetodoPagamento.choices)
    versato_da = models.CharField(max_length=160, help_text="Chi ha pagato, per la ricevuta.")
    note = models.CharField(max_length=300, blank=True)
    registrato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Receipt (DEC-84): numbered per associative year of the payment date.
    anno_ricevuta = models.PositiveSmallIntegerField()
    numero_ricevuta = models.PositiveIntegerField()
    ricevuta_inviata_il = models.DateTimeField(null=True, blank=True)
    annullato_il = models.DateTimeField(null=True, blank=True)
    annullato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    motivo_annullamento = models.CharField(max_length=300, blank=True)
    # The fee of someone not in the registry, recorded after the event (DEC-461): no lines,
    # `versato_da` is their name, the whole amount is the event's.
    evento = models.ForeignKey(
        "eventi.Evento",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="quote_esterne",
    )

    class Meta:
        verbose_name = "pagamento"
        verbose_name_plural = "pagamenti"
        ordering = ["-data", "-numero_ricevuta"]
        constraints = [
            models.UniqueConstraint(
                fields=["anno_ricevuta", "numero_ricevuta"], name="ricevuta_unica"
            )
        ]

    def __str__(self) -> str:
        return f"Ricevuta {self.numero} ({self.importo} €)"

    @property
    def numero(self) -> str:
        """e.g. 2026-27/015 (DEC-84)."""
        return f"{self.anno_ricevuta - 1}-{str(self.anno_ricevuta)[-2:]}/{self.numero_ricevuta:03d}"


class RipartizionePagamento(models.Model):
    """The part of a payment that goes to one fee."""

    pagamento = models.ForeignKey(Pagamento, on_delete=models.CASCADE, related_name="righe")
    quota = models.ForeignKey(Quota, on_delete=models.PROTECT, related_name="pagamenti")
    importo = _euro(validators=[MinValueValidator(CENTESIMO)])

    class Meta:
        verbose_name = "ripartizione del pagamento"
        verbose_name_plural = "ripartizioni dei pagamenti"
        constraints = [
            models.UniqueConstraint(fields=["pagamento", "quota"], name="ripartizione_unica")
        ]

    def __str__(self) -> str:
        return f"{self.importo} € su {self.quota}"

    @property
    def restituibile(self) -> Decimal:
        """What can still be given back of this part (DEC-472)."""
        restituito = self.restituzioni.aggregate(totale=Sum("importo"))["totale"] or ZERO
        return self.importo - restituito


class Restituzione(ModelloTracciato):
    """Money of a paid fee given back to the family, all or part (DEC-472): not a mistake
    (that is cancelling the payment) but money that really goes out, on its own day. In the
    cash book a negative amount in the income category of the fee; the fee is due again for
    the difference. Never edited."""

    riga = models.ForeignKey(
        RipartizionePagamento, on_delete=models.PROTECT, related_name="restituzioni"
    )
    data = models.DateField()
    importo = _euro(validators=[MinValueValidator(CENTESIMO)])
    motivo = models.CharField(max_length=300)
    registrata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "restituzione di una quota"
        verbose_name_plural = "restituzioni di quote"
        ordering = ["-data", "-pk"]

    def __str__(self) -> str:
        return f"{self.importo} € restituiti su {self.riga.quota}"


class CreditoQuerySet(models.QuerySet):
    def aperti(self):
        """With something still to use or to give back."""

        def somma(modello, **filtri):
            righe = modello.objects.filter(credito=OuterRef("pk"), **filtri)
            totale = righe.order_by().values("credito").annotate(t=Sum("importo")).values("t")
            return Coalesce(Subquery(totale), Value(ZERO), output_field=models.DecimalField())

        return self.annotate(
            speso=somma(UsoCredito, pagamento__annullato_il__isnull=True) + somma(RimborsoCredito)
        ).filter(importo__gt=F("speso"))


class Credito(ModelloTracciato):
    """Money of an event's fee that the group owes the family and keeps for the next fees
    (DEC-553), for who paid and can no longer take part. Born with the `Restituzione` that takes
    it off the fee; it never expires. It is the member's, and of the family."""

    restituzione = models.OneToOneField(
        Restituzione, on_delete=models.PROTECT, related_name="credito"
    )
    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.PROTECT, related_name="crediti"
    )
    importo = _euro(validators=[MinValueValidator(CENTESIMO)])
    # Where the money lies: it did not move.
    cassa = models.ForeignKey("cassa.Cassa", on_delete=models.PROTECT, related_name="crediti")
    # Who left the group with it and nobody of the family in it: told once.
    avvisato_il = models.DateField(null=True, blank=True)

    objects = CreditoQuerySet.as_manager()

    class Meta:
        verbose_name = "credito di una famiglia"
        verbose_name_plural = "crediti delle famiglie"
        ordering = ["creato_il", "pk"]

    def __str__(self) -> str:
        return f"Credito di {self.importo} € di {self.persona}"

    @property
    def residuo(self) -> Decimal:
        # A use whose payment was archived with its fee still counts.
        usato = self.usi.filter(pagamento__annullato_il__isnull=True).aggregate(t=Sum("importo"))
        reso = self.rimborsi.aggregate(t=Sum("importo"))
        return self.importo - (usato["t"] or ZERO) - (reso["t"] or ZERO)


class UsoCredito(ModelloTracciato):
    """A part of a credit that paid some fees: its payment has the way CREDITO and its own
    receipt. Cancelling the payment gives the credit back."""

    credito = models.ForeignKey(Credito, on_delete=models.CASCADE, related_name="usi")
    importo = _euro(validators=[MinValueValidator(CENTESIMO)])
    pagamento = models.OneToOneField(
        Pagamento, null=True, blank=True, on_delete=models.SET_NULL, related_name="uso_credito"
    )

    class Meta:
        verbose_name = "uso di un credito"
        verbose_name_plural = "usi dei crediti"
        ordering = ["pk"]

    def __str__(self) -> str:
        return f"{self.importo} € usati"


class RimborsoCredito(ModelloTracciato):
    """A credit, or a part of it, handed back in money after all."""

    credito = models.ForeignKey(Credito, on_delete=models.CASCADE, related_name="rimborsi")
    importo = _euro(validators=[MinValueValidator(CENTESIMO)])
    data = models.DateField()
    motivo = models.CharField(max_length=300)
    registrato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "rimborso di un credito"
        verbose_name_plural = "rimborsi dei crediti"
        ordering = ["data", "pk"]

    def __str__(self) -> str:
        return f"{self.importo} € rimborsati"


class ContatoreRicevute(models.Model):
    """Last receipt number of an associative year."""

    anno = models.PositiveSmallIntegerField(unique=True)
    ultimo = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "contatore delle ricevute"
        verbose_name_plural = "contatori delle ricevute"

    def __str__(self) -> str:
        return f"Ricevute {AnnoAssociativo(self.anno).etichetta}: {self.ultimo}"


# --- Payments the family reports (DEC-255) -------------------------------------------------


class StatoSegnalazione(models.TextChoices):
    IN_VERIFICA = "IN_VERIFICA", "In verifica"
    CONFERMATA = "CONFERMATA", "Confermata"
    RIFIUTATA = "RIFIUTATA", "Non confermata"
    ANNULLATA = "ANNULLATA", "Annullata"


# The ways a family pays by itself, and reports.
METODI_SEGNALABILI = (MetodoPagamento.PAYPAL, MetodoPagamento.BONIFICO)


class SegnalazionePagamento(ModelloTracciato):
    """A payment the family made outside the app (PayPal, bank transfer) and reports: the
    fees stay "in verifica" until a capo confirms it, and only then the payment exists,
    with its receipt and its place in the cash book."""

    metodo = models.CharField(max_length=10, choices=MetodoPagamento.choices)
    quote = models.ManyToManyField(Quota, related_name="segnalazioni")
    # What was left to pay on those fees when reported, and PayPal's extra (DEC-253).
    importo = _euro()
    maggiorazione = _euro(default=Decimal("0.00"))
    data = models.DateField()
    segnalata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    # The family's proof (PDF, JPEG, PNG), under a random name, served by the API only and
    # deleted at the check (DEC-255, as DEC-200).
    ricevuta = models.FileField(upload_to="segnalazioni/", blank=True)
    ricevuta_tipo = models.CharField(max_length=40, blank=True)
    stato = models.CharField(
        max_length=12, choices=StatoSegnalazione.choices, default=StatoSegnalazione.IN_VERIFICA
    )
    verificata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    verificata_il = models.DateTimeField(null=True, blank=True)
    motivo_rifiuto = models.CharField(max_length=300, blank=True)
    # The payment its confirmation recorded or, when a capo had already recorded it by hand,
    # the receipts it was linked to (DEC-464).
    pagamenti = models.ManyToManyField(Pagamento, blank=True, related_name="segnalazioni")

    class Meta:
        verbose_name = "pagamento segnalato"
        verbose_name_plural = "pagamenti segnalati"
        ordering = ["creato_il"]

    def __str__(self) -> str:
        return f"{self.get_metodo_display()} {self.importo} € ({self.get_stato_display()})"


# --- PayPal inside the app, for the group that links its Business account (DEC-533) --------


class AmbientePayPal(models.TextChoices):
    # PayPal's sandbox: invented money, only where QDC_PAYPAL_PROVA allows it (never on the
    # group's real server: its receipts and cash book would fill with invented payments).
    PROVA = "PROVA", "Di prova"
    REALE = "REALE", "Reale"


class CollegamentoPayPal(ModelloTracciato):
    """The group's PayPal account, one row while it is linked. Apart from `Gruppo`, whose
    changes go to the audit log with their values: the secret stays out of it."""

    ambiente = models.CharField(max_length=5, choices=AmbientePayPal.choices)
    client_id = models.CharField(max_length=200)
    # Encrypted (`impostazioni.segreti`), written once and never read again by anyone.
    segreto = models.TextField()
    # PayPal's id of the automatic notifications; empty where PayPal cannot reach the app.
    avviso_id = models.CharField(max_length=60, blank=True)
    collegato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "collegamento con PayPal"
        verbose_name_plural = "collegamento con PayPal"

    def __str__(self) -> str:
        return f"PayPal ({self.get_ambiente_display()})"


class StatoOrdine(models.TextChoices):
    CREATO = "CREATO", "Da pagare"
    # The money was asked for and PayPal has not answered yet: it may have been taken.
    IN_CORSO = "IN_CORSO", "In corso"
    SOSPESO = "SOSPESO", "In sospeso"
    COMPLETATO = "COMPLETATO", "Pagato"
    RIFIUTATO = "RIFIUTATO", "Rifiutato"
    ANNULLATO = "ANNULLATO", "Annullato"
    # The money arrived but its fees could not take it (already paid, cancelled): the
    # treasurer and the capigruppo decide.
    DA_SISTEMARE = "DA_SISTEMARE", "Da sistemare"
    SISTEMATO = "SISTEMATO", "Sistemato"


# The fees wait for PayPal: "in verifica", not to be paid again.
ORDINI_IN_ATTESA = (StatoOrdine.IN_CORSO, StatoOrdine.SOSPESO)


def _riferimento() -> str:
    return str(uuid.uuid4())


class OrdinePayPal(ModelloTracciato):
    """A payment of a family through PayPal, from the button to the receipt. PayPal knows it
    by `riferimento`, which says nothing of who pays; no name nor email of theirs is kept."""

    riferimento = models.CharField(max_length=36, unique=True, default=_riferimento)
    ambiente = models.CharField(max_length=5, choices=AmbientePayPal.choices)
    # The account it was paid to: only that one can answer about it or refund it.
    client_id = models.CharField(max_length=200)
    utente = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    importo = _euro()  # of the fees
    quota_paypal = _euro()  # what the family adds for PayPal's fee
    ordine_id = models.CharField(max_length=60, blank=True, db_index=True)
    # Where the family pays: to go back there when PayPal refuses the card.
    pagina = models.URLField(max_length=500, blank=True)
    cattura_id = models.CharField(max_length=60, blank=True, db_index=True)
    stato = models.CharField(
        max_length=12, choices=StatoOrdine.choices, default=StatoOrdine.CREATO, db_index=True
    )
    # Cards PayPal refused so far: each new try is a new request to it.
    tentativi = models.PositiveSmallIntegerField(default=0)
    problema = models.CharField(max_length=300, blank=True)
    pagamento = models.OneToOneField(
        Pagamento, null=True, blank=True, on_delete=models.SET_NULL, related_name="ordine_paypal"
    )

    class Meta:
        verbose_name = "pagamento con PayPal"
        verbose_name_plural = "pagamenti con PayPal"
        ordering = ["-creato_il"]

    def __str__(self) -> str:
        return f"PayPal {self.totale} € ({self.get_stato_display()})"

    @property
    def totale(self) -> Decimal:
        return self.importo + self.quota_paypal


class RigaOrdinePayPal(models.Model):
    """What was left to pay on a fee when the family went to PayPal."""

    ordine = models.ForeignKey(OrdinePayPal, on_delete=models.CASCADE, related_name="righe")
    quota = models.ForeignKey(Quota, on_delete=models.CASCADE, related_name="ordini_paypal")
    importo = _euro()

    class Meta:
        verbose_name = "quota pagata con PayPal"
        verbose_name_plural = "quote pagate con PayPal"
        constraints = [
            models.UniqueConstraint(fields=["ordine", "quota"], name="ordine_paypal_quota_unica")
        ]

    def __str__(self) -> str:
        return f"{self.importo} € su {self.quota}"


class StatoRimborso(models.TextChoices):
    IN_CORSO = "IN_CORSO", "In corso"  # asked for, no answer yet
    SOSPESO = "SOSPESO", "In sospeso"
    COMPLETATO = "COMPLETATO", "Restituito"
    FALLITO = "FALLITO", "Non riuscito"


RIMBORSI_IN_ATTESA = (StatoRimborso.IN_CORSO, StatoRimborso.SOSPESO)


class RimborsoPayPal(ModelloTracciato):
    """Money of a fee given back on PayPal (DEC-472, DEC-533), saved before PayPal is asked:
    were its answer lost, the same request is sent again and not made twice. The
    `Restituzione` is born when PayPal confirms."""

    riferimento = models.CharField(max_length=36, unique=True, default=_riferimento)
    ordine = models.ForeignKey(OrdinePayPal, on_delete=models.CASCADE, related_name="rimborsi")
    # None: the whole payment, which was never recorded on a fee.
    riga = models.ForeignKey(
        RipartizionePagamento,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="rimborsi_paypal",
    )
    importo = _euro(validators=[MinValueValidator(CENTESIMO)])
    motivo = models.CharField(max_length=300)
    utente = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    rimborso_id = models.CharField(max_length=60, blank=True, db_index=True)
    stato = models.CharField(
        max_length=10, choices=StatoRimborso.choices, default=StatoRimborso.IN_CORSO
    )
    restituzione = models.OneToOneField(
        Restituzione, null=True, blank=True, on_delete=models.SET_NULL, related_name="su_paypal"
    )
    # The part of its fee PayPal gave back, in the cash book.
    trattenuta_resa = models.OneToOneField(
        "cassa.Movimento", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "restituzione su PayPal"
        verbose_name_plural = "restituzioni su PayPal"
        ordering = ["-creato_il"]

    def __str__(self) -> str:
        return f"PayPal, {self.importo} € restituiti ({self.get_stato_display()})"


class EventoPayPal(models.Model):
    """A notification already dealt with: PayPal sends the same one again when in doubt."""

    evento_id = models.CharField(max_length=100, unique=True)
    tipo = models.CharField(max_length=80)
    ricevuto_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "avviso di PayPal"
        verbose_name_plural = "avvisi di PayPal"

    def __str__(self) -> str:
        return self.tipo
