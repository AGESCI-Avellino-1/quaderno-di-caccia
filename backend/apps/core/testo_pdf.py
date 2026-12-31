"""The editor's HTML as reportlab flowables, for every print made from a text (DEC-322)."""

import re
from html.parser import HTMLParser
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    ListFlowable,
    ListItem,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from apps.impostazioni.html import NOTA, RISALTO

MARGINE = 18 * mm
LARGHEZZA = A4[0] - 2 * MARGINE
TITOLO = ParagraphStyle("titolo", fontName="Helvetica-Bold", fontSize=14, leading=18, spaceAfter=2)
SOTTOTITOLO = ParagraphStyle("sottotitolo", fontName="Helvetica", fontSize=9, leading=12)
TESTO = ParagraphStyle("testo", fontName="Helvetica", fontSize=10, leading=14, spaceAfter=6)
CELLA = ParagraphStyle("cella", fontName="Helvetica", fontSize=9, leading=12)
STILI_TITOLO = {
    "h2": ParagraphStyle(
        "h2", fontName="Helvetica-Bold", fontSize=12, leading=16, spaceBefore=6, spaceAfter=4
    ),
    "h3": ParagraphStyle(
        "h3", fontName="Helvetica-Bold", fontSize=10.5, leading=14, spaceBefore=4, spaceAfter=3
    ),
    # Titolo 3 of the editor (DEC-441).
    "h4": ParagraphStyle(
        "h4", fontName="Helvetica-Bold", fontSize=10, leading=13, spaceBefore=3, spaceAfter=2
    ),
}
# The editor's styles (DEC-441), with the colours an email gets (`impostazioni.html`).
INDACO, GRIGIO, GRIGIO_SCURO = "#462d7b", "#adb5bd", "#495057"
STILE_NOTA = {"fontSize": 8.5, "leading": 11, "textColor": "#6c757d"}
STILE_CITAZIONE = {"fontName": "Helvetica-Oblique", "textColor": GRIGIO_SCURO}
ALLINEAMENTI = {"left": 0, "center": 1, "right": 2}
# What the editor's inline marks become in reportlab's own markup.
SEGNI = {"strong": "b", "b": "b", "em": "i", "i": "i", "u": "u", "s": "strike"}
# A link reportlab can write: a relative one would be taken for a place in the document.
_INDIRIZZO = re.compile(r"(?:https?|mailto):", re.IGNORECASE)
# Every tag of the markup but the line break; the text between them is already escaped.
_MARCHI = re.compile(r"<(?!br/>)[^>]*>")


def _paragrafo(markup: str, stile: ParagraphStyle) -> Paragraph | None:
    """The markup, or its text alone when reportlab refuses it (a paragraph inside bold,
    for instance)."""
    try:
        return Paragraph(markup, stile)
    except ValueError:
        semplice = _MARCHI.sub("", markup).strip()
        return Paragraph(semplice, stile) if semplice else None


class _Lettore(HTMLParser):
    """Turns the HTML the server cleaned (`impostazioni.html.pulisci`) into flowables. It
    handles what that whitelist lets through; anything else is only its text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elementi: list = []
        self._testo: list[str] = []
        self._blocco = "p"
        self._allineamento = 0
        self._liste: list[dict] = []
        self._tabella: list[list] | None = None
        self._riga: list | None = None
        self._cella = False
        # A paragraph's style (`RISALTO`, `NOTA`) and whether it is in a quotation.
        self._classe = ""
        self._citazione = False
        # The paragraphs of the open quotation: one line along all of them.
        self._citati: list[Paragraph] = []
        # For each open link, whether it was written as one.
        self._link: list[bool] = []

    def _stile(self) -> ParagraphStyle:
        base = STILI_TITOLO.get(self._blocco, TESTO)
        extra = {}
        if self._classe == NOTA:
            extra = STILE_NOTA
        if self._citazione:
            extra = {**extra, **STILE_CITAZIONE}
        nome = f"{base.name}-{self._allineamento}-{self._classe}-{self._citazione}"
        return ParagraphStyle(nome, base, alignment=self._allineamento, **extra)

    def _chiudi_testo(self) -> Paragraph | None:
        markup = "".join(self._testo).strip()
        self._testo = []
        return _paragrafo(markup, self._stile()) if markup else None

    def _aggiungi_paragrafo(self) -> None:
        paragrafo = self._chiudi_testo()
        if paragrafo is None:
            return
        if self._classe == RISALTO:
            self.elementi.append(_riquadro(paragrafo, INDACO, 3, "#f1edf7"))
        elif self._citazione:
            self._citati.append(paragrafo)
        else:
            self.elementi.append(paragrafo)

    def handle_starttag(self, tag: str, attrs: list) -> None:
        attributi = dict(attrs)
        if tag in SEGNI:
            self._testo.append(f"<{SEGNI[tag]}>")
        elif tag == "br":
            self._testo.append("<br/>")
        elif tag == "a":
            indirizzo = (attributi.get("href") or "").strip()
            self._link.append(bool(_INDIRIZZO.match(indirizzo)))
            apertura = f"<a href={quoteattr(indirizzo)}>" if self._link[-1] else ""
            self._testo.append(f"{apertura}<u>")
        elif tag in ("p", "h2", "h3", "h4"):
            if self._cella or self._liste:
                return
            self._aggiungi_paragrafo()
            self._blocco = tag
            stile = (attributi.get("style") or "").replace("text-align:", "").strip()
            self._allineamento = ALLINEAMENTI.get(stile, 0)
            self._classe = attributi.get("class") or ""
        elif tag == "blockquote":
            self._aggiungi_paragrafo()
            self._citazione = True
        elif tag == "hr":
            self._aggiungi_paragrafo()
            self.elementi.append(
                HRFlowable(width="100%", thickness=0.5, color=GRIGIO, spaceBefore=4, spaceAfter=8)
            )
        elif tag in ("ul", "ol"):
            if not self._liste:
                self._aggiungi_paragrafo()
            self._liste.append({"tipo": tag, "voci": []})
        elif tag == "li":
            self._blocco, self._allineamento = "p", 0
            self._testo = []
        elif tag == "table":
            self._aggiungi_paragrafo()
            self._tabella = []
        elif tag == "tr" and self._tabella is not None:
            self._riga = []
        elif tag in ("td", "th"):
            self._cella = True
            self._testo = ["<b>"] if tag == "th" else []

    def handle_endtag(self, tag: str) -> None:
        if tag in SEGNI:
            self._testo.append(f"</{SEGNI[tag]}>")
        elif tag == "a":
            scritto = self._link.pop() if self._link else False
            self._testo.append("</u></a>" if scritto else "</u>")
        elif tag in ("p", "h2", "h3", "h4"):
            if not (self._cella or self._liste):
                self._aggiungi_paragrafo()
                self._blocco, self._classe = "p", ""
        elif tag == "blockquote":
            self._aggiungi_paragrafo()
            self._citazione = False
            if self._citati:
                self.elementi.append(_riquadro(self._citati, GRIGIO, 2))
            self._citati = []
        elif tag == "li" and self._liste:
            paragrafo = self._chiudi_testo()
            if paragrafo is not None:
                self._liste[-1]["voci"].append(ListItem(paragrafo, leftIndent=12))
        elif tag in ("ul", "ol") and self._liste:
            lista = self._liste.pop()
            if not lista["voci"]:
                return
            piatta = ListFlowable(
                lista["voci"],
                bulletType="1" if lista["tipo"] == "ol" else "bullet",
                start=None if lista["tipo"] == "ol" else "•",
                leftIndent=14,
            )
            if self._liste:
                self._liste[-1]["voci"].append(ListItem(piatta, leftIndent=12))
            else:
                self.elementi.append(piatta)
        elif tag in ("td", "th") and self._riga is not None:
            if tag == "th":
                self._testo.append("</b>")
            markup = "".join(self._testo).strip()
            vuota = markup in ("", "<b></b>")
            self._riga.append("" if vuota else _paragrafo(markup, CELLA) or "")
            self._testo, self._cella = [], False
        elif tag == "tr" and self._tabella is not None and self._riga is not None:
            self._tabella.append(self._riga)
            self._riga = None
        elif tag == "table" and self._tabella is not None:
            self.elementi.append(self._chiudi_tabella())
            self._tabella = None

    def _chiudi_tabella(self):
        colonne = max((len(r) for r in self._tabella), default=0)
        if not colonne:
            return Spacer(1, 0)
        righe = [r + [""] * (colonne - len(r)) for r in self._tabella]
        tabella = Table(
            righe, colWidths=[LARGHEZZA / colonne] * colonne, repeatRows=0, splitInRow=1
        )
        tabella.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.25, "#999999"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        return tabella

    def handle_data(self, data: str) -> None:
        self._testo.append(escape(data))

    def close(self) -> None:
        super().close()
        self._aggiungi_paragrafo()


def _riquadro(paragrafi, colore: str, spessore: float, sfondo: str | None = None):
    """Paragraphs with a line on their left (and a background): reportlab draws borders
    only all around a paragraph, a one-column table only on one side."""
    if isinstance(paragrafi, Paragraph):
        paragrafi = [paragrafi]
    stile = [
        ("LINEBEFORE", (0, 0), (0, -1), spessore, colore),
        ("LEFTPADDING", (0, 0), (0, -1), 8),
        ("TOPPADDING", (0, 0), (0, -1), 3),
        ("BOTTOMPADDING", (0, 0), (0, -1), 3),
    ]
    if sfondo:
        stile.append(("BACKGROUND", (0, 0), (0, -1), sfondo))
    # The frame's own padding (6 points a side) left out: as wide as the text.
    tabella = Table(
        [[p] for p in paragrafi],
        colWidths=[LARGHEZZA - 12],
        spaceAfter=6,
        hAlign="LEFT",
        splitInRow=1,
    )
    tabella.setStyle(TableStyle(stile))
    return tabella


def flowable_del_testo(html: str) -> list:
    lettore = _Lettore()
    lettore.feed(html)
    lettore.close()
    return lettore.elementi
