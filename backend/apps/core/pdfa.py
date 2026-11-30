"""PDF/A-2b for the documents kept over time, so far the receipts (DEC-442).

PDF/A wants every font inside the file: reportlab's standard fonts (Helvetica) are not
embedded, so these documents use Titillium Web, the app's font, from `data/font/` (SIL
OFL, as in the PWA), also as the document's `initialFontName` (reportlab otherwise starts
every page with Helvetica). reportlab draws the page; pikepdf adds what PDF/A needs (the sRGB
output intent, the XMP metadata) and validates the bytes it writes, refusing a file that
does not conform.
"""

import io
from functools import cache
from pathlib import Path

import pikepdf
import pikepdf.pdfa
from fontTools.ttLib import TTFont as FontTools
from reportlab.lib.fonts import addMapping
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

CARTELLA = Path(__file__).resolve().parents[2] / "data" / "font"
FONT = "TitilliumWeb"
GRASSETTO = "TitilliumWeb-Bold"
CORSIVO = "TitilliumWeb-Italic"
GRASSETTO_CORSIVO = "TitilliumWeb-BoldItalic"


def registra_font() -> None:
    """Once per process: the family, so that `<b>` and `<i>` in a Paragraph use it."""
    if FONT in pdfmetrics.getRegisteredFontNames():
        return
    for nome, file in (
        (FONT, "TitilliumWeb-Regular.ttf"),
        (GRASSETTO, "TitilliumWeb-Bold.ttf"),
        (CORSIVO, "TitilliumWeb-Italic.ttf"),
        (GRASSETTO_CORSIVO, "TitilliumWeb-BoldItalic.ttf"),
    ):
        pdfmetrics.registerFont(TTFont(nome, CARTELLA / file))
    for grassetto, corsivo, nome in (
        (0, 0, FONT),
        (1, 0, GRASSETTO),
        (0, 1, CORSIVO),
        (1, 1, GRASSETTO_CORSIVO),
    ):
        addMapping(FONT, grassetto, corsivo, nome)


@cache
def _caratteri() -> frozenset[int]:
    """The characters every style of the font draws."""
    insieme = None
    for file in CARTELLA.glob("TitilliumWeb-*.ttf"):
        cmap = set(FontTools(file).getBestCmap())
        insieme = cmap if insieme is None else insieme & cmap
    return frozenset(insieme or ())


def disegnabile(testo: str) -> str:
    """A character the font lacks (Cyrillic, an emoji…) becomes «?»: PDF/A forbids text
    without its glyph, and the receipt must always go out (maintainer, DEC-442). Line
    breaks and tabs stay."""
    caratteri = _caratteri()
    return "".join(c if ord(c) in caratteri or c in "\n\t" else "?" for c in testo)


def in_pdfa(contenuto: bytes) -> bytes:
    """The same document as PDF/A-2b; `pikepdf.pdfa.PdfaError` if it cannot conform."""
    uscita = io.BytesIO()
    with pikepdf.open(io.BytesIO(contenuto)) as pdf:
        for pagina in pdf.pages:
            # reportlab writes an empty page transition (a slide-show effect): allowed by
            # PDF/A, but the validator approves only what it knows, so it goes.
            if pikepdf.Name.Trans in pagina.obj:
                del pagina.obj[pikepdf.Name.Trans]
        pikepdf.pdfa.save(pdf, uscita, "2b")
    return uscita.getvalue()
