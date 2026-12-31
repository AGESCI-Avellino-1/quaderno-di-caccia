"""The count of a stock with an Excel file (DEC-543): one sheet per category, one row per item
and size, downloaded, filled in and loaded back. Loading only previews the differences; they are
written by `deposito.conta`, as a count by hand. The file is never stored.

A blank cell changes nothing, 0 means none left (for the threshold: no threshold). A hidden
column has what the stock held at the download: a cell left as it was is no change, even if the
stock moved since; one changed on a stock that moved is told in the preview."""

import io
from datetime import date

from django.core.exceptions import ValidationError
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from apps.core.compressi import controlla_zip
from apps.core.excel import aggiungi, scrivi_cella
from apps.organizzazione.models import Unita

from . import deposito
from .models import CategoriaShop

INTESTAZIONE = (
    "Codice",
    "Alla data del file",
    "Soglia alla data del file",
    "Articolo",
    "Taglia",
    "Pezzi in deposito",
    "Da ricomprare sotto",
)
NASCOSTE = ("A", "B", "C")
DA_COMPILARE = PatternFill("solid", fgColor="FFF2A8")
MASSIMO_FILE = 5 * 1024**2
MASSIMO_RIGHE = 5000
# Rows looked at in a sheet, the empty ones too: an editor may leave many after the last.
MASSIMO_RIGHE_LETTE = 100_000
NON_VALIDO = (
    "Non riconosco il file: scaricalo da questa pagina, scrivi i pezzi e ricaricalo in formato "
    ".xlsx."
)


def _segno(unita: Unita | None) -> str:
    return f"QDC-DEPOSITO-{unita.pk if unita else 0}"


def crea(unita: Unita | None, giorno: date) -> bytes:
    libro = Workbook()
    guida = libro.active
    guida.title = "Istruzioni"
    for riga in (
        f"Deposito ScoutShop: {deposito.nome_deposito(unita)}, al {giorno:%d/%m/%Y}",
        "Un foglio per categoria. Scrivi nelle colonne gialle:",
        "• Pezzi in deposito: quanti ce ne sono davvero. Vuota non cambia niente, 0 vuol dire finiti.",
        "• Da ricomprare sotto: facoltativa. Vuota non cambia niente, 0 toglie la soglia.",
        "Non cambiare le altre colonne. Poi salva e carica il file nella pagina Deposito:",
        "prima di scrivere qualcosa l'app ti mostra le differenze.",
    ):
        aggiungi(guida, [riga])
    guida["A1"].font = Font(bold=True)
    guida.column_dimensions["A"].width = 95
    # Which stock the file is of, checked when it comes back.
    scrivi_cella(guida["B1"], _segno(unita))
    guida.column_dimensions["B"].hidden = True
    righe = deposito.contenuto(unita)
    for categoria, nome in CategoriaShop.choices:
        della_categoria = [r for r in righe if r["categoria"] == categoria]
        if not della_categoria:
            continue
        foglio = libro.create_sheet(nome)
        foglio.append(INTESTAZIONE)
        for cella in foglio[1]:
            cella.font = Font(bold=True)
            cella.alignment = Alignment(wrap_text=True, vertical="top")
        for numero, r in enumerate(della_categoria, start=2):
            pezzi = r["pezzi"] if r["contato"] else None
            scrivi_cella(foglio.cell(numero, 1), f"{r['articolo_id']}|{r['taglia']}")
            foglio.cell(numero, 2, r["pezzi"])
            foglio.cell(numero, 3, r["soglia"])
            scrivi_cella(foglio.cell(numero, 4), r["nome_articolo"])
            scrivi_cella(foglio.cell(numero, 5), r["taglia"])
            foglio.cell(numero, 6, pezzi).fill = DA_COMPILARE
            foglio.cell(numero, 7, r["soglia"]).fill = DA_COMPILARE
        for colonna in NASCOSTE:
            foglio.column_dimensions[colonna].hidden = True
        for colonna, larghezza in (("D", 60), ("E", 14), ("F", 14), ("G", 16)):
            foglio.column_dimensions[colonna].width = larghezza
        foglio.freeze_panes = "A2"
        foglio.auto_filter.ref = f"D1:G{len(della_categoria) + 1}"
    uscita = io.BytesIO()
    libro.save(uscita)
    return uscita.getvalue()


def _apri(contenuto: bytes):
    if len(contenuto) > MASSIMO_FILE:
        raise ValidationError("Il file è troppo grande: il massimo è 5 MB.")
    try:
        controlla_zip(contenuto)
        return load_workbook(io.BytesIO(contenuto), read_only=True, data_only=True)
    except ValidationError:
        raise
    except Exception as errore:  # noqa: BLE001 - any broken file is the same answer
        raise ValidationError(NON_VALIDO) from errore


def _righe(foglio) -> list[tuple[int, tuple]]:
    """The rows under the header that hold something, with their number."""
    troppe = ValidationError(
        f"Foglio {foglio.title}: ci sono troppe righe, al massimo {MASSIMO_RIGHE}. Scarica di "
        "nuovo il file da questa pagina e scrivi lì i pezzi."
    )
    righe = []
    tutte = foglio.iter_rows(max_row=MASSIMO_RIGHE_LETTE + 1, max_col=7, values_only=True)
    for numero, celle in enumerate(tutte, start=1):
        if numero > MASSIMO_RIGHE_LETTE:
            raise troppe
        if numero > 1 and any(c is not None for c in celle):
            if len(righe) == MASSIMO_RIGHE:
                raise troppe
            righe.append((numero, celle))
    return righe


def _numero(valore, dove: str) -> int | None:
    if valore is None or (isinstance(valore, str) and not valore.strip()):
        return None
    try:
        if isinstance(valore, bool):
            raise ValueError
        numero = float(str(valore).strip().replace(",", "."))
        if numero != int(numero) or not 0 <= numero <= deposito.MASSIMO:
            raise ValueError
    except (ValueError, OverflowError) as errore:
        raise ValidationError(
            f"{dove}: scrivi un numero intero da 0 a {deposito.MASSIMO}."
        ) from errore
    return int(numero)


def leggi(contenuto: bytes, unita: Unita | None) -> dict:
    """The differences between the file and the stock now, and the rows not recognised."""
    libro = _apri(contenuto)
    try:
        prima_riga = next(libro["Istruzioni"].iter_rows(max_row=1, max_col=2, values_only=True))
        segno = prima_riga[1]
        fogli = [(f.title, _righe(f)) for f in libro if f.title != "Istruzioni"]
    except ValidationError:
        raise
    except Exception as errore:  # noqa: BLE001
        raise ValidationError(NON_VALIDO) from errore
    if not isinstance(segno, str) or not segno.startswith("QDC-DEPOSITO-"):
        raise ValidationError(NON_VALIDO)
    if segno != _segno(unita):
        raise ValidationError(
            "Questo file è di un altro deposito: scegli il deposito giusto e ricaricalo."
        )
    ora = {(r["articolo_id"], r["taglia"]): r for r in deposito.contenuto(unita)}
    differenze: list[dict] = []
    non_riconosciute = 0
    viste = set()
    for foglio, righe in fogli:
        for numero, celle in righe:
            celle = (*celle, *(None,) * (7 - len(celle)))
            articolo, _, taglia = str(celle[0] or "").partition("|")
            riga = ora.get((int(articolo), taglia)) if articolo.isdecimal() else None
            if riga is None:
                non_riconosciute += 1
                continue
            dove = f"Foglio {foglio}, riga {numero}"
            chiave = (riga["articolo_id"], taglia)
            if chiave in viste:
                raise ValidationError(f"{dove}: {riga['nome_articolo']} compare due volte.")
            viste.add(chiave)
            al_file = _numero(celle[1], dove) or 0
            pezzi = _numero(celle[5], dove)
            soglia = _numero(celle[6], dove)
            if pezzi in (al_file, riga["pezzi"]):
                pezzi = None
            if soglia is not None and soglia in (
                _numero(celle[2], dove) or 0,
                riga["soglia"] or 0,
            ):
                soglia = None
            if pezzi is None and soglia is None:
                continue
            differenze.append(
                {
                    "articolo_id": riga["articolo_id"],
                    "nome_articolo": riga["nome_articolo"],
                    "categoria": riga["categoria"],
                    "taglia": taglia,
                    "prima": riga["pezzi"],
                    "pezzi": pezzi,
                    "soglia_prima": riga["soglia"],
                    "soglia": soglia,
                    # The stock moved after the download: to look at before writing.
                    "al_file": al_file,
                    "cambiato": pezzi is not None and al_file != riga["pezzi"],
                }
            )
    return {"differenze": differenze, "non_riconosciute": non_riconosciute}
