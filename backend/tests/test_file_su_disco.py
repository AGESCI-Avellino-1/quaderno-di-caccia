"""Files on disk go with the rows that own them, and only then."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.db import transaction

from apps.cerimonie.models import AllegatoVoce, VoceLibro
from apps.core import file_su_disco
from apps.organizzazione.models import Gruppo
from apps.tribu.models import Totem

pytestmark = pytest.mark.django_db


@pytest.fixture
def disco(settings, tmp_path):
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    }
    settings.MEDIA_ROOT = str(tmp_path)
    return tmp_path


def _scrivi(disco, nome: str) -> str:
    percorso = disco / nome
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_bytes(b"prova")
    return nome


def _voce(disco, nomi: list[str]) -> VoceLibro:
    voce = VoceLibro.objects.create(titolo="Prova", tipo="CERIMONIA", ambito="GRUPPO")
    for nome in nomi:
        AllegatoVoce.objects.create(voce=voce, titolo=nome, file=_scrivi(disco, nome))
    return voce


def test_cancellata_la_riga_anche_a_cascata_il_file_se_ne_va(
    disco, django_capture_on_commit_callbacks
):
    voce = _voce(disco, ["cerimonie/a.pdf", "cerimonie/b.pdf"])
    with django_capture_on_commit_callbacks(execute=True):
        voce.delete()
        assert (disco / "cerimonie/a.pdf").exists()  # not before the commit
    assert not (disco / "cerimonie/a.pdf").exists()
    assert not (disco / "cerimonie/b.pdf").exists()


def test_transazione_annullata_il_file_resta(disco, django_capture_on_commit_callbacks):
    voce = _voce(disco, ["cerimonie/a.pdf"])
    with (
        django_capture_on_commit_callbacks(execute=True),
        pytest.raises(RuntimeError),
        transaction.atomic(),
    ):
        voce.delete()
        raise RuntimeError
    assert (disco / "cerimonie/a.pdf").exists()


def test_un_file_di_un_altra_riga_resta(disco, django_capture_on_commit_callbacks):
    voce = _voce(disco, ["cerimonie/a.pdf"])
    altra = _voce(disco, ["cerimonie/a.pdf"])
    with django_capture_on_commit_callbacks(execute=True):
        voce.delete()
    assert (disco / "cerimonie/a.pdf").exists()
    with django_capture_on_commit_callbacks(execute=True):
        AllegatoVoce.objects.filter(voce=altra).delete()
    assert not (disco / "cerimonie/a.pdf").exists()


def test_file_sostituito_o_tolto(disco, gruppo, django_capture_on_commit_callbacks):
    gruppo.logo = _scrivi(disco, "gruppo/vecchio.png")
    gruppo.save()
    with django_capture_on_commit_callbacks(execute=True):
        gruppo.logo = _scrivi(disco, "gruppo/nuovo.png")
        gruppo.save()
    assert not (disco / "gruppo/vecchio.png").exists()
    # A save that leaves the file alone keeps it.
    with django_capture_on_commit_callbacks(execute=True):
        Gruppo.objects.get(pk=gruppo.pk).save()
    assert (disco / "gruppo/nuovo.png").exists()
    with django_capture_on_commit_callbacks(execute=True):
        gruppo.logo = ""
        gruppo.save(update_fields=["logo"])
    assert not (disco / "gruppo/nuovo.png").exists()


def test_file_passato_a_un_altro_campo(disco, estraneo, django_capture_on_commit_callbacks):
    totem = Totem(persona=estraneo, nome="Lupo")
    totem.immagine = _scrivi(disco, "totem/prima.jpg")
    totem.immagine_in_attesa = _scrivi(disco, "totem/dopo.jpg")
    totem.save()
    with django_capture_on_commit_callbacks(execute=True):
        totem.immagine = totem.immagine_in_attesa.name
        totem.immagine_in_attesa = ""
        totem.save()
    assert not (disco / "totem/prima.jpg").exists()
    assert (disco / "totem/dopo.jpg").exists()


def test_comando_file_orfani(disco, monkeypatch, capsys):
    _voce(disco, ["cerimonie/usato.pdf"])
    _scrivi(disco, "cerimonie/orfano.pdf")
    # Just written: it may belong to a row not saved yet.
    call_command("file_orfani", "--applica")
    assert (disco / "cerimonie/orfano.pdf").exists()
    monkeypatch.setattr(file_su_disco, "ETA_MINIMA", timedelta(seconds=-1))
    capsys.readouterr()

    call_command("file_orfani")
    uscita = capsys.readouterr().out
    assert "File non più usati: 1." in uscita and "orfano" not in uscita
    assert (disco / "cerimonie/orfano.pdf").exists()

    call_command("file_orfani", "--applica")
    assert "orfano" not in capsys.readouterr().out
    assert not (disco / "cerimonie/orfano.pdf").exists()
    assert (disco / "cerimonie/usato.pdf").exists()


def test_comando_senza_cartella(settings, tmp_path, disco, capsys):
    settings.MEDIA_ROOT = str(tmp_path / "non-c-e")
    call_command("file_orfani")
    assert "File non più usati: 0." in capsys.readouterr().out
