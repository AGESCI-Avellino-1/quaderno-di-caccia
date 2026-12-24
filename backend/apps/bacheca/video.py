"""The video of a notice: a public link of Google Drive, nothing else (DEC-545). Only its
address is kept; the app never asks Google anything."""

import re
from urllib.parse import parse_qs, urlsplit

from django.core.exceptions import ValidationError

_CODICE = re.compile(r"^[A-Za-z0-9_-]{10,100}$")
_PERCORSO = re.compile(r"^/file/(?:u/\d+/)?d/([^/]+)(?:/|$)")


def indirizzo(link: str) -> str:
    """The link as it is kept, whatever the form it was copied in; empty stays empty."""
    link = link.strip()
    if not link:
        return ""
    try:
        parti = urlsplit(link)
        parametri = parse_qs(parti.query)
    except ValueError:
        parti, parametri = urlsplit(""), {}
    trovato = _PERCORSO.match(parti.path)
    if trovato:
        codice = trovato.group(1)
    elif parti.path in ("/open", "/uc"):
        codice = parametri.get("id", [""])[0]
    else:
        codice = ""
    if parti.scheme != "https" or parti.netloc != "drive.google.com" or not _CODICE.match(codice):
        raise ValidationError(
            "Il link del video non è di Google Drive: su Drive tocca «Condividi» e poi «Copia link»."
        )
    # Older files need this key too.
    chiave = parametri.get("resourcekey", [""])[0]
    coda = f"?resourcekey={chiave}" if _CODICE.match(chiave) else ""
    return f"https://drive.google.com/file/d/{codice}/view{coda}"


def riquadro(video: str) -> str:
    """The address of Google's player, for the box in the notice."""
    return video.replace("/view", "/preview", 1)
