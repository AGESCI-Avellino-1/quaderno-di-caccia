"""Files that are not what they should be: a plain message, never a crash."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from apps.anagrafica.models import Persona
from apps.importazione import api
from apps.importazione.buonastrada import FormatoNonValido, leggi_genitori, leggi_ricerca_soci
from apps.importazione.servizi import applica
from tests.export_sintetico import GENITORI_ROSSI, costruisci_csv, righe_standard

GENITORE = GENITORI_ROSSI.split(";")[0]


@pytest.mark.parametrize(
    ("contenuto", "messaggio"),
    [
        (b"sep=,\nNOME\n\xff\xfe\x00", "non si legge"),
        ("sep=,\nNOME\nNiccolò\n".encode("cp1252"), "non si legge"),
        (b"sep=,\nNOME\n" + b"a" * 200_000 + b"\n", "troppo lunga"),
        (b"sep=,\n" + b"a" * 200_000, "troppo lunga"),
    ],
)
def test_file_rovinato(contenuto, messaggio):
    with pytest.raises(FormatoNonValido, match=messaggio):
        leggi_ricerca_soci(contenuto)


def test_genitore_con_un_testo_troppo_lungo():
    lungo = GENITORE.replace("e-mail: ", "e-mail: " + " " * 1000)
    genitori, illeggibili = leggi_genitori(f"{GENITORE};{lungo}")
    assert len(genitori) == 1
    assert illeggibili == [lungo.strip()]


def test_nome_e_cognome_troppo_lunghi():
    righe = righe_standard()
    righe[0]["NOME"] = "N" * 81
    righe[0]["COGNOME"] = "C" * 81
    righe[0]["RESP.GENITORIALE DATI"] = GENITORE.replace("Rossi", "R" * 81, 1)
    risultato = leggi_ricerca_soci(costruisci_csv(righe))
    giulia = risultato.righe[0]
    assert (giulia.nome, giulia.cognome) == ("", "")
    assert all(len(g.nome) <= 80 and len(g.cognome) <= 80 for g in giulia.genitori)
    messaggi = [a.messaggio for a in risultato.avvisi if a.codice_socio == "9000001"]
    assert any(m.startswith("Nome troppo lungo") for m in messaggi)
    assert any(m.startswith("Cognome troppo lungo") for m in messaggi)
    assert any("di un genitore troppo lungo" in m for m in messaggi)


@pytest.mark.django_db
def test_un_nome_scartato_non_svuota_quello_che_c_e():
    applica(leggi_ricerca_soci(costruisci_csv(righe_standard())))
    righe = righe_standard()
    righe[0]["NOME"] = "N" * 81
    applica(leggi_ricerca_soci(costruisci_csv(righe)))
    assert Persona.objects.get(codice_socio="9000001").nome == "Giulia"


@pytest.mark.django_db
def test_file_troppo_grande(capogruppo, monkeypatch):
    client = Client()
    client.force_login(capogruppo.utente)
    monkeypatch.setattr(api, "MASSIMO_FILE", 10)
    file = SimpleUploadedFile("RicercaSoci.csv", costruisci_csv(righe_standard()))
    risposta = client.post("/api/v1/importazioni", {"file": file})
    assert risposta.status_code == 400
    assert "20 MB" in risposta.json()["detail"]
