"""Sending someone the link to choose a new password (DEC-535), besides «Password
dimenticata», which they use by themselves.

The email goes to the account's address and who sends it never sees the link. Only the
technical administrator may also get the link, to send it by another channel: whoever has it
can enter the account, so it needs a reason and the person is told by email. The key is
allauth's own: good once, for `PASSWORD_RESET_TIMEOUT`. An account without an email gets a new
personal link instead (DEC-530)."""

from datetime import datetime, timedelta

from allauth.account.adapter import get_adapter
from allauth.account.forms import default_token_generator
from allauth.account.utils import user_pk_to_url_str
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.impostazioni.email import invia

from .gestione import AzioneNonPermessa, avvisa, avvisa_capigruppo
from .models import AzioneAccount, User
from .senza_email import e_interno

# Between two emails to the same account, whoever sends them.
PAUSA = timedelta(minutes=10)
DALLA_SCHEDA = "Dalla scheda della persona"


def _link(utente: User) -> str:
    chiave = f"{user_pk_to_url_str(utente)}-{default_token_generator.make_token(utente)}"
    return get_adapter().get_reset_password_from_key_url(chiave)


def _controlla(utente: User) -> None:
    if not utente.is_active:
        raise AzioneNonPermessa("L'account è disattivato: prima va riattivato.")
    if e_interno(utente.email):
        raise AzioneNonPermessa(
            "Questo account è senza email: per una nuova password serve un nuovo link personale, "
            "dalla scheda della persona."
        )


def _registra(utente: User, tipo: str, motivo: str, da: User) -> None:
    """Never the link: it would let whoever reads the log in."""
    motivo = motivo.strip()
    if not motivo:
        raise AzioneNonPermessa("Scrivi il motivo: resta nel registro delle modifiche.")
    AzioneAccount.objects.create(
        account_id=utente.pk, email=utente.email, tipo=tipo, motivo=motivo[:500], fatta_da=da
    )


@transaction.atomic
def manda_email(utente: User, *, da: User, motivo: str = DALLA_SCHEDA) -> None:
    """The same email as «Password dimenticata». If it cannot leave, nothing is written."""
    # One at a time on the same account: two taps send one email.
    utente = User.objects.select_for_update().get(pk=utente.pk)
    _controlla(utente)
    ultima = AzioneAccount.objects.filter(
        account_id=utente.pk,
        tipo=AzioneAccount.Tipo.EMAIL_PASSWORD,
        creato_il__gt=timezone.now() - PAUSA,
    ).first()
    if ultima is not None:
        raise AzioneNonPermessa(
            f"L'email è già partita alle {timezone.localtime(ultima.creato_il):%H:%M}: se non "
            "arriva, fai controllare anche la posta indesiderata e riprova tra qualche minuto."
        )
    _registra(utente, AzioneAccount.Tipo.EMAIL_PASSWORD, motivo, da)
    invia("reimposta_password", {"Link": _link(utente)}, [utente.email])


@transaction.atomic
def crea_link(utente: User, *, da: User, motivo: str) -> tuple[str, datetime]:
    """The link and until when it is good, for the technical administrator only. No link
    without the notice to the person and to the capigruppo (DEC-577)."""
    _controlla(utente)
    _registra(utente, AzioneAccount.Tipo.LINK_PASSWORD, motivo, da)
    avvisa(AzioneAccount.Tipo.LINK_PASSWORD, [utente.email])
    avvisa_capigruppo(AzioneAccount.Tipo.LINK_PASSWORD, utente.email, motivo, da=da, prima=set())
    scadenza = timezone.now() + timedelta(seconds=settings.PASSWORD_RESET_TIMEOUT)
    return _link(utente), scadenza
