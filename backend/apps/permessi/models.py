"""Log of who read or downloaded sensitive data (DEC-101).

Changes are already tracked by django-auditlog; this records READS, which auditlog does
not see. Consulted by the Co.Ca.; parents and judicial authorities on request.
"""

from django.conf import settings
from django.db import models

from apps.anagrafica.models import Persona


class Categoria(models.TextChoices):
    SANITARIE = "SANITARIE", "Informazioni sanitarie"
    DEROGA_SQ = "DEROGA_SQ", "Eccezione sulla squadriglia"
    FASCICOLO = "FASCICOLO", "Fascicolo completo"
    MODULI = "MODULI", "Moduli firmati"
    ISCRIZIONI = "ISCRIZIONI", "Dati per BuonaStrada"
    REGOLE_MINORE = "REGOLE", "Regole sul rapporto con il minore"
    VERBALI = "VERBALI", "Verbali delle riunioni"
    NOTE = "NOTE", "Note dello staff"
    BUONACACCIA = "BUONACACCIA", "Foto e presentazione per BuonaCaccia"
    PUNTO_STRADA = "PUNTO_STRADA", "Punto della Strada, parte riservata"


class Azione(models.TextChoices):
    LETTURA = "LETTURA", "Lettura"
    SCARICO_OFFLINE = "SCARICO_OFFLINE", "Scaricate sul dispositivo"
    MODIFICA = "MODIFICA", "Modifica"
    STAMPA = "STAMPA", "Stampa"
    ARCHIVIAZIONE = "ARCHIVIA", "Archiviazione sul Drive del gruppo"
    TRASFERIMENTO = "TRASFERIM", "Esportazione verso un altro gruppo"
    ESPORTAZIONE = "ESPORTAZIONE", "Esportazione per un diritto dell'interessato"
    CANCELLAZIONE = "CANCELLAZIONE", "Cancellazione per un diritto dell'interessato"


class AccessoDatoSensibile(models.Model):
    utente = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    # Copied on the day: who read stays known when their account is gone, which is what the
    # log is for (DEC-583). An erasure of the reader does not touch it.
    nome_utente = models.CharField(max_length=200, blank=True)
    # Empty for what is about no one person: the minutes of the Co.Ca. (DEC-329).
    persona = models.ForeignKey(
        Persona, null=True, blank=True, on_delete=models.CASCADE, related_name="accessi_sensibili"
    )
    verbale = models.ForeignKey(
        "verbali.Verbale", null=True, blank=True, on_delete=models.CASCADE, related_name="accessi"
    )
    categoria = models.CharField(max_length=12, choices=Categoria.choices)
    azione = models.CharField(max_length=16, choices=Azione.choices)
    # Who the user was acting as (apps.impersonazione); `utente` is the real one.
    per_conto_di = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Copied too; it goes with the erasure of that person, who read nothing.
    nome_per_conto_di = models.CharField(max_length=200, blank=True)
    dispositivo = models.ForeignKey(
        "dispositivi.Dispositivo",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    creato_il = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "accesso a dati sensibili"
        verbose_name_plural = "accessi a dati sensibili"
        ordering = ["-creato_il"]

    def __str__(self) -> str:
        return f"{self.get_azione_display()} {self.get_categoria_display()} di {self.persona}"

    @property
    def chi(self) -> str:
        """Who read, and in whose place; empty only for the entries older than the copy whose
        account was already gone."""
        nome = self.nome_utente or (self.utente.email if self.utente else "")
        altro = self.nome_per_conto_di or (self.per_conto_di.email if self.per_conto_di else "")
        return f"{nome or '?'} al posto di {altro}" if altro else nome


def _nome(utente) -> str:
    """Name and surname of the account's person; the address for one without."""
    if utente is None:
        return ""
    persona = Persona.objects.filter(utente=utente).first()
    return str(f"{persona.nome} {persona.cognome}" if persona else utente.email)[:200]


def _chi(request) -> dict:
    """Who is reading, for a row of the log."""
    impersonatore = getattr(request, "impersonatore", None)
    utente, per_conto_di = impersonatore or request.auth, _per_conto_di(request, impersonatore)
    return {
        "utente": utente,
        "nome_utente": _nome(utente),
        "per_conto_di": per_conto_di,
        "nome_per_conto_di": _nome(per_conto_di),
    }


def _per_conto_di(request, impersonatore):
    """The account the user acted or looked as; none for the stand-in of a person without
    an account (DEC-528)."""
    if impersonatore is None or getattr(request.auth, "persona_vista", None) is not None:
        return None
    return request.auth


def registra_accesso_verbale(request, verbale, azione: str) -> None:
    """Who read the minutes of the Co.Ca. (DEC-329), of a staff or of people chosen
    (DEC-592): they may speak of anyone."""
    AccessoDatoSensibile.objects.create(
        **_chi(request),
        verbale=verbale,
        categoria=Categoria.VERBALI,
        azione=azione,
        dispositivo=getattr(request, "dispositivo", None),
    )


def registra_accessi(request, persone, categoria: str, azione: str) -> None:
    """One row per person: the Co.Ca. can answer "who saw my child's data?"."""
    dispositivo = getattr(request, "dispositivo", None)
    chi = _chi(request)
    AccessoDatoSensibile.objects.bulk_create(
        AccessoDatoSensibile(
            **chi,
            persona=persona,
            categoria=categoria,
            azione=azione,
            dispositivo=dispositivo,
        )
        for persona in persone
    )


def registra_letture(request, persone, categoria: str, azione: str = Azione.LETTURA) -> None:
    """Like `registra_accessi`, but not when the person or a parent reads (DEC-592). When the
    app is used as someone else it is always written."""
    from . import policy

    if getattr(request, "impersonatore", None) is None:
        persone = [p for p in persone if not policy.lettura_di_famiglia(request.auth, p)]
    registra_accessi(request, persone, categoria, azione)
