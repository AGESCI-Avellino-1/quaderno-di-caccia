"""How often something may be asked: by one person, when it costs the group (`limita`), and at the
public addresses (`limiti`). Far above what a family does; the counts are in the cache."""

from ninja.errors import HttpError
from ninja.throttling import AnonRateThrottle, AuthRateThrottle, BaseThrottle, UserRateThrottle


def limita(request, cosa: str, quante: str) -> None:
    """`quante`: as ninja's rates, "30/h". Past it a 429, until the oldest ones are far enough."""
    limite = UserRateThrottle(quante)
    limite.scope = cosa
    if not limite.allow_request(request):
        raise HttpError(
            429, "Hai mandato molte richieste in poco tempo: aspetta un po' (al massimo un'ora)."
        )


def limiti(pagine: str, anonimi: str, utenti: str | None = None) -> list[BaseThrottle]:
    """The limits of one group of public addresses, each with its own count. Ninja keeps one
    count per client for every AnonRateThrottle, whatever its rate: without a scope of their own
    a family's calendars would use up the sign-ups to the waiting list."""
    regole: list[BaseThrottle] = [AnonRateThrottle(anonimi)]
    if utenti:
        regole.append(AuthRateThrottle(utenti))
    for regola in regole:
        regola.scope = f"{pagine}_{regola.scope}"
    return regole
