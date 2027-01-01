"""Important messages after an update (DEC-610): written on purpose for the news that ask
to do something or change a lot, shown after the login to whom they are for, until they say
they have understood. Text and recipients are decided by the maintainer at each release."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date

from django.utils import timezone

from apps.accounts.models import User
from apps.permessi import policy

from .models import MessaggioLetto


@dataclass(frozen=True)
class Messaggio:
    # Never changed nor used again: it is what `MessaggioLetto` remembers.
    codice: str
    # Who got an account from this day on never sees it.
    dal: date
    titolo: str
    testo: str
    destinatari: Callable[[User], bool]
    link: str = ""
    testo_link: str = ""


MESSAGGI: tuple[Messaggio, ...] = (
    Messaggio(
        codice="conferma-capi-campo",
        dal=date(2027, 1, 1),
        titolo="Capi: confermate che partecipate",
        testo=(
            "Prima di un campo o di un'uscita, ogni capo che parte conferma che partecipa, "
            "dalla pagina dell'evento. Solo così la sua scheda sanitaria si può leggere durante "
            "l'evento ed entra nella busta per l'ospedale."
        ),
        destinatari=policy.e_capo_censito,
        link="/eventi",
        testo_link="Vai agli eventi",
    ),
)


def _per(utente: User, candidati: Iterable[Messaggio]) -> list[Messaggio]:
    """Those of `candidati` that are for this account, read or not."""
    iscritto_il = timezone.localdate(utente.date_joined)
    return [m for m in candidati if iscritto_il < m.dal and m.destinatari(utente)]


def da_leggere(utente: User) -> list[Messaggio]:
    """Not read yet, oldest first: who skipped more versions sees them together."""
    letti = set(MessaggioLetto.objects.filter(utente=utente).values_list("codice", flat=True))
    suoi = _per(utente, (m for m in MESSAGGI if m.codice not in letti))
    return sorted(suoi, key=lambda m: m.dal)


def segna_letto(utente: User, codice: str) -> bool:
    """False for an unknown message or one not for this account. Safe to repeat, also by two
    requests at once: the unique constraint keeps one row."""
    if not _per(utente, (m for m in MESSAGGI if m.codice == codice)):
        return False
    MessaggioLetto.objects.get_or_create(utente=utente, codice=codice)
    return True
