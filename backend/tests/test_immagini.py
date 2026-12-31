"""Uploaded images: which are accepted, how large, and what is kept of them."""

import contextlib
import io
import struct
import zlib

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import ExifTags, Image

from apps.buonacaccia.servizi import prepara_foto
from apps.core.immagini import TROPPO_GRANDE, apri
from apps.impostazioni.immagini import riduci
from apps.organizzazione.animali import _ricodifica
from apps.privacy.servizi import unisci_foto
from tests.conftest import conferma_identita

APRI = [prepara_foto, riduci, _ricodifica, lambda f: unisci_foto([f.read()])]


def _file(contenuto: bytes) -> SimpleUploadedFile:
    return SimpleUploadedFile("foto.jpg", contenuto, content_type="image/jpeg")


def _immagine(formato: str, misura=(64, 48), modo="RGB", **opzioni) -> bytes:
    uscita = io.BytesIO()
    Image.new(modo, misura).save(uscita, formato, **opzioni)
    return uscita.getvalue()


def _png_dichiarato(larghezza: int, altezza: int) -> bytes:
    """A PNG that is only its header: the size must be refused before reading further."""

    def pezzo(nome: bytes, dati: bytes) -> bytes:
        return (
            struct.pack(">I", len(dati)) + nome + dati + struct.pack(">I", zlib.crc32(nome + dati))
        )

    ihdr = struct.pack(">IIBBBBB", larghezza, altezza, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + pezzo(b"IHDR", ihdr) + pezzo(b"IDAT", b"") + pezzo(b"IEND", b"")


@pytest.mark.parametrize("formato", ["JPEG", "PNG", "WEBP"])
def test_le_foto_passano(formato):
    contenuto = _immagine(formato)
    assert prepara_foto(_file(contenuto))
    assert riduci(_file(contenuto))[0]


@pytest.mark.parametrize("apri_con", APRI)
@pytest.mark.parametrize("formato", ["GIF", "TIFF", "BMP"])
def test_altri_formati_rifiutati(apri_con, formato):
    with pytest.raises(ValidationError):
        apri_con(_file(_immagine(formato)))


def test_il_messaggio_del_formato():
    with pytest.raises(ValidationError, match="Carica una foto"):
        prepara_foto(_file(_immagine("GIF")))


@pytest.mark.parametrize("formato", ["JPEG", "PNG", "WEBP"])
def test_la_foto_resta_girata_come_scattata(formato):
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6
    contenuto = _immagine(formato, (80, 40), exif=exif)
    with Image.open(io.BytesIO(prepara_foto(_file(contenuto)))) as salvata:
        assert salvata.size == (40, 80)
        assert not salvata.getexif()
    with Image.open(io.BytesIO(riduci(_file(contenuto))[0])) as salvata:
        assert salvata.size == (40, 80)


@pytest.mark.parametrize(
    "misura", [(6000, 5000), (20_000, 20_000)], ids=["sopra il tetto", "enorme"]
)
def test_troppo_grande(misura):
    with pytest.raises(ValidationError, match=TROPPO_GRANDE):
        prepara_foto(_file(_png_dichiarato(*misura)))


def test_jpeg_progressivo_troppo_grande():
    contenuto = _immagine("JPEG", (8000, 7000), "L", progressive=True)
    with pytest.raises(ValidationError, match=TROPPO_GRANDE):
        prepara_foto(_file(contenuto))


def test_foto_grande_di_un_telefono():
    contenuto = _immagine("JPEG", (8000, 6000))
    # Read already reduced, never below what is kept.
    letta = apri(_file(contenuto), "no", lato=2048)
    assert letta.size == (4000, 3000)
    with Image.open(io.BytesIO(prepara_foto(_file(contenuto)))) as salvata:
        assert salvata.size == (2048, 1536)


@pytest.mark.parametrize("apri_con", APRI)
@pytest.mark.parametrize("formato", ["JPEG", "PNG"])
def test_exif_rovinato_da_un_messaggio(apri_con, formato):
    contenuto = _immagine(formato, exif=b"Exif\0\0MM\0*\0\0\0\x08rovinato")
    # Either the picture is read without it, or it is refused: never another error.
    with contextlib.suppress(ValidationError):
        apri_con(_file(contenuto))


@pytest.mark.parametrize("contenuto", [b"", b"non una foto", _immagine("JPEG")[:40]])
def test_file_illeggibile(contenuto):
    with pytest.raises(ValidationError, match="Carica una foto"):
        prepara_foto(_file(contenuto))


def test_il_logo_si_carica_solo_dall_app(admin_client, gruppo):
    conferma_identita(admin_client)
    pagina = admin_client.get(f"/admin/organizzazione/gruppo/{gruppo.pk}/change/")
    assert pagina.status_code == 200
    assert 'name="logo"' not in pagina.content.decode()
