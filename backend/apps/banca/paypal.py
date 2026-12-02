"""Reading PayPal's activity export (CSV, the account in Italian; structure in
docs/analisi/estratto-conto-banca.md).

Columns are found by their name. Only the lines that change the balance ("Impatto sul
saldo" Accredito or Addebito) are read; each carries the gross amount and the fee PayPal
kept, and the balance after it: the file is refused when one line does not follow from the
one before (DEC-221, DEC-494). PayPal writes the newest line first or last depending on the
export: both orders are accepted."""

import csv
import io
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError

from .estratto import Estratto, Movimento

COLONNE = (
    "Data",
    "Nome",
    "Tipo",
    "Valuta",
    "Lordo",
    "Tariffa",
    "Netto",
    "Codice transazione",
    "Saldo",
    "Impatto sul saldo",
)
# Only these change the balance; "Memo" lines (a request, an authorisation) do not.
IMPATTI = ("Accredito", "Addebito")
ERRORE = "Non è un file delle attività di PayPal nel formato atteso (CSV, in italiano)."


def riconosce(testo: str) -> bool:
    prima = testo.lstrip("\ufeff").split("\n", 1)[0]
    return all(f'"{c}"' in prima or c in prima.split(",") for c in COLONNE)


def _euro(valore: str) -> Decimal:
    valore = (valore or "").strip()
    if not valore:
        return Decimal("0.00")
    try:
        return Decimal(valore.replace(".", "").replace(",", ".")).quantize(Decimal("0.01"))
    except InvalidOperation as e:
        raise ValidationError(ERRORE) from e


def _data(valore: str) -> date:
    try:
        return datetime.strptime(valore.strip(), "%d/%m/%Y").date()
    except ValueError as e:
        raise ValidationError(ERRORE) from e


def _dettaglio(riga: dict) -> str:
    """Who, what for and PayPal's code: the bank's long text of a PayPal line (personal
    data, DEC-226)."""
    parti = [
        ("Nome", riga.get("Nome")),
        ("Oggetto", riga.get("Titolo oggetto") or riga.get("Oggetto")),
        ("Messaggio", riga.get("Messaggio")),
        ("Ordine", riga.get("N° ordine commerciante")),
        ("Codice", riga.get("Codice transazione")),
    ]
    return " · ".join(f"{nome}: {v.strip()}" for nome, v in parti if v and v.strip())


def _segue(righe: list[dict]) -> bool:
    for prima, dopo in zip(righe, righe[1:], strict=False):
        if _euro(prima["Saldo"]) + _euro(dopo["Netto"]) != _euro(dopo["Saldo"]):
            return False
    return True


def leggi(contenuto: bytes) -> Estratto:
    try:
        testo = contenuto.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise ValidationError(ERRORE) from e
    lettore = csv.DictReader(io.StringIO(testo))
    if not lettore.fieldnames or not all(c in lettore.fieldnames for c in COLONNE):
        raise ValidationError(ERRORE)
    righe = [r for r in lettore if (r.get("Impatto sul saldo") or "").strip() in IMPATTI]
    if not righe:
        raise ValidationError("Il file di PayPal non ha movimenti.")
    if any((r.get("Valuta") or "").strip() != "EUR" for r in righe):
        raise ValidationError(
            "Il file di PayPal ha movimenti in un'altra valuta: l'app tiene solo gli euro."
        )
    for r in righe:
        if _euro(r["Lordo"]) + _euro(r["Tariffa"]) != _euro(r["Netto"]):
            raise ValidationError(ERRORE)
    if not _segue(righe):
        righe.reverse()
        if not _segue(righe):
            raise ValidationError(
                "I movimenti del file non tornano con i saldi di PayPal: scarica di nuovo il "
                "file delle attività."
            )
    movimenti = [
        Movimento(
            data=_data(r["Data"]),
            data_valuta=None,
            operazione=r["Tipo"].strip()[:200],
            dettaglio=_dettaglio(r),
            importo=_euro(r["Lordo"]),
            commissione=_euro(r["Tariffa"]),
            codice=r["Codice transazione"].strip(),
        )
        for r in righe
    ]
    return Estratto(
        data_iniziale=movimenti[0].data,
        saldo_iniziale=_euro(righe[0]["Saldo"]) - _euro(righe[0]["Netto"]),
        data_finale=movimenti[-1].data,
        saldo_finale=_euro(righe[-1]["Saldo"]),
        movimenti=movimenti,
    )
