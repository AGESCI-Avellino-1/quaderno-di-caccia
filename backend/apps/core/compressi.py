"""What a ZIP (an .xlsx too) holds, read under a ceiling: the size it declares may be false."""

import io
import zipfile

from django.core.exceptions import ValidationError

TETTO = 50 * 1024 * 1024
_PEZZO = 64 * 1024


def leggi_voce(archivio: zipfile.ZipFile, nome: str, tetto: int = TETTO) -> bytes:
    """One file of a ZIP; never more than `tetto` in memory, whatever it says of itself."""
    with archivio.open(nome) as voce:
        dati = voce.read(tetto + 1)
    if len(dati) > tetto:
        raise ValidationError("Il file è troppo grande una volta aperto.")
    return dati


def controlla_zip(contenuto: bytes) -> None:
    """Every entry read in pieces, stopping past the cap. A broken archive raises what
    `zipfile` raises: the caller says the file is not readable."""
    totale = 0
    with zipfile.ZipFile(io.BytesIO(contenuto)) as archivio:
        for voce in archivio.infolist():
            with archivio.open(voce) as aperta:
                while pezzo := aperta.read(_PEZZO):
                    totale += len(pezzo)
                    if totale > TETTO:
                        raise ValidationError(
                            "Il file è troppo grande una volta aperto: il massimo è 50 MB."
                        )
