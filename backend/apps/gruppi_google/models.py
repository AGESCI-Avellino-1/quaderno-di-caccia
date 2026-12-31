"""Mailing lists as Google Groups (DEC-558).

A `Prefisso` (of a unit, of two linked units together, of the Co.Ca. or of all the parents) says
how the addresses start; its `Lista`s are the groups chosen, one by one. `MembroLista` is what
the app put in Google, compared with Google every night; who should be there is always computed
(`membri.py`), never stored.
"""

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q

from apps.core.models import ModelloTracciato


class Configurazione(ModelloTracciato):
    """One row: the domain of the group's Google Workspace and who owns the groups."""

    dominio = models.CharField(max_length=120, blank=True)
    proprietario = models.EmailField(blank=True)
    # An update under way: only one at a time, also between the cron and a page.
    in_corso_dal = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "configurazione delle mailing list"
        verbose_name_plural = "configurazione delle mailing list"

    def __str__(self) -> str:
        return "Configurazione delle mailing list"

    @classmethod
    def carica(cls) -> Configurazione:
        return cls.objects.get_or_create(pk=1)[0]


class Ambito(models.TextChoices):
    UNITA = "UNITA", "Unità"
    COPPIA = "COPPIA", "Due unità collegate"
    COCA = "COCA", "Comunità capi"
    GENITORI = "GENITORI", "Tutti i genitori"


class TipoLista(models.TextChoices):
    STAFF = "STAFF", "Staff"
    GENITORI = "GENITORI", "Genitori"
    SOCI = "SOCI", "Soci"
    COCA = "COCA", "Comunità capi"
    TUTTI_GENITORI = "TUTTI_GENITORI", "Tutti i genitori del gruppo"


# After the prefix.
SUFFISSO = {TipoLista.GENITORI: "-genitori", TipoLista.SOCI: "-soci"}
# Where the members only read, and may leave: families and R/S. The others are the capi's.
PER_CHI_LEGGE = frozenset({TipoLista.GENITORI, TipoLista.SOCI, TipoLista.TUTTI_GENITORI})

prefisso_valido = RegexValidator(
    r"^[a-z0-9]([a-z0-9._-]{0,38}[a-z0-9])?$",
    "Nel prefisso usa solo lettere minuscole senza accenti, numeri, punto e trattino.",
)


class Prefisso(ModelloTracciato):
    ambito = models.CharField(max_length=10, choices=Ambito.choices)
    unita = models.ForeignKey(
        "organizzazione.Unita",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="prefissi_google",
    )
    # COPPIA only: the unit linked to it (DEC-279); `unita` is the one with the lower id.
    altra_unita = models.ForeignKey(
        "organizzazione.Unita", null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    prefisso = models.CharField(max_length=40, validators=[prefisso_valido])

    class Meta:
        verbose_name = "prefisso delle mailing list"
        verbose_name_plural = "prefissi delle mailing list"
        constraints = [
            models.UniqueConstraint(
                fields=["ambito"],
                condition=Q(ambito__in=["COCA", "GENITORI"]),
                name="prefisso_google_unico_gruppo",
            ),
            models.UniqueConstraint(
                fields=["ambito", "unita"],
                condition=Q(unita__isnull=False),
                name="prefisso_google_unico_unita",
            ),
        ]

    def __str__(self) -> str:
        return self.prefisso

    @property
    def nome(self) -> str:
        if self.ambito == Ambito.UNITA:
            return str(self.unita)
        if self.ambito == Ambito.COPPIA:
            return f"{self.unita} e {self.altra_unita}"
        return self.get_ambito_display()


class Lista(ModelloTracciato):
    prefisso = models.ForeignKey(Prefisso, on_delete=models.CASCADE, related_name="liste")
    tipo = models.CharField(max_length=16, choices=TipoLista.choices)
    # The group's address, kept when the prefix or the domain change until it is linked again.
    indirizzo = models.EmailField(unique=True)
    # Wanted: unticked, the app leaves the group as it is on Google; who left stays remembered.
    scelta = models.BooleanField(default=True)
    # Confirmed after the preview: only from then on the app changes the group.
    collegata_il = models.DateTimeField(null=True, blank=True)
    aggiornata_il = models.DateTimeField(null=True, blank=True)
    # Why the last update stopped, in plain words; empty: all well.
    problema = models.CharField(max_length=300, blank=True)
    # Who writes and who sees the members still has to be written on Google: until then nobody
    # enters, whoever goes on after an interruption (DEC-571).
    da_impostare = models.BooleanField(default=False)
    # Too many would leave at once: stopped until somebody looks and confirms again.
    da_riconfermare = models.BooleanField(default=False)

    class Meta:
        verbose_name = "mailing list"
        verbose_name_plural = "mailing list"
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["prefisso", "tipo"], name="lista_google_unica")
        ]

    def __str__(self) -> str:
        return self.indirizzo

    @property
    def nome(self) -> str:
        if self.tipo in (TipoLista.COCA, TipoLista.TUTTI_GENITORI):
            return self.get_tipo_display()
        return f"{self.get_tipo_display()}: {self.prefisso.nome}"


class RuoloGoogle(models.TextChoices):
    MEMBER = "MEMBER", "Membro"
    MANAGER = "MANAGER", "Gestore"


class MembroLista(models.Model):
    """An address the app put in a group."""

    lista = models.ForeignKey(Lista, on_delete=models.CASCADE, related_name="membri")
    # Whose it is (one of them, when two people share it); none after an erasure: the address
    # leaves the group at the next update.
    persona = models.ForeignKey(
        "anagrafica.Persona",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="nelle_liste_google",
    )
    indirizzo = models.EmailField()
    google_id = models.CharField(max_length=60, blank=True)
    ruolo = models.CharField(max_length=10, choices=RuoloGoogle.choices)
    riceve = models.BooleanField(default=True)
    # Google refused the address: tried again every night.
    rifiutato = models.BooleanField(default=False)

    class Meta:
        verbose_name = "membro di una mailing list"
        verbose_name_plural = "membri delle mailing list"
        constraints = [
            models.UniqueConstraint(fields=["lista", "indirizzo"], name="membro_google_unico")
        ]

    def __str__(self) -> str:
        return f"{self.lista}: membro {self.pk}"


class SceltaPersona(ModelloTracciato):
    """The address a person uses in the groups, when it is not the app's."""

    persona = models.OneToOneField(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="scelta_gruppi_google"
    )
    # Empty: the app's.
    indirizzo = models.EmailField(blank=True)
    # In the groups without the emails, to keep the folders of photos.
    riceve = models.BooleanField(default=True)
    # Written by a capogruppo or a technical administrator in the person's place.
    per_assistenza = models.BooleanField(default=False)
    modificata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # A new address, until its mailbox confirms it (`nuovo_indirizzo.py`): never used before.
    in_attesa = models.EmailField(blank=True)
    in_attesa_impronta = models.CharField(max_length=64, blank=True, db_index=True)
    in_attesa_fino_al = models.DateTimeField(null=True, blank=True)
    in_attesa_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    in_attesa_assistenza = models.BooleanField(default=False)

    class Meta:
        verbose_name = "scelta per le mailing list"
        verbose_name_plural = "scelte per le mailing list"

    def __str__(self) -> str:
        return f"Mailing list di {self.persona}"


class Uscita(ModelloTracciato):
    """Who chose to leave a list: never put back by itself."""

    lista = models.ForeignKey(Lista, on_delete=models.CASCADE, related_name="uscite")
    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="uscite_gruppi_google"
    )
    # From Google's own page, not from the app.
    da_google = models.BooleanField(default=False)

    class Meta:
        verbose_name = "uscita da una mailing list"
        verbose_name_plural = "uscite dalle mailing list"
        constraints = [
            models.UniqueConstraint(fields=["lista", "persona"], name="uscita_google_unica")
        ]

    def __str__(self) -> str:
        return f"{self.persona} fuori da {self.lista}"
