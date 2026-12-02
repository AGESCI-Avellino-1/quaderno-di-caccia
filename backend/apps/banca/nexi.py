"""Reading the list of card payments taken by the group's POS, as Nexi exports it (CSV
separated by semicolons; structure in docs/analisi/estratto-conto-banca.md).

Nexi pays them into the bank account later, several at a time and without its fee: the
list tells which payments, gross and fee, make up each "Accredito POS" of the bank
(DEC-495). Only the payments Nexi has accounted are read. No card number is kept."""

import csv
import hashlib
import io
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError

COLONNE = (
    "Data",
    "N. autorizzazione",
    "Importo",
    "Stato transazione",
    "Circuito",
    "Commissione calcolata arrotondata",
    "Netto transazione arrotondato",
    "Data Contabilizzazione",
)
CONTABILIZZATA = "Contabilizzata"
ERRORE = "Non è un elenco delle transazioni del POS Nexi nel formato atteso (CSV)."


@dataclass
class Transazione:
    data: date
    data_contabile: date
    importo: Decimal
    commissione: Decimal
    netto: Decimal
    circuito: str
    codice: str

    @property
    def impronta(self) -> str:
        return hashlib.sha256(f"nexi|{self.codice}".encode()).hexdigest()


def riconosce(testo: str) -> bool:
    prima = testo.lstrip("\ufeff").split("\n", 1)[0]
    return all(c in prima.split(";") for c in COLONNE)


def _euro(valore: str) -> Decimal:
    try:
        return Decimal(valore.strip().replace(".", "").replace(",", ".")).quantize(Decimal("0.01"))
    except (InvalidOperation, AttributeError) as e:
        raise ValidationError(ERRORE) from e


def _data(valore: str) -> date:
    try:
        return datetime.strptime(valore.strip(), "%d.%m.%Y").date()
    except (ValueError, AttributeError) as e:
        raise ValidationError(ERRORE) from e


def _codice(riga: dict) -> str:
    """Nexi's own id when it gives one, else date, authorisation and amount."""
    proprio = (riga.get("Omnichannel ID") or "").strip()
    if proprio and proprio != "-":
        return proprio
    return "|".join(
        (riga["Data"].strip(), riga["N. autorizzazione"].strip(), riga["Importo"].strip())
    )


def leggi(contenuto: bytes) -> list[Transazione]:
    try:
        testo = contenuto.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise ValidationError(ERRORE) from e
    lettore = csv.DictReader(io.StringIO(testo), delimiter=";")
    if not lettore.fieldnames or not all(c in lettore.fieldnames for c in COLONNE):
        raise ValidationError(ERRORE)
    transazioni = []
    for r in lettore:
        if (r.get("Stato transazione") or "").strip() != CONTABILIZZATA:
            continue
        importo = _euro(r["Importo"])
        commissione = _euro(r["Commissione calcolata arrotondata"])
        netto = _euro(r["Netto transazione arrotondato"])
        if importo - commissione != netto:
            raise ValidationError(ERRORE)
        transazioni.append(
            Transazione(
                data=_data(r["Data"]),
                data_contabile=_data(r["Data Contabilizzazione"]),
                importo=importo,
                commissione=commissione,
                netto=netto,
                circuito=(r.get("Circuito") or "").strip()[:60],
                codice=_codice(r),
            )
        )
    if not transazioni:
        raise ValidationError("Il file di Nexi non ha transazioni contabilizzate.")
    return transazioni
