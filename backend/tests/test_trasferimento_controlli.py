"""What a file from another group, or from the archive, may bring in: only values the app
accepts, and an archived record only for the person it is of."""

import io
import json
import zipfile

import pytest
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.test import Client

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.archivio.models import Archiviazione, impronta_codice_fiscale
from apps.fascicolo import trasferimento
from apps.note.models import Nota
from apps.progressione.models import PeriodoBranca
from tests.conftest import INIZIO_ANNO, crea_persona

pytestmark = pytest.mark.django_db
CF = "RSSMRA80A01T999X"


@pytest.fixture
def tornato(db):
    return crea_persona("Mario", "Tornato", codice_fiscale=CF)


def _archiviato(coca, impronta):
    persona = crea_persona("Mario", "Rimasto")
    Appartenenza.objects.create(
        persona=persona,
        unita=coca,
        ruolo=RuoloAppartenenza.CAPO,
        data_inizio=INIZIO_ANNO,
        data_fine=INIZIO_ANNO,
    )
    Archiviazione.objects.create(
        persona=persona,
        nome="Rimasto Mario",
        file_drive="x",
        nome_file="x.zip",
        md5="0" * 32,
        dimensione=1,
        impronta_cf=impronta,
    )
    return persona


def _importa(capogruppo, **altro):
    client = Client()
    client.force_login(capogruppo.utente)
    dati = {
        "formato": "qdc-fascicolo",
        "versione": 2,
        "gruppo": "Altro 1",
        "persona": {"codice_fiscale": CF},
        "note": [{"tipo": "STAFF", "testo": "Una nota", "visibile_ragazzo": True}],
    } | altro
    file = ContentFile(json.dumps(dati).encode(), name="f.json")
    return client.post("/api/v1/trasferimenti", {"file": file})


@pytest.mark.parametrize("cf", [None, "VRDLGU80A01T999Y"], ids=["senza", "di un altro"])
def test_scheda_archiviata_senza_prova_resta_dov_e(capogruppo, coca, tornato, cf):
    rimasto = _archiviato(coca, impronta_codice_fiscale(cf) if cf else "")
    risposta = _importa(capogruppo, archivio={"persona_id": rimasto.pk})
    assert risposta.status_code == 200, risposta.content
    assert risposta.json()["archivio_non_unito"] == "Mario Rimasto"
    assert Persona.objects.filter(pk=rimasto.pk).exists()
    assert not Appartenenza.objects.filter(persona=tornato).exists()
    assert Archiviazione.objects.get().persona == rimasto
    assert Nota.objects.get().persona == tornato  # the rest came in


def test_scheda_archiviata_della_stessa_persona(capogruppo, coca, tornato):
    rimasto = _archiviato(coca, impronta_codice_fiscale(CF))
    risposta = _importa(capogruppo, archivio={"persona_id": rimasto.pk})
    assert risposta.json()["archivio_non_unito"] == ""
    assert Appartenenza.objects.filter(persona=tornato).exists()
    assert not Persona.objects.filter(pk=rimasto.pk).exists()


@pytest.mark.parametrize(
    "altro",
    [
        {"note": [{"tipo": "INVENTATO", "testo": "x"}]},
        {"note": "abc"},
        {"note": [{"tipo": "STAFF", "testo": "x"}, {"tipo": "STAFF"}]},
        {"progressione": [{"branca": "ZZ", "data_inizio": "2020-10-01"}]},
        {"progressione": [{"branca": "EG", "data_inizio": "ieri"}]},
        {"persona": []},
        {"archivio": {"persona_id": "7"}},
        {"archivio": "sì"},
        {"gruppo": {"nome": "x"}},
        {"capo": {"anni": [{"anno": "boh"}]}},
        {"percorso": [{"unita": "x"}]},
    ],
)
def test_un_file_malfatto_si_rifiuta_con_parole(capogruppo, tornato, altro):
    risposta = _importa(capogruppo, **altro)
    assert risposta.status_code == 400, risposta.content
    assert risposta.json()["detail"]
    assert not Nota.objects.exists() and not PeriodoBranca.objects.exists()


def _zip(contenuto: bytes) -> bytes:
    uscita = io.BytesIO()
    with zipfile.ZipFile(uscita, "w", zipfile.ZIP_DEFLATED) as archivio:
        archivio.writestr(trasferimento.FILE_ARCHIVIO, contenuto)
    return uscita.getvalue()


def test_un_archivio_si_legge_fino_a_un_tetto(monkeypatch):
    assert trasferimento.leggi(_zip(b'{"formato": "x"}')) == {"formato": "x"}
    monkeypatch.setattr(trasferimento, "DIMENSIONE_MASSIMA", 1000)
    for grosso in (_zip(b" " * 2000), b" " * 2000):
        with pytest.raises(ValidationError, match="troppo grande"):
            trasferimento.leggi(grosso)


def test_un_archivio_rovinato_si_rifiuta():
    buono = _zip(json.dumps({"a": "b" * 500}).encode())
    for rovinato in (b"PK\x03\x04", buono[:60], buono.replace(b"\x08\x00", b"\x63\x00")):
        with pytest.raises(ValidationError):
            trasferimento.leggi(rovinato)
