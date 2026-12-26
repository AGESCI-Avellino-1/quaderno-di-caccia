"""Who paid the event's fee, when and how, to print on the group's letterhead (DEC-550).
Generated on request, never stored. No amounts; one column per instalment."""

import io
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.core.pdfa import FONT, GRASSETTO, disegnabile, registra_font
from apps.core.stampa import decora_pagina, intestazione
from apps.organizzazione.models import Gruppo

from .models import Evento

NON_PAGATO = "Non pagato"
# The family says it is paid, or PayPal is about to: only the check is left (DEC-551).
DA_VERIFICARE = "Pagato, da verificare"
IN_PARTE = "Pagato in parte"
NON_DOVUTA = "Non dovuta"
# More instalments than these and the page is turned.
RATE_IN_VERTICALE = 3
MARGINE = 18 * mm

TESTO = ParagraphStyle("quote-evento", fontName=FONT, fontSize=9.5, leading=12)
FORTE = ParagraphStyle("quote-evento-forte", TESTO, fontName=GRASSETTO)
TITOLO = ParagraphStyle("quote-evento-titolo", FORTE, fontSize=15, leading=19)


@dataclass
class Casella:
    """One person and one instalment: the payments (day, method), then what is missing."""

    versamenti: list[tuple[date, str]] = field(default_factory=list)
    nota: str = ""
    pagata: bool = False
    da_pagare: bool = False
    da_verificare: bool = False


@dataclass
class Riga:
    nome: str
    caselle: list[Casella | None]  # None: nothing asked for that instalment
    esterna: bool = False


@dataclass
class Riepilogo:
    rate: list[str]
    righe: list[Riga]


def _esterne(evento: Evento):
    return evento.quote_esterne.filter(annullato_il__isnull=True)


def _tipo(evento: Evento):
    return getattr(evento, "quota", None)


def ha_quote(evento: Evento) -> bool:
    tipo = _tipo(evento)
    return (tipo is not None and tipo.quote.valide().exists()) or _esterne(evento).exists()


def _casella(quota, in_verifica: bool) -> Casella:
    versamenti = []
    pagato = 0
    for riga in quota.pagamenti.all():
        if riga.pagamento.annullato_il:
            continue
        # What was given back to the family no longer counts (DEC-472).
        netto = riga.importo - sum(r.importo for r in riga.restituzioni.all())
        if netto > 0:
            pagato += netto
            versamenti.append((riga.pagamento.data, riga.pagamento.get_metodo_display()))
    versamenti.sort()
    if quota.dovuto - pagato > 0:
        if versamenti:
            nota = f"{IN_PARTE}, il resto da verificare" if in_verifica else IN_PARTE
        else:
            nota = DA_VERIFICARE if in_verifica else NON_PAGATO
        return Casella(versamenti, nota, da_pagare=not in_verifica, da_verificare=in_verifica)
    if not versamenti:
        return Casella(nota=NON_DOVUTA)
    return Casella(versamenti, pagata=True)


def _rate(tipo, quote) -> dict[date, str]:
    """The columns: the days the fees are issued for, with the instalment's name."""
    nomi = {
        date.fromisoformat(str(r["scadenza"])): r.get("descrizione") or f"Rata {n}"
        for n, r in enumerate(tipo.rate, 1)
    }
    periodi = sorted({q.periodo for q in quote})
    # An instalment taken away after somebody paid it is no longer in the type.
    return {p: nomi.get(p) or f"Rata del {p:%d/%m/%Y}" for p in periodi}


def riepilogo(evento: Evento) -> Riepilogo:
    from apps.quote.models import CategoriaQuota
    from apps.quote.segnalazioni import in_verifica

    tipo = _tipo(evento)
    quote = []
    if tipo is not None:
        quote = list(
            tipo.quote.valide()
            .select_related("persona", "agevolazione")
            .prefetch_related("pagamenti__pagamento", "pagamenti__restituzioni")
        )
    verifica = in_verifica(quote)
    rate = {}
    if quote and tipo.categoria == CategoriaQuota.EVENTO:
        rate = _rate(tipo, quote)
    # BuonaCaccia: one fee each, whatever day it was issued for.
    colonne = list(rate) if len(rate) > 1 else [None]
    per_persona = defaultdict(dict)
    for quota in quote:
        chiave = quota.periodo if len(colonne) > 1 else None
        per_persona[quota.persona][chiave] = _casella(quota, quota.pk in verifica)
    righe = [
        Riga(f"{persona.cognome} {persona.nome}", [caselle.get(c) for c in colonne])
        for persona, caselle in sorted(
            per_persona.items(), key=lambda x: (x[0].cognome.casefold(), x[0].nome.casefold())
        )
    ]
    # Not in the registry (DEC-461): the name is free text, paid all at once, so at the end
    # and in the first column.
    for pagamento in sorted(_esterne(evento), key=lambda p: p.versato_da.casefold()):
        casella = Casella([(pagamento.data, pagamento.get_metodo_display())], pagata=True)
        righe.append(
            Riga(pagamento.versato_da, [casella] + [None] * (len(colonne) - 1), esterna=True)
        )
    return Riepilogo([rate[c] for c in colonne] if len(colonne) > 1 else [], righe)


def _conteggio(dati: Riepilogo) -> list[str]:
    soci = [r for r in dati.righe if not r.esterna]
    esterne = len(dati.righe) - len(soci)

    def frase(n: int) -> str:
        caselle = [r.caselle[n] for r in soci if r.caselle[n]]
        da_verificare = sum(c.da_verificare for c in caselle)
        return (
            f"hanno pagato {sum(c.pagata for c in caselle)}, "
            + (f"da verificare {da_verificare}, " if da_verificare else "")
            + f"da pagare {sum(c.da_pagare for c in caselle)}"
        )

    testi = [f"{nome}: {frase(n)}." for n, nome in enumerate(dati.rate or ["Soci"]) if soci]
    if esterne:
        testi.append(f"Non in anagrafica: hanno pagato {esterne}.")
    return testi


def _p(testo: str, stile=TESTO) -> Paragraph:
    return Paragraph(escape(disegnabile(testo)).replace("\n", "<br/>"), stile)


def _celle(casella: Casella | None, una_rata: bool) -> list[Paragraph]:
    if casella is None:
        return [_p("–")]
    if una_rata:
        giorni = [f"{g:%d/%m/%Y}" for g, _ in casella.versamenti] or ["–"]
        modi = [m for _, m in casella.versamenti]
        return [_p("\n".join(giorni)), _p("\n".join(modi + [casella.nota] * bool(casella.nota)))]
    righe = [f"{g:%d/%m/%Y}, {m}" for g, m in casella.versamenti]
    return [_p("\n".join(righe + [casella.nota] * bool(casella.nota)))]


def _quando(evento: Evento) -> str:
    inizio, fine = timezone.localdate(evento.inizio), timezone.localdate(evento.fine)
    giorni = f"{inizio:%d/%m/%Y}" + (f" – {fine:%d/%m/%Y}" if fine != inizio else "")
    return " · ".join(x for x in (giorni, evento.luogo) if x)


def pdf(evento: Evento) -> bytes:
    registra_font()
    gruppo = Gruppo.objects.first()
    dati = riepilogo(evento)
    una_rata = not dati.rate
    pagina = landscape(A4) if len(dati.rate) > RATE_IN_VERTICALE else A4
    larghezza = pagina[0] - 2 * MARGINE
    if una_rata:
        testata = ["Nome", "Data", "Modalità"]
        larghezze = [larghezza * 0.5, larghezza * 0.18, larghezza * 0.32]
    else:
        testata = ["Nome", *dati.rate]
        nome = larghezza * (0.34 if len(dati.rate) <= RATE_IN_VERTICALE else 0.22)
        larghezze = [nome] + [(larghezza - nome) / len(dati.rate)] * len(dati.rate)
    righe = [[_p(t, FORTE) for t in testata]]
    for riga in dati.righe:
        nome = riga.nome + (" (non in anagrafica)" if riga.esterna else "")
        righe.append([_p(nome)] + [p for c in riga.caselle for p in _celle(c, una_rata)])
    tabella = Table(righe, colWidths=larghezze, repeatRows=1)
    tabella.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), FONT),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.whitesmoke]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elementi = [
        intestazione(gruppo, larghezza, font=FONT, filtro=disegnabile),
        Spacer(1, 6 * mm),
        _p(f"Quote: {evento.titolo}", TITOLO),
        _p(_quando(evento)),
        Spacer(1, 4 * mm),
        tabella,
        Spacer(1, 4 * mm),
        *[_p(t, FORTE) for t in _conteggio(dati)],
    ]
    if dati.rate and any(r.esterna for r in dati.righe):
        elementi.append(
            _p(
                "Chi non è in anagrafica ha pagato tutto in una volta: data e modalità sono "
                "nella prima colonna."
            )
        )
    elementi.append(
        _p(
            f"Situazione al {timezone.localtime():%d/%m/%Y, ore %H:%M}. "
            "Documento riservato alla Comunità Capi."
        )
    )
    uscita = io.BytesIO()
    documento = SimpleDocTemplate(
        uscita,
        pagesize=pagina,
        initialFontName=FONT,
        title=f"Quote: {evento.titolo}",
        leftMargin=MARGINE,
        rightMargin=MARGINE,
        topMargin=MARGINE,
        bottomMargin=MARGINE,
    )
    decora = decora_pagina(gruppo, MARGINE, font=FONT, filtro=disegnabile)
    documento.build(elementi, onFirstPage=decora, onLaterPages=decora)
    return uscita.getvalue()
