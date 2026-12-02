"""The branch an item of the ScoutShop belongs to, read from its name (DEC-496): the shop
has no field for it. Checked on the whole catalog of 02/12/2026 (210 items): every
specialità and brevetto names its branch; 52 items (flags, socks, the promise badge…) are
for everyone and get none."""

import re

from apps.organizzazione.models import Branca

REGOLE = (
    (Branca.LC, re.compile(r"\bl/c\b|lupett|coccinell|sestiglia|\bbranco\b|\bcerchio\b")),
    (Branca.EG, re.compile(r"\be/g\b|\beg\b|squadriglia|\breparto\b|\btappa\b")),
    (Branca.RS, re.compile(r"\br/s\b|\bclan\b|\bfuoco\b|\brover\b|\bscolt")),
)


def branca_articolo(nome: str) -> str | None:
    """The one branch named, or None for an item of every branch (or of more than one)."""
    testo = nome.lower()
    trovate = [branca for branca, regola in REGOLE if regola.search(testo)]
    return trovate[0].value if len(trovate) == 1 else None
