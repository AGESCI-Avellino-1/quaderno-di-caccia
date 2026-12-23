"""The state of the census as an Excel file for the Comunità Capi (DEC-536), who chases the
families: made on request from the census table, never stored. It reaches capi who do not see
those members in the app, so only what is written here goes in: no amounts, contacts, codes nor
anything about the medical form."""

import io
from datetime import date

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from .censimento import COMPLETATO, INIZIATO, NON_INIZIATO, SENZA_ACCOUNT

# State: label, colour of the row, meaning (DEC-541). The label is also a column, for who
# prints in black and white or does not tell the colours apart.
STATI = {
    COMPLETATO: (
        "Completato",
        "C6E0B4",
        "non manca niente, o è solo da caricare su BuonaStrada (lo dice «Manca dal gruppo»)",
    ),
    INIZIATO: (
        "Iniziato, manca qualcosa",
        "FFF2A8",
        "qualcosa è fatto, il resto è in «Manca dalla famiglia» e «Manca dal gruppo»",
    ),
    NON_INIZIATO: (
        "Non iniziato",
        "F8B878",
        "niente privacy e nessuna quota di censimento pagata o segnalata",
    ),
    SENZA_ACCOUNT: (
        "Senza account",
        "F08C8C",
        "manca qualcosa dalla famiglia e nessuno può entrare nell'app per completarlo: non ha "
        "l'account il socio maggiorenne, o nessun genitore del minorenne",
    ),
}

RIEPILOGO = (
    "Unità",
    "Soci",
    "A posto",
    "di cui: da caricare su BuonaStrada",
    "Da completare",
    "di cui: manca qualcosa dalla famiglia",
    "di cui: manca solo dal gruppo",
    *(nome for nome, _, _ in STATI.values()),
)
SOCI = (
    "Unità",
    "Cognome",
    "Nome",
    "Stato",
    "Ragazzo/a o capo",
    "Privacy",
    "Quota di censimento",
    "Manca dalla famiglia",
    "Manca dal gruppo",
)
QUOTA = {"PAGATA": "pagata", "DA_PAGARE": "da pagare", "NESSUNA": "non emessa"}
LARGHEZZA_MASSIMA = 60


def _scrivi(foglio: Worksheet, valori, grassetto: bool = False, colore: str = "") -> None:
    """One row; a text stays text, also when it looks like a formula."""
    numero = foglio.max_row + 1 if foglio["A1"].value is not None else 1
    for colonna, valore in enumerate(valori, start=1):
        cella = foglio.cell(numero, colonna)
        if isinstance(valore, str):
            cella.value = ILLEGAL_CHARACTERS_RE.sub("", valore)
            cella.data_type = "s"
        else:
            cella.value = valore
        cella.font = Font(bold=grassetto)
        if colore:
            cella.fill = PatternFill("solid", fgColor=colore)
        cella.alignment = Alignment(vertical="top", wrap_text=isinstance(valore, str))


def _larghezze(foglio: Worksheet, dalla_riga: int) -> None:
    for colonna in foglio.iter_cols(min_row=dalla_riga):
        larghezza = max(len(str(c.value or "")) for c in colonna) + 4
        foglio.column_dimensions[colonna[0].column_letter].width = min(larghezza, LARGHEZZA_MASSIMA)


def _conta(righe: list[dict]) -> list[int]:
    """In order means completed, the members only to upload to BuonaStrada included (DEC-542)."""
    da_completare = [r for r in righe if r["stato"] != COMPLETATO]
    da_caricare = sum(1 for r in righe if r["stato"] == COMPLETATO and r["manca_gruppo"])
    famiglia = sum(1 for r in da_completare if r["manca_famiglia"])
    return [
        len(righe),
        len(righe) - len(da_completare),
        da_caricare,
        len(da_completare),
        famiglia,
        len(da_completare) - famiglia,
        *(sum(1 for r in righe if r["stato"] == stato) for stato in STATI),
    ]


def xlsx(dati: dict, giorno: date) -> bytes:
    """`dati` is `censimento.tabella()`."""
    righe = dati["righe"]
    libro = Workbook()
    riepilogo = libro.active
    riepilogo.title = "Riepilogo"
    _scrivi(riepilogo, [f"Censimento {dati['anno']}: situazione al {giorno:%d/%m/%Y}"], True)
    riepilogo["A1"].alignment = Alignment(wrap_text=False)
    _scrivi(riepilogo, RIEPILOGO, True)
    for unita in sorted({r["unita"] for r in righe}):
        _scrivi(riepilogo, [unita, *_conta([r for r in righe if r["unita"] == unita])])
    _scrivi(riepilogo, ["Totale", *_conta(righe)], True)
    _larghezze(riepilogo, 2)
    prima = len(RIEPILOGO) - len(STATI) + 1
    for colonna, (_, colore, _) in enumerate(STATI.values(), start=prima):
        riepilogo.cell(2, colonna).fill = PatternFill("solid", fgColor=colore)
    # The legend, after a blank row and after the widths: its texts run over the next cells.
    riepilogo.cell(riepilogo.max_row + 2, 1, "Colori del foglio «Soci»").font = Font(bold=True)
    for nome, colore, significato in STATI.values():
        numero = riepilogo.max_row + 1
        riepilogo.cell(numero, 1, nome).fill = PatternFill("solid", fgColor=colore)
        riepilogo.cell(numero, 2, significato)
    riepilogo.freeze_panes = "A3"

    soci = libro.create_sheet("Soci")
    _scrivi(soci, SOCI, True)
    for r in sorted(
        righe,
        # Who has something to complete, then who is to upload to BuonaStrada, then the others.
        key=lambda r: (
            r["stato"] == COMPLETATO,
            not r["manca_gruppo"] if r["stato"] == COMPLETATO else False,
            r["unita"],
            r["cognome"],
            r["nome"],
        ),
    ):
        _scrivi(
            soci,
            [
                r["unita"],
                r["cognome"],
                r["nome"],
                STATI[r["stato"]][0],
                "capo" if r["capo"] else "ragazzo/a",
                "a posto" if r["privacy_a_posto"] else "da completare",
                QUOTA[r["quota"]],
                "; ".join(r["manca_famiglia"]),
                "; ".join(r["manca_gruppo"]),
            ],
            colore=STATI[r["stato"]][1],
        )
    _larghezze(soci, 1)
    soci.freeze_panes = "A2"
    soci.auto_filter.ref = soci.dimensions
    uscita = io.BytesIO()
    libro.save(uscita)
    return uscita.getvalue()
