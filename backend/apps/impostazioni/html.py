"""HTML of the email templates (DEC-250): what the editor may produce, and the plain-text
version derived from it.

The editor's HTML is cleaned on the server with nh3 (a whitelist): it reaches people's
mailboxes, so only simple formatting, tables, http(s)/mailto links and images from the
app's own store survive.
"""

import re
from functools import partial
from html.parser import HTMLParser

import nh3

TAG = {"p", "br", "strong", "b", "em", "i", "u", "s", "ul", "ol", "li", "a", "h2", "h3"}
TAG |= {"table", "thead", "tbody", "tr", "th", "td", "img"}
# The editor's styles (DEC-441): Titolo 1–3 are h2–h4, the quotation, the dividing line.
TAG |= {"h4", "blockquote", "hr"}
ATTRIBUTI = {
    "a": {"href"},
    "img": {"src", "alt", "width"},
    "th": {"colspan", "rowspan", "style"},
    "td": {"colspan", "rowspan", "style"},
    # The alignment of text, and of the images inside a paragraph (DEC-305); a paragraph's
    # style, only one of `CLASSI` (DEC-441).
    "p": {"style", "class"},
    "h2": {"style"},
    "h3": {"style"},
    "h4": {"style"},
}
# «Paragrafo in risalto» and «Nota in piccolo» (DEC-441): the app draws them with its
# stylesheet, an email with the inline styles of `per_email`, a PDF in `core.testo_pdf`.
RISALTO = "qdc-risalto"
NOTA = "qdc-nota"
CLASSI = {RISALTO, NOTA}
# In an email nothing but inline styles survives; the colours of the AGESCI palette
# (`core.stampa`), as in the app.
STILI_EMAIL = {
    RISALTO: "background-color:#f1edf7;border-left:4px solid #462d7b;padding:8px 12px",
    NOTA: "font-size:85%;color:#6c757d",
    "blockquote": "margin:0 0 0 8px;padding:0 0 0 12px;border-left:3px solid #adb5bd;"
    "color:#495057;font-style:italic",
    "hr": "border:0;border-top:1px solid #adb5bd;margin:16px 0",
}
ALLINEAMENTI = {"left", "center", "right"}
# The images of an email never wider than the message (DEC-305): added when sending.
STILE_IMMAGINE = "max-width:100%;height:auto"
SCHEMI = {"http", "https", "mailto"}
# Images only from the app's own store (`ImmagineEmail`): never from elsewhere.
IMMAGINI = "/api/v1/immagini/"
# Those in a notice of the board (DEC-545): served only to who reads it.
IMMAGINI_AVVISO = "/api/v1/immagini-avviso/"
# The names the app gives its images (`token_hex(16)`, PNG or JPEG): the whole name must be
# one, so an address cannot lead anywhere else (`..`, encoded slashes, a query).
_NOME_IMMAGINE = re.compile(r"[0-9a-f]{32}\.(?:png|jpg)")


def _filtra(tag: str, attributo: str, valore: str, archivio: str = IMMAGINI) -> str | None:
    if tag == "img" and attributo == "src":
        nome = valore.removeprefix(archivio)
        if nome == valore or not _NOME_IMMAGINE.fullmatch(nome):
            return None
    if attributo in ("width", "colspan", "rowspan") and not valore.isdigit():
        return None
    if attributo == "style":
        return _allineamento(valore)
    if attributo == "class":
        return valore.strip() if valore.strip() in CLASSI else None
    return valore


def _allineamento(stile: str) -> str | None:
    """Of a style, only `text-align` left, center or right survives."""
    for dichiarazione in stile.split(";"):
        nome, _, valore = dichiarazione.partition(":")
        if nome.strip().lower() == "text-align" and valore.strip().lower() in ALLINEAMENTI:
            return f"text-align: {valore.strip().lower()}"
    return None


def _con_stile(apertura: re.Match, stile: str) -> str:
    """The opening tag with `stile` added to the style it may already have."""
    tag, attributi = apertura.group(1), apertura.group(2)
    esistente = re.search(r'\sstyle="([^"]*)"', attributi)
    if esistente:
        unito = f"{esistente.group(1).rstrip(';')};{stile}"
        attributi = attributi.replace(esistente.group(0), f' style="{unito}"')
    else:
        attributi += f' style="{stile}"'
    return f"<{tag}{attributi}>"


def per_email(html: str) -> str:
    """Images fitting the message on a phone too, whatever their width (DEC-305); the
    editor's styles as inline styles, the only ones an email keeps (DEC-441)."""
    html = re.sub(r"<img\b", f'<img style="{STILE_IMMAGINE}"', html)
    for classe in CLASSI:
        html = re.sub(
            rf'<(p)(\b[^>]*\bclass="{classe}"[^>]*)>',
            lambda m, c=classe: _con_stile(m, STILI_EMAIL[c]),
            html,
        )
    html = re.sub(r"<(blockquote)()>", lambda m: _con_stile(m, STILI_EMAIL["blockquote"]), html)
    return re.sub(r"<(hr)()\s*/?>", lambda m: _con_stile(m, STILI_EMAIL["hr"]), html)


def pulisci(html: str, immagini: bool = True, archivio: str = IMMAGINI) -> str:
    """`immagini=False`: the minutes, whose pictures are attachments (DEC-322). `archivio`:
    the only store the images may come from."""
    pulito = nh3.clean(
        html,
        tags=TAG if immagini else TAG - {"img"},
        attributes=ATTRIBUTI,
        attribute_filter=partial(_filtra, archivio=archivio),
        url_schemes=SCHEMI,
        link_rel="noopener noreferrer",
    )
    # An image left without its source (from elsewhere) goes entirely.
    return re.sub(r"<img(?![^>]*\bsrc=)[^>]*>", "", pulito).strip()


# Between table cells while reading; `_righe_tabella` turns it into " | ".
CELLA = "\x1f"


def _righe_tabella(riga: str) -> str | None:
    """A table row: its cells joined by " | ", trailing empty ones dropped; None if the
    row is empty."""
    celle = [c.strip() for c in riga.split(CELLA)]
    while celle and not celle[-1]:
        celle.pop()
    return " | ".join(celle) if celle else None


class _Testo(HTMLParser):
    """Paragraphs and headings separated by a blank line, list items with "- " or
    "1. ", links as "text (address)" unless the text is the address."""

    BLOCCHI = {"p", "h2", "h3", "h4", "ul", "ol", "table"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parti: list[str] = []
        self.liste: list[list[int]] = []  # [counter] for ol, [] for ul
        self.link: str | None = None
        self.testo_link: list[str] = []
        # Inside a table cell paragraphs do not break the row; cells are "a | b".
        self.celle = 0
        self.prima_cella = True
        # A quotation between «» (DEC-441): its paragraphs on separate lines.
        self.citazione = 0

    def _a_capo(self, righe: int) -> None:
        testo = "".join(self.parti).rstrip(" ")
        finali = len(testo) - len(testo.rstrip("\n"))
        if testo and finali < righe:
            self.parti.append("\n" * (righe - finali))

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "h2", "h3", "h4") and self.celle:
            return
        if tag == "blockquote":
            self._a_capo(2)
            self.parti.append("«")
            self.citazione = 1
        elif tag in ("p", "h2", "h3", "h4") and self.citazione:
            if self.citazione > 1:
                self.parti.append("\n")
            self.citazione += 1
        elif tag == "hr":
            self._a_capo(2)
            self.parti.append("-" * 20)
            self._a_capo(2)
        elif tag in ("p", "h2", "h3", "h4"):
            self._a_capo(1 if self.liste else 2)
        elif tag in ("ul", "ol"):
            self._a_capo(1 if self.liste else 2)
            self.liste.append([0] if tag == "ol" else [])
        elif tag == "li":
            self._a_capo(1)
            lista = self.liste[-1] if self.liste else []
            rientro = "   " * (len(self.liste) - 1)
            if lista:
                lista[0] += 1
                self.parti.append(f"{rientro}{lista[0]}. ")
            else:
                self.parti.append(f"{rientro}- ")
        elif tag == "br":
            self.parti.append("\n")
        elif tag == "table":
            self._a_capo(2)
        elif tag == "tr":
            self._a_capo(1)
            self.prima_cella = True
        elif tag in ("td", "th"):
            if not self.prima_cella:
                self.parti.append(CELLA)
            self.prima_cella = False
            self.celle += 1
        elif tag == "img":
            alt = (dict(attrs).get("alt") or "").strip()
            if alt:
                self.parti.append(f"[{alt}]")
        elif tag == "a":
            self.link = dict(attrs).get("href") or ""
            self.testo_link = []

    def handle_endtag(self, tag):
        if tag in ("ul", "ol") and self.liste:
            self.liste.pop()
            self._a_capo(1 if self.liste else 2)
        elif tag in ("td", "th"):
            self.celle = max(0, self.celle - 1)
        elif tag == "blockquote" and self.citazione:
            testo = "".join(self.parti).rstrip()
            self.parti = [testo, "»"]
            self.citazione = 0
            self._a_capo(2)
        elif tag in ("p", "h2", "h3", "h4") and self.citazione:
            pass
        elif tag in ("p", "h2", "h3", "h4") and not self.celle:
            self._a_capo(1 if self.liste else 2)
        elif tag == "table":
            self._a_capo(2)
        elif tag == "a" and self.link is not None:
            testo = "".join(self.testo_link).strip()
            indirizzo = self.link.removeprefix("mailto:")
            self.parti.append(
                testo if not indirizzo or testo == indirizzo else f"{testo} ({indirizzo})"
            )
            self.link = None

    def handle_data(self, data):
        if not data.strip() and "\n" in data:
            return  # indentation between tags
        if self.link is not None:
            self.testo_link.append(data)
        else:
            self.parti.append(data)


def in_testo(html: str) -> str:
    """The plain-text version of an email, derived from its HTML."""
    lettore = _Testo()
    lettore.feed(html)
    lettore.close()
    righe = []
    for riga in "".join(lettore.parti).split("\n"):
        if CELLA in riga:
            riga = _righe_tabella(riga)
            if riga is None:
                continue
        righe.append(riga.rstrip())
    testo = "\n".join(righe).strip("\n")
    while "\n\n\n" in testo:
        testo = testo.replace("\n\n\n", "\n\n")
    return testo + "\n"
