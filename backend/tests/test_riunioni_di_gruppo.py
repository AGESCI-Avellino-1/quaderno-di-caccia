"""Group meetings: every member invited, ragazzi/e and capi; created by any capo, managed by who
created it and the capigruppo (DEC-522)."""

# The fixtures come from the staff meetings.
# ruff: noqa: F401, F811

import pytest

from apps.eventi.models import Evento, Livello
from apps.permessi import policy
from tests.conftest import crea_capo
from tests.test_riunioni_staff import (
    _client,
    _post,
    _put,
    _sabato,
    _singola,
    akela,
    altro_capo,
    branco,
    email_accese,
)

pytestmark = pytest.mark.django_db
URL = "/api/v1/riunioni"


def _corpo(**altro):
    return _singola([], cerchia="GRUPPO", **altro)


def _crea(chi, **altro) -> Evento:
    risposta = _post(chi, URL, _corpo(**altro))
    assert risposta.status_code == 201, risposta.content
    return Evento.objects.get(pk=risposta.json()[0]["id"])


def _invitati(evento) -> set[int]:
    return set(evento.partecipazioni.values_list("persona_id", flat=True))


def test_invitati_tutti_i_soci(altro_capo, capo, akela, capogruppo, ragazza, csq, genitore):
    evento = _crea(altro_capo)
    assert evento.livello == Livello.GRUPPO and evento.titolo == "Riunione di gruppo"
    # Ragazzi/e and capi; parents are not invited, but see their children's meeting.
    assert _invitati(evento) == {
        altro_capo.pk,
        capo.pk,
        akela.pk,
        capogruppo.pk,
        ragazza.pk,
        csq.pk,
    }
    assert policy.eventi_visibili(genitore.utente).filter(pk=evento.pk).exists()


def test_chi_crea(capo, altro_capo, capogruppo, csq, ragazza, genitore, estraneo):
    for chi in (csq, ragazza, genitore, estraneo):
        assert _post(chi, URL, _corpo()).status_code == 403
    # A capo with a provisional code waits for BuonaStrada.
    in_attesa = crea_capo("Nuovo", "Entrato", "nuovo@example.invalid")
    in_attesa.codice_socio = "9000000031"
    in_attesa.save()
    assert _post(in_attesa, URL, _corpo()).status_code == 403
    for chi in (capo, altro_capo, capogruppo):
        assert _post(chi, URL, _corpo()).status_code == 201


def test_chi_gestisce(altro_capo, capo, capogruppo):
    evento = _crea(altro_capo)
    assert policy.puo_gestire_evento(altro_capo.utente, evento)
    assert policy.puo_gestire_evento(capogruppo.utente, evento)
    assert not policy.puo_gestire_evento(capo.utente, evento)
    # Any capo marks the attendance, as at a group event; nobody prints medical forms for a
    # meeting, the capigruppo neither (DEC-593).
    assert policy.puo_segnare_presenze(capo.utente, evento)
    assert not policy.puo_stampare_schede_evento(altro_capo.utente, evento)
    assert not policy.puo_stampare_schede_evento(capogruppo.utente, evento)


def test_serie_di_gruppo(altro_capo, capo, ragazza):
    corpo = {**_corpo(), "giorno": None, "giorno_settimana": _sabato(1).weekday()}
    corpo |= {"dal": _sabato(1).isoformat(), "al": _sabato(3).isoformat()}
    risposta = _post(altro_capo, URL, corpo)
    assert risposta.status_code == 201, risposta.content
    eventi = Evento.objects.filter(pk__in=[e["id"] for e in risposta.json()])
    assert eventi.count() == 3
    assert all(e.livello == Livello.GRUPPO and ragazza.pk in _invitati(e) for e in eventi)
    serie = eventi.first().riunione
    assert serie.unita_id is None and str(serie.cerchia) == "GRUPPO"
    elenco = _client(altro_capo).get(f"{URL}/serie").json()
    (trovata,) = [s for s in elenco if s["id"] == serie.pk]
    assert trovata["puo_gestire"] and trovata["titolo"] == "Riunione di gruppo"
    (trovata,) = [s for s in _client(capo).get(f"{URL}/serie").json() if s["id"] == serie.pk]
    assert not trovata["puo_gestire"]


def test_non_online(altro_capo):
    risposta = _post(altro_capo, URL, _corpo(modalita="ONLINE", link="https://meet.example/x"))
    assert risposta.status_code == 400
