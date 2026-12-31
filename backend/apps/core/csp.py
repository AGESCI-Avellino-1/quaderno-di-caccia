"""What the browsers report about the Content-Security-Policy: a line in the log with the rule and
the origin of what was refused, never whole addresses (they may carry a secret)."""

import json
import logging
import re
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)
MASSIMO = 10_000  # bytes read of a report


def _origine(indirizzo: str) -> str:
    try:
        parti = urlsplit(indirizzo)
    except ValueError:
        return "?"
    # "inline", "eval", "data": the browser gives the word alone.
    testo = f"{parti.scheme}://{parti.hostname}" if parti.hostname else indirizzo.split(":")[0]
    return re.sub(r"[^\w.:/-]", "", testo)[:80] or "?"


def registra(corpo: bytes) -> None:
    try:
        rapporto = json.loads(corpo[:MASSIMO])["csp-report"]
        regola = str(rapporto.get("effective-directive") or rapporto.get("violated-directive"))
        fermato = _origine(str(rapporto.get("blocked-uri") or ""))
    except ValueError, KeyError, TypeError, AttributeError:
        return
    logger.warning("CSP: %s da %s", re.sub(r"[^\w-]", "", regola)[:40], fermato)
