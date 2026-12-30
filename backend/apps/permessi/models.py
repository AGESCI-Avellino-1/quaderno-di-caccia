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


def _per_conto_di(request, impersonatore):
    """The account the user acted or looked as; none for the stand-in of a person without
    an account (DEC-528)."""
    if impersonatore is None or getattr(request.auth, "persona_vista", None) is not None:
        return None
    return request.auth


def registra_accesso_verbale(request, verbale, azione: str) -> None:
    """Who read the minutes of the Co.Ca. (DEC-329), of a staff or of people chosen
    (DEC-592): they may speak of anyone."""
    impersonatore = getattr(request, "impersonatore", None)
    AccessoDatoSensibile.objects.create(
        utente=impersonatore or request.auth,
        per_conto_di=_per_conto_di(request, impersonatore),
        verbale=verbale,
        categoria=Categoria.VERBALI,
        azione=azione,
        dispositivo=getattr(request, "dispositivo", None),
    )


def registra_accessi(request, persone, categoria: str, azione: str) -> None:
    """One row per person: the Co.Ca. can answer "who saw my child's data?"."""
    dispositivo = getattr(request, "dispositivo", None)
    impersonatore = getattr(request, "impersonatore", None)
    AccessoDatoSensibile.objects.bulk_create(
        AccessoDatoSensibile(
            utente=impersonatore or request.auth,
            per_conto_di=_per_conto_di(request, impersonatore),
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
