import json
from pathlib import Path

import pytest

CATALOGHI = Path(__file__).resolve().parent.parent / "data" / "cataloghi"


@pytest.mark.parametrize(
    ("file", "voci"),
    [
        ("specialita_lc.json", 40),
        ("specialita_eg.json", 65),
        ("specialita_squadriglia.json", 12),
        ("brevetti_eg.json", 15),
    ],
)
def test_cataloghi_pp(file, voci):
    dati = json.loads((CATALOGHI / file).read_text(encoding="utf-8"))
    codici = [v["codice"] for v in dati["voci"]]
    assert len(codici) == voci
    assert len(set(codici)) == voci


def test_tipologie_buonacaccia():
    dati = json.loads((CATALOGHI / "tipologie_buonacaccia.json").read_text(encoding="utf-8"))
    codici = [v["codice"] for v in dati["voci"]]
    assert len(codici) == len(set(codici)) == 64
    assert {v["categoria"] for v in dati["voci"]} == {
        "LC",
        "EG",
        "RS",
        "FORMAZIONE_CAPI",
        "SPECIALE",
    }


def test_modello_d_righe_non_selezionabili():
    dati = json.loads((CATALOGHI / "modello_d_2024_2025.json").read_text(encoding="utf-8"))
    grigie = {
        f"{lato[0].upper()}.{sezione['sezione']}.{voce['numero']}"
        for lato in ("entrate", "uscite")
        for sezione in dati[lato]
        for voce in sezione["voci"]
        if not voce["selezionabile"]
    }
    assert grigie == {"E.A.5", "E.C.3", "E.E.1", "U.A.4", "U.C.3", "U.E.4"}


def test_modello_d_2025_2026():
    """The vademecum updated on 22/10/2026 (DEC-477): section B grey, new scout items, the
    investments and divestments in section F (QdC's letter)."""
    dati = json.loads((CATALOGHI / "modello_d_2025_2026.json").read_text(encoding="utf-8"))
    grigie = {
        f"{lato[0].upper()}.{sezione['sezione']}.{voce['numero']}"
        for lato in ("entrate", "uscite")
        for sezione in dati[lato]
        for voce in sezione["voci"]
        if not voce["selezionabile"]
    }
    sezione_b = {f"E.B.{n}" for n in range(1, 7)} | {f"U.B.{n}" for n in range(1, 6)}
    assert grigie == {"E.A.5", "E.C.3", "E.E.1", "U.A.4", "U.C.3", "U.E.4"} | sezione_b
    uscite = {s["sezione"]: s for s in dati["uscite"]}
    a5 = next(v for v in uscite["A"]["voci"] if v["numero"] == 5)["voci_scout"]
    assert a5[-2:] == ["Offerta per uso Parrocchia", "Donazione"]
    assert [len(s["voci"]) for s in dati["entrate"] + dati["uscite"] if s["sezione"] == "F"] == [
        4,
        4,
    ]
