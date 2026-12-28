"""Who is to be registered on BuonaCaccia, on paper (DEC-565): for each event the link, when the
registrations open and the codes to type, with a box to tick. Never stored."""

import io
from datetime import date, datetime
from xml.sax.saxutils import escape, quoteattr

from django.utils import timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

from apps.core.stampa import decora_pagina, intestazione
from apps.organizzazione.elenco_incarichi import (
    LARGHEZZA,
    SEZIONE,
    TESTATA,
    TESTO,
    TITOLO,
    codice_da_stampare,
)
from apps.organizzazione.models import Gruppo
from apps.progressione.stampa_consegne import Casella, _t, _tabella

AVVISO = ParagraphStyle("avviso", TESTO, textColor="#b00020")
COLONNE = [8 * mm, 56 * mm, 26 * mm, 38 * mm]
COLONNE += [LARGHEZZA - sum(COLONNE)]


def _giorni(inizio: datetime, fine: datetime) -> str:
    dal, al = timezone.localdate(inizio), timezone.localdate(fine)
    return f"{dal:%d/%m/%Y}" if dal == al else f"dal {dal:%d/%m/%Y} al {al:%d/%m/%Y}"


def _finestra(apertura: date | None, chiusura: date | None) -> str:
    """BuonaCaccia always opens and closes at 09:00 (DEC-521)."""
    parti = [
        (
            f"si aprono il {apertura:%d/%m/%Y} alle 09:00"
            if apertura
            else "il giorno di apertura non è indicato"
        )
    ]
    if chiusura:
        parti.append(f"si chiudono il {chiusura:%d/%m/%Y} alle 09:00")
    return f"Iscrizioni: {', '.join(parti)}."


def _testa(evento: dict) -> list[Paragraph]:
    righe = [
        _t(evento["titolo"], SEZIONE),
        _t(
            " · ".join(
                x
                for x in (
                    _giorni(evento["inizio"], evento["fine"]),
                    evento["luogo"],
                    evento["tipologia"],
                )
                if x
            )
        ),
        _t(_finestra(evento["apertura_iscrizioni"], evento["chiusura_iscrizioni"])),
    ]
    if evento["link"]:
        righe.append(
            Paragraph(
                f"<link href={quoteattr(evento['link'])}>"
                f'<font color="#1a4fa3"><u>{escape(evento["link"])}</u></font></link>',
                TESTO,
            )
        )
    return righe + [_t(a, AVVISO) for a in evento["avvisi"]]


def _persone(persone: list[dict]) -> Table:
    righe = [
        [_t(t, TESTATA) for t in ("", "Chi", "Codice socio", "Unità", "Capo unità e codice socio")]
    ]
    for p in persone:
        capo = [_t(p["capo_unita"]), _t(codice_da_stampare(p["capo_unita_codice"]))]
        righe.append(
            [
                Casella(),
                [
                    _t(p["persona"]),
                    *([_t(f"{p['esito_nome']}: {p['nota']}")] if p["nota"] else []),
                    *(_t(a, AVVISO) for a in p["avvisi"]),
                ],
                _t(codice_da_stampare(p["codice_socio"])),
                _t(p["unita"]),
                _t("Non serve: è un capo") if p["e_capo"] else capo if p["capo_unita"] else "",
            ]
        )
    return _tabella(righe, COLONNE)


def _con_la_prima_riga(testa: list[Paragraph], tabella: Table) -> CondPageBreak:
    """A new page unless the event's title fits with the first person under it."""
    alta = sum(f.wrap(LARGHEZZA, A4[1])[1] + f.getSpaceBefore() + f.getSpaceAfter() for f in testa)
    tabella.wrap(LARGHEZZA, A4[1])
    return CondPageBreak(alta + sum(tabella._rowHeights[:2]) + 2 * mm)


def pdf(eventi: list[dict]) -> bytes:
    gruppo = Gruppo.objects.first()
    uscita = io.BytesIO()
    documento = SimpleDocTemplate(
        uscita,
        pagesize=A4,
        title="Da iscrivere su BuonaCaccia",
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=14 * mm,
        bottomMargin=18 * mm,
    )
    elementi = [
        intestazione(gruppo, LARGHEZZA),
        Spacer(1, 4 * mm),
        _t("Da iscrivere su BuonaCaccia", TITOLO),
        _t(f"Al {timezone.localdate():%d/%m/%Y}."),
    ]
    if not eventi:
        elementi += [Spacer(1, 4 * mm), _t("Nessuna persona da iscrivere.")]
    for evento in eventi:
        testa, tabella = _testa(evento), _persone(evento["persone"])
        elementi += [_con_la_prima_riga(testa, tabella), *testa, Spacer(1, 2 * mm), tabella]
    pagina = decora_pagina(gruppo)
    documento.build(elementi, onFirstPage=pagina, onLaterPages=pagina)
    return uscita.getvalue()
