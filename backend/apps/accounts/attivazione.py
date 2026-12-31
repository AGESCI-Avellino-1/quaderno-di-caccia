"""A ragazzo's personal link to create their account (DEC-309).

The staff of the unit, the capigruppo or the capo squadriglia generate it and send it by
any channel (WhatsApp, by voice…): it carries the codice socio (not sensitive) and a random
secret. Who opens it confirms the birth date and writes their own email; the app sends
there an ordinary invitation, so the address is confirmed by opening it, and the account
is created as with every invitation. The link is spent, and the parents are told, when the
account is created (`adapters.collega_invito`); until then another address may replace a
mistyped one.

Without an email (DEC-530, L/C and E/G only): the invitation goes to an internal address and
its link is returned to who opened the personal link, who goes on at once. A ragazzo/a who
already has such an account gets, from a new personal link, a new password instead: the
capo squadriglia cannot generate that one, the parents are told by email and it stays among
the actions on the accounts (DEC-576)."""

import hashlib
import secrets
from datetime import date, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.impostazioni.email import invia

from . import senza_email
from .models import AzioneAccount, Invito, LinkAttivazione, MetodoVerificaGenitore, User
from .servizi import email_occupata

VALIDITA = timedelta(days=30)
# Wrong birth dates before the link is void.
DATE_MASSIME = 5
# Links generated for the same person in a day (DEC-576): each one gives new attempts on the
# birth date. [da verificare] the number.
LINK_AL_GIORNO = 5
# Addresses written with one link: the answers tell which ones have an account already.
INDIRIZZI_MASSIMI = 10


class LinkNonValido(Exception):
    """Said as it is to who opened the link."""


def _impronta(segreto: str) -> str:
    return hashlib.sha256(segreto.encode()).hexdigest()


def link(codice_socio: str, segreto: str) -> str:
    return f"{settings.FRONTEND_URL}/attiva/{codice_socio}/{segreto}"


@transaction.atomic
def genera(persona, da) -> tuple[str, LinkAttivazione]:
    """A new link for `persona`; the previous ones stop working. The link is shown once:
    the server keeps only the fingerprint of its secret."""
    if not persona.codice_socio:
        raise LinkNonValido("Manca il codice socio: il link si genera dopo l'iscrizione.")
    adesso = timezone.now()
    # One at a time on the same person, so that the count holds.
    type(persona).objects.select_for_update().get(pk=persona.pk)
    if (
        LinkAttivazione.objects.filter(
            persona=persona, creato_il__gt=adesso - timedelta(days=1)
        ).count()
        >= LINK_AL_GIORNO
    ):
        raise LinkNonValido(
            f"Per oggi sono già stati generati {LINK_AL_GIORNO} link per questa persona: "
            "riprova domani."
        )
    LinkAttivazione.objects.filter(
        persona=persona, usato_il__isnull=True, annullato_il__isnull=True
    ).update(annullato_il=adesso)
    segreto = secrets.token_urlsafe(24)
    voce = LinkAttivazione.objects.create(
        persona=persona, impronta=_impronta(segreto), scadenza=adesso + VALIDITA, creato_da=da
    )
    return link(persona.codice_socio, segreto), voce


def attivo(persona) -> LinkAttivazione | None:
    return next(
        (
            v
            for v in LinkAttivazione.objects.filter(persona=persona).order_by("-creato_il")
            if v.valido
        ),
        None,
    )


def _trova(codice_socio: str, segreto: str) -> LinkAttivazione:
    voce = (
        LinkAttivazione.objects.select_related("persona__utente", "creato_da")
        .filter(impronta=_impronta(segreto), persona__codice_socio=codice_socio)
        .first()
    )
    if (
        voce is None
        or not voce.valido
        or (
            voce.persona.utente_id is not None and not senza_email.account_senza_email(voce.persona)
        )
        or not _eta_ammessa(voce.persona)
        or not _autore_ammesso(voce)
    ):
        raise LinkNonValido(
            "Questo link non vale più: chiedi ai tuoi capi o al capo squadriglia di mandartene "
            "uno nuovo."
        )
    return voce


def _eta_ammessa(persona) -> bool:
    """Under 14 the mark (and the feature) must still be there when the link is used
    (DEC-519): taken away, the link stops."""
    from apps.permessi.policy import autoiscrizione_consentita

    eta = persona.eta()
    return eta is None or eta >= 14 or autoiscrizione_consentita(persona)


def _autore_ammesso(voce: LinkAttivazione) -> bool:
    """A link that changes the password of an account must come from who may give one today
    (DEC-576): not one the capo squadriglia made before the account was there."""
    from apps.permessi.policy import puo_generare_link_attivazione

    if voce.persona.utente_id is None:
        return True
    autore = voce.creato_da
    return (
        autore is not None
        and autore.is_active
        and puo_generare_link_attivazione(autore, voce.persona)
    )


def controlla(codice_socio: str, segreto: str) -> LinkAttivazione:
    """The link is good: who it is for (the first name only is shown)."""
    return _trova(codice_socio, segreto)


def nuova_password(voce: LinkAttivazione) -> bool:
    """The link gives a new password to an account without an email (DEC-530)."""
    return senza_email.account_senza_email(voce.persona)


def senza_email_possibile(voce: LinkAttivazione) -> bool:
    return voce.persona.utente_id is None and senza_email.branca_ammessa(voce.persona)


def _controlla_data(voce: LinkAttivazione, data_nascita: date) -> None:
    """Compared and counted under lock: requests sent together get no attempts more."""
    giusta = voce.persona.data_nascita == data_nascita
    with transaction.atomic():
        voce = LinkAttivazione.objects.select_for_update().get(pk=voce.pk)
        if not voce.valido:
            raise LinkNonValido("Questo link non vale più: chiedine uno nuovo.")
        if giusta:
            return
        voce.date_sbagliate += 1
        if voce.date_sbagliate >= DATE_MASSIME:
            voce.annullato_il = timezone.now()
        voce.save(update_fields=["date_sbagliate", "annullato_il", "aggiornato_il"])
    raise _DataSbagliata(voce)


@transaction.atomic
def _conta_indirizzo(voce: LinkAttivazione) -> None:
    """On its own, before looking at the address: a refused one counts too."""
    voce = LinkAttivazione.objects.select_for_update().get(pk=voce.pk)
    if voce.indirizzi_provati >= INDIRIZZI_MASSIMI:
        raise LinkNonValido(
            "Con questo link sono già stati provati troppi indirizzi: chiedine uno nuovo."
        )
    voce.indirizzi_provati += 1
    voce.save(update_fields=["indirizzi_provati", "aggiornato_il"])


def usa(
    codice_socio: str, segreto: str, data_nascita: date, email: str, senza: bool = False
) -> Invito:
    voce = _trova(codice_socio, segreto)
    if voce.persona.utente_id is not None:
        raise LinkNonValido("Hai già l'account: con questo link scegli una nuova password.")
    _controlla_data(voce, data_nascita)
    if senza:
        return _crea_invito_senza_email(voce)
    _conta_indirizzo(voce)
    return _crea_invito(voce, email)


@transaction.atomic
def _crea_invito_senza_email(voce: LinkAttivazione) -> Invito:
    """No email (DEC-530): an invitation to an internal address, not sent; who opened the
    link goes on with it at once. A pending invitation to another address (a wrong or
    made-up one) stops working."""
    voce = LinkAttivazione.objects.select_for_update().select_related("persona").get(pk=voce.pk)
    if not voce.valido:
        raise LinkNonValido("Questo link non vale più: chiedine uno nuovo.")
    persona = voce.persona
    if not senza_email.branca_ammessa(persona):
        raise LinkNonValido(
            "Senza email si entra solo da lupetti, coccinelle, esploratori e guide: "
            "scrivi la tua email."
        )
    Invito.objects.filter(persona=persona, usato_il__isnull=True).update(scadenza=timezone.now())
    invito = Invito(
        email=senza_email.nuovo_indirizzo(),
        persona=persona,
        creato_da=voce.creato_da,
        da_link=voce,
    )
    if invito.richiede_consenso_genitore():
        invito.consenso_genitore_il = persona.autoiscrizione_il
        invito.consenso_genitore_metodo = MetodoVerificaGenitore.MODULO_FIRMATO
    invito.save()
    return invito


def cambia_password(codice_socio: str, segreto: str, data_nascita: date, password: str) -> None:
    """A new password for an account without an email, from a new personal link (DEC-530).
    The link is spent, the change is written down and the parents are told (DEC-576)."""
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError

    voce = _trova(codice_socio, segreto)
    if not nuova_password(voce):
        raise LinkNonValido("Questo link serve a creare l'account.")
    _controlla_data(voce, data_nascita)
    utente = voce.persona.utente
    try:
        validate_password(password, utente)
    except ValidationError as errore:
        raise LinkNonValido(" ".join(errore.messages)) from errore
    with transaction.atomic():
        voce = LinkAttivazione.objects.select_for_update().get(pk=voce.pk)
        if not voce.valido:
            raise LinkNonValido("Questo link non vale più: chiedine uno nuovo.")
        utente.set_password(password)
        utente.save(update_fields=["password"])
        voce.usato_il = timezone.now()
        voce.save(update_fields=["usato_il", "aggiornato_il"])
        AzioneAccount.objects.create(
            account_id=utente.pk,
            email=utente.email,
            tipo=AzioneAccount.Tipo.PASSWORD_DA_LINK,
            motivo="Con un nuovo link personale",
            fatta_da=voce.creato_da,
        )
    indirizzi = _indirizzi_genitori(voce.persona)
    if indirizzi:
        invia(
            "password_figlio",
            {
                "Ragazzo": f"{voce.persona.nome} {voce.persona.cognome}",
                "Capo": _nome(voce.creato_da),
            },
            indirizzi,
        )


def _nome(utente) -> str:
    persona = getattr(utente, "persona", None)
    return f"{persona.nome} {persona.cognome}" if persona else "un capo del gruppo"


@transaction.atomic
def _crea_invito(voce: LinkAttivazione, email: str) -> Invito:
    voce = LinkAttivazione.objects.select_for_update().select_related("persona").get(pk=voce.pk)
    if not voce.valido:
        raise LinkNonValido("Questo link non vale più: chiedine uno nuovo.")
    persona = voce.persona
    email = User.objects.normalize_email(email.strip())
    if not email or "@" not in email:
        raise LinkNonValido("Scrivi la tua email.")
    if email_occupata(email):
        raise LinkNonValido("Questa email ha già un account: scrivine una tua.")
    from apps.anagrafica.models import Persona

    if Persona.objects.exclude(pk=persona.pk).filter(email__iexact=email).exists():
        raise LinkNonValido(
            "Questa email è di un'altra persona (per esempio un genitore): serve un'email tua."
        )
    # A mistyped address: the new one replaces it. The link is spent when the account is
    # created (adapters.collega_invito).
    Invito.objects.filter(da_link=voce, usato_il__isnull=True).update(scadenza=timezone.now())
    invito = Invito(email=email, persona=persona, creato_da=voce.creato_da, da_link=voce)
    if invito.richiede_consenso_genitore():
        # Under 14: the parents' written authorisation, marked by a capo (DEC-24, DEC-519).
        invito.consenso_genitore_il = persona.autoiscrizione_il
        invito.consenso_genitore_metodo = MetodoVerificaGenitore.MODULO_FIRMATO
    invito.save()
    from .servizi import link_invito

    invia(
        "attivazione_account",
        {
            "Nome": persona.nome,
            "Link": link_invito(invito),
            "Scadenza": invito.scadenza.astimezone().strftime("%d/%m/%Y"),
        },
        [email],
    )
    return invito


class _DataSbagliata(LinkNonValido):
    def __init__(self, voce: LinkAttivazione):
        rimasti = DATE_MASSIME - voce.date_sbagliate
        super().__init__(
            "La data di nascita non corrisponde."
            + (
                f" Puoi riprovare ancora {rimasti} volte."
                if rimasti > 1
                else (
                    " Puoi riprovare ancora una volta."
                    if rimasti == 1
                    else " Il link non vale più: chiedine uno nuovo."
                )
            )
        )


def _indirizzi_genitori(persona) -> set[str]:
    from apps.anagrafica.models import RelazioneTutela

    indirizzi = set()
    for tutela in RelazioneTutela.objects.filter(
        minore=persona, responsabilita_genitoriale=True
    ).select_related("tutore__utente"):
        tutore = tutela.tutore
        indirizzo = tutore.utente.email if tutore.utente_id else tutore.email
        if indirizzo:
            indirizzi.add(indirizzo)
    return indirizzi


def avvisa_genitori(persona) -> None:
    """The ragazzo created their account from the personal link (DEC-309)."""
    indirizzi = _indirizzi_genitori(persona)
    if indirizzi:
        invia("account_figlio", {"Ragazzo": f"{persona.nome} {persona.cognome}"}, indirizzi)
