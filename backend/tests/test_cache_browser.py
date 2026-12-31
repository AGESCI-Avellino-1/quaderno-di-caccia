"""What the browser may keep on disk: nothing private (DEC-97)."""

import pytest
from django.core.files.base import ContentFile
from django.test import Client

from apps.dispositivi.models import Dispositivo
from apps.impostazioni.models import ImmagineEmail

pytestmark = pytest.mark.django_db


def _client(persona) -> Client:
    client = Client()
    client.force_login(persona.utente)
    return client


@pytest.mark.parametrize("coda", ["", "/sanitarie", "/fascicolo"])
def test_i_dati_di_una_persona_non_si_conservano(capogruppo, ragazza, coda):
    risposta = _client(capogruppo).get(f"/api/v1/persone/{ragazza.pk}{coda}")
    assert risposta.status_code == 200
    assert "no-store" in risposta["Cache-Control"]


@pytest.mark.parametrize(
    "dove", ["/api/v1/io", "/api/v1/unita", "/_allauth/browser/v1/auth/session"]
)
def test_profilo_elenchi_e_accesso_non_si_conservano(capo, dove):
    assert "no-store" in _client(capo).get(dove)["Cache-Control"]


def test_neanche_gli_errori_e_le_risposte_dei_middleware(capo):
    assert Client().get("/api/v1/io")["Cache-Control"] == "no-store"
    assert _client(capo).get("/api/v1/non-esiste")["Cache-Control"] == "no-store"
    # A disconnected device is answered before any endpoint.
    telefono = _client(capo)
    telefono.post("/api/v1/dispositivi", {"nome": "Telefono"}, content_type="application/json")
    Dispositivo.objects.update(revocato_il="2026-10-01T00:00Z")
    risposta = telefono.get("/api/v1/io")
    assert risposta.status_code == 401
    assert risposta["Cache-Control"] == "no-store"


def test_le_immagini_delle_email_si_conservano(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    immagine = ImmagineEmail(tipo="image/png")
    immagine.file.save("a1b2.png", ContentFile(b"png"), save=True)
    risposta = Client().get(f"/api/v1/immagini/{immagine.nome}")
    assert risposta.status_code == 200
    assert risposta["Cache-Control"] == "public, max-age=604800"
    assert Client().get("/api/v1/immagini/manca.png")["Cache-Control"] == "no-store"
