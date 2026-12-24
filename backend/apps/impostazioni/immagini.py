"""Images uploaded into a formatted text: turned as they were taken, reduced and re-encoded,
so the metadata (the place of a photo, for one) are gone (DEC-250, DEC-545)."""

import io

from django.core.exceptions import ValidationError
from PIL import Image, ImageOps, UnidentifiedImageError

LATO_MASSIMO = 1200
PESO_MASSIMO = 1024 * 1024
CARICATA_MASSIMA = 10 * 1024 * 1024


def riduci(file) -> tuple[bytes, str, str]:
    """The image's bytes, type and extension: PNG only when it has transparency."""
    if file.size > CARICATA_MASSIMA:
        raise ValidationError("L'immagine è troppo grande: al massimo 10 MB.")
    try:
        immagine = Image.open(file)
        immagine.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as errore:
        raise ValidationError("Carica un'immagine PNG o JPEG.") from errore
    immagine = ImageOps.exif_transpose(immagine)
    immagine.thumbnail((LATO_MASSIMO, LATO_MASSIMO))
    buffer = io.BytesIO()
    if immagine.mode in ("RGBA", "LA", "P"):
        immagine.convert("RGBA").save(buffer, "PNG", optimize=True)
        tipo, estensione = "image/png", "png"
    else:
        immagine.convert("RGB").save(buffer, "JPEG", quality=85, optimize=True)
        tipo, estensione = "image/jpeg", "jpg"
    if buffer.tell() > PESO_MASSIMO:
        raise ValidationError("L'immagine resta sopra 1 MB anche ridotta: usane una più leggera.")
    return buffer.getvalue(), tipo, estensione
