"""The privacy of the members (DEC-447): GESTIONE DIGITALE from BuonaStrada, the mark by hand,
the state of every member, the signed forms."""

from datetime import date

import pytest
from django.core.files.base import ContentFile
from django.test import Client

from apps.anagrafica.models import Persona
from apps.importazione.buonastrada import leggi_ricerca_soci
from apps.importazione.servizi import applica
from apps.permessi import policy
from apps.privacy import servizi
from apps.privacy.models import PrivacyFirmata, StatoFirmata, TipoModulo
from tests.conftest import nato_anni_fa
from tests.export_sintetico import costruisci_csv, righe_standard

pytestmark = pytest.mark.django_db
OGGI = date(2026, 10, 21)


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _importa(righe):
    return applica(leggi_ricerca_soci(costruisci_csv(righe), oggi=OGGI))


def test_gestione_digitale_da_buonastrada():
    righe = righe_standard()
    righe[0]["GESTIONE DIGITALE"] = "True"
    righe[1]["GESTIONE DIGITALE"] = "False"
    righe[2]["GESTIONE DIGITALE"] = ""  # the export does not say
    _importa(righe)
    giulia, luca, terzo = (Persona.objects.get(codice_socio=r["CODICE SOCIO"]) for r in righe[:3])
    assert giulia.gestione_digitale is True and servizi.stato(giulia).a_posto
    assert luca.gestione_digitale is False and servizi.stato(luca).stato == "MANCANTE"
    assert terzo.gestione_digitale is None


def test_il_segno_a_mano_cede_a_buonastrada():
    righe = righe_standard()
    righe[0]["GESTIONE DIGITALE"] = ""
    _importa(righe)
    giulia = Persona.objects.get(codice_socio=righe[0]["CODICE SOCIO"])
    servizi.segna_su_buonastrada(giulia, None)
    assert servizi.stato(giulia).stato == "SEGNATA"
    righe[0]["GESTIONE DIGITALE"] = "False"
    riepilogo = _importa(righe)
    giulia.refresh_from_db()
    assert giulia.privacy_su_buonastrada_il is None
    assert servizi.stato(giulia).stato == "MANCANTE"
    assert any("torna a servire il modulo privacy" in a["messaggio"] for a in riepilogo.avvisi)


def test_stato_con_il_modulo_firmato_e_i_18_anni(ragazza):
    ragazza.codice_socio = "1234567"
    ragazza.save()
    assert servizi.stato(ragazza).tipo == TipoModulo.MINORI
    firmata = PrivacyFirmata.objects.create(persona=ragazza, tipo=TipoModulo.MINORI)
    firmata.file.save("x.pdf", ContentFile(b"%PDF-1.4"), save=True)
    assert servizi.stato(ragazza).stato == "DA_VERIFICARE"
    firmata.stato = StatoFirmata.VALIDA
    firmata.save()
    assert servizi.stato(ragazza).a_posto
    # At 18 the parents' consent decays: the member's own is needed.
    ragazza.data_nascita = nato_anni_fa(18)
    ragazza.save()
    nuovo = servizi.stato(ragazza)
    assert nuovo.tipo == TipoModulo.MAGGIORENNI and nuovo.stato == "MANCANTE"


def test_chi_segna_la_privacy(capo, capogruppo, csq, ragazza, genitore, estraneo, coca):
    ragazza.codice_socio = "1234567"
    ragazza.save()
    url = f"/api/v1/persone/{ragazza.pk}/privacy-buonastrada"
    for chi in (csq, ragazza, genitore, estraneo):
        assert not policy.puo_gestire_privacy(chi.utente, ragazza)
        assert _client(chi).post(url).status_code in (403, 404)
    assert policy.puo_gestire_privacy(capo.utente, ragazza)  # the unit's staff
    assert _client(capo).post(url).status_code == 204
    ragazza.refresh_from_db()
    assert ragazza.privacy_su_buonastrada_da == capo
    dettaglio = _client(capo).get(f"/api/v1/persone/{ragazza.pk}").json()
    assert dettaglio["privacy"]["stato"] == "SEGNATA" and dettaglio["puo_gestire_privacy"]
    assert _client(capogruppo).delete(url).status_code == 204
    # A capo's privacy: the capigruppo only.
    assert not policy.puo_gestire_privacy(capo.utente, capogruppo)
    assert policy.puo_gestire_privacy(capogruppo.utente, capo)
    # When BuonaStrada says, that counts.
    ragazza.gestione_digitale = False
    ragazza.save()
    assert _client(capo).post(url).status_code == 400


def _testo_del_pdf(contenuto: bytes) -> bytes:
    """Every stream decoded, to find what was drawn."""
    import contextlib
    import io

    import pikepdf

    testo = b""
    with pikepdf.open(io.BytesIO(contenuto)) as pdf:
        for oggetto in pdf.objects:
            if isinstance(oggetto, pikepdf.Stream):
                # Images in formats pikepdf does not decode are skipped.
                with contextlib.suppress(pikepdf.PdfError):
                    testo += oggetto.read_bytes()
    return testo


def test_modulistica_privacy(capo, capogruppo, ragazza, settings, tmp_path):
    """DEC-447: the app's two forms, replaceable by the group's, and back."""
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": str(tmp_path)},
        },
    }
    assert _client(ragazza).get("/api/v1/privacy/moduli").status_code == 403
    elenco = _client(capo).get("/api/v1/privacy/moduli").json()
    assert [(m["tipo"], m["del_gruppo"]) for m in elenco] == [
        ("MAGGIORENNI", False),
        ("MINORI", False),
    ]
    vuoto = _client(capo).get("/api/v1/privacy/moduli/MINORI/vuoto")
    assert vuoto.content.startswith(b"%PDF") and len(vuoto.content) > 50_000
    url = "/api/v1/privacy/moduli/MINORI"
    from django.core.files.uploadedfile import SimpleUploadedFile

    def carica(chi, contenuto):
        return _client(chi).post(url, {"file": SimpleUploadedFile("m.pdf", contenuto)})

    assert carica(capo, b"%PDF-1.4 nostro").status_code == 403
    assert carica(capogruppo, b"non un pdf").status_code == 400
    assert carica(capogruppo, b"%PDF-1.4 nostro").json()["del_gruppo"] is True
    assert _client(capo).get(f"{url}/vuoto").content == b"%PDF-1.4 nostro"
    assert _client(capogruppo).delete(url).json()["del_gruppo"] is False


def test_modulo_precompilato_e_chi_lo_scarica(capo, csq, ragazza, genitore, estraneo):
    """The parents of a minor, the adult member, the staff; filled in with the app's data."""
    ragazza.codice_socio = "1234567"
    ragazza.save()
    url = f"/api/v1/persone/{ragazza.pk}/privacy/modulo"
    for chi in (csq, ragazza, estraneo):
        assert _client(chi).get(url).status_code == 404
    for chi in (genitore, capo):
        risposta = _client(chi).get(url)
        assert risposta.status_code == 200
        testo = _testo_del_pdf(risposta.content)
        assert b"Giulia Esploratrice" in testo and b"Mario Genitore" in testo
    # The adult fills in their own.
    genitore.codice_socio = "7654321"
    genitore.save()
    modulo = _client(genitore).get(f"/api/v1/persone/{genitore.pk}/privacy/modulo")
    assert modulo.status_code == 200 and b"Mario Genitore" in _testo_del_pdf(modulo.content)
