"""Opening an image that comes from a user or from outside: photo formats only, the size
checked on the header before anything is decoded, one error for whatever goes wrong."""

from math import ceil

from django.core.exceptions import ValidationError
from PIL import Image, ImageOps

FORMATI = ("JPEG", "PNG", "WEBP")
# A JPEG is decoded already reduced, so a phone photo of many pixels costs little; the other
# formats, and a progressive JPEG in part, take memory for the whole image.
PIXEL_JPEG = 110_000_000
PIXEL_JPEG_PROGRESSIVO = 50_000_000
PIXEL_ALTRI = 25_000_000
TROPPO_GRANDE = "L'immagine ha una risoluzione troppo alta: riducila e riprova."


def _massimo(immagine: Image.Image) -> int:
    if immagine.format not in ("JPEG", "MPO"):  # MPO: a JPEG with more pictures, as phones make
        return PIXEL_ALTRI
    return PIXEL_JPEG_PROGRESSIVO if immagine.info.get("progressive") else PIXEL_JPEG


def apri(file, messaggio: str, *, lato: int, formati: tuple[str, ...] = FORMATI) -> Image.Image:
    """The decoded image, turned as it was taken. `lato` is the longest side the caller keeps:
    a JPEG is read no larger than it needs, never smaller. `ValidationError` with `messaggio`
    if the file is not a readable image of `formati`."""
    try:
        immagine = Image.open(file, formats=formati)
        larghezza, altezza = immagine.size
        if larghezza * altezza > _massimo(immagine):
            raise ValidationError(TROPPO_GRANDE)
        scala = lato / max(larghezza, altezza)
        if scala < 1:
            immagine.draft(None, (ceil(larghezza * scala), ceil(altezza * scala)))
        immagine.load()
        ImageOps.exif_transpose(immagine, in_place=True)
    except ValidationError:
        raise
    except Image.DecompressionBombError as errore:
        raise ValidationError(TROPPO_GRANDE) from errore
    # A damaged file makes Pillow raise many kinds of errors (OSError, SyntaxError,
    # ValueError, struct.error...): all of them mean the same to who uploaded it.
    except Exception as errore:
        raise ValidationError(messaggio) from errore
    return immagine
