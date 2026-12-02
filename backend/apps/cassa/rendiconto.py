"""The complete Modello D of a balance year (DEC-477), as the official form: every section
of the year's vademecum, the year and the one before, the results, cash and bank at the
start and at the end of the year; as PDF/A (BuonaStrada asks for it) and Excel, never stored.

Amounts come from the cash book (`servizi.modello_d`, DEC-87, DEC-469). PayPal is with
the bank in "Depositi bancari e postali". The section of investments and divestments has
no letter on the form: "F" is QdC's own (see `data/cataloghi/README.md`).
[da verificare: le sezioni del modulo ministeriale oltre a entrate e uscite (imposte, costi
e proventi figurativi) sull'app nazionale.]
"""

import io
from datetime import timedelta
from decimal import Decimal
from xml.sax.saxutils import escape

from apps.core.anno import AnnoAssociativo

from .catalogo import ENTRATA, USCITA, catalogo
from .models import ZERO, AnnoFuoriPrimaNota, Cassa, TipoCassa

INVESTIMENTI = "F"  # the app's letter for the unlettered section of the form
NOMI_LATO = {ENTRATA: "Entrate", USCITA: "Uscite"}


def _saldi(giorno) -> dict[str, Decimal]:
    """Cash and deposits (bank and PayPal) at the end of `giorno`."""
    cassa = depositi = ZERO
    for conto in Cassa.objects.all():
        saldo = conto.saldo(al_giorno=giorno)
        if conto.tipo == TipoCassa.CONTANTI:
            cassa += saldo
        else:
            depositi += saldo
    return {"cassa": cassa, "depositi": depositi, "totale": cassa + depositi}


def _totali(anno: AnnoAssociativo) -> dict[tuple[str, str], Decimal]:
    from .servizi import modello_d

    return {(r["lato"], r["riga"]): r["totale"] for r in modello_d(anno)["righe"]}


def nel_libro(anno: AnnoAssociativo) -> bool:
    """Whether the cash book covers the year: some box started by its end."""
    return Cassa.objects.filter(data_saldo_iniziale__lte=anno.fine).exists()


def rendiconto(anno: AnnoAssociativo) -> dict:
    """The year before comes from the cash book or, when it is not there, from the totals
    written by hand (DEC-478)."""
    voci = catalogo(anno)
    corrente, precedente = _totali(anno), _totali(anno.precedente())
    a_mano = AnnoFuoriPrimaNota.objects.filter(anno=anno.anno_fine - 1).first()
    if a_mano is not None:
        precedente = {
            tuple(chiave.split(":", 1)): Decimal(str(valore))
            for chiave, valore in a_mano.righe.items()
        }
    sezioni = []
    somme = {
        (lato, gestione): [ZERO, ZERO] for lato in (ENTRATA, USCITA) for gestione in (True, False)
    }
    for lato, lettera, titolo in voci.sezioni:
        righe = []
        for riga_lato, riga, titolo_riga in voci.righe:
            if riga_lato != lato or riga.split(".")[0] != lettera:
                continue
            valori = (corrente.get((lato, riga), ZERO), precedente.get((lato, riga), ZERO))
            righe.append(
                {
                    "riga": riga,
                    "numero": riga.split(".")[1],
                    "titolo": titolo_riga,
                    "corrente": valori[0],
                    "precedente": valori[1],
                }
            )
        totale = [
            sum((r["corrente"] for r in righe), ZERO),
            sum((r["precedente"] for r in righe), ZERO),
        ]
        chiave = (lato, lettera != INVESTIMENTI)
        somme[chiave] = [somme[chiave][0] + totale[0], somme[chiave][1] + totale[1]]
        sezioni.append(
            {
                "lato": lato,
                "lettera": "" if lettera == INVESTIMENTI else lettera,
                "titolo": titolo,
                "righe": righe,
                "corrente": totale[0],
                "precedente": totale[1],
            }
        )

    def coppia(valori: list[Decimal]) -> dict:
        return {"corrente": valori[0], "precedente": valori[1]}

    def differenza(a, b) -> list[Decimal]:
        return [a[0] - b[0], a[1] - b[1]]

    gestione = differenza(somme[(ENTRATA, True)], somme[(USCITA, True)])
    investimenti = differenza(somme[(ENTRATA, False)], somme[(USCITA, False)])
    complessivo = [gestione[0] + investimenti[0], gestione[1] + investimenti[1]]
    inizio = {
        "corrente": _saldi(anno.inizio - timedelta(days=1)),
        "precedente": _saldi(anno.precedente().inizio - timedelta(days=1)),
    }
    fine = {"corrente": _saldi(anno.fine), "precedente": _saldi(anno.precedente().fine)}
    if a_mano is not None:
        inizio["precedente"] = None  # not on the form of the AGESCI tool
        fine["precedente"] = {
            "cassa": a_mano.cassa,
            "depositi": a_mano.depositi,
            "totale": a_mano.cassa + a_mano.depositi,
        }
    return {
        "anno_bilancio": voci.anno_bilancio,
        "anno_fine": anno.anno_fine,
        "anno_etichetta": anno.etichetta,
        "precedente_etichetta": anno.precedente().etichetta,
        "sezioni": sezioni,
        "entrate_gestione": coppia(somme[(ENTRATA, True)]),
        "uscite_gestione": coppia(somme[(USCITA, True)]),
        "avanzo_gestione": coppia(gestione),
        "entrate_investimenti": coppia(somme[(ENTRATA, False)]),
        "uscite_investimenti": coppia(somme[(USCITA, False)]),
        "avanzo_investimenti": coppia(investimenti),
        "avanzo_complessivo": coppia(complessivo),
        "inizio": inizio,
        "fine": fine,
        "precedente_a_mano": a_mano is not None,
        # The year before can be written by hand: it is not in the cash book (DEC-478).
        "precedente_scrivibile": not nel_libro(anno.precedente()),
        # Start + result = end: false only if something is outside the cash book.
        "quadra": inizio["corrente"]["totale"] + complessivo[0] == fine["corrente"]["totale"],
    }


# --- The rows of the form, shared by the PDF and the Excel file ----------------------------


def _righe_stampa(dati: dict) -> list[tuple[str, str, str, Decimal | None, Decimal | None]]:
    """(kind, code, text, year, previous year); kind: lato, sezione, riga, totale, risultato,
    saldo."""
    righe = []

    def risultato(testo: str, chiave: str) -> None:
        righe.append(("risultato", "", testo, dati[chiave]["corrente"], dati[chiave]["precedente"]))

    for lato in (ENTRATA, USCITA):
        righe.append(("lato", "", NOMI_LATO[lato], None, None))
        for sezione in (s for s in dati["sezioni"] if s["lato"] == lato and s["lettera"]):
            righe.append(("sezione", sezione["lettera"], sezione["titolo"], None, None))
            for r in sezione["righe"]:
                righe.append(
                    ("riga", f"{r['numero']})", r["titolo"], r["corrente"], r["precedente"])
                )
            righe.append(
                (
                    "totale",
                    "",
                    f"Totale {sezione['lettera']}",
                    sezione["corrente"],
                    sezione["precedente"],
                )
            )
        chiave = "entrate_gestione" if lato == ENTRATA else "uscite_gestione"
        risultato(f"Totale {NOMI_LATO[lato].lower()} della gestione", chiave)
    risultato("Avanzo/disavanzo d'esercizio", "avanzo_gestione")
    for lato in (USCITA, ENTRATA):
        for sezione in (s for s in dati["sezioni"] if s["lato"] == lato and not s["lettera"]):
            righe.append(("sezione", "", sezione["titolo"], None, None))
            for r in sezione["righe"]:
                righe.append(
                    ("riga", f"{r['numero']})", r["titolo"], r["corrente"], r["precedente"])
                )
            righe.append(("totale", "", "Totale", sezione["corrente"], sezione["precedente"]))
    risultato(
        "Avanzo/disavanzo da entrate e uscite per investimenti e disinvestimenti",
        "avanzo_investimenti",
    )
    risultato("Avanzo/disavanzo complessivo", "avanzo_complessivo")
    for quando, testo in (("inizio", "inizio anno"), ("fine", "fine anno")):
        righe.append(("sezione", "", f"Cassa e banca a {testo}", None, None))
        for chiave, nome in (("cassa", "Cassa"), ("depositi", "Depositi bancari e postali")):
            righe.append(
                (
                    "saldo",
                    "",
                    nome,
                    dati[quando]["corrente"][chiave],
                    (dati[quando]["precedente"] or {}).get(chiave),
                )
            )
    return righe


def xlsx(dati: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    libro = Workbook()
    foglio = libro.active
    foglio.title = f"Modello D {dati['anno_etichetta'].replace('/', '-')}"
    foglio.append(["", "Voce", dati["anno_etichetta"], dati["precedente_etichetta"]])
    for cella in foglio[1]:
        cella.font = Font(bold=True)
    for tipo, codice, testo, corrente, precedente in _righe_stampa(dati):
        foglio.append([codice, testo, corrente, precedente])
        if tipo != "riga":
            for cella in foglio[foglio.max_row]:
                cella.font = Font(bold=True)
    for colonna, larghezza in (("A", 6), ("B", 80), ("C", 14), ("D", 14)):
        foglio.column_dimensions[colonna].width = larghezza
    for riga in foglio.iter_rows(min_row=2, min_col=3, max_col=4):
        for cella in riga:
            cella.number_format = "#,##0.00"
    uscita = io.BytesIO()
    libro.save(uscita)
    return uscita.getvalue()


def _euro(valore: Decimal | None) -> str:
    if valore is None:
        return ""
    testo = f"{valore:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{testo} €"


def _testo(valore: str) -> str:
    """Escaped for a Paragraph, with only the characters the embedded font has."""
    from apps.core.pdfa import disegnabile

    return escape(disegnabile(valore))


# What each section's result is called on the form (E has none).
ATTIVITA = {
    "A": "attività di interesse generale",
    "B": "attività diverse",
    "C": "attività di raccolta fondi",
    "D": "attività finanziarie e patrimoniali",
}


def pdf(dati: dict) -> bytes:
    """PDF/A-2b, as BuonaStrada wants the balance (DEC-477), with the app's font embedded.
    Laid out as the form of the AGESCI balance tool: per section the outflows on the left
    and the incomes on the right, the year and the one before (by their end year), each
    section's result, the results of the year, cash and bank at the end. On plain paper, no
    letterhead (maintainer, 02/12): the group's name and codice fiscale in the title.
    Taxes are not in the cash book: their rows stay empty."""
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    from apps.core.pdfa import FONT, GRASSETTO, disegnabile, in_pdfa, registra_font
    from apps.organizzazione.models import Gruppo

    registra_font()
    gruppo = Gruppo.objects.first()
    larghezza = A4[0] - 30 * mm
    testo = ParagraphStyle("testo", fontName=FONT, fontSize=8, leading=9.6)
    grassetto = ParagraphStyle("grassetto", parent=testo, fontName=GRASSETTO)
    destra = ParagraphStyle("destra", parent=testo, alignment=2, fontSize=7.5)
    destra_g = ParagraphStyle("destra_g", parent=grassetto, alignment=2)
    centro = ParagraphStyle("centro", parent=grassetto, fontSize=10, leading=13, alignment=1)
    fine, prima = str(dati["anno_fine"]), str(dati["anno_fine"] - 1)
    valore = larghezza * 0.115  # two amount columns per side
    colonne = [larghezza * 0.27, valore, valore] * 2

    def p(contenuto: str, stile=testo) -> Paragraph:
        return Paragraph(_testo(contenuto), stile)

    def importi(coppia: tuple | None, forte: bool = False) -> list:
        if coppia is None:
            return [p(""), p("")]
        stile = destra_g if forte else destra
        return [p(_euro(coppia[0]), stile), p(_euro(coppia[1]), stile)]

    def vuoto() -> list:
        return [p(""), p(""), p("")]

    def lato(titolo: str, coppia: tuple | None = None, forte: bool = False, destra_t=False):
        stile = destra_g if destra_t else (grassetto if forte else testo)
        return [p(titolo, stile), *importi(coppia, forte)]

    righe = [
        [
            p("USCITE", grassetto),
            p(fine, destra_g),
            p(prima, destra_g),
            p("ENTRATE", grassetto),
            p(fine, destra_g),
            p(prima, destra_g),
        ]
    ]
    forti: list[int] = [0]

    def aggiungi(sinistra: list, dx: list, forte: bool = False) -> None:
        righe.append(sinistra + dx)
        if forte:
            forti.append(len(righe) - 1)

    def sezione(uscite: dict | None, entrate: dict | None, intestazione: tuple[str, str]):
        aggiungi(lato(intestazione[0], forte=True), lato(intestazione[1], forte=True), True)
        su, se = (uscite or {}).get("righe", []), (entrate or {}).get("righe", [])
        for n in range(max(len(su), len(se))):
            sinistra = (
                lato(
                    f"{su[n]['numero']}) {su[n]['titolo']}",
                    (su[n]["corrente"], su[n]["precedente"]),
                )
                if n < len(su)
                else vuoto()
            )
            dx = (
                lato(
                    f"{se[n]['numero']}) {se[n]['titolo']}",
                    (se[n]["corrente"], se[n]["precedente"]),
                )
                if n < len(se)
                else vuoto()
            )
            aggiungi(sinistra, dx)
        tot = lambda s: (s["corrente"], s["precedente"]) if s else (ZERO, ZERO)  # noqa: E731
        aggiungi(
            lato("Totale", tot(uscite), forte=True, destra_t=True),
            lato("Totale", tot(entrate), forte=True, destra_t=True),
            True,
        )
        return tot(uscite), tot(entrate)

    per_lettera = {(s["lato"], s["lettera"]): s for s in dati["sezioni"]}
    for lettera in "ABCDE":
        uscite, entrate = per_lettera.get((USCITA, lettera)), per_lettera.get((ENTRATA, lettera))
        if not (uscite or entrate):
            continue
        tu, te = sezione(
            uscite,
            entrate,
            (
                f"{lettera}) {uscite['titolo']}" if uscite else "",
                f"{lettera}) {entrate['titolo']}" if entrate else "",
            ),
        )
        if lettera in ATTIVITA:
            aggiungi(
                vuoto(),
                lato(
                    f"Avanzo/disavanzo {ATTIVITA[lettera]}",
                    (te[0] - tu[0], te[1] - tu[1]),
                    destra_t=True,
                ),
            )

    def c(chiave: str) -> tuple:
        return dati[chiave]["corrente"], dati[chiave]["precedente"]

    aggiungi(
        lato("Totale uscite della gestione", c("uscite_gestione"), True, True),
        lato("Totale entrate della gestione", c("entrate_gestione"), True, True),
        True,
    )
    aggiungi(
        vuoto(),
        lato("Avanzo/disavanzo d'esercizio prima delle imposte", c("avanzo_gestione"), True, True),
    )
    aggiungi(vuoto(), lato("Imposte", None, destra_t=True))
    prima_di = (
        "Avanzo/disavanzo d'esercizio prima di investimenti e disinvestimenti patrimoniali, "
        "e finanziamenti"
    )
    aggiungi(vuoto(), lato(prima_di, c("avanzo_gestione"), destra_t=True))
    investimenti_u = per_lettera.get((USCITA, ""))
    investimenti_e = per_lettera.get((ENTRATA, ""))
    if investimenti_u or investimenti_e:
        sezione(
            investimenti_u,
            investimenti_e,
            (
                investimenti_u["titolo"] if investimenti_u else "",
                investimenti_e["titolo"] if investimenti_e else "",
            ),
        )
        aggiungi(vuoto(), lato("Imposte", None, destra_t=True))
    da_investimenti = (
        "Avanzo/disavanzo da entrate e uscite per investimenti e disinvestimenti patrimoniali "
        "e finanziamenti"
    )
    aggiungi(vuoto(), lato(da_investimenti, c("avanzo_investimenti"), destra_t=True))

    stile_tabella = [
        ("FONTNAME", (0, 0), (-1, -1), FONT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, HexColor("#666666")),
    ]
    tabella = Table(righe, colWidths=colonne, repeatRows=1)
    tabella.setStyle(TableStyle(stile_tabella))

    def saldo(quando: str, chiave: str) -> tuple:
        return dati[quando]["corrente"][chiave], dati[quando]["precedente"][chiave]

    finale = [
        [p(""), p(fine, destra_g), p(prima, destra_g)],
        [p(prima_di), *importi(c("avanzo_gestione"))],
        [p(da_investimenti), *importi(c("avanzo_investimenti"))],
        [p("Avanzo/disavanzo complessivo"), *importi(c("avanzo_complessivo"))],
        [p("Cassa e banca", grassetto), *importi(saldo("fine", "totale"), True)],
        [p("Cassa"), *importi(saldo("fine", "cassa"))],
        [p("Depositi bancari e postali"), *importi(saldo("fine", "depositi"))],
    ]
    riepilogo = Table(finale, colWidths=[larghezza - 2 * valore, valore, valore])
    riepilogo.setStyle(TableStyle(stile_tabella))

    nome = ""
    if gruppo is not None:
        nome = f"AGESCI Gruppo {gruppo.denominazione}".upper()
        if gruppo.codice_fiscale:
            nome += f" - C.F. {gruppo.codice_fiscale}"
    inizio = f"01/10/{dati['anno_fine'] - 1}"
    elementi = [
        p("MOD. D", grassetto),
        p("RENDICONTO PER CASSA", centro),
        p(nome, centro),
        Spacer(1, 3 * mm),
        p(
            f"ESERCIZIO SOCIALE {dati['anno_fine'] - 1}-{dati['anno_fine']} "
            f"({inizio} - 30/09/{dati['anno_fine']})",
            centro,
        ),
        Spacer(1, 2 * mm),
        tabella,
        Spacer(1, 6 * mm),
        riepilogo,
    ]
    uscita = io.BytesIO()
    documento = SimpleDocTemplate(
        uscita,
        pagesize=A4,
        initialFontName=FONT,
        title=f"Modello D {dati['anno_etichetta']}",
        author=disegnabile(nome),
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
    )

    def numero_pagina(canvas, documento_) -> None:
        canvas.saveState()
        canvas.setFont(FONT, 8)
        canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f"Pagina {documento_.page}")
        canvas.restoreState()

    documento.build(elementi, onFirstPage=numero_pagina, onLaterPages=numero_pagina)
    return in_pdfa(uscita.getvalue())
