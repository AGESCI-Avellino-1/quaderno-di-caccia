"""Who writes a member's consents (DEC-582): the parents of a minor and the adult member;
the unit staff and the capigruppo from the signed form, with its date; nobody else."""

from datetime import date, timedelta

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.anagrafica.models import CAMPI_CONSENSO, CorrezioneAnagrafica, StatoCorrezione
from apps.permessi import policy
from apps.permessi.policy import ModoConsensi
from tests.conftest import crea_capo, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db
FIRMA = date.today() - timedelta(days=20)


def _client(chi) -> Client:
    client = Client()
    client.force_login(getattr(chi, "utente", chi))
    return client


@pytest.fixture
def amministratore(db) -> User:
    return User.objects.create_user(email="admin@example.invalid", amministratore_tecnico=True)


@pytest.fixture
def scrivi(ragazza):
    def _scrivi(chi, valore, firma=None, campo="consenso_foto"):
        dati = {"campo": campo, "valore": valore}
        if firma is not None:
            dati["modulo_firmato_il"] = firma.isoformat()
        url = f"/api/v1/persone/{ragazza.pk}/correzioni"
        return _client(chi).post(url, dati, content_type="application/json")

    return _scrivi


def _campo(risposta, campo="consenso_foto") -> dict:
    return next(c for c in risposta.json()["campi"] if c["campo"] == campo)


def test_chi_scrive_i_consensi(
    ragazza, genitore, capo, capogruppo, csq, estraneo, amministratore, coca
):
    modo = policy.modo_consensi
    altro_capo = crea_capo("Carlo", "Altro", "altro@example.invalid")
    assert modo(genitore.utente, ragazza) == ModoConsensi.DIRETTO
    assert modo(capo.utente, ragazza) == modo(capogruppo.utente, ragazza) == ModoConsensi.MODULO
    for chi in (ragazza.utente, csq.utente, estraneo.utente, altro_capo.utente, amministratore):
        assert modo(chi, ragazza) is None, chi
        assert not policy.campi_correggibili(chi, ragazza) & set(CAMPI_CONSENSO), chi
    assert modo(capogruppo.utente, capogruppo) == ModoConsensi.DIRETTO  # their own
    ragazza.data_nascita = nato_anni_fa(18)
    ragazza.save()
    assert modo(ragazza.utente, ragazza) == ModoConsensi.DIRETTO
    assert modo(genitore.utente, ragazza) is None
    assert modo(capo.utente, ragazza) == ModoConsensi.MODULO


def test_la_famiglia_scrive_senza_modulo(ragazza, genitore, scrivi):
    risposta = scrivi(genitore, "False")
    assert risposta.status_code == 200
    assert not _campo(risposta)["serve_modulo"] and _campo(risposta)["dal_modulo"] is None
    ragazza.refresh_from_db()
    assert ragazza.consenso_foto is False


def test_lo_staff_e_i_capigruppo_con_la_data_del_modulo(
    ragazza, genitore, capo, capogruppo, scrivi
):
    for chi in (capo, capogruppo):
        assert scrivi(chi, "True").status_code == 400
        assert scrivi(chi, "True", date.today() + timedelta(days=1)).status_code == 400
    ragazza.refresh_from_db()
    assert ragazza.consenso_foto is None
    risposta = scrivi(capo, "True", FIRMA)
    assert risposta.status_code == 200
    assert _campo(risposta)["serve_modulo"]
    # The family reads where it comes from.
    vista = _client(genitore).get(f"/api/v1/persone/{ragazza.pk}/correzioni")
    dal_modulo = _campo(vista)["dal_modulo"]
    assert dal_modulo["firmato_il"] == FIRMA.isoformat()
    assert dal_modulo["scritto_da"] == "Anna Capo"
    # And changes it: the form is no longer behind the value.
    assert _campo(scrivi(genitore, "False"))["dal_modulo"] is None


def test_l_amministratore_tecnico_mai(ragazza, amministratore, scrivi):
    risposta = scrivi(amministratore, "True", FIRMA)
    assert risposta.status_code == 403
    assert "modulo firmato" in risposta.json()["detail"]
    ragazza.refresh_from_db()
    assert ragazza.consenso_foto is None


def test_tornare_al_valore_di_prima_tiene_la_data_del_modulo(
    ragazza, genitore, capo, capogruppo, scrivi
):
    ragazza.consenso_foto = True
    ragazza.save()
    scrivi(genitore, "False")
    risposta = scrivi(capo, "True", FIRMA)
    assert _campo(risposta)["correzione"] is None  # nothing to forward
    assert _campo(risposta)["dal_modulo"]["firmato_il"] == FIRMA.isoformat()
    correzione = CorrezioneAnagrafica.objects.get(persona=ragazza)
    assert correzione.stato == StatoCorrezione.RECEPITA
    assert (correzione.richiesta_da, correzione.modulo_firmato_il) == (capo.utente, FIRMA)


def test_un_consenso_non_si_scarta(ragazza, genitore, capogruppo, amministratore, scrivi):
    scrivi(genitore, "False")
    correzione = CorrezioneAnagrafica.objects.get(persona=ragazza)
    for chi in (capogruppo, amministratore):
        risposta = _client(chi).post(
            f"/api/v1/correzioni/{correzione.pk}/scarta",
            {"motivo": "No"},
            content_type="application/json",
        )
        assert risposta.status_code == 409
    ragazza.refresh_from_db()
    assert ragazza.consenso_foto is False


def test_email_di_un_altro_detta_solo_ai_capi(ragazza, genitore, capo, estraneo):
    crea_persona("Zoe", "Nota", email="zoe@example.invalid")

    def prova(chi, persona, valore):
        url = f"/api/v1/persone/{persona.pk}/correzioni"
        risposta = _client(chi).post(
            url, {"campo": "email", "valore": valore}, content_type="application/json"
        )
        assert risposta.status_code == 400
        return risposta.json()["detail"]

    # The same words for one that is taken and one that is not an email.
    assert prova(genitore, ragazza, "zoe@example.invalid") == prova(genitore, ragazza, "non email")
    assert "altra persona" not in prova(genitore, ragazza, "zoe@example.invalid")
    assert "altra persona" in prova(capo, ragazza, "zoe@example.invalid")
