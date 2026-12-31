"""Writing Excel files with openpyxl: what people typed goes in as text."""

from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE, Cell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet


def scrivi_cella(cella: Cell, valore) -> None:
    """A text stays text, also when it looks like a formula, without the control characters
    openpyxl refuses; numbers, dates and the rest keep their type."""
    if isinstance(valore, str):
        cella.value = ILLEGAL_CHARACTERS_RE.sub("", valore)
        cella.data_type = "s"
    else:
        cella.value = valore


def scrivi(foglio: Worksheet, valori, grassetto: bool = False, colore: str = "") -> None:
    """One row after the last one written."""
    numero = foglio.max_row + 1 if foglio["A1"].value is not None else 1
    for colonna, valore in enumerate(valori, start=1):
        cella = foglio.cell(numero, colonna)
        scrivi_cella(cella, valore)
        cella.font = Font(bold=grassetto)
        if colore:
            cella.fill = PatternFill("solid", fgColor=colore)
        cella.alignment = Alignment(vertical="top", wrap_text=isinstance(valore, str))


def aggiungi(foglio: Worksheet, valori) -> None:
    """`foglio.append` with the same care for texts, and no style of its own."""
    foglio.append([ILLEGAL_CHARACTERS_RE.sub("", v) if isinstance(v, str) else v for v in valori])
    for cella in foglio[foglio.max_row]:
        if isinstance(cella.value, str):
            cella.data_type = "s"
