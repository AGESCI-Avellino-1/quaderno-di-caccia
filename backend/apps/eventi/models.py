"""Events, recurring meetings, participants and attendance (DEC-75, DEC-78).

- participants are by default all the members of the units involved (the whole group
  for a group event) (DEC-137);
- the family (or the adult member) says the member will not take part; the staff (the
  Co.Ca. for group events) may not invite a member, with a reason the family sees
  (DEC-137);
- attendance is present, absent or excused, marked by capi only, also offline, at
  recurring meetings and at every other event (for a camp, once for the event)
  (DEC-138);
- BuonaCaccia events are external events with single participants, recorded by the
  staff (minors) or the adult themself (DEC-144, DEC-158…DEC-164, `apps.buonacaccia`);
- patrol meetings are patrol events: the CSQ, a member they delegate (to create them
  only) or the reparto staff create them, and the CSQ marks their attendance; the staff
  also creates the patrol's mission (with notes for the parents the ragazzi do not
  see) and other activities of one patrol (DEC-139);
- the staff creates events for the Consiglio Capi (CSQ), the Con.Ca.Vi. (CSQ and
  VCSQ) and the Alta Squadriglia (chosen by the staff each year), of one or more
  reparti of the group (DEC-140);
- meetings are not events for who uses the app (DEC-310): their own page, never a fee.
  Each one is still an `Evento` of type RIUNIONE, so attendance, the calendar and the
  offline copy are the same; a series (`RiunioneRicorrente`) has its kind, its place and
  whether the uniform is worn, which a single meeting may change.
"""

from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import ModelloTracciato
from apps.organizzazione.models import Branca


class Livello(models.TextChoices):
    """DEC-75."""

    GRUPPO = "GRUPPO", "Gruppo"
    BRANCA = "BRANCA", "Branca"
    UNITA = "UNITA", "Unità"
    SQUADRIGLIA = "SQUADRIGLIA", "Squadriglia"
    # Organised outside the group, on BuonaCaccia (DEC-158): single participants.
    ESTERNO = "ESTERNO", "Evento su BuonaCaccia"


class TipoEvento(models.TextChoices):
    RIUNIONE = "RIUNIONE", "Riunione"
    USCITA = "USCITA", "Uscita"
    CAMPO = "CAMPO", "Campo"
    AUTOFINANZIAMENTO = "AUTOFINANZIAMENTO", "Autofinanziamento"  # DEC-90
    MISSIONE = "MISSIONE", "Missione di squadriglia"
    ALTRO = "ALTRO", "Altro evento"


class Cerchia(models.TextChoices):
    """Who of the reparti involved is invited."""

    TUTTI = "TUTTI", "Tutti"
    CONSIGLIO_CAPI = "CONCA", "Consiglio Capi"
    CONSIGLIO_CAPI_VICE = "CONCAVI", "Consiglio Capi e Vice"
    ALTA_SQUADRIGLIA = "ALTA_SQ", "Alta Squadriglia"
    # Of a branco or cerchio (DEC-310): its Consiglio degli Anziani.
    CONSIGLIO_ANZIANI = "CDA", "Consiglio degli Anziani"
    # The parents of the unit's members, or of the whole group (DEC-325).
    GENITORI = "GENITORI", "Riunione dei genitori"
    # The members of age and the parents of the minors, for the whole group (DEC-326).
    SOCI = "SOCI", "Assemblea dei soci"
    # The staff of one unit, or the staffs of units chosen freely (DEC-401).
    STAFF = "STAFF", "Riunione di staff"
    # People chosen one by one, of no unit (DEC-430).
    SCELTI = "SCELTI", "Partecipanti selezionati"
    # Every member of the group, ragazzi/e and capi, created by any capo (DEC-522).
    GRUPPO = "GRUPPO", "Riunione di gruppo"


# Convened one at a time with an email and documents; nobody says whether they come (DEC-327).
CERCHIE_CONVOCATE = {Cerchia.GENITORI, Cerchia.SOCI}


class Modalita(models.TextChoices):
    """Where a meeting is held (DEC-402): online it has the link and no place, mixed both."""

    PRESENZA = "PRESENZA", "In presenza"
    ONLINE = "ONLINE", "Online"
    MISTA = "MISTA", "Mista"


# Who of a reparto is invited, and who of a branco or cerchio.
CERCHIE_DI_REPARTO = {
    Cerchia.CONSIGLIO_CAPI,
    Cerchia.CONSIGLIO_CAPI_VICE,
    Cerchia.ALTA_SQUADRIGLIA,
}


class Localita(ModelloTracciato):
    """A place of the group for meetings and events (DEC-310): the seats, a base. The
    capigruppo keep the list; who creates a meeting may add a new one."""

    # How the list calls it: "Sede".
    nome = models.CharField(max_length=120)
    # Its own name, whatever the address (DEC-367): what who is invited reads, when there is one.
    denominazione = models.CharField(max_length=200, blank=True)
    indirizzo = models.CharField(max_length=250, blank=True)
    # Apart from the address: the search service often has only the street (DEC-366).
    civico = models.CharField(max_length=20, blank=True)
    mappa = models.URLField(blank=True)
    attiva = models.BooleanField(default=True)
    creata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "località"
        verbose_name_plural = "località"
        ordering = ["nome"]

    def __str__(self) -> str:
        return self.nome

    @property
    def nome_visibile(self) -> str:
        return self.denominazione or self.nome

    @property
    def indirizzo_completo(self) -> str:
        """The number right after the street: "Via Roma 1, 83100 Avellino"."""
        if not self.civico or not self.indirizzo:
            return self.indirizzo
        via, virgola, resto = self.indirizzo.partition(",")
        return f"{via.rstrip()} {self.civico}{virgola}{resto}"


def _errori_modalita(modalita: str, link: str) -> list[str]:
    if modalita != Modalita.PRESENZA and not link:
        return ["Scrivi il link della riunione online."]
    if link and not link.lower().startswith("https://"):
        return ["Il link della riunione deve iniziare con https://."]
    return []


class RiunioneRicorrente(ModelloTracciato):
    """e.g. every Saturday 16–18 from October to June (DEC-78): the app creates one
    event per date, each with its own attendance; a single date can be cancelled."""

    # None: people chosen one by one (DEC-430).
    unita = models.ForeignKey(
        "organizzazione.Unita",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="riunioni_ricorrenti",
    )
    giorno_settimana = models.PositiveSmallIntegerField(help_text="0 = lunedì, 6 = domenica.")
    ora_inizio = models.TimeField()
    ora_fine = models.TimeField()
    luogo = models.CharField(max_length=200, blank=True)
    dal = models.DateField()
    al = models.DateField()
    creata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # DEC-310: the kind of meeting (the unit's, a patrol's, a council of the unit and the
    # unit linked to it), its place and the uniform.
    titolo = models.CharField(max_length=160, blank=True)
    cerchia = models.CharField(max_length=8, choices=Cerchia.choices, default=Cerchia.TUTTI)
    unita_insieme = models.ManyToManyField(
        "organizzazione.Unita", blank=True, related_name="riunioni_insieme"
    )
    squadriglia = models.ForeignKey(
        "organizzazione.Squadriglia",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="riunioni_ricorrenti",
    )
    localita = models.ForeignKey(
        Localita, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    uniforme = models.BooleanField(default=True)
    # An Alta Squadriglia's: its antechamber invited too (DEC-439), copied to each meeting.
    anticamera = models.BooleanField(default=False)
    # DEC-402: online or mixed with the platform's link; a meeting may change both.
    modalita = models.CharField(max_length=8, choices=Modalita.choices, default=Modalita.PRESENZA)
    link = models.URLField(max_length=500, blank=True)

    class Meta:
        verbose_name = "riunione ricorrente"
        verbose_name_plural = "riunioni ricorrenti"

    def __str__(self) -> str:
        return f"Riunioni di {self.unita}" if self.unita_id else self.titolo

    def clean(self) -> None:
        errori = []
        if self.cerchia == Cerchia.SCELTI:
            if not self.titolo:
                errori.append("Scrivi il titolo della riunione.")
        elif self.cerchia == Cerchia.GRUPPO:
            if self.unita_id:
                errori.append("Una riunione di gruppo non è di un'unità.")
        elif not self.unita_id:
            errori.append("Scegli l'unità.")
        if not 0 <= self.giorno_settimana <= 6:
            errori.append("Scegli il giorno della settimana.")
        if self.ora_fine and self.ora_inizio and self.ora_fine <= self.ora_inizio:
            errori.append("L'ora di fine deve seguire quella di inizio.")
        if self.al and self.dal and self.al < self.dal:
            errori.append("La data di fine deve seguire quella di inizio.")
        elif self.al and self.dal and (self.al - self.dal).days > 366:
            errori.append("Le riunioni ricorrenti coprono al massimo un anno.")
        errori += _errori_modalita(self.modalita, self.link)
        if errori:
            raise ValidationError(errori)


class Evento(ModelloTracciato):
    titolo = models.CharField(max_length=160)
    tipo = models.CharField(max_length=20, choices=TipoEvento.choices)
    livello = models.CharField(max_length=12, choices=Livello.choices)
    # Who is involved, by level: the branch, the units (one or more), the patrol.
    branca = models.CharField(max_length=4, choices=Branca.choices, blank=True)
    unita = models.ManyToManyField("organizzazione.Unita", blank=True, related_name="eventi")
    squadriglia = models.ForeignKey(
        "organizzazione.Squadriglia",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="eventi",
    )
    inizio = models.DateTimeField()
    fine = models.DateTimeField()
    # Only the day is known, for an event on BuonaCaccia (DEC-391): `inizio` at 00:00 and
    # `fine` at 23:59 local time, so it stays under way for all of its last day.
    senza_ora_inizio = models.BooleanField(default=False)
    senza_ora_fine = models.BooleanField(default=False)
    luogo = models.CharField(max_length=200, blank=True)
    descrizione = models.TextField(blank=True)
    # Notes the parents and the capi read, the ragazzi do not (a patrol's mission).
    note_genitori = models.TextField(blank=True)
    cerchia = models.CharField(max_length=8, choices=Cerchia.choices, default=Cerchia.TUTTI)
    # Camp budget (DEC-91): two of the three are set, the third follows from the number
    # of participants: totale = quota × participants + quota_staff × staff + contributo.
    # The staff (all the staff of the units involved) has its own contribution per head,
    # also zero, counted in the budget only (DEC-156).
    budget_quota = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    budget_contributo = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    budget_totale = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    budget_quota_staff = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    riunione = models.ForeignKey(
        RiunioneRicorrente, null=True, blank=True, on_delete=models.CASCADE, related_name="eventi"
    )
    localita = models.ForeignKey(
        Localita, null=True, blank=True, on_delete=models.SET_NULL, related_name="eventi"
    )
    # A meeting (DEC-310): with the uniform or not (None: as its series) and what the
    # staff writes about it, as cleaned HTML.
    uniforme = models.BooleanField(null=True, blank=True)
    informazioni = models.TextField(blank=True)
    # An Alta Squadriglia's: who is in its antechamber is invited too, chosen by the staff
    # each time (DEC-439).
    anticamera = models.BooleanField(default=False)
    # DEC-402: in person, online or mixed, with the link; copied from the series.
    modalita = models.CharField(max_length=8, choices=Modalita.choices, default=Modalita.PRESENZA)
    link = models.URLField(max_length=500, blank=True)
    # The agenda of a Co.Ca. or parents' meeting, as cleaned HTML (DEC-362): read through its
    # own endpoint, out of the audit log and of the offline copy (DEC-365).
    ordine_del_giorno = models.TextField(blank=True)
    # In the audit log in its place: who changed it and when, never the text.
    ordine_del_giorno_cambiato_il = models.DateTimeField(null=True, blank=True)
    annullato_il = models.DateTimeField(null=True, blank=True)
    motivo_annullamento = models.CharField(max_length=300, blank=True)
    # When the convocation went out, with its attachments (DEC-327).
    convocata_il = models.DateTimeField(null=True, blank=True)
    # At the assembly attendance is marked by the capigruppo or who they choose (DEC-326).
    presenze_da = models.ForeignKey(
        "anagrafica.Persona", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    creato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # An event of people chosen (DEC-531): the unit whose cash its fees and expenses go to,
    # chosen when it is created; None is the group's.
    unita_cassa = models.ForeignKey(
        "organizzazione.Unita", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        verbose_name = "evento"
        verbose_name_plural = "eventi"
        ordering = ["inizio"]

    def __str__(self) -> str:
        return f"{self.titolo} ({self.inizio:%d/%m/%Y})"

    def dove(self) -> str:
        """The place and the link, for an email: "a Sede", "online: https://…" (DEC-402)."""
        online = f"online: {self.link}" if self.modalita != Modalita.PRESENZA else ""
        if self.modalita == Modalita.ONLINE:
            return online
        luogo = f"a {self.luogo}" if self.luogo else ""
        return " e ".join(p for p in (luogo, online) if p)

    @property
    def di_scelti(self) -> bool:
        """An event, not a meeting, of people chosen one by one (DEC-531)."""
        return self.cerchia == Cerchia.SCELTI and self.tipo != TipoEvento.RIUNIONE

    def con_uniforme(self) -> bool | None:
        """A meeting's uniform: its own choice, or its series' (DEC-310)."""
        if self.tipo != TipoEvento.RIUNIONE:
            return None
        if self.uniforme is not None:
            return self.uniforme
        return self.riunione.uniforme if self.riunione_id else None

    def clean(self) -> None:
        errori = []
        if self.fine and self.inizio and self.fine < self.inizio:
            errori.append("La fine deve seguire l'inizio.")
        if self.livello == Livello.BRANCA and not self.branca:
            errori.append("Scegli la branca.")
        if self.livello == Livello.SQUADRIGLIA and not self.squadriglia_id:
            errori.append("Scegli la squadriglia.")
        if self.tipo == TipoEvento.MISSIONE and self.livello != Livello.SQUADRIGLIA:
            errori.append("La missione è di una squadriglia.")
        if self.tipo == TipoEvento.RIUNIONE and self.livello == Livello.ESTERNO:
            errori.append("Un evento su BuonaCaccia non è una riunione.")
        errori += _errori_modalita(self.modalita, self.link)
        if self.modalita != Modalita.PRESENZA and self.tipo != TipoEvento.RIUNIONE:
            errori.append("Solo una riunione può essere online.")
        if self.cerchia == Cerchia.GENITORI:
            if self.livello not in (Livello.UNITA, Livello.GRUPPO):
                errori.append("Una riunione dei genitori è di una o più unità o del gruppo.")
        elif self.cerchia == Cerchia.SOCI:
            if self.livello != Livello.GRUPPO:
                errori.append("L'assemblea dei soci è di tutto il gruppo.")
        elif self.cerchia == Cerchia.STAFF:
            if self.livello != Livello.UNITA:
                errori.append("Una riunione di staff è di una o più unità.")
        elif self.cerchia == Cerchia.SCELTI:
            # A meeting (DEC-430) or an event (DEC-531), never a patrol's mission.
            if self.tipo == TipoEvento.MISSIONE:
                errori.append("La missione di squadriglia non ha partecipanti selezionati.")
            elif self.livello != Livello.UNITA:
                errori.append("Con partecipanti selezionati non si sceglie il livello.")
        elif self.cerchia == Cerchia.GRUPPO:
            if self.tipo != TipoEvento.RIUNIONE or self.livello != Livello.GRUPPO:
                errori.append("Una riunione di gruppo è una riunione di tutto il gruppo.")
        elif self.cerchia != Cerchia.TUTTI and self.livello != Livello.UNITA:
            errori.append(
                "Consiglio Capi, Con.Ca.Vi., Alta Squadriglia e Consiglio degli Anziani "
                "sono riunioni di un'unità."
            )
        if errori:
            raise ValidationError(errori)


class StatoPartecipazione(models.TextChoices):
    INVITATO = "INVITATO", "Invitato"
    NON_PARTECIPA = "NON_PARTECIPA", "Non partecipa"  # said by the family
    NON_INVITATO = "NON_INVITATO", "Non invitato"  # decided by the staff, with a reason


class Partecipazione(ModelloTracciato):
    evento = models.ForeignKey(Evento, on_delete=models.CASCADE, related_name="partecipazioni")
    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="partecipazioni"
    )
    stato = models.CharField(
        max_length=14, choices=StatoPartecipazione.choices, default=StatoPartecipazione.INVITATO
    )
    motivo = models.CharField(max_length=300, blank=True)
    cambiato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "partecipazione"
        verbose_name_plural = "partecipazioni"
        constraints = [
            models.UniqueConstraint(fields=["evento", "persona"], name="partecipazione_unica")
        ]

    def __str__(self) -> str:
        return f"{self.persona} a {self.evento}: {self.get_stato_display()}"


class StatoPresenza(models.TextChoices):
    PRESENTE = "PRESENTE", "Presente"
    ASSENTE = "ASSENTE", "Assente"
    GIUSTIFICATO = "GIUSTIFICATO", "Assente giustificato"


class Presenza(ModelloTracciato):
    """One record per member and event: marked offline it never conflicts with another
    member's (DEC-96); for the same member the last mark wins."""

    evento = models.ForeignKey(Evento, on_delete=models.CASCADE, related_name="presenze")
    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="presenze"
    )
    stato = models.CharField(max_length=12, choices=StatoPresenza.choices)
    registrata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "presenza"
        verbose_name_plural = "presenze"
        constraints = [models.UniqueConstraint(fields=["evento", "persona"], name="presenza_unica")]

    def __str__(self) -> str:
        return f"{self.persona} a {self.evento}: {self.get_stato_display()}"


class ConfermaCapo(ModelloTracciato):
    """A capo said that they go to a camp or an outing, or a capogruppo said it for them: only
    then who manages it reads the capo's medical form (DEC-593). Being invited or marked present
    by someone else is not enough. Written through `servizi.conferma_capo`."""

    evento = models.ForeignKey(Evento, on_delete=models.CASCADE, related_name="conferme_capi")
    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="conferme_eventi"
    )
    confermata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "conferma di un capo"
        verbose_name_plural = "conferme dei capi"
        constraints = [
            models.UniqueConstraint(fields=["evento", "persona"], name="conferma_capo_unica")
        ]

    def __str__(self) -> str:
        return f"{self.persona} a {self.evento}"


class PresenzeAnnue(models.Model):
    """What stays after two years (DEC-78): totals per member and associative year."""

    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="presenze_annue"
    )
    anno = models.PositiveSmallIntegerField()
    presenti = models.PositiveIntegerField(default=0)
    assenti = models.PositiveIntegerField(default=0)
    giustificati = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "presenze di un anno"
        verbose_name_plural = "presenze per anno"
        constraints = [
            models.UniqueConstraint(fields=["persona", "anno"], name="presenze_annue_uniche")
        ]

    def __str__(self) -> str:
        return f"Presenze di {self.persona} nel {self.anno}"


class DelegaSquadriglia(ModelloTracciato):
    """A member the CSQ delegates to create the patrol's meetings (not to mark their
    attendance). One at a time."""

    squadriglia = models.ForeignKey(
        "organizzazione.Squadriglia", on_delete=models.CASCADE, related_name="deleghe"
    )
    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="deleghe_squadriglia"
    )
    revocata_il = models.DateTimeField(null=True, blank=True)
    data_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "delega di squadriglia"
        verbose_name_plural = "deleghe di squadriglia"
        constraints = [
            models.UniqueConstraint(
                fields=["squadriglia"],
                condition=models.Q(revocata_il__isnull=True),
                name="una_delega_alla_volta",
            )
        ]

    def __str__(self) -> str:
        return f"{self.persona} per {self.squadriglia}"


class AltaSquadrigliaQuerySet(models.QuerySet):
    def di(self, reparto):
        """Of this reparto or the one linked to it, open or closed."""
        reparti = [reparto.pk] + ([reparto.collegata_a_id] if reparto.collegata_a_id else [])
        return self.filter(reparto_id__in=reparti)

    def aperte_di(self, reparto):
        return self.di(reparto).filter(chiusa_il__isnull=True)


class AltaSquadriglia(ModelloTracciato):
    """The Alta Squadriglia of a reparto, or of two linked reparti (DEC-440): one open at a time,
    with a name the staff corrects when it likes; closed, it stays for the history with its
    periods and its entries of the book, and a new one starts empty."""

    # The reparto it was created for; with the one linked to it, it is theirs.
    reparto = models.ForeignKey(
        "organizzazione.Unita", on_delete=models.PROTECT, related_name="alte_squadriglie"
    )
    nome = models.CharField(max_length=120)
    aperta_il = models.DateField(default=date.today)
    chiusa_il = models.DateField(null=True, blank=True)

    objects = AltaSquadrigliaQuerySet.as_manager()

    class Meta:
        verbose_name = "Alta Squadriglia"
        verbose_name_plural = "Alte Squadriglie"
        ordering = ["-aperta_il", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["reparto"],
                condition=models.Q(chiusa_il__isnull=True),
                name="una_alta_aperta_per_reparto",
            )
        ]

    def __str__(self) -> str:
        """The name, said as an Alta Squadriglia unless it already is one."""
        if self.nome.lower().startswith("alta squadriglia"):
            return self.nome
        return f"Alta Squadriglia «{self.nome}»"

    def reparti(self) -> list[int]:
        """Its reparto and the one linked to it."""
        collegata = self.reparto.collegata_a_id
        return [self.reparto_id] + ([collegata] if collegata else [])


class MembroAltaSquadrigliaQuerySet(models.QuerySet):
    def entrati(self, al_giorno: date | None = None):
        """Who is in the Alta Squadriglia on that day (today by default): entered, not out."""
        giorno = al_giorno or date.today()
        return self.filter(data_inizio__lte=giorno).filter(
            models.Q(data_fine__isnull=True) | models.Q(data_fine__gt=giorno)
        )

    def in_anticamera(self):
        """About to enter, not yet in (DEC-439)."""
        return self.filter(data_inizio__isnull=True, data_fine__isnull=True)

    def dell_alta(self, reparto):
        """Of the Alta Squadriglia open now for this reparto: two linked reparti share one
        (DEC-439, DEC-440)."""
        return self.filter(alta__in=AltaSquadriglia.objects.aperte_di(reparto))


class MembroAltaSquadriglia(ModelloTracciato):
    """A period in the Alta Squadriglia of a reparto (DEC-439): `data_inizio` = the day of
    entry, with the entry ceremony or by hand, `data_fine` exclusive = out of the reparto or
    taken off by the staff. Without `data_inizio`, in the antechamber since
    `in_anticamera_dal`. Kept after leaving: past meetings keep their invited. The yearly
    lists of before became periods (migration 0015)."""

    # Which one (DEC-440); `reparto` is the person's own, of the two linked ones.
    alta = models.ForeignKey(AltaSquadriglia, on_delete=models.CASCADE, related_name="membri")
    reparto = models.ForeignKey(
        "organizzazione.Unita", on_delete=models.CASCADE, related_name="alta_squadriglia"
    )
    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="alta_squadriglia"
    )
    in_anticamera_dal = models.DateField(null=True, blank=True)
    data_inizio = models.DateField(null=True, blank=True)
    data_fine = models.DateField(null=True, blank=True)

    objects = MembroAltaSquadrigliaQuerySet.as_manager()

    class Meta:
        verbose_name = "membro dell'Alta Squadriglia"
        verbose_name_plural = "Alta Squadriglia"
        ordering = ["data_inizio", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["persona"],
                condition=models.Q(data_fine__isnull=True),
                name="alta_sq_una_aperta",
            )
        ]

    def __str__(self) -> str:
        if self.data_inizio is None:
            return f"{self.persona} nell'anticamera dell'Alta Squadriglia"
        return f"{self.persona} in Alta Squadriglia dal {self.data_inizio:%d/%m/%Y}"


def _token() -> str:
    import secrets

    return secrets.token_urlsafe(32)


class CalendarioPersonale(ModelloTracciato):
    """The secret address of a user's calendar feed (DEC-79): calendar apps cannot log
    in, so the long random token is the key. Regenerating it turns the old one off."""

    utente = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="calendario"
    )
    token = models.CharField(max_length=64, unique=True, default=_token)

    class Meta:
        verbose_name = "calendario personale"
        verbose_name_plural = "calendari personali"

    def __str__(self) -> str:
        return f"Calendario di {self.utente}"

    def rigenera(self) -> None:
        self.token = _token()
        self.save(update_fields=["token", "aggiornato_il"])

    @classmethod
    def cambia_indirizzo(cls, utente) -> None:
        """A device was revoked or the password changed: whoever had the address loses it
        (DEC-578). Nothing for who never asked for one."""
        calendario = cls.objects.filter(utente=utente).first()
        if calendario is not None:
            calendario.rigenera()


# --- Turns of the patrols and of the sestiglie (DEC-312) -------------------------------------


class Sestiglia(ModelloTracciato):
    """A group of children of a branco or cerchio, for the turns only (DEC-312): no
    capo sestiglia, made by the staff."""

    unita = models.ForeignKey(
        "organizzazione.Unita", on_delete=models.PROTECT, related_name="sestiglie"
    )
    nome = models.CharField(max_length=80)
    attiva = models.BooleanField(default=True)

    class Meta:
        verbose_name = "sestiglia"
        verbose_name_plural = "sestiglie"
        ordering = ["nome"]

    def __str__(self) -> str:
        return f"Sestiglia {self.nome}"


class MembroSestiglia(ModelloTracciato):
    """One sestiglia at a time; leaving it closes the period."""

    sestiglia = models.ForeignKey(Sestiglia, on_delete=models.CASCADE, related_name="membri")
    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="sestiglie"
    )
    data_inizio = models.DateField()
    data_fine = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "membro di una sestiglia"
        verbose_name_plural = "membri delle sestiglie"

    def __str__(self) -> str:
        return f"{self.persona} in {self.sestiglia}"


class Rotazione(models.TextChoices):
    SETTIMANALE = "SETTIMANALE", "Ogni settimana"
    MENSILE = "MENSILE", "Ogni mese"


class TurniUnita(ModelloTracciato):
    """The turns of a reparto (to its patrols) or of a branco/cerchio (to its sestiglie),
    in rotation from `dal`, also with the unit linked to it (DEC-312). Weekly: one step
    at every meeting of the unit held (cancelled ones do not count); monthly: one step at
    the first meeting of each month."""

    unita = models.OneToOneField(
        "organizzazione.Unita", on_delete=models.CASCADE, related_name="turni"
    )
    con_collegata = models.BooleanField(default=False)
    nomi = models.JSONField(default=list)  # the turns, in order
    rotazione = models.CharField(
        max_length=12, choices=Rotazione.choices, default=Rotazione.SETTIMANALE
    )
    dal = models.DateField()

    class Meta:
        verbose_name = "turni di un'unità"
        verbose_name_plural = "turni delle unità"

    def __str__(self) -> str:
        return f"Turni di {self.unita}"


class TurnoCambiato(ModelloTracciato):
    """The staff gave one turn of one meeting to another group (DEC-312); the rotation
    goes on as planned afterwards."""

    evento = models.ForeignKey(Evento, on_delete=models.CASCADE, related_name="turni_cambiati")
    turno = models.CharField(max_length=80)
    squadriglia = models.ForeignKey(
        "organizzazione.Squadriglia", null=True, blank=True, on_delete=models.CASCADE
    )
    sestiglia = models.ForeignKey(Sestiglia, null=True, blank=True, on_delete=models.CASCADE)

    class Meta:
        verbose_name = "turno cambiato"
        verbose_name_plural = "turni cambiati"
        constraints = [
            models.UniqueConstraint(fields=["evento", "turno"], name="turno_cambiato_unico")
        ]

    def __str__(self) -> str:
        return f"{self.turno} ({self.evento})"


class PeriodoTurno(models.TextChoices):
    SETTIMANA = "SETTIMANA", "Ogni settimana"
    MESE = "MESE", "Ogni mese"
    TRIMESTRE = "TRIMESTRE", "Ogni tre mesi"


class TurnoGruppo(ModelloTracciato):
    """A turn that goes round the units (DEC-406), e.g. cleaning the shared rooms of the
    sede: from `dal`, one period each to the next unit of `unita` (their ids, in order).
    A week counts from `dal`; a month or a quarter from the first day of `dal`'s month."""

    nome = models.CharField(max_length=80)
    unita = models.JSONField(default=list)
    periodo = models.CharField(
        max_length=10, choices=PeriodoTurno.choices, default=PeriodoTurno.MESE
    )
    dal = models.DateField()

    class Meta:
        verbose_name = "turno del gruppo"
        verbose_name_plural = "turni del gruppo"
        ordering = ["nome"]

    def __str__(self) -> str:
        return self.nome


class PeriodoCambiato(ModelloTracciato):
    """One period of a group turn given by hand to another unit (DEC-406); the rotation
    goes on as planned afterwards. `indice` counts the periods from the first (0)."""

    turno = models.ForeignKey(TurnoGruppo, on_delete=models.CASCADE, related_name="cambi")
    indice = models.PositiveIntegerField()
    unita = models.ForeignKey("organizzazione.Unita", on_delete=models.CASCADE)

    class Meta:
        verbose_name = "periodo cambiato"
        verbose_name_plural = "periodi cambiati"
        constraints = [
            models.UniqueConstraint(fields=["turno", "indice"], name="periodo_cambiato_unico")
        ]

    def __str__(self) -> str:
        return f"{self.turno}, periodo {self.indice + 1}"
