"""Compressed files are measured by decompressing them, and their rows are capped."""

import io
import struct
import zipfile
from datetime import date

import pytest
from django.core.exceptions import ValidationError
from openpyxl import Workbook, load_workbook

from apps.banca import configurabile, estratto
from apps.core import compressi
from apps.scoutshop import deposito_excel
from tests.estratto_sintetico import costruisci_xlsx, movimento


def _zip(voci: dict[str, bytes]) -> bytes:
    uscita = io.BytesIO()
    with zipfile.ZipFile(uscita, "w", zipfile.ZIP_DEFLATED) as archivio:
        for nome, contenuto in voci.items():
            archivio.writestr(nome, contenuto)
    return uscita.getvalue()


def _dimensione_dichiarata(contenuto: bytes, dimensione: int) -> bytes:
    """The same archive, saying each entry is `dimensione` bytes long."""
    dati = bytearray(contenuto)
    # Offset of the uncompressed size in the local header and in the central directory.
    for firma, scarto in ((b"PK\x03\x04", 22), (b"PK\x01\x02", 24)):
        inizio = dati.find(firma)
        while inizio >= 0:
            dati[inizio + scarto : inizio + scarto + 4] = struct.pack("<I", dimensione)
            inizio = dati.find(firma, inizio + 4)
    return bytes(dati)


@pytest.fixture
def tetto(monkeypatch):
    monkeypatch.setattr(compressi, "TETTO", 100_000)


def test_oltre_il_tetto_in_totale(tetto):
    compressi.controlla_zip(_zip({"a": b"0" * 40_000, "b": b"0" * 40_000}))
    with pytest.raises(ValidationError, match="troppo grande"):
        compressi.controlla_zip(_zip({"a": b"0" * 60_000, "b": b"0" * 60_000}))


def test_la_dimensione_dichiarata_non_conta(tetto):
    """A larger size than the true one changes nothing; a smaller one makes a broken file."""
    piccolo = _zip({"a": b"0" * 1000})
    compressi.controlla_zip(_dimensione_dichiarata(piccolo, 10**9))
    grande = _zip({"a": b"0" * 200_000})
    with pytest.raises(zipfile.BadZipFile):
        compressi.controlla_zip(_dimensione_dichiarata(grande, 10))


@pytest.mark.parametrize(
    "lettura",
    [
        estratto.leggi,
        configurabile.righe_del_file,
        lambda contenuto: deposito_excel.leggi(contenuto, None),
    ],
)
def test_ogni_lettura_di_un_excel_controlla_la_dimensione(tetto, lettura):
    with pytest.raises(ValidationError, match="troppo grande"):
        lettura(_zip({"xl/workbook.xml": b"0" * 200_000}))


def test_troppe_righe_nell_estratto(monkeypatch):
    buono = costruisci_xlsx("100", [movimento(date(2026, 1, 2), "CANONE", "-5", "x")])
    estratto.leggi(buono)
    monkeypatch.setattr(estratto, "MASSIMO_RIGHE", 5)
    for lettura in (estratto.leggi, configurabile.righe_del_file):
        with pytest.raises(ValidationError, match="righe"):
            lettura(buono)


def test_troppe_righe_in_un_csv(monkeypatch):
    monkeypatch.setattr(configurabile, "MASSIMO_RIGHE", 2)
    assert len(configurabile.righe_del_file(b"a;b\n1;2\n")) == 2
    with pytest.raises(ValidationError, match="righe"):
        configurabile.righe_del_file(b"a;b\n1;2\n3;4\n")


def _foglio(righe: list[int]):
    libro = Workbook()
    for numero in righe:
        libro.active.cell(numero, 1, "x")
    uscita = io.BytesIO()
    libro.save(uscita)
    return load_workbook(io.BytesIO(uscita.getvalue()), read_only=True).active


def test_troppe_righe_nel_deposito(monkeypatch):
    monkeypatch.setattr(deposito_excel, "MASSIMO_RIGHE", 2)
    monkeypatch.setattr(deposito_excel, "MASSIMO_RIGHE_LETTE", 10)
    # The header and the empty rows do not count.
    assert [n for n, _ in deposito_excel._righe(_foglio([1, 2, 7]))] == [2, 7]
    for righe in ([1, 2, 3, 4], [1, 2, 1_000_000]):
        with pytest.raises(ValidationError, match="troppe righe"):
            deposito_excel._righe(_foglio(righe))
