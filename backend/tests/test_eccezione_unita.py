"""Registered on BuonaStrada in another unit than the app's, on purpose (DEC-549)."""

from datetime import date, timedelta

import pytest
from django.test import Client

from apps.anagrafica import eccezioni
from apps.anagrafica.models import (
    Appartenenza,
    EccezioneUnita,
    Persona,
    RelazioneTutela,
    RuoloAppartenenza,
)
from apps.core.models import FonteDato
from apps.importazione.buonastrada import leggi_ricerca_soci
from apps.importazione.servizi import anteprima, applica
from apps.organizzazione.models import Gruppo, Incarico, RuoloIncarico, TipoUnita, Unita
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa
from tests.export_sintetico import costruisci_csv, righe_standard

pytestmark = pytest.mark.django_db
OGGI = date(2026, 1, 15)
DOMANI = date.today() + timedelta(days=1)


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _export(anno=2026, **giulia):
    righe = [r | {"ANNO SCOUT": str(anno)} for r in righe_standard()]
    righe[0] |= giulia
    return leggi_ricerca_soci(costruisci_csv(righe))


CLAN = {"TIPO UNITA": "CLAN/FUOCO", "CUN": "T", "BRANCA": "Branca R/S"}


@pytest.fixture
def anticipata(db):
    """Moved up in the app; on BuonaStrada still in the reparto, with the exception."""
    applica(_export(), oggi=OGGI)
    giulia = Persona.objects.get(codice_socio="9000001")
    clan = Unita.objects.get(tipo=TipoUnita.CLAN_FUOCO)
    vecchia = Appartenenza.objects.get(persona=giulia)
    Appartenenza.objects.filter(pk=vecchia.pk).update(data_fine=OGGI)
    Appartenenza.objects.create(
        persona=giulia,
        unita=clan,
        ruolo=RuoloAppartenenza.RAGAZZO,
        data_inizio=OGGI,
        fonte=FonteDato.APP,
    )
    EccezioneUnita.objects.create(
        persona=giulia, unita=vecchia.unita, motivo="Passaggio anticipato", dal_anno=2026, anno=2026
    )
    return giulia


def _unita(persona):
    return Appartenenza.objects.attive(OGGI).get(persona=persona).unita


def test_resta_nell_unita_dell_app_senza_differenze(anticipata):
    # BuonaStrada's data are more recent: without the exception it would win.
    riepilogo = applica(_export(**{"CELLULARE": "3331112223"}), oggi=OGGI, aggiornato_al=DOMANI)
    assert riepilogo.differenze == [] and riepilogo.appartenenze_chiuse == []
    assert _unita(anticipata).tipo == TipoUnita.CLAN_FUOCO
    # The other data are updated as always.
    anticipata.refresh_from_db()
    assert anticipata.cellulare == "3331112223"
    assert eccezioni.aperta(anticipata) is not None


def test_senza_eccezione_tornerebbe_indietro(anticipata):
    eccezioni.chiudi(eccezioni.aperta(anticipata))
    [differenza] = applica(_export(), oggi=OGGI, aggiornato_al=DOMANI).differenze
    assert differenza.scelta == "BUONASTRADA"
    assert _unita(anticipata).tipo == TipoUnita.REPARTO


def test_si_chiude_quando_buonastrada_si_allinea(anticipata):
    riepilogo = applica(_export(2027, **CLAN), oggi=OGGI)
    assert riepilogo.differenze == [] and len(riepilogo.eccezioni_chiuse) == 1
    assert eccezioni.aperta(anticipata) is None
    assert applica(_export(2027, **CLAN), oggi=OGGI).eccezioni_chiuse == []


def test_in_attesa_di_rinnovo_non_segnala(anticipata):
    riepilogo = applica(
        _export(2027, **{"CODICE STATUS SOCIO": "S"}), oggi=OGGI, aggiornato_al=DOMANI
    )
    assert riepilogo.differenze == []


def test_rinnovata_ancora_li_si_chiede_una_volta(anticipata):
    chiave = f"{anticipata.pk}:unita:RAGAZZO"
    [differenza] = anteprima(_export(2027), oggi=OGGI, aggiornato_al=DOMANI).differenze
    # The app is proposed, whatever the dates.
    assert (differenza.chiave, differenza.scelta) == (chiave, "APP")
    assert eccezioni.aperta(anticipata).anno == 2026  # the preview writes nothing
    applica(_export(2027), oggi=OGGI, aggiornato_al=DOMANI)
    assert _unita(anticipata).tipo == TipoUnita.CLAN_FUOCO
    assert applica(_export(2027), oggi=OGGI, aggiornato_al=DOMANI).differenze == []
    # The year after, BuonaStrada chosen: they move and the exception is over.
    applica(_export(2028), oggi=OGGI, scelte={chiave: "BUONASTRADA"})
    assert _unita(anticipata).tipo == TipoUnita.REPARTO
    assert eccezioni.aperta(anticipata) is None


def test_una_terza_unita_e_una_differenza(anticipata):
    riepilogo = applica(_export(**{"TIPO UNITA": "REPARTO MASCHILE", "CUN": "M"}), oggi=OGGI)
    assert [d.campo for d in riepilogo.differenze] == ["Unità"]


def test_nello_storico_nessun_periodo_mai_vissuto(anticipata):
    """An export with several years: the year registered elsewhere is not a period there."""
    EccezioneUnita.objects.update(dal_anno=2027, anno=2027)
    giulia = righe_standard()[0]
    storia = [
        giulia | CLAN | {"ANNO SCOUT": "2026"},
        giulia | {"ANNO SCOUT": "2027"},
        giulia | CLAN | {"ANNO SCOUT": "2028"},
    ]
    applica(leggi_ricerca_soci(costruisci_csv(storia)), oggi=OGGI)
    reparto = Appartenenza.objects.filter(persona=anticipata, unita__tipo=TipoUnita.REPARTO)
    assert reparto.count() == 1  # the one before the passage


# --- Who sees and who records it ------------------------------------------------------------


@pytest.fixture
def altra_unita(reparto):
    return Unita.objects.create(
        gruppo=Gruppo.objects.get(), nome="Vega", tipo=TipoUnita.REPARTO, composizione="F"
    )


def _url(persona):
    return f"/api/v1/persone/{persona.pk}"


def _registra(chi, persona, unita, motivo="Passaggio anticipato"):
    return _client(chi).put(
        f"{_url(persona)}/eccezione-unita",
        {"unita_id": unita.pk, "motivo": motivo},
        "application/json",
    )


@pytest.fixture
def delegato(coca, gruppo):
    persona = crea_capo("Dario", "Delegato", "delegato@example.invalid")
    Incarico.objects.create(
        persona=persona,
        ruolo=RuoloIncarico.DELEGATO_CENSIMENTI,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    return persona


def test_la_registrano_solo_capigruppo_e_delegato(
    capo, capogruppo, delegato, csq, ragazza, genitore, estraneo, altra_unita
):
    for chi in (capo, csq, ragazza, genitore):
        assert _registra(chi, ragazza, altra_unita).status_code == 403
        assert _client(chi).delete(f"{_url(ragazza)}/eccezione-unita").status_code == 403
        assert not _client(chi).get(_url(ragazza)).json()["puo_gestire_eccezione_unita"]
    assert _registra(estraneo, ragazza, altra_unita).status_code == 404
    assert not EccezioneUnita.objects.exists()
    for chi in (capogruppo, delegato):
        assert _registra(chi, ragazza, altra_unita).status_code == 204
        assert _client(chi).get(_url(ragazza)).json()["puo_gestire_eccezione_unita"]
    assert EccezioneUnita.objects.count() == 1  # the second corrects the first
    assert _client(delegato).delete(f"{_url(ragazza)}/eccezione-unita").status_code == 204
    assert eccezioni.aperta(ragazza) is None


def test_la_vedono_i_capi_lei_e_i_suoi_genitori(
    capo, capogruppo, csq, ragazza, genitore, estraneo, altra_unita, reparto
):
    _registra(capogruppo, ragazza, altra_unita)
    altro_capo = crea_capo("Carlo", "Altro", "altro@example.invalid")
    for chi in (capo, capogruppo, altro_capo, ragazza, genitore):
        eccezione = _client(chi).get(_url(ragazza)).json()["eccezione_unita"]
        assert eccezione["unita"] == str(altra_unita)
        assert eccezione["motivo"] == "Passaggio anticipato"
    # The CSQ sees her card, not this; other parents and ragazzi do not even open the card.
    assert _client(csq).get(_url(ragazza)).json()["eccezione_unita"] is None
    figlia = crea_persona("Elsa", "Altra", "elsa@example.invalid", data_nascita=nato_anni_fa(12))
    Appartenenza.objects.create(
        persona=figlia, unita=reparto, ruolo="RAGAZZO", data_inizio=INIZIO_ANNO
    )
    altro_genitore = crea_persona("Olga", "Altra", "olga@example.invalid")
    RelazioneTutela.objects.create(tutore=altro_genitore, minore=figlia, tipo="GENITORE")
    for chi in (figlia, altro_genitore, estraneo):
        assert _client(chi).get(_url(ragazza)).status_code == 404


def test_un_capo_in_attesa_non_la_vede(capogruppo, ragazza, altra_unita, coca):
    _registra(capogruppo, ragazza, altra_unita)
    nuovo = crea_capo("Nino", "Nuovo", "nuovo@example.invalid")
    nuovo.codice_socio = "9000000001"
    nuovo.save()
    assert _client(nuovo).get(_url(ragazza)).json()["eccezione_unita"] is None


def test_cosa_non_si_registra(capogruppo, capo, ragazza, altra_unita, reparto, coca):
    assert _registra(capogruppo, ragazza, reparto).status_code == 400
    assert _registra(capogruppo, ragazza, coca).status_code == 400
    assert _registra(capogruppo, ragazza, altra_unita, "  ").status_code == 400
    altra_unita.attiva = False
    altra_unita.save()
    assert _registra(capogruppo, ragazza, altra_unita).status_code == 400
    assert _registra(capogruppo, capo, reparto).status_code == 403  # only for the ragazzi


def test_nel_fascicolo_e_nella_cancellazione(capogruppo, ragazza, altra_unita):
    from apps.diritti.servizi import fascicolo

    _registra(capogruppo, ragazza, altra_unita)
    [voce] = fascicolo(ragazza)["eccezioni_unita"]
    assert voce["Motivo"] == "Passaggio anticipato"
