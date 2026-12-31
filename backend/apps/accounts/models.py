"""Users and invitations (DEC-21, DEC-24)."""

import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.core.models import ModelloTracciato


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra):
        if not email:
            raise ValueError("L'email è obbligatoria.")
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email: str, password: str | None = None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("amministratore_tecnico", True)
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    """Email-based user. Domain data lives on anagrafica.Persona (user.persona)."""

    username = None
    email = models.EmailField("email", unique=True)
    # Technical administrator: catalogs, imports, accounts (DEC-12).
    amministratore_tecnico = models.BooleanField(default=False)
    # The buttons next to every phone number, chosen by the person for themself (DEC-301):
    # on the account, so the same on every device; call and WhatsApp unless changed.
    telefono_chiama = models.BooleanField("pulsante per chiamare", default=True)
    telefono_whatsapp = models.BooleanField("pulsante per WhatsApp", default=True)
    telefono_sms = models.BooleanField("pulsante per l'SMS", default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    class Meta:
        verbose_name = "utente"
        verbose_name_plural = "utenti"

    def __str__(self) -> str:
        return self.email

    def save(self, **kwargs) -> None:
        """A new password, however it comes (app, link, command line, administration), also
        changes the secret address of the calendar (DEC-578). `_password` is set by
        `set_password` only; Django clears it when it merely renews the hash at login."""
        nuova = self._password is not None and not self._state.adding
        super().save(**kwargs)
        if nuova:
            from apps.eventi.models import CalendarioPersonale

            CalendarioPersonale.cambia_indirizzo(self)


def _nuovo_token() -> str:
    return secrets.token_urlsafe(32)


def _scadenza_predefinita():
    return timezone.now() + timedelta(days=settings.QDC_INVITO_VALIDITA_GIORNI)


class MetodoVerificaGenitore(models.TextChoices):
    """How the app verified that the consent came from a parent (DEC-24)."""

    ACCOUNT_GENITORE = "ACCOUNT_GENITORE", "Dall'account del genitore collegato"
    IN_PRESENZA = "IN_PRESENZA", "In presenza, davanti a un capo"
    MODULO_FIRMATO = "MODULO_FIRMATO", "Modulo firmato consegnato"


class Invito(ModelloTracciato):
    """Invitation that opens sign-up for one email and links the account to a Persona."""

    email = models.EmailField()
    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="inviti"
    )
    token = models.CharField(max_length=64, unique=True, default=_nuovo_token, editable=False)
    scadenza = models.DateTimeField(default=_scadenza_predefinita)
    creato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    usato_il = models.DateTimeField(null=True, blank=True)
    # Parental consent, mandatory for members under 14 (DEC-24, art. 2-quinquies).
    consenso_genitore_da = models.ForeignKey(
        "anagrafica.Persona",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="consensi_dati",
    )
    consenso_genitore_il = models.DateTimeField(null=True, blank=True)
    consenso_genitore_metodo = models.CharField(
        max_length=20, choices=MetodoVerificaGenitore.choices, blank=True
    )
    # Asked by the ragazzo through their personal link (DEC-309): the parents are told
    # when the account is created.
    da_link = models.ForeignKey(
        "accounts.LinkAttivazione",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="inviti",
    )

    class Meta:
        verbose_name = "invito"
        verbose_name_plural = "inviti"

    def __str__(self) -> str:
        return f"Invito per {self.email}"

    @property
    def valido(self) -> bool:
        return self.usato_il is None and self.scadenza > timezone.now()

    def richiede_consenso_genitore(self) -> bool:
        eta = self.persona.eta()
        return eta is not None and eta < 14

    def autorizzato_per_iscritto(self) -> bool:
        """Asked from the personal link of a ragazzo under 14 marked for it (DEC-519): the
        parents' written authorisation is with the group, the app does not know which
        parent signed it."""
        return (
            self.da_link_id is not None
            and self.consenso_genitore_metodo == MetodoVerificaGenitore.MODULO_FIRMATO
            and self.persona.autoiscrizione_il is not None
        )

    def clean(self) -> None:
        if self.richiede_consenso_genitore() and not self.autorizzato_per_iscritto():
            if not (
                self.consenso_genitore_da_id
                and self.consenso_genitore_il
                and self.consenso_genitore_metodo
            ):
                raise ValidationError(
                    "Sotto i 14 anni serve il consenso del genitore: chi, quando e come "
                    "è stato verificato."
                )
            if not self.persona.tutori.filter(
                tutore_id=self.consenso_genitore_da_id, responsabilita_genitoriale=True
            ).exists():
                raise ValidationError(
                    "Il consenso deve venire da chi esercita la responsabilità genitoriale."
                )
            if (
                self.consenso_genitore_metodo == MetodoVerificaGenitore.ACCOUNT_GENITORE
                and self.consenso_genitore_da
                and self.consenso_genitore_da.utente_id is None
            ):
                raise ValidationError(
                    "Questo genitore non ha un account: indica come è stato verificato."
                )


class AzioneAccount(ModelloTracciato):
    """What the technical administrator did to an account, and why (DEC-313). Kept by
    the account's id and address: the account itself may be gone."""

    class Tipo(models.TextChoices):
        SBLOCCA = "SBLOCCA", "Tentativi di accesso sbloccati"
        DISATTIVA = "DISATTIVA", "Account disattivato"
        RIATTIVA = "RIATTIVA", "Account riattivato"
        CAMBIA_EMAIL = "CAMBIA_EMAIL", "Email cambiata"
        REVOCA_DISPOSITIVI = "REVOCA_DISPOSITIVI", "Dispositivi revocati"
        TOGLI_PASSKEY = "TOGLI_PASSKEY", "Passkey tolte"
        TOGLI_SECONDO_FATTORE = "TOGLI_SECONDO_FATTORE", "Secondo fattore tolto"
        CANCELLA = "CANCELLA", "Account cancellato"
        # A capo too, from the person's page (DEC-535).
        EMAIL_PASSWORD = "EMAIL_PASSWORD", "Email per la nuova password mandata"
        LINK_PASSWORD = "LINK_PASSWORD", "Link per la nuova password creato"
        # An account without an email, from the personal link a capo generated (DEC-576).
        PASSWORD_DA_LINK = "PASSWORD_DA_LINK", "Password cambiata dal link personale"
        # The emergency action of the technical administrator (DEC-577).
        NOMINA_CAPOGRUPPO = "NOMINA_CAPOGRUPPO", "Capogruppo nominato d'emergenza"

    account_id = models.PositiveIntegerField()
    email = models.EmailField()
    tipo = models.CharField(max_length=24, choices=Tipo.choices)
    motivo = models.CharField(max_length=500)
    # The new address, for CAMBIA_EMAIL.
    dettaglio = models.CharField(max_length=300, blank=True)
    fatta_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "azione su un account"
        verbose_name_plural = "azioni sugli account"
        ordering = ["-creato_il"]

    def __str__(self) -> str:
        return f"{self.get_tipo_display()} ({self.email})"


class LinkAttivazione(ModelloTracciato):
    """A ragazzo's personal link to create their account (DEC-309): the codice socio and a
    random secret, of which only the fingerprint is kept. 30 days, once; a new one voids
    the old. Who opens it confirms the birth date: after a few wrong ones it is void."""

    persona = models.ForeignKey(
        "anagrafica.Persona", on_delete=models.CASCADE, related_name="link_attivazione"
    )
    impronta = models.CharField(max_length=64, unique=True, editable=False)
    scadenza = models.DateTimeField()
    creato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    usato_il = models.DateTimeField(null=True, blank=True)
    annullato_il = models.DateTimeField(null=True, blank=True)
    date_sbagliate = models.PositiveSmallIntegerField(default=0)
    # Addresses written with this link (attivazione.INDIRIZZI_MASSIMI).
    indirizzi_provati = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "link personale"
        verbose_name_plural = "link personali"

    def __str__(self) -> str:
        return f"Link personale di {self.persona}"

    @property
    def valido(self) -> bool:
        return (
            self.usato_il is None and self.annullato_il is None and self.scadenza > timezone.now()
        )
