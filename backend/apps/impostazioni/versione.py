"""The version installed on this server (DEC-380): the one in pyproject.toml, which every
release sets and the image carries. The PWA compares it with its own.

The PWA also tells which version it is, at every request (DEC-611)."""

import re
import tomllib
from functools import lru_cache

from django.conf import settings

INTESTAZIONE_VERSIONE = "X-QdC-Versione"
# Below it the app must be updated (DEC-611). Raised by hand at a release, only when the
# maintainer decides it.
VERSIONE_MINIMA = "2.39.0"
FORMATO = re.compile(r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}")


def versione_app(request) -> str:
    """The version of the app making this request; "" when it does not say, or not as X.Y.Z."""
    versione = request.headers.get(INTESTAZIONE_VERSIONE, "")
    return versione if FORMATO.fullmatch(versione) else ""


def numeri(versione: str) -> tuple[int, ...]:
    """To compare by number: 2.9.0 comes before 2.10.0."""
    return tuple(int(n) for n in versione.split("."))


def inferiore(a: str, b: str) -> bool:
    """Whether `a` is older than `b`; False when either is not X.Y.Z."""
    if not (FORMATO.fullmatch(a) and FORMATO.fullmatch(b)):
        return False
    return numeri(a) < numeri(b)


@lru_cache(maxsize=1)
def versione_server() -> str:
    try:
        progetto = tomllib.loads((settings.BASE_DIR / "pyproject.toml").read_text())
        return progetto["project"]["version"]
    except OSError, KeyError, tomllib.TOMLDecodeError:
        return ""
