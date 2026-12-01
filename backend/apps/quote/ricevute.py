"""Non-fiscal receipt as PDF, made out by the group (DEC-84). Generated on request,
never stored: the payment record is the source.

PDF/A-2b with the app's font embedded, signed with the printed names of the capigruppo
in office on the day of the payment, from the history of the roles (DEC-442): a receipt
downloaded again years later still carries them."""

import io
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from apps.core.euro import euro as _euro
from apps.core.pdfa import FONT, GRASSETTO, disegnabile, in_pdfa, registra_font
from apps.core.stampa import decora_pagina, intestazione
from apps.organizzazione.models import Gruppo, Incarico, RuoloIncarico

from .models import Pagamento

TESTO = ParagraphStyle("ricevuta", fontName=FONT, fontSize=10, leading=13)
TITOLO = ParagraphStyle(
    "ricevuta-titolo", TESTO, fontName=GRASSETTO, fontSize=16, leading=20, alignment=TA_CENTER
)
FIRMA = ParagraphStyle("ricevuta-firma", TESTO, alignment=TA_RIGHT)


def capigruppo(pagamento: Pagamento) -> list[str]:
    """Who was capogruppo on the day of the payment (DEC-442), by surname."""
    incarichi = (
        Incarico.objects.attivi(pagamento.data)
        .filter(ruolo=RuoloIncarico.CAPOGRUPPO)
        .select_related("persona")
        .order_by("persona__cognome", "persona__nome")
    )
    return [f"{i.persona.nome} {i.persona.cognome}" for i in incarichi]


def pdf(pagamento: Pagamento) -> bytes:
    registra_font()
    gruppo = Gruppo.objects.first()
    uscita = io.BytesIO()
    documento = SimpleDocTemplate(
        uscita,
        pagesize=A4,
        initialFontName=FONT,
        title=f"Ricevuta {pagamento.numero}",
        author=disegnabile(gruppo.denominazione_sociale or gruppo.denominazione) if gruppo else "",
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )
    elementi = [intestazione(gruppo, A4[0] - 40 * mm, font=FONT, filtro=disegnabile)]
    elementi += [
        Spacer(1, 8 * mm),
        Paragraph(f"Ricevuta n. {pagamento.numero}", TITOLO),
        Spacer(1, 4 * mm),
    ]
    if pagamento.annullato_il:
        elementi.append(
            Paragraph(
                f"<b>ANNULLATA</b> il {pagamento.annullato_il.strftime('%d/%m/%Y')}: "
                f"{escape(disegnabile(pagamento.motivo_annullamento))}",
                TESTO,
            )
        )
    elementi += [
        Paragraph(
            f"Ricevuti da <b>{escape(disegnabile(pagamento.versato_da))}</b> il "
            f"{pagamento.data.strftime('%d/%m/%Y')}, {pagamento.get_metodo_display().lower()}, "
            f"<b>{_euro(pagamento.importo)}</b> per:",
            TESTO,
        ),
        Spacer(1, 4 * mm),
    ]
    righe = [["Partecipante" if pagamento.evento_id else "Socio", "Quota", "Importo"]]
    if pagamento.evento_id:
        # Someone not in the registry (DEC-461): one line, the event's fee.
        evento = pagamento.evento
        righe.append(
            [
                Paragraph(escape(disegnabile(pagamento.versato_da)), TESTO),
                Paragraph(
                    escape(
                        disegnabile(
                            f"Quota dell'evento «{evento.titolo}» del "
                            f"{timezone.localdate(evento.inizio):%d/%m/%Y}"
                        )
                    ),
                    TESTO,
                ),
                _euro(pagamento.importo),
            ]
        )
    for riga in pagamento.righe.select_related("quota__tipo", "quota__persona"):
        persona = riga.quota.persona
        righe.append(
            [
                Paragraph(escape(disegnabile(f"{persona.nome} {persona.cognome}")), TESTO),
                Paragraph(escape(disegnabile(riga.quota.descrizione)), TESTO),
                _euro(riga.importo),
            ]
        )
    righe.append(["", "Totale", _euro(pagamento.importo)])
    tabella = Table(righe, colWidths=[55 * mm, 85 * mm, 30 * mm])
    tabella.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), FONT),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
                ("LINEABOVE", (0, -1), (-1, -1), 0.5, colors.black),
                ("FONTNAME", (0, 0), (-1, 0), GRASSETTO),
                ("FONTNAME", (0, -1), (-1, -1), GRASSETTO),
                ("ALIGN", (2, 0), (2, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elementi += [
        tabella,
        Spacer(1, 8 * mm),
        Paragraph("Ricevuta non fiscale.", TESTO),
    ]
    if pagamento.note:
        elementi.append(Paragraph(f"Note: {escape(disegnabile(pagamento.note))}", TESTO))
    nomi = capigruppo(pagamento)
    if nomi:
        elementi.append(
            KeepTogether(
                [Spacer(1, 12 * mm), Paragraph("I Capigruppo", FIRMA)]
                + [Paragraph(escape(disegnabile(nome)), FIRMA) for nome in nomi]
            )
        )
    pagina = decora_pagina(gruppo, 20 * mm, font=FONT, filtro=disegnabile)
    documento.build(elementi, onFirstPage=pagina, onLaterPages=pagina)
    return in_pdfa(uscita.getvalue())
