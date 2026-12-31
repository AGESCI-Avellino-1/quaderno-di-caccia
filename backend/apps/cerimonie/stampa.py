"""An entry of the book as a PDF (DEC-437, the totem ceremony's since DEC-416): a plain sheet,
never stored. Longer than one page, every page says «Pagina x di y» (DEC-445)."""

import io
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from apps.core.testo_pdf import MARGINE, TITOLO, flowable_del_testo


class _ConNumeri(Canvas):
    """Keeps the pages until the end, when their number is known: «Pagina x di y» at the
    bottom right of each, only when there is more than one."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pagine: list[dict] = []

    def showPage(self) -> None:
        self._pagine.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        totale = len(self._pagine)
        for stato in self._pagine:
            self.__dict__.update(stato)
            if totale > 1:
                larghezza = self._pagesize[0]
                self.setFont("Helvetica", 8)
                self.drawRightString(
                    larghezza - MARGINE, 9 * mm, f"Pagina {self._pageNumber} di {totale}"
                )
            super().showPage()
        super().save()


def pdf_voce(titolo: str, html: str) -> bytes:
    uscita = io.BytesIO()
    documento = SimpleDocTemplate(
        uscita,
        pagesize=A4,
        leftMargin=MARGINE,
        rightMargin=MARGINE,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        title=titolo,
    )
    documento.build(
        [Paragraph(escape(titolo), TITOLO), Spacer(1, 5 * mm), *flowable_del_testo(html)],
        canvasmaker=_ConNumeri,
    )
    return uscita.getvalue()
