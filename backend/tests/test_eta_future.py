"""The ragazzi's ages in the next years, coloured by branch (DEC-532)."""

from datetime import date

import pytest
from django.test import Client

from apps.anagrafica import eta_future
from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
from apps.core.anno import AnnoAssociativo
from apps.impostazioni.models import Impostazioni
from apps.organizzazione.models import Composizione, TipoUnita, Unita
from apps.permessi import policy
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona

pytestmark = pytest.mark.django_db
URL = "/api/v1/soci/eta-future"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _primo_anno() -> int:
    return AnnoAssociativo.corrente().anno_fine - 1


def test_branca_per_eta():
    massime = {"LC": 11, "EG": 15, "RS": 21}
    assert [eta_future.branca(e, massime) for e in (7, 11, 12, 15, 16, 21, 22)] == [
        "LC",
        "LC",
        "EG",
        "EG",
        "RS",
        "RS",
        "CAPI",
    ]


def test_tabella_dal_anno_in_corso(capo, ragazza, csq, gruppo):
    primo = _primo_anno()
    branco = Unita.objects.create(
        gruppo=gruppo, tipo=TipoUnita.BRANCO, composizione=Composizione.MISTA, nome="Seeonee"
    )
    lupetto = crea_persona("Mowgli", "Lupo", data_nascita=date(primo - 8, 12, 31))
    Appartenenza.objects.create(
        persona=lupetto, unita=branco, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    risposta = _client(capo).get(URL)
    assert risposta.status_code == 200
    dati = risposta.json()
    assert dati["anni"][0] == f"{primo}/{str(primo + 1)[-2:]}" and len(dati["anni"]) == 5
    assert dati["eta_massime"] == {"LC": 11, "EG": 15, "RS": 21}
    # Only the ragazzi, the youngest first; the capo is not there.
    ids = [r["id"] for r in dati["righe"]]
    assert ids == [lupetto.pk, ragazza.pk, csq.pk]
    riga = dati["righe"][0]
    # The year minus the year of birth, whatever the day of birth.
    assert [c["eta"] for c in riga["eta"]] == [8, 9, 10, 11, 12]
    assert [c["branca"] for c in riga["eta"]] == ["LC", "LC", "LC", "LC", "EG"]
    assert riga["anno_nascita"] == primo - 8 and "Seeonee" in riga["unita"]
    # The unit's filter.
    solo = _client(capo).get(URL, {"unita": branco.pk}).json()
    assert [r["id"] for r in solo["righe"]] == [lupetto.pk]


def test_le_eta_del_gruppo_cambiano_i_colori(capo, csq):
    imp = Impostazioni.carica()
    imp.eta_massima_eg = 14
    imp.save()
    nato = csq.data_nascita.year
    riga = _client(capo).get(URL).json()["righe"][0]
    for cella, anno in zip(riga["eta"], range(_primo_anno(), _primo_anno() + 5), strict=True):
        assert cella["branca"] == (
            "EG" if anno - nato <= 14 else "RS" if anno - nato <= 21 else "CAPI"
        )


def test_chi_vede_la_tabella(capo, capogruppo, csq, ragazza, genitore, estraneo):
    for chi in (capo, capogruppo):
        assert _client(chi).get(URL).status_code == 200
    for chi in (csq, ragazza, genitore, estraneo):
        assert _client(chi).get(URL).status_code == 403, chi
    in_attesa = crea_capo("Tea", "Attesa", "attesa@example.invalid")
    in_attesa.codice_socio = "9000000001"
    in_attesa.save()
    assert _client(in_attesa).get(URL).status_code == 403
    assert not policy.vede_eta_future(in_attesa.utente)


def test_impostazione_delle_eta(capo, capogruppo):
    url = "/api/v1/impostazioni/eta-branche"
    corpo = {"lc": 10, "eg": 14, "rs": 20}
    assert _client(capo).put(url, corpo, content_type="application/json").status_code == 403
    assert not policy.puo_modificare_eta_branche(capo.utente)
    risposta = _client(capogruppo).put(url, corpo, content_type="application/json")
    assert risposta.status_code == 200
    assert risposta.json()["eta_massime"] == {"LC": 10, "EG": 14, "RS": 20}
    assert risposta.json()["puo_modificare_eta_branche"]
    for sbagliate in ({"lc": 12, "eg": 12, "rs": 20}, {"lc": 4, "eg": 14, "rs": 20}):
        assert (
            _client(capogruppo).put(url, sbagliate, content_type="application/json").status_code
            == 400
        )
    imp = Impostazioni.carica()
    assert (imp.eta_massima_lc, imp.eta_massima_eg, imp.eta_massima_rs) == (10, 14, 20)
