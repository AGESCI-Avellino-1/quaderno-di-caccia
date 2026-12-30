"""Who reads what of the group's activity: the Progressione for the CSQ and the summaries of
the passages (DEC-588), the authors of notes and minutes (DEC-589), who left the group
(DEC-590), the log of readings (DEC-592)."""

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.anagrafica.models import Appartenenza
from apps.organizzazione.models import Composizione, TipoUnita, Unita
from apps.progressione.models import Impegno, PassaggioPersona, PeriodoBranca, Promessa
from tests.conftest import crea_capo

pytestmark = pytest.mark.django_db

OGGI = timezone.localdate()


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _get(chi, url):
    return _client(chi).get(f"/api/v1{url}")


def _post(chi, url, dati=None):
    return _client(chi).post(f"/api/v1{url}", dati or {}, content_type="application/json")


def _put(chi, url, dati=None):
    return _client(chi).put(f"/api/v1{url}", dati or {}, content_type="application/json")


def _ok(risposta):
    assert risposta.status_code in (200, 201), risposta.content
    return risposta.json()


@pytest.fixture
def altro_capo(coca):
    return crea_capo("Carlo", "Altro", "altro@example.invalid")


@pytest.fixture
def in_attesa(coca):
    """A capo with a provisional codice socio (DEC-123)."""
    persona = crea_capo("Piero", "Attesa", "attesa@example.invalid")
    persona.codice_socio = "9000000001"
    persona.save()
    return persona


# --- DEC-588 ---------------------------------------------------------------------------------

SINTESI = "Timida, va incoraggiata"


@pytest.fixture
def passata(capogruppo, capo, ragazza, reparto, gruppo):
    """`ragazza`, come from the branco with a summary for the new capi, in her sentiero E/G."""
    branco = Unita.objects.create(
        gruppo=gruppo, nome="Seeonee", tipo=TipoUnita.BRANCO, composizione=Composizione.MISTA
    )
    appartenenza = Appartenenza.objects.get(persona=ragazza)
    appartenenza.unita = branco
    appartenenza.save()
    lc = PeriodoBranca.objects.create(
        persona=ragazza, branca="LC", data_inizio=OGGI - timedelta(days=900)
    )
    Promessa.objects.create(periodo=lc, data=OGGI - timedelta(days=700))
    Impegno.objects.create(periodo=lc, testo="Una preda di allora")
    dati = _ok(
        _post(
            capogruppo,
            f"/unita/{branco.pk}/passaggi",
            {
                "unita_destinazione_id": reparto.pk,
                "data": str(OGGI),
                "persone": [{"persona_id": ragazza.pk, "sintesi": SINTESI}],
            },
        )
    )
    _ok(_post(capogruppo, f"/passaggi/{dati['in_uscita'][0]['id']}/esegui"))
    assert PassaggioPersona.objects.get().sintesi == SINTESI
    return ragazza


def test_la_sintesi_la_leggono_solo_i_capi(
    passata, capo, altro_capo, capogruppo, in_attesa, csq, genitore, estraneo
):
    url = f"/persone/{passata.pk}/progressione"
    for chi in (capo, altro_capo, capogruppo):
        periodi = _ok(_get(chi, url))["periodi"]
        assert periodi[-1]["passaggio"]["sintesi"] == SINTESI
    for chi in (passata, genitore):
        periodi = _ok(_get(chi, url))["periodi"]
        assert periodi[-1]["passaggio"]["sintesi"] is None
        assert periodi[-1]["passaggio"]["da"]  # the passage itself stays
    for chi in (in_attesa, estraneo):
        assert _get(chi, url).status_code == 404
    for chi in (passata, genitore, csq):
        for pagina in (url, f"/persone/{passata.pk}/fascicolo-anno"):
            assert SINTESI not in _get(chi, pagina).content.decode()
        report = f"/passaggi/{PassaggioPersona.objects.get().passaggio_id}/report/{passata.pk}.pdf"
        assert _get(chi, report).status_code == 403
    # The export for the family, made by a capogruppo.
    assert SINTESI not in _get(capogruppo, f"/persone/{passata.pk}/fascicolo").content.decode()


def test_il_csq_legge_solo_mete_impegni_e_specialita(passata, capo, csq, genitore):
    from django.core.files.uploadedfile import SimpleUploadedFile

    url = f"/persone/{passata.pk}/progressione"
    periodo = PeriodoBranca.objects.get(persona=passata, branca="EG")
    _ok(_post(capo, f"/progressione/periodi/{periodo.pk}/promessa", {"data": str(OGGI)}))
    _ok(_post(capo, f"{url}/mete", {"testo": "Parlare in pubblico"}))
    scheda = _ok(_post(capo, f"{url}/impegni", {"testo": "Animare un bivacco"}))
    impegno = next(i for i in scheda["impegni"] if i["testo"] == "Animare un bivacco")
    _ok(_post(capo, f"{url}/competenze", {"tipo": "SPECIALITA", "codice": "EGSP001"}))
    allegato = _client(capo).post(
        f"/api/v1/allegati-pp/impegni/{impegno['id']}",
        {"titolo": "Foto", "file": SimpleUploadedFile("a.pdf", b"%PDF-1.4 x", "application/pdf")},
    )
    voce = next(i for i in _ok(allegato)["impegni"] if i["id"] == impegno["id"])
    file = f"/allegati-pp/{voce['allegati'][0]['id']}"

    vista = _ok(_get(csq, url))
    assert vista["ridotta"] is True
    assert [m["testo"] for m in vista["mete"]] == ["Parlare in pubblico"]
    assert [i["testo"] for i in vista["impegni"]] == ["Animare un bivacco"]
    assert len(vista["competenze"]) == 1
    assert vista["impegni"][0]["allegati"] == []
    # Of the periods only the sentiero of today, without tappe nor Promessa.
    (oggi,) = vista["periodi"]
    assert oggi["branca"] == "EG" and oggi["attivo"]
    assert oggi["tappe"] == [] and oggi["promessa"] is None and oggi["passaggio"] is None
    for vuoto in ("posti_azione", "punti_strada", "piccole_orme", "stagioni"):
        assert vista[vuoto] == []
    assert _get(csq, file).status_code == 404
    preda = Impegno.objects.get(testo="Una preda di allora")
    assert _post(csq, f"/progressione/impegni/{preda.pk}/proponi_verifica").status_code == 404
    # Asking for the verification still works, and the page of the patrol too (DEC-564).
    Impegno.objects.filter(pk=impegno["id"]).update(stato="IN_CORSO")
    dopo = _ok(_post(csq, f"/progressione/impegni/{impegno['id']}/proponi_verifica"))
    assert dopo["ridotta"] and dopo["impegni"][0]["verifica_proposta"]
    (squadriglia,) = _ok(_get(csq, "/squadriglie-guidate/sentiero"))
    riga = next(r for r in squadriglia["ragazzi"] if r["persona_id"] == passata.pk)
    assert riga["tappa"] and riga["sentiero_aperto"]

    # Everybody else as before.
    for chi in (capo, passata, genitore):
        intera = _ok(_get(chi, url))
        assert not intera["ridotta"]
        assert len(intera["periodi"]) == 2 and intera["periodi"][-1]["tappe"]
        assert _get(chi, file).status_code == 200
