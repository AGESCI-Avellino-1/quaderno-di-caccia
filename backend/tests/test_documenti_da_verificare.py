"""The documents waiting for a check, one after the other, and the census table read by the
staff (DEC-516)."""

from datetime import timedelta

import pytest
from django.core.files.base import ContentFile
from django.test import Client
from django.utils import timezone

from apps.permessi.models import AccessoDatoSensibile
from apps.privacy.models import PrivacyFirmata, StatoFirmata, TipoModulo
from apps.sanitaria.models import AllegatoSanitario

pytestmark = pytest.mark.django_db
URL = "/api/v1/documenti-da-verificare"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _firmata(persona, stato=StatoFirmata.DA_VERIFICARE) -> PrivacyFirmata:
    firmata = PrivacyFirmata(persona=persona, tipo=TipoModulo.MINORI, stato=stato)
    firmata.file.save("firmata.pdf", ContentFile(b"%PDF-1.4"), save=False)
    firmata.save()
    return firmata


def _allegato(persona, tipo="SCHEDA") -> AllegatoSanitario:
    allegato = AllegatoSanitario(
        persona=persona, tipo=tipo, nome_file="scheda.pdf", tipo_contenuto="application/pdf"
    )
    allegato.file.save("x.pdf", ContentFile(b"%PDF-1.4"), save=False)
    allegato.save()
    return allegato


def _documenti(chi) -> list[dict]:
    risposta = _client(chi).get(URL)
    assert risposta.status_code == 200, risposta.content
    return risposta.json()["documenti"]


def test_chi_vede_quali_documenti(capo, capogruppo, csq, ragazza, genitore, estraneo):
    firmata = _firmata(ragazza)
    allegato = _allegato(csq)
    # The oldest first.
    AllegatoSanitario.objects.filter(pk=allegato.pk).update(
        creato_il=timezone.now() - timedelta(days=2)
    )
    for chi in (capo, capogruppo):
        documenti = _documenti(chi)
        assert [(d["genere"], d["id"]) for d in documenti] == [
            ("SANITARIO", allegato.pk),
            ("PRIVACY", firmata.pk),
        ]
        assert documenti[0]["tipo"] == "SCHEDA" and documenti[0]["unita"]
        assert documenti[1]["tipo_contenuto"] == "application/pdf"
        assert _client(chi).get("/api/v1/io").json()["documenti_da_verificare"] == 2
    for chi in (csq, ragazza, genitore, estraneo):
        assert _documenti(chi) == []
        assert _client(chi).get("/api/v1/io").json()["documenti_da_verificare"] == 0
    # The list reads no file: nothing in the access log.
    assert not AccessoDatoSensibile.objects.exists()


def test_scheda_firmata_senza_scheda_nell_app(capo, ragazza):
    """The page says the medical form is not in the app yet, and lets the capo transcribe it
    (DEC-517)."""
    from apps.sanitaria.models import InformazioniSanitarie

    _allegato(ragazza)
    [documento] = _documenti(capo)
    assert documento["scheda_compilata"] is False and documento["puo_trascrivere"] is True
    InformazioniSanitarie.objects.create(persona=ragazza, inserite_da="CAPO")
    assert _documenti(capo)[0]["scheda_compilata"] is True


def test_un_capo_lo_verificano_solo_i_capigruppo(capo, capogruppo, ragazza):
    """A capo's privacy is the capigruppo's (DEC-458); the staff of the reparto sees a capo's
    medical scans only if they serve their unit, which a capo never belongs to."""
    from tests.conftest import crea_capo

    altro = crea_capo("Carla", "Capo", "carla@example.invalid")
    _allegato(altro)
    assert [d["persona_id"] for d in _documenti(capogruppo)] == [altro.pk]
    assert _documenti(capo) == []


def test_solo_i_documenti_ancora_da_verificare(capo, ragazza, csq):
    _firmata(ragazza, StatoFirmata.VALIDA)
    verificato = _allegato(csq)
    verificato.verificato_il = timezone.now()
    verificato.save()
    assert _documenti(capo) == []
    # A newer form replaces an older one still waiting: only the newest is listed.
    vecchia = _firmata(csq)
    nuova = _firmata(csq)
    PrivacyFirmata.objects.filter(pk=vecchia.pk).update(
        creato_il=timezone.now() - timedelta(days=1)
    )
    assert [d["id"] for d in _documenti(capo)] == [nuova.pk]


def test_lo_staff_legge_il_censimento_della_sua_unita(capo, capogruppo, ragazza, csq):
    from tests.conftest import crea_capo

    altro = crea_capo("Carla", "Capo", "carla@example.invalid")
    _allegato(ragazza)
    risposta = _client(capo).get("/api/v1/censimento")
    assert risposta.status_code == 200, risposta.content
    dati = risposta.json()
    assert not dati["puo_modificare"]
    righe = {r["persona_id"]: r for r in dati["righe"]}
    # The reparto's ragazzi/e, not the capi of the Co.Ca.
    assert set(righe) == {ragazza.pk, csq.pk}
    assert altro.pk not in righe and capo.pk not in righe
    assert righe[ragazza.pk]["scheda"]["documenti_da_verificare"] == 1
    # Read only.
    corpo = {"righe": [{"persona_id": ragazza.pk, "modo": "DIGITALE"}]}
    assert _client(capo).put("/api/v1/censimento", corpo, "application/json").status_code == 403
    assert _client(capo).get("/api/v1/io").json()["vede_censimento"]
    assert not _client(capo).get("/api/v1/io").json()["censimento"]
    tutti = _client(capogruppo).get("/api/v1/censimento").json()
    assert tutti["puo_modificare"] and altro.pk in {r["persona_id"] for r in tutti["righe"]}


def test_documento_della_scheda_rifiutato_con_il_motivo(capo, ragazza, genitore, mailoutbox):
    from apps.permessi.models import Azione

    allegato = _allegato(ragazza, "TESSERA")
    AllegatoSanitario.objects.filter(pk=allegato.pk).update(caricato_da=genitore.utente)
    url = f"/api/v1/allegati-sanitari/{allegato.pk}/rifiuta"
    # Only who checks; the reason is required.
    assert _client(genitore).post(url, {"motivo": "x"}, "application/json").status_code == 403
    assert _client(capo).post(url, {"motivo": " "}, "application/json").status_code == 400
    risposta = _client(capo).post(url, {"motivo": "Foto sfocata"}, "application/json")
    assert risposta.status_code == 200, risposta.content
    assert not AllegatoSanitario.objects.exists()
    assert AccessoDatoSensibile.objects.filter(utente=capo.utente, azione=Azione.MODIFICA).exists()
    (email,) = mailoutbox
    assert email.to == [genitore.utente.email]
    assert "Foto sfocata" in email.body and "Tessera sanitaria" in email.subject
    assert _documenti(capo) == []
