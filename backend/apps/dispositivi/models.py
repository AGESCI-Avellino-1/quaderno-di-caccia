"""Phones and computers where an account is open (DEC-23, DEC-97).

A device is registered when its user sets up the local protection (PIN, biometrics). A
browser that keeps nothing is one too (`solo_online`), registered by the middleware when the
app starts, so that it can be disconnected as well.
Its id is stored in the server-side session, so revoking it cannot be dodged by the
client: the next request from that session is logged out and told to wipe its data.
"""

import uuid
from datetime import timedelta
from importlib import import_module

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import ModelloTracciato

CHIAVE_SESSIONE_DISPOSITIVO = "qdc_dispositivo"


class DispositivoQuerySet(models.QuerySet):
    def attivi(self):
        return self.filter(revocato_il__isnull=True)

    def in_elenco(self):
        """Without the browsers that kept nothing and whose session is over: there is nothing
        left to disconnect."""
        sessioni = import_module(settings.SESSION_ENGINE).SessionStore.get_model_class()
        aperta = sessioni.objects.filter(
            session_key=models.OuterRef("chiave_sessione"), expire_date__gt=timezone.now()
        )
        return self.filter(
            models.Q(solo_online=False)
            | models.Q(revocato_il__isnull=False)
            | models.Exists(aperta)
        )


def protetto(request):
    """The device of this request when it keeps data under a PIN, else None."""
    dispositivo = getattr(request, "dispositivo", None)
    return None if dispositivo is None or dispositivo.solo_online else dispositivo


class Dispositivo(ModelloTracciato):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    utente = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="dispositivi"
    )
    nome = models.CharField(max_length=80, help_text="Es. «iPhone di Laura».")
    user_agent = models.CharField(max_length=300, blank=True)
    # As the app said it at its last request (DEC-611); empty: older than it says.
    versione_app = models.CharField(max_length=20, blank=True, default="")
    solo_online = models.BooleanField(
        default=False, help_text="Non tiene dati: senza PIN, funziona solo con la rete."
    )
    chiave_sessione = models.CharField(max_length=40, blank=True, editable=False)
    ultimo_contatto = models.DateTimeField(default=timezone.now)
    revocato_il = models.DateTimeField(null=True, blank=True)
    revocato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    objects = DispositivoQuerySet.as_manager()

    class Meta:
        verbose_name = "dispositivo"
        verbose_name_plural = "dispositivi"
        ordering = ["-ultimo_contatto"]
        constraints = [
            # Requests of the same browser arriving together register it once.
            models.UniqueConstraint(
                fields=["chiave_sessione"],
                condition=models.Q(solo_online=True, revocato_il__isnull=True)
                & ~models.Q(chiave_sessione=""),
                name="un_browser_solo_online_per_sessione",
            )
        ]

    def __str__(self) -> str:
        return f"{self.nome} ({self.utente})"

    @property
    def revocato(self) -> bool:
        return self.revocato_il is not None

    def offline_fino_al(self):
        """Until when the device may keep data without talking to the server (DEC-97).
        Past this moment the app deletes its local data by itself."""
        return self.ultimo_contatto + timedelta(days=settings.QDC_OFFLINE_GIORNI)
