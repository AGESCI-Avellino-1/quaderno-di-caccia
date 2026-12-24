"""Accounts without an email for lupetti/coccinelle and esploratori/guide (DEC-530).

From the personal link (DEC-309) a ragazzo/a of L/C or E/G may choose «Non ho un'email»: the
account gets an internal address nobody receives, in `DOMINIO`, and they log in with the
passkey of their phone or with their codice socio and a password. The login page turns the
codice socio into the internal address (`indirizzo_per_codice`), then allauth logs in as
usual (django-axes, second factor). A new personal link from a capo gives a new password on
the same account. Emails to these addresses are dropped by `impostazioni.posta`; the parents
keep receiving theirs. In R/S an email is always required: the account keeps working and the
app asks for one (`da_aggiungere`).
"""

import hashlib
import hmac
import secrets

from django.conf import settings

DOMINIO = "senza-email.qdc.invalid"


def e_interno(email: str | None) -> bool:
    return bool(email) and email.lower().endswith(f"@{DOMINIO}")


def nuovo_indirizzo() -> str:
    return f"{secrets.token_hex(8)}@{DOMINIO}"


def account_senza_email(persona) -> bool:
    return persona.utente_id is not None and e_interno(persona.utente.email)


def _finto(codice: str) -> str:
    """The same shape as a real one, for a code with no such account: the answer tells
    nobody whether the code exists."""
    firma = hmac.new(settings.SECRET_KEY.encode(), codice.encode(), hashlib.sha256)
    return f"{firma.hexdigest()[:16]}@{DOMINIO}"


def indirizzo_per_codice(codice: str) -> str:
    """The address to log in with for a codice socio (today's code, DEC-530)."""
    from apps.anagrafica.models import Persona

    codice = codice.strip()
    persona = (
        Persona.objects.filter(codice_socio=codice, utente__isnull=False)
        .select_related("utente")
        .first()
    )
    if persona is not None and e_interno(persona.utente.email):
        return persona.utente.email
    return _finto(codice)


def branca_ammessa(persona) -> bool:
    """A ragazzo/a active in L/C or E/G and in no R/S unit (DEC-530)."""
    from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
    from apps.organizzazione.models import Branca

    branche = {
        a.unita.branca
        for a in Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO)
        .select_related("unita")
    }
    return bool(branche) and branche <= {Branca.LC, Branca.EG}


def da_aggiungere(persona) -> bool:
    """An account without an email of someone now in R/S: the app asks for one (DEC-530)."""
    from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
    from apps.organizzazione.models import Branca

    if persona is None or not account_senza_email(persona):
        return False
    return any(
        a.unita.branca == Branca.RS
        for a in Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO)
        .select_related("unita")
    )


def aggiungi_email(request, utente, email: str) -> None:
    """An account without an email gives its own address (DEC-530): allauth sends the
    confirmation there; once confirmed it replaces the internal one (`email_confermata`)."""
    from allauth.account.models import EmailAddress
    from django.core.exceptions import ValidationError
    from django.core.validators import validate_email

    from .models import User

    email = User.objects.normalize_email(email.strip()).lower()
    validate_email(email)
    if e_interno(email):
        raise ValidationError("Scrivi la tua email.")
    if (
        User.objects.filter(email__iexact=email).exists()
        or EmailAddress.objects.filter(email__iexact=email, verified=True).exists()
    ):
        raise ValidationError("Questa email ha già un account: scrivine una tua.")
    EmailAddress.objects.add_new_email(request, utente, email)


def email_confermata(sender, request, email_address, **kwargs) -> None:
    """The ragazzo/a's own address, confirmed: it becomes the account's, the internal one
    goes (DEC-530). Nothing for the other accounts."""
    from allauth.account.models import EmailAddress

    utente = email_address.user
    if not e_interno(utente.email) or e_interno(email_address.email):
        return
    email_address.set_as_primary()
    EmailAddress.objects.filter(user=utente).exclude(pk=email_address.pk).delete()
    utente.refresh_from_db(fields=["email"])
    persona = getattr(utente, "persona", None)
    if persona is not None:
        from .servizi import email_nella_scheda

        email_nella_scheda(persona, utente)
