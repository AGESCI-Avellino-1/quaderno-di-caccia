"""The attendance sheet to print and fill in by hand (DEC-78), on the group's letterhead and
with what is already marked in the app (DEC-554). Generated on request, never stored."""

import io
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.core.pdfa import FONT, GRASSETTO, disegnabile, registra_font
from apps.core.stampa import decora_pagina, intestazione
from apps.organizzazione.models import Gruppo

from .models import Evento, StatoPartecipazione, StatoPresenza

MARGINE = 18 * mm
COLONNE = [StatoPresenza.PRESENTE, StatoPresenza.ASSENTE, StatoPresenza.GIUSTIFICATO]
TESTATA = ["Socio", "Presente", "Assente", "Giustificato"]

TESTO = ParagraphStyle("presenze", fontName=FONT, fontSize=10, leading=13)
FORTE = ParagraphStyle("presenze-forte", TESTO, fontName=GRASSETTO)
TITOLO = ParagraphStyle("presenze-titolo", FORTE, fontSize=15, leading=19)


def _p(testo: str, stile=TESTO) -> Paragraph:
    return Paragraph(escape(disegnabile(testo)), stile)


def righe(evento: Evento) -> list[list[str]]:
    """Name and an X under the mark already given in the app; who has none stays blank, to
    fill in by hand."""
    segni = dict(evento.presenze.values_list("persona_id", "stato"))
    uscita = []
    for p in (
        evento.partecipazioni.exclude(stato=StatoPartecipazione.NON_INVITATO)
        .select_related("persona")
        .order_by("persona__cognome", "persona__nome")
    ):
        nota = (
            " (ha detto che non partecipa)" if p.stato == StatoPartecipazione.NON_PARTECIPA else ""
        )
        segno = segni.get(p.persona_id)
        uscita.append(
            [f"{p.persona.cognome} {p.persona.nome}{nota}"]
            + ["X" if segno == stato else "" for stato in COLONNE]
        )
    return uscita


def foglio(evento: Evento) -> bytes:
    registra_font()
    gruppo = Gruppo.objects.first()
    larghezza = A4[0] - 2 * MARGINE
    dati = righe(evento)
    segnati = any("X" in riga[1:] for riga in dati)
    caselle = [23 * mm, 23 * mm, 28 * mm]
    tabella = Table(
        [[_p(t, FORTE) for t in TESTATA]] + [[_p(nome), *segni] for nome, *segni in dati],
        colWidths=[larghezza - sum(caselle), *caselle],
        repeatRows=1,
    )
    tabella.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), FONT),
                ("FONTNAME", (1, 1), (-1, -1), GRASSETTO),
                ("FONTSIZE", (1, 1), (-1, -1), 11),
                ("ALIGN", (1, 1), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.whitesmoke]),
                ("TOPPADDING", (0, 1), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
            ]
        )
    )
    quando = f"{timezone.localtime(evento.inizio):%d/%m/%Y %H:%M}"
    elementi = [
        intestazione(gruppo, larghezza, font=FONT, filtro=disegnabile),
        Spacer(1, 6 * mm),
        _p(f"Presenze: {evento.titolo}", TITOLO),
        _p(" · ".join(x for x in (quando, evento.luogo) if x)),
        Spacer(1, 4 * mm),
        tabella,
        Spacer(1, 4 * mm),
        _p("Segna una X; poi riporta le presenze nell'app."),
    ]
    if segnati:
        elementi.append(
            _p(
                f"Le X stampate sono le presenze nell'app al {timezone.localtime():%d/%m/%Y, %H:%M}."
            )
        )
    uscita = io.BytesIO()
    documento = SimpleDocTemplate(
        uscita,
        pagesize=A4,
        initialFontName=FONT,
        title=f"Presenze: {evento.titolo}",
        leftMargin=MARGINE,
        rightMargin=MARGINE,
        topMargin=MARGINE,
        bottomMargin=MARGINE,
    )
    decora = decora_pagina(gruppo, MARGINE, font=FONT, filtro=disegnabile)
    documento.build(elementi, onFirstPage=decora, onLaterPages=decora)
    return uscita.getvalue()
