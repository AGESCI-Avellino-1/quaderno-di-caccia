"""Excel exports: what people typed is written as text, never as a formula."""

import io
from datetime import date
from decimal import Decimal

from openpyxl import Workbook, load_workbook

from apps.core.excel import aggiungi, scrivi
from apps.iscrizioni import esportazione
from apps.iscrizioni.servizi import COLONNE
from apps.privacy.per_buonastrada import _evidenzia

FORMULA = "=1+1"
CONTROLLO = "Ada\x00\x0bLovelace"


def _riletto(libro: Workbook):
    uscita = io.BytesIO()
    libro.save(uscita)
    return load_workbook(io.BytesIO(uscita.getvalue())).active


def test_testi_come_testo_numeri_e_date_invariati():
    for funzione in (aggiungi, scrivi):
        libro = Workbook()
        funzione(libro.active, [FORMULA, CONTROLLO, 12, Decimal("3.50"), date(2026, 1, 2), None])
        funzione(libro.active, ["#N/A", ""])
        foglio = _riletto(libro)
        formula, testo, numero, euro, giorno = foglio[1][:5]
        assert (formula.value, formula.data_type) == (FORMULA, "s")
        assert testo.value == "AdaLovelace"
        assert (numero.value, numero.data_type) == (12, "n")
        assert (euro.value, euro.data_type) == (3.5, "n")
        assert giorno.is_date and giorno.value.date() == date(2026, 1, 2)
        assert foglio["F1"].value is None
        assert (foglio["A2"].value, foglio["A2"].data_type) == ("#N/A", "s")


def test_iscrizioni_per_buonastrada():
    riga = [FORMULA, CONTROLLO] + [""] * (len(COLONNE) - 2)
    foglio = load_workbook(io.BytesIO(esportazione.xlsx([riga]))).active
    assert (foglio["A2"].value, foglio["A2"].data_type) == (FORMULA, "s")
    assert foglio["B2"].value == "AdaLovelace"


def test_commento_senza_caratteri_di_controllo():
    libro = Workbook()
    _evidenzia(libro.active["A1"], CONTROLLO)
    assert _riletto(libro)["A1"].comment.text == "Su BuonaStrada: AdaLovelace"
