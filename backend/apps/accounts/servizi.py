"""Invitation delivery (DEC-21, DEC-25)."""

from django.conf import settings

from apps.impostazioni.email import invia

from .models import Invito, User


def link_invito(invito: Invito) -> str:
    return f"{settings.FRONTEND_URL}/invito/{invito.token}"


def invia_invito(invito: Invito) -> None:
    """Email the invitation link; the text names the person the account is for. Every
    account has its own address, a child's too (refines DEC-25, see api.crea_invito)."""
    invia(
        "invito",
        {
            "Persona": f"{invito.persona.nome} {invito.persona.cognome}",
            "Link": link_invito(invito),
            "Scadenza": invito.scadenza.astimezone().strftime("%d/%m/%Y"),
        },
        [invito.email],
    )


def account_da_collegare(email: str) -> User | None:
    """The active account with this address and no person: since a registration never links
    who the app already knows (DEC-573), an invitation to it links the person (DEC-575)."""
    from apps.permessi.policy import EMAIL_VISIONE

    return (
        User.objects.filter(email__iexact=email, is_active=True, persona__isnull=True)
        .exclude(email=EMAIL_VISIONE)
        .first()
    )


def email_occupata(email: str) -> bool:
    """An account has this address and an invitation cannot link it."""
    return User.objects.filter(email__iexact=email).exists() and account_da_collegare(email) is None


# --- Several invitations at once (DEC-308) ---------------------------------------------------


MOTIVO_MINORENNE = "è minorenne: mandale il link personale"


def perche_non_invitabile(user, persona) -> str | None:
    """Why `persona` cannot get an invitation in a bulk sending, None if they can: only
    parents and adults with an email of their own, with no account and no invitation
    still valid. Minors get the personal link (DEC-309)."""
    from apps.anagrafica.models import Persona, RelazioneTutela
    from apps.permessi import policy

    if not policy.puo_invitare(user, persona):
        if policy.solo_i_capigruppo_invitano(persona):
            return "è capo o ha un incarico nel gruppo: la invitano i capigruppo"
        return "non puoi invitarla"
    if persona.utente_id is not None:
        return "ha già un account"
    if not persona.email:
        return "non ha un'email"
    genitore = RelazioneTutela.objects.filter(tutore=persona).exists()
    if not genitore:
        if persona.eta() is None:
            return "manca la data di nascita"
        if persona.e_minorenne():
            return MOTIVO_MINORENNE
    if any(i.valido for i in persona.inviti.all()):
        return "ha già un invito valido"
    if email_occupata(persona.email):
        return "la sua email è già di un altro account"
    altri = list(Persona.objects.exclude(pk=persona.pk).filter(email__iexact=persona.email))
    if altri:
        return f"la sua email è anche {con_chi_condivide(persona, altri)}"
    return None


def email_nella_scheda(persona, da) -> None:
    """The account's email becomes the person's (DEC-548): a correction to take to BuonaStrada.
    Not the internal address of who has no email (DEC-530), nor one of another person."""
    from django.core.exceptions import ValidationError

    from apps.anagrafica.servizi import correggi_campo

    from .senza_email import e_interno

    email = persona.utente.email if persona.utente_id else ""
    if not email or e_interno(email) or email.casefold() == persona.email.casefold():
        return
    try:
        correggi_campo(persona, "email", email, richiesta_da=da)
    except ValidationError:
        return  # another person has it: theirs stays
    persona.refresh_from_db(fields=["email"])


# Who else has the same email, without naming them (DEC-451): the capo may not see that person.
def con_chi_condivide(persona, altri) -> str:
    from apps.anagrafica.models import RelazioneTutela

    figli = set(RelazioneTutela.objects.filter(tutore=persona).values_list("minore_id", flat=True))
    genitori = set(
        RelazioneTutela.objects.filter(minore=persona).values_list("tutore_id", flat=True)
    )
    stesso_nome = [
        a
        for a in altri
        if a.nome.casefold() == persona.nome.casefold()
        and a.cognome.casefold() == persona.cognome.casefold()
    ]
    if stesso_nome:
        return "di un'altra scheda con lo stesso nome (forse un doppione da correggere)"
    if any(a.pk in figli for a in altri):
        return "di un figlio o una figlia"
    if any(a.pk in genitori for a in altri):
        return "di un genitore"
    altri_genitori = set(
        RelazioneTutela.objects.filter(minore_id__in=figli)
        .exclude(tutore=persona)
        .values_list("tutore_id", flat=True)
    )
    if any(a.pk in altri_genitori for a in altri):
        return "dell'altro genitore"
    return "di un'altra persona"


def invita_molti(user, persone) -> tuple[list, list[tuple[object, str]]]:
    """Invite each person who may be invited; the others are skipped with the reason.
    The emails go out a few at a time (DEC-311)."""
    invitati, saltati = [], []
    for persona in persone:
        motivo = perche_non_invitabile(user, persona)
        if motivo:
            saltati.append((persona, motivo))
            continue
        invito = Invito(email=persona.email, persona=persona, creato_da=user)
        invito.full_clean()
        invito.save()
        invia_invito(invito)
        invitati.append(persona)
    return invitati, saltati
