"""The medical form of a capo (DEC-593): themself, the capigruppo and, around a camp or an
outing, who manages it. The forms of the ragazzi stay open to every capo."""

from datetime import date, datetime, time, timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.anagrafica.models import Appartenenza, Persona
from apps.eventi.models import Evento
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy
from apps.permessi.models import AccessoDatoSensibile, Azione, Categoria
from apps.sanitaria.models import InformazioniSanitarie
from tests.conftest import INIZIO_ANNO, crea_capo

pytestmark = pytest.mark.django_db


@pytest.fixture
def collega(coca) -> Persona:
    """A capo of the group with a medical form, in no unit of `capo`."""
    persona = crea_capo("Carlo", "Collega", "collega@example.invalid")
    InformazioniSanitarie.objects.create(persona=persona, gruppo_sanguigno="0+")
    return persona


@pytest.fixture
def altro_capo(coca) -> Persona:
    return crea_capo("Dina", "Altra", "altra@example.invalid")


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _giorno(giorni: int, ora: int = 12) -> datetime:
    return datetime.combine(
        timezone.localdate() + timedelta(days=giorni), time(ora), timezone.get_current_timezone()
    )


def _evento(reparto, dal: int, al: int, tipo="USCITA", **campi) -> Evento:
    evento = Evento.objects.create(
        titolo="Prova",
        tipo=tipo,
        livello=campi.pop("livello", "UNITA"),
        inizio=_giorno(dal, 9),
        fine=_giorno(al, 18),
        **campi,
    )
    evento.unita.add(reparto)
    return evento


def _partecipa(evento, persona, stato="INVITATO"):
    evento.partecipazioni.create(persona=persona, stato=stato)
    return evento


def _legge(chi, persona) -> bool:
    risposta = _client(chi).get(f"/api/v1/persone/{persona.pk}/sanitarie")
    assert risposta.status_code in (200, 404), risposta.content
    assert policy.puo_vedere_sanitarie(chi.utente, persona) == (risposta.status_code == 200)
    return risposta.status_code == 200


def test_chi_legge_la_scheda_di_un_capo(
    collega, capo, altro_capo, capogruppo, csq, ragazza, genitore, estraneo
):
    for chi in (collega, capogruppo):
        assert _legge(chi, collega)
    for chi in (capo, altro_capo, csq, ragazza, genitore, estraneo):
        assert not _legge(chi, collega), chi
        for pagina in ("sanitarie/modulo.pdf", "sanitarie/allegati"):
            url = f"/api/v1/persone/{collega.pk}/{pagina}"
            assert _client(chi).get(url).status_code == 404
    # The ragazzi's forms do not change; nor do the contacts of the capi for the Co.Ca.
    for chi in (capo, altro_capo, capogruppo, genitore):
        assert _legge(chi, ragazza)
    assert policy.puo_vedere_dati_sensibili(altro_capo.utente, collega)


def test_assistente_ecclesiastico_di_gruppo(collega, altro_capo, gruppo):
    Incarico.objects.create(
        persona=altro_capo, ruolo=RuoloIncarico.AE_GRUPPO, gruppo=gruppo, data_inizio=INIZIO_ANNO
    )
    assert _legge(altro_capo, collega)


def test_un_capo_genitore_legge_quella_dei_figli(altro_capo, ragazza, collega):
    from apps.anagrafica.models import RelazioneTutela

    RelazioneTutela.objects.create(tutore=altro_capo, minore=ragazza, tipo="GENITORE")
    assert _legge(altro_capo, ragazza)
    assert not _legge(altro_capo, collega)


def test_ex_capo(collega, capo, capogruppo):
    """Who left stays protected; a capo who left reads nobody's."""
    Appartenenza.objects.filter(persona=collega).update(data_fine=date.today())
    assert not _legge(capo, collega)
    assert _legge(capogruppo, collega)
    Appartenenza.objects.filter(persona=capo).update(data_fine=date.today())
    evento = _partecipa(
        Evento.objects.create(
            titolo="Prova",
            tipo="USCITA",
            livello="UNITA",
            inizio=_giorno(0, 9),
            fine=_giorno(1),
            cerchia="SCELTI",
            creato_da=capo.utente,
        ),
        collega,
    )
    assert not policy.puo_vedere_sanitarie(capo.utente, collega)
    assert not policy.puo_preparare_busta(capo.utente, evento)


@pytest.mark.parametrize(
    ("dal", "al", "legge"),
    [(4, 5, False), (3, 4, True), (0, 1, True), (-2, -1, True), (-3, -2, False)],
)
def test_chi_gestisce_l_uscita_nei_giorni_giusti(
    dal, al, legge, collega, capo, altro_capo, reparto
):
    """From three days before to the day after the end."""
    _partecipa(_evento(reparto, dal, al), collega)
    assert _legge(capo, collega) == legge
    assert not _legge(altro_capo, collega)  # does not manage it


def test_in_attesa_non_legge(collega, capo, reparto):
    _partecipa(_evento(reparto, 0, 1), collega)
    capo.codice_socio = "9000000031"
    capo.save()
    assert not _legge(capo, collega)


def test_quali_eventi_non_contano(collega, capo, reparto):
    _partecipa(_evento(reparto, 0, 1, tipo="RIUNIONE"), collega)
    _partecipa(_evento(reparto, 0, 0, tipo="ALTRO"), collega)  # no night
    _partecipa(_evento(reparto, 0, 1, livello="ESTERNO"), collega)
    _partecipa(_evento(reparto, 0, 1, annullato_il=timezone.now()), collega)
    _partecipa(_evento(reparto, 0, 1), collega, stato="NON_PARTECIPA")
    assert not _legge(capo, collega)
    # Any event with a night is one.
    _partecipa(_evento(reparto, 0, 1, tipo="ALTRO"), collega)
    assert _legge(capo, collega)


def test_staff_presente_e_assente(collega, capo, reparto):
    evento = _evento(reparto, 0, 1)
    assert not _legge(capo, collega)
    presenza = evento.presenze.create(persona=collega, stato="PRESENTE")
    assert _legge(capo, collega)
    presenza.stato = "ASSENTE"
    presenza.save()
    assert not _legge(capo, collega)
    # Invited, then marked absent.
    _partecipa(evento, collega)
    assert not _legge(capo, collega)


def test_nessuna_scheda_per_le_riunioni(collega, ragazza, capo, capogruppo, reparto):
    riunione = _evento(reparto, 0, 0, tipo="RIUNIONE")
    for chi in (collega, ragazza):
        _partecipa(riunione, chi)
    for chi in (capo, capogruppo):
        assert not policy.puo_stampare_schede_evento(chi.utente, riunione)
        url = f"/api/v1/eventi/{riunione.pk}/schede-sanitarie.pdf"
        assert _client(chi).get(url).status_code in (403, 404)


def test_stampa_delle_schede_di_un_uscita(collega, ragazza, capo, capogruppo, reparto):
    persone = [ragazza, collega]
    lontana = _evento(reparto, 10, 11)
    assert policy.schede_stampabili(capo.utente, lontana, persone) == [ragazza]
    assert policy.schede_stampabili(capogruppo.utente, lontana, persone) == persone
    _partecipa(lontana, collega)
    url = f"/api/v1/eventi/{lontana.pk}/schede-sanitarie.pdf"
    assert _client(capo).get(url).status_code == 400  # only a capo's, too early
    _partecipa(lontana, ragazza)
    assert _client(capo).get(url).status_code == 200
    stampate = AccessoDatoSensibile.objects.filter(utente=capo.utente, azione=Azione.STAMPA)
    assert {a.persona_id for a in stampate} == {ragazza.pk}
    vicina = _partecipa(_evento(reparto, 1, 2), collega)
    assert policy.schede_stampabili(capo.utente, vicina, persone) == persone


def test_nella_copia_per_il_campo_della_coca(collega, capo, altro_capo, capogruppo, coca, reparto):
    _partecipa(_evento(reparto, 0, 1), collega)
    for chi, legge in ((altro_capo, False), (capo, False), (capogruppo, True), (collega, True)):
        client = _client(chi)
        client.post("/api/v1/dispositivi", {"nome": "Prova"}, content_type="application/json")
        AccessoDatoSensibile.objects.all().delete()
        risposta = client.get(f"/api/v1/campo/{coca.pk}")
        assert risposta.status_code == 200, risposta.content
        scheda = next(p for p in risposta.json()["persone"] if p["id"] == collega.pk)
        assert scheda["sanitarie_riservate"] is not legge
        assert scheda["sanitarie"]["compilate"] is legge
        letti = AccessoDatoSensibile.objects.filter(persona=collega, categoria=Categoria.SANITARIE)
        assert letti.exists() is legge


def test_chi_scrive_la_scheda_di_un_capo(collega, capo, altro_capo, capogruppo, reparto):
    """The staff of the unit where the capo serves does not write it either."""
    Incarico.objects.create(
        persona=collega, ruolo=RuoloIncarico.STAFF, unita=reparto, data_inizio=INIZIO_ANNO
    )
    for chi in (collega, capogruppo):
        assert policy.puo_modificare_sanitarie(chi.utente, collega)
    for chi in (capo, altro_capo):
        assert not policy.puo_modificare_sanitarie(chi.utente, collega)
        assert not policy.puo_registrare_firma_sanitaria(chi.utente, collega)
    assert policy.puo_registrare_firma_sanitaria(capogruppo.utente, collega)


def test_fascicolo_dell_anno(collega, altro_capo, capogruppo):
    for chi, legge in ((altro_capo, False), (capogruppo, True)):
        risposta = _client(chi).get(f"/api/v1/persone/{collega.pk}/fascicolo-anno")
        assert risposta.status_code == 200, risposta.content
        letti = AccessoDatoSensibile.objects.filter(
            utente=chi.utente, categoria=Categoria.SANITARIE
        )
        assert letti.exists() is legge


def test_chi_agisce_per_un_capo_non_legge_la_sua(collega, altro_capo, capogruppo):
    """A technical administrator using the app as a capo does not open their form; a
    capogruppo, who may read it, does."""
    altro_capo.utente.amministratore_tecnico = True
    altro_capo.utente.save()
    for chi, atteso in ((altro_capo, 404), (capogruppo, 200)):
        client = _client(chi)
        risposta = client.post(
            "/api/v1/impersonazione",
            {"persona_id": collega.pk, "motivo": "Non riesce ad aprire la scheda"},
            content_type="application/json",
        )
        assert risposta.status_code in (200, 201), risposta.content
        assert client.get(f"/api/v1/persone/{collega.pk}/sanitarie").status_code == atteso
