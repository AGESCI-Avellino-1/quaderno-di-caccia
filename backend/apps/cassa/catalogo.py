"""The categories of the cash book: the lines of the Modello D (DEC-87).

A category is a scout item of a line or, for a line without scout items, the line
itself; lines that cannot be selected (5x1000, staff) are left out. Read from the
catalogs in `data/cataloghi/`, one file per vademecum: a balance year uses the newest file
not later than itself (an earlier year than every file, the oldest), so a new vademecum
does not change the years before it. A movement keeps the code and the name of its
category as they were when it was recorded.
"""

import json
import re
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

from apps.core.anno import AnnoAssociativo

CATALOGHI = Path(__file__).resolve().parent.parent.parent / "data" / "cataloghi"
ENTRATA, USCITA = "E", "U"


@dataclass(frozen=True)
class Voce:
    id: str  # e.g. "U:A.5:2": side, line, position of the scout item ("m" = the line)
    lato: str  # E or U
    riga: str  # e.g. "A.5", the Modello D line
    titolo_riga: str
    nome: str  # the scout item, or the line's title
    # False for the app's own categories it uses by itself only (cash differences).
    a_mano: bool = True


@dataclass(frozen=True)
class Catalogo:
    anno_bilancio: str
    voci: tuple[Voce, ...]
    righe: tuple[tuple[str, str, str], ...]  # (side, line, title), selectable or not
    # (side, section letter, title), in the form's order.
    sezioni: tuple[tuple[str, str, str], ...] = ()

    def voce(self, id_voce: str) -> Voce | None:
        return next((v for v in self.voci if v.id == id_voce), None)

    def cerca(self, lato: str, riga: str, inizio: str = "") -> Voce:
        """The first category of a line whose name starts with `inizio`."""
        return next(
            v for v in self.voci if v.lato == lato and v.riga == riga and v.nome.startswith(inizio)
        )


# The app's own categories under a Modello D line, so these movements are easy to find
# when writing the balance on the national app (DEC-254): (side, line, key, name, chosen by
# hand). PayPal's extra paid by the family with the bank income, what PayPal keeps with the
# bank charges; a cash check's difference, shortfall and surplus (DEC-469); the ScoutShop
# orders (DEC-470).
VOCI_QDC = (
    (ENTRATA, "D.1", "paypal", "Quota PayPal", True),
    (USCITA, "A.2", "paypal", "Trattenuta PayPal", True),
    (USCITA, "A.5", "differenza", "Differenza di cassa", False),
    (ENTRATA, "A.10", "differenza", "Differenza di cassa", False),
    (USCITA, "A.1", "scoutshop", "Acquisti per ordini ScoutShop", True),
    (ENTRATA, "A.3", "scoutshop", "Rimborso ordini ScoutShop", True),
)
QUOTA_PAYPAL, TRATTENUTA_PAYPAL = "E:D.1:paypal", "U:A.2:paypal"
AMMANCO, ECCEDENZA = "U:A.5:differenza", "E:A.10:differenza"
ACQUISTI_SCOUTSHOP, RIMBORSO_SCOUTSHOP = "U:A.1:scoutshop", "E:A.3:scoutshop"


def _file_per_anno(anno_fine: int) -> Path:
    """`modello_d_2024_2025.json` is the balance 2024/25, associative year 2025."""
    files = sorted(
        (int(trovato.group(1)), file)
        for file in CATALOGHI.glob("modello_d_*.json")
        if (trovato := re.fullmatch(r"modello_d_\d{4}_(\d{4})\.json", file.name))
    )
    validi = [file for fine, file in files if fine <= anno_fine]
    return validi[-1] if validi else files[0][1]


def catalogo(anno: AnnoAssociativo | int | None = None) -> Catalogo:
    """The catalog of a balance year (an associative year, or its end year); the current one
    by default."""
    if anno is None:
        anno = AnnoAssociativo.corrente()
    return _catalogo(_file_per_anno(anno if isinstance(anno, int) else anno.anno_fine))


def catalogo_del_giorno(giorno: date) -> Catalogo:
    return catalogo(AnnoAssociativo.da_data(giorno))


@cache
def _catalogo(file: Path) -> Catalogo:
    dati = json.loads(file.read_text(encoding="utf-8"))
    voci, righe, sezioni = [], [], []
    for lato, chiave in ((ENTRATA, "entrate"), (USCITA, "uscite")):
        for sezione in dati[chiave]:
            sezioni.append((lato, sezione["sezione"], sezione["titolo"]))
            for linea in sezione["voci"]:
                riga = f"{sezione['sezione']}.{linea['numero']}"
                righe.append((lato, riga, linea["titolo"]))
                if not linea["selezionabile"]:
                    continue
                scout = linea["voci_scout"]
                if not scout:
                    voci.append(
                        Voce(f"{lato}:{riga}:m", lato, riga, linea["titolo"], linea["titolo"])
                    )
                for posizione, nome in enumerate(scout):
                    voci.append(
                        Voce(f"{lato}:{riga}:{posizione}", lato, riga, linea["titolo"], nome)
                    )
    titoli = {(lato, riga): titolo for lato, riga, titolo in righe}
    for lato, riga, chiave, nome, a_mano in VOCI_QDC:
        if (lato, riga) in titoli:
            voci.append(
                Voce(f"{lato}:{riga}:{chiave}", lato, riga, titoli[(lato, riga)], nome, a_mano)
            )
    return Catalogo(dati["anno_bilancio"], tuple(voci), tuple(righe), tuple(sezioni))


# Categories the app uses by itself (DEC-84, DEC-86).
def voce_quota(categoria: str, giorno: date | None = None) -> Voce:
    """Fee payments: national and group fee in A.1, the monthly unit fee in A.2."""
    voci = catalogo_del_giorno(giorno or date.today())
    if categoria == "SCOUTSHOP":  # the cost of an order paid back (DEC-470, DEC-486)
        return voci.voce(RIMBORSO_SCOUTSHOP) or voci.cerca(ENTRATA, "A.3")
    if categoria == "CENSIMENTO":
        return voci.cerca(ENTRATA, "A.1", "Quota associativa nazionale")
    if categoria == "GRUPPO":
        return voci.cerca(ENTRATA, "A.1", "Eventuale - Quota associativa di Gruppo")
    return voci.cerca(ENTRATA, "A.2")


def voce_attivita(giorno: date) -> Voce:
    """Fees paid to BuonaCaccia for a ragazzo (DEC-89): A.2, activities."""
    return catalogo_del_giorno(giorno).cerca(USCITA, "A.2", "Spese per attività")


def voce_formazione(giorno: date) -> Voce:
    """A capi training fee paid by the group (DEC-474) [da verificare con il tesoriere]."""
    return catalogo_del_giorno(giorno).cerca(USCITA, "A.2", "Consulenze tecniche, formazione")


def voce_censimenti(giorno: date, livello: str) -> Voce:
    """Fees sent to the national, Zona or regional level (DEC-475): A.5."""
    return catalogo_del_giorno(giorno).cerca(
        USCITA, "A.5", f"Censimenti inviati al livello {livello}"
    )


def voce_rimborsi(giorno: date | None = None) -> Voce:
    return catalogo_del_giorno(giorno or date.today()).cerca(
        USCITA, "A.5", "Rimborsi spese volontari"
    )
