"""Reading the statement of a bank the app does not know, with the account's own format
(DEC-503): an Excel (XLSX) or CSV file, columns found by the text of their header.

The file's text holds personal data (who paid, the reason): it is shown back only to who
loads it, never logged, never stored but in the lines of the statement.
"""

import csv
import io
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError

from .estratto import (
    MASSIMO_RIGHE,
    TROPPE_RIGHE,
    Estratto,
    Movimento,
    numera_ripetizioni,
    righe_excel,
)
from .models import FormatoEstratto

RIGHE_INIZIO = 15  # the first lines of the file, to choose the header's
RIGHE_ANTEPRIMA = 8
CENTESIMI = Decimal("0.01")


class _PuntoEVirgola(csv.excel):
    delimiter = ";"


def righe_del_file(contenuto: bytes) -> list[list]:
    """Every line of the file: an Excel's cells keep their type (dates, numbers), a CSV's
    are text."""
    if contenuto.startswith(b"PK"):
        try:
            return righe_excel(contenuto)
        except ValidationError:
            raise
        except Exception as e:  # noqa: BLE001 - any broken file is the same answer
            raise ValidationError("Il file Excel non si apre.") from e
    for codifica in ("utf-8-sig", "cp1252"):
        try:
            testo = contenuto.decode(codifica)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValidationError("Il file non è né un Excel né un CSV leggibile.")
    if "\x00" in testo:
        raise ValidationError("Il file non è né un Excel né un CSV leggibile.")
    try:
        dialetto = csv.Sniffer().sniff(testo[:4096], delimiters=";,\t|")
    except csv.Error:
        dialetto = (
            _PuntoEVirgola if testo[:4096].count(";") > testo[:4096].count(",") else csv.excel
        )
    righe = []
    for riga in csv.reader(io.StringIO(testo), dialetto):
        if len(righe) == MASSIMO_RIGHE:
            raise ValidationError(TROPPE_RIGHE)
        righe.append([c.strip() for c in riga])
    return righe


def testo_cella(valore) -> str:
    if valore is None:
        return ""
    if isinstance(valore, datetime):
        return valore.strftime("%d/%m/%Y")
    if isinstance(valore, date):
        return valore.strftime("%d/%m/%Y")
    return str(valore).strip()


def numero(valore, separatore: str = ",") -> Decimal | None:
    """An amount as banks write it: «1.234,56», «-12,30», «12,30-», «€ 5», or a number of
    an Excel cell."""
    if valore in (None, ""):
        return None
    if isinstance(valore, bool):
        return None
    if isinstance(valore, int | float | Decimal):
        return Decimal(str(valore)).quantize(CENTESIMI)
    testo = str(valore).strip().replace("€", "").replace(" ", "").replace(" ", "")
    if testo.endswith("-") and len(testo) > 1:
        testo = "-" + testo[:-1]
    if testo.startswith("+"):
        testo = testo[1:]
    if separatore == ",":
        testo = testo.replace(".", "").replace(",", ".")
    else:
        testo = testo.replace(",", "")
    try:
        risultato = Decimal(testo)
    except InvalidOperation:
        return None
    return risultato.quantize(CENTESIMI) if risultato.is_finite() else None


def data(valore, formato: str) -> date | None:
    if isinstance(valore, datetime):
        return valore.date()
    if isinstance(valore, date):
        return valore
    testo = testo_cella(valore)
    if not testo:
        return None
    for candidato in (testo, testo[:10]):
        try:
            return datetime.strptime(candidato, formato).date()
        except ValueError:
            continue
    return None


def _indici(intestazione: list, formato: FormatoEstratto) -> dict[str, int]:
    testi = [testo_cella(c) for c in intestazione]
    indici = {}
    for campo in (
        "colonna_data",
        "colonna_descrizione",
        "colonna_dettaglio",
        "colonna_importo",
        "colonna_accrediti",
        "colonna_addebiti",
        "colonna_data_valuta",
        "colonna_saldo",
    ):
        nome = getattr(formato, campo)
        if not nome:
            continue
        if nome not in testi:
            raise ValidationError(
                f"Nel file manca la colonna «{nome}»: il file non è nel formato del conto."
            )
        indici[campo] = testi.index(nome)
    return indici


def controlla(formato: FormatoEstratto) -> None:
    """What a format needs: the date, the description and the amounts."""
    if not formato.colonna_data or not formato.colonna_descrizione:
        raise ValidationError("Indica le colonne della data e della descrizione.")
    if not formato.colonna_importo and not (formato.colonna_accrediti and formato.colonna_addebiti):
        raise ValidationError("Indica la colonna dell'importo, oppure accrediti e addebiti.")
    if formato.colonna_importo and (formato.colonna_accrediti or formato.colonna_addebiti):
        raise ValidationError("O la colonna dell'importo, o accrediti e addebiti: non tutte.")
    if formato.riga_intestazione < 1:
        raise ValidationError("La riga delle intestazioni parte da 1.")


def _movimenti(righe: list[list], formato: FormatoEstratto) -> list[tuple[Movimento, Decimal]]:
    """The lines with a date and an amount, oldest first, each with the balance after it
    (None without the balance's column)."""
    controlla(formato)
    if len(righe) < formato.riga_intestazione:
        raise ValidationError("Il file ha meno righe della riga delle intestazioni.")
    indici = _indici(righe[formato.riga_intestazione - 1], formato)
    sep = formato.separatore_decimali

    def cella(riga, campo):
        i = indici.get(campo)
        return riga[i] if i is not None and i < len(riga) else None

    letti = []
    for riga in righe[formato.riga_intestazione :]:
        quando = data(cella(riga, "colonna_data"), formato.formato_data)
        if quando is None:
            continue  # totals, notes, empty lines
        if formato.colonna_importo:
            importo = numero(cella(riga, "colonna_importo"), sep)
        else:
            accredito = numero(cella(riga, "colonna_accrediti"), sep)
            addebito = numero(cella(riga, "colonna_addebiti"), sep)
            importo = accredito if accredito else (-abs(addebito) if addebito else None)
        if not importo:
            continue
        saldo = numero(cella(riga, "colonna_saldo"), sep) if formato.colonna_saldo else None
        letti.append(
            (
                Movimento(
                    data=quando,
                    data_valuta=data(cella(riga, "colonna_data_valuta"), formato.formato_data),
                    operazione=testo_cella(cella(riga, "colonna_descrizione"))[:200],
                    dettaglio=testo_cella(cella(riga, "colonna_dettaglio")),
                    importo=importo,
                ),
                saldo,
            )
        )
    if len(letti) > 1 and letti[0][0].data > letti[-1][0].data:
        letti.reverse()  # newest first in the file
    return letti


def leggi(contenuto: bytes, formato: FormatoEstratto) -> Estratto:
    """The lines; with the balance's column the balances are checked line by line, as for
    the ready formats (DEC-221); without it the balances are None."""
    letti = _movimenti(righe_del_file(contenuto), formato)
    if not letti:
        raise ValidationError(
            "Nessun movimento letto: controlla il formato del conto (colonne, date, decimali)."
        )
    movimenti = [m for m, _ in letti]
    numera_ripetizioni(movimenti)
    saldo_iniziale = saldo_finale = None
    if formato.colonna_saldo:
        if any(s is None for _, s in letti):
            raise ValidationError("Una riga non ha il saldo: controlla la colonna del saldo.")
        saldo_iniziale = letti[0][1] - letti[0][0].importo
        corrente = saldo_iniziale
        for movimento, saldo in letti:
            corrente += movimento.importo
            if corrente != saldo:
                raise ValidationError(
                    "I movimenti del file non tornano con i saldi: controlla il formato o "
                    "scarica di nuovo il file dalla banca."
                )
        saldo_finale = corrente
    return Estratto(
        data_iniziale=movimenti[0].data,
        saldo_iniziale=saldo_iniziale,
        data_finale=movimenti[-1].data,
        saldo_finale=saldo_finale,
        movimenti=movimenti,
    )


def anteprima(contenuto: bytes, formato: FormatoEstratto | None) -> dict:
    """For the form: the first lines of the file (to choose the header's), the headers and,
    with a format, the first lines it reads or why it reads none."""
    righe = righe_del_file(contenuto)
    uscita = {
        "inizio": [[testo_cella(c) for c in r] for r in righe[:RIGHE_INIZIO]],
        "intestazioni": [],
        "movimenti": [],
        "letti": 0,
        "errore": "",
    }
    if formato is None:
        return uscita
    if len(righe) >= formato.riga_intestazione >= 1:
        uscita["intestazioni"] = [
            t for t in (testo_cella(c) for c in righe[formato.riga_intestazione - 1]) if t
        ]
    try:
        letti = _movimenti(righe, formato)
    except ValidationError as errore:
        uscita["errore"] = " ".join(errore.messages)
        return uscita
    uscita["letti"] = len(letti)
    uscita["movimenti"] = [
        {
            "data": m.data,
            "descrizione": m.operazione,
            "dettaglio": m.dettaglio[:200],
            "importo": m.importo,
            "saldo": saldo,
        }
        for m, saldo in letti[:RIGHE_ANTEPRIMA]
    ]
    if not letti:
        uscita["errore"] = "Nessun movimento letto: controlla colonne, date e decimali."
    return uscita
