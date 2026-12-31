"""Reading the bank's "Lista Movimenti" export (XLSX; structure in
docs/analisi/estratto-conto-banca.md). Rows are found by the header, not by number:
the part above may change. Only the operations already accounted are read; the
initial balance plus the movements must give the final balance, or the file is
refused (DEC-221)."""

import hashlib
import io
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

import openpyxl
from django.core.exceptions import ValidationError

from apps.core.compressi import controlla_zip

INTESTAZIONE = ("Data contabile", "Descrizione", "Accrediti", "Addebiti", "Descrizione estesa")
SALDO_INIZIALE = "Saldo contabile iniziale in Euro"
SALDO_FINALE = "Saldo contabile finale in Euro"
NON_CONTABILIZZATE = "Operazioni non contabilizzate"
# Far more than a year of an account; the cells past the last column are not kept.
MASSIMO_RIGHE = 20_000
MASSIMO_COLONNE = 100
TROPPE_RIGHE = "Il file ha più di 20.000 righe: scarica dalla banca un periodo più breve."
NON_E_LISTA_MOVIMENTI = "Non è un estratto conto della banca nel formato atteso (Lista Movimenti)."


@dataclass
class Movimento:
    data: date
    data_valuta: date | None
    operazione: str
    dettaglio: str
    # Money in or out, before the fee kept by whoever moved it (PayPal): the line's
    # effect on the account is `importo + commissione`.
    importo: Decimal
    commissione: Decimal = Decimal("0.00")
    # The operation's own code, when the file gives one (PayPal): it alone tells a line
    # loaded twice.
    codice: str = ""
    # How many equal lines come before this one in the same file (`numera_ripetizioni`).
    ripetizione: int = 0

    @property
    def impronta(self) -> str:
        if self.codice:
            testo = f"codice|{self.codice}"
        else:
            testo = f"{self.data.isoformat()}|{self.importo}|{self.dettaglio.strip()}"
        # The first of equal lines keeps the fingerprint it has always had.
        if self.ripetizione:
            testo = f"{testo}|{self.ripetizione}"
        return hashlib.sha256(testo.encode()).hexdigest()


def numera_ripetizioni(movimenti: list[Movimento]) -> None:
    """Two lines of one file with the same date, amount and description are two operations:
    from the second on their fingerprint says so."""
    viste: Counter[str] = Counter()
    for movimento in movimenti:
        movimento.ripetizione = 0
        prima = movimento.impronta
        movimento.ripetizione = viste[prima]
        viste[prima] += 1


@dataclass
class Estratto:
    data_iniziale: date | None
    saldo_iniziale: Decimal
    data_finale: date | None
    saldo_finale: Decimal
    movimenti: list[Movimento]


def _euro(valore) -> Decimal:
    if valore in (None, ""):
        return Decimal("0.00")
    if isinstance(valore, str):
        valore = valore.replace(".", "").replace(",", ".")
    return Decimal(str(valore)).quantize(Decimal("0.01"))


def _data(valore) -> date | None:
    if isinstance(valore, datetime):
        return valore.date()
    if isinstance(valore, date):
        return valore
    if isinstance(valore, str):
        try:
            return datetime.strptime(valore.strip(), "%d.%m.%Y").date()
        except ValueError:
            return None
    return None


def righe_excel(contenuto: bytes) -> list[list]:
    """The rows of the first sheet of an XLSX, with the caps above."""
    controlla_zip(contenuto)
    foglio = openpyxl.load_workbook(io.BytesIO(contenuto), read_only=True, data_only=True).active
    righe = []
    for riga in foglio.iter_rows(max_row=MASSIMO_RIGHE + 1, values_only=True):
        righe.append(list(riga[:MASSIMO_COLONNE]))
    if len(righe) > MASSIMO_RIGHE:
        raise ValidationError(TROPPE_RIGHE)
    return righe


def leggi(contenuto: bytes) -> Estratto:
    errore = NON_E_LISTA_MOVIMENTI
    try:
        righe = righe_excel(contenuto)
    except ValidationError:
        raise
    except Exception as e:  # noqa: BLE001 - any broken file is the same answer
        raise ValidationError(errore) from e
    date_saldi: dict[str, date | None] = {}
    colonne: dict[str, int] | None = None
    saldo_iniziale = saldo_finale = None
    movimenti: list[Movimento] = []
    for riga in righe:
        testi = [c.strip() if isinstance(c, str) else c for c in riga]
        if colonne is None:
            for i, c in enumerate(testi):
                if c in ("Saldo contabile iniziale al:", "Saldo contabile finale al:"):
                    date_saldi[c] = _data(testi[i + 1]) if i + 1 < len(testi) else None
            if all(t in testi for t in INTESTAZIONE):
                colonne = {t: testi.index(t) for t in testi if isinstance(t, str) and t}
            continue
        if NON_CONTABILIZZATE in testi:
            break

        def cella(nome, testi=testi, colonne=colonne):
            i = colonne.get(nome)
            return testi[i] if i is not None and i < len(testi) else None

        descrizione = cella("Descrizione")
        if descrizione == SALDO_INIZIALE:
            saldo_iniziale = _euro(cella("Addebiti") or cella("Accrediti"))
            continue
        if descrizione == SALDO_FINALE:
            saldo_finale = _euro(cella("Addebiti") or cella("Accrediti"))
            continue
        quando = _data(cella("Data contabile"))
        if quando is None:
            continue
        accredito, addebito = cella("Accrediti"), cella("Addebiti")
        importo = _euro(accredito) if accredito not in (None, "") else -abs(_euro(addebito))
        movimenti.append(
            Movimento(
                data=quando,
                data_valuta=_data(cella("Data valuta")),
                operazione=str(descrizione or "").strip()[:200],
                dettaglio=str(cella("Descrizione estesa") or "").strip(),
                importo=importo,
            )
        )
    if colonne is None or saldo_iniziale is None or saldo_finale is None:
        raise ValidationError(errore)
    if saldo_iniziale + sum((m.importo for m in movimenti), Decimal("0")) != saldo_finale:
        raise ValidationError(
            "I movimenti del file non tornano con i saldi iniziale e finale: scarica di nuovo "
            "l'estratto conto dalla banca."
        )
    numera_ripetizioni(movimenti)
    return Estratto(
        data_iniziale=date_saldi.get("Saldo contabile iniziale al:"),
        saldo_iniziale=saldo_iniziale,
        data_finale=date_saldi.get("Saldo contabile finale al:"),
        saldo_finale=saldo_finale,
        movimenti=movimenti,
    )
