from importlib import import_module

from django.conf import settings
from django.contrib.auth import SESSION_KEY
from django.utils import timezone

from apps.impostazioni.versione import versione_app

from .models import CHIAVE_SESSIONE_DISPOSITIVO, Dispositivo

# In this order: an iPad's browser may also say Macintosh, an Android phone also Linux.
NOMI = (
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Android", "Telefono Android"),
    ("Macintosh", "Mac"),
    ("Windows", "Computer Windows"),
)


def registra_browser(request) -> Dispositivo:
    """The browser of this session, that has not chosen a PIN: in the list too, so a lost
    phone can always be disconnected (DEC-23). The app replaces it when the PIN is chosen."""
    agente = request.headers.get("User-Agent", "")[:300]
    versione = versione_app(request)
    dispositivo, creato = Dispositivo.objects.get_or_create(
        chiave_sessione=request.session.session_key,
        solo_online=True,
        revocato_il=None,
        defaults={
            "utente": request.user,
            "nome": next((nome for segno, nome in NOMI if segno in agente), "Browser"),
            "user_agent": agente,
            "versione_app": versione,
        },
    )
    if not creato and versione and versione != dispositivo.versione_app:
        dispositivo.versione_app = versione
        Dispositivo.objects.filter(pk=dispositivo.pk).update(versione_app=versione)
    request.session[CHIAVE_SESSIONE_DISPOSITIVO] = str(dispositivo.pk)
    return dispositivo


def revoca(dispositivo: Dispositivo, da) -> None:
    """Revoke a device: its session ends now, its local data is wiped at the next contact
    or when its offline window expires (DEC-97). The address of the calendar changes too:
    the lost phone had it (DEC-578)."""
    if dispositivo.revocato:
        return
    dispositivo.revocato_il = timezone.now()
    dispositivo.revocato_da = da
    dispositivo.save(update_fields=["revocato_il", "revocato_da", "aggiornato_il"])
    if dispositivo.chiave_sessione:
        motore = import_module(settings.SESSION_ENGINE)
        motore.SessionStore().delete(dispositivo.chiave_sessione)
    from apps.eventi.models import CalendarioPersonale

    CalendarioPersonale.cambia_indirizzo(dispositivo.utente)


def chiudi_sessioni(utente, tranne: str | None = None) -> None:
    """End every session of `utente`, also of the browsers that never became a device (no
    PIN), except the one with key `tranne`. Whose a session is can only be read inside it.
    The address of the calendar changes, as for a revoked device (DEC-578)."""
    motore = import_module(settings.SESSION_ENGINE)
    modello = motore.SessionStore.get_model_class()
    chiave_utente = str(utente.pk)
    da_chiudere = [
        s.pk
        for s in modello.objects.filter(expire_date__gt=timezone.now()).iterator()
        if s.pk != tranne and s.get_decoded().get(SESSION_KEY) == chiave_utente
    ]
    modello.objects.filter(pk__in=da_chiudere).delete()
    from apps.eventi.models import CalendarioPersonale

    CalendarioPersonale.cambia_indirizzo(utente)
