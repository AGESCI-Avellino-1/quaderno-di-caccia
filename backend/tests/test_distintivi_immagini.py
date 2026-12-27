"""The images of the badges from the ScoutShop's site (DEC-557): invented pictures, no
network."""

import io
from datetime import date, timedelta

import pytest
import requests
from django.test import Client
from PIL import Image

from apps.accounts.models import User
from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
from apps.organizzazione.models import TipoUnita, Unita
from apps.permessi import policy
from apps.progressione import distintivi
from apps.progressione.models import DistintivoPP, LetturaDistintivi
from tests.conftest import crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db

BASE = "https://www.scoutshopcampania.it/wp-content/uploads"
URL = "/api/v1/progressione/distintivi/lettura"


def _json(chi, metodo, url, dati=None):
    client = Client()
    client.force_login(chi if isinstance(chi, User) else chi.utente)
    return getattr(client, metodo)(url, dati or {}, content_type="application/json")


def _prodotto(codice, nome, *immagini):
    return {
        "id": codice,
        "name": nome,
        "images": [
            {"id": n, "src": f"{BASE}/{i}", "thumbnail": f"{BASE}/p-{i}"}
            for n, i in enumerate(immagini)
        ],
    }


def _prodotti():
    return [
        _prodotto(1, "Specialità E/G Guida Marina", "marina.png"),
        _prodotto(2, "Specialità E/G Lavoratore in cuoio", "cuoio.png"),
        _prodotto(3, "Specialità L/C Metereologo", "meteo.png"),
        _prodotto(4, "Distintivo brevetto di competenza EG Animazione sportiva", "anim.png"),
        _prodotto(
            5, "Distintivo di progressione personale prima tappa", "tappa-a.png", "tappa-b.png"
        ),
        _prodotto(6, "Specialità E/G Allevatore", "allevatore.png"),
        _prodotto(7, "Distintivo misterioso", "mistero.png"),
    ]


class _Pagina:
    headers = {"X-WP-TotalPages": "1"}

    def __init__(self, dati):
        self._dati = dati

    def json(self):
        return self._dati


def _png(lato=600):
    uscita = io.BytesIO()
    Image.new("RGBA", (lato, lato), (0, 128, 0, 255)).save(uscita, "PNG")
    return uscita.getvalue()


@pytest.fixture
def sito(monkeypatch, settings, tmp_path):
    """The shop's site: its products, and what was downloaded."""
    settings.MEDIA_ROOT = str(tmp_path)
    stato = {"prodotti": _prodotti(), "scaricati": [], "rotti": set()}

    def scarica(url):
        stato["scaricati"].append(url.rsplit("/", 1)[-1])
        if url.rsplit("/", 1)[-1] in stato["rotti"]:
            raise requests.ConnectionError
        return _png()

    monkeypatch.setattr(distintivi, "SINCRONO", True)
    monkeypatch.setattr(distintivi, "_get", lambda url, **p: _Pagina(stato["prodotti"]))
    monkeypatch.setattr(distintivi, "_scarica", scarica)
    return stato


def _voci(risposta):
    return {v["chiave"]: v for v in risposta.json()["lettura"]["voci"]}


def _aggiorna(chi, scelte=(), tutte=False):
    lettura = _json(chi, "post", URL).json()["lettura"]
    risposta = _json(
        chi, "post", f"{URL}/{lettura['id']}/applica", {"scelte": list(scelte), "tutte": tutte}
    )
    assert risposta.status_code == 200, risposta.content
    return risposta.json()


def test_chi_aggiorna(capogruppo, capo, csq, ragazza, genitore, estraneo):
    tecnico = User.objects.create_user(email="tecnico@example.invalid", password="x")  # noqa: S106
    tecnico.amministratore_tecnico = True
    tecnico.save()
    for chi, atteso in (
        (capogruppo.utente, True),
        (tecnico, True),
        (capo.utente, False),
        (csq.utente, False),
        (ragazza.utente, False),
        (genitore.utente, False),
        (estraneo.utente, False),
    ):
        assert policy.puo_aggiornare_immagini_progressione(chi) is atteso
        assert _json(chi, "get", URL).status_code == (200 if atteso else 403)
    assert _json(capo, "post", URL).status_code == 403
    assert _json(capo, "post", f"{URL}/1/applica").status_code == 403
    assert _json(capogruppo, "get", "/api/v1/impostazioni").json()["puo_aggiornare_immagini"]


def test_anteprima_abbina_solo_il_nome_intero(sito, capogruppo):
    risposta = _json(capogruppo, "post", URL)
    assert risposta.status_code == 202
    voci = _voci(risposta)
    # Other names of the same badge.
    assert voci["SPECIALITA:EGSP044"]["codice_sito"] == 2
    assert voci["SPECIALITA_LC:LCSP034"]["codice_sito"] == 3
    assert voci["BREVETTO:EGBR001"]["codice_sito"] == 4
    assert voci["TAPPA:EG:SCOPERTA"]["origine"].endswith("tappa-a.png")
    # «Guida» is not «Guida marina».
    guida = next(v for v in voci.values() if v["nome"] == "Guida")
    assert guida["stato"] == "manca" and guida["codice_sito"] is None
    assert {v["stato"] for v in voci.values()} == {"nuova", "manca"}
    # Nothing changes before the confirmation.
    assert not DistintivoPP.objects.exists() and not sito["scaricati"]


def test_applica_scarica_e_ripete_solo_le_cambiate(sito, capogruppo, ragazza):
    esito = _aggiorna(capogruppo)
    assert esito["lettura"]["applicata"] and esito["con_immagine"] == 6
    assert len(sito["scaricati"]) == 6
    cataloghi = _json(ragazza, "get", "/api/v1/progressione/cataloghi").json()
    allevatore = next(v for v in cataloghi["specialita"] if v["nome"] == "Allevatore")
    immagine = _json(ragazza, "get", allevatore["immagine"])
    assert immagine["Content-Type"] == "image/webp"
    with Image.open(io.BytesIO(b"".join(immagine.streaming_content))) as letta:
        assert letta.size == (distintivi.LATO, distintivi.LATO)
    assert Client().get(allevatore["immagine"]).status_code == 401
    assert _json(ragazza, "get", "/api/v1/progressione/immagini/altra.webp").status_code == 404

    sito["scaricati"].clear()
    sito["prodotti"][5] = _prodotto(6, "Specialità E/G Allevatore", "allevatore-2.png")
    vecchio = DistintivoPP.objects.get(chiave="SPECIALITA:EGSP001").immagine.name
    _aggiorna(capogruppo)
    assert sito["scaricati"] == ["allevatore-2.png"]
    assert DistintivoPP.objects.get(chiave="SPECIALITA:EGSP001").immagine.name != vecchio
    # Every image again, for one replaced under the same address.
    sito["scaricati"].clear()
    _aggiorna(capogruppo, tutte=True)
    assert len(sito["scaricati"]) == 6


def test_scelta_a_mano_resta_e_si_annulla(sito, capogruppo):
    guida = next(c for c in distintivi.chiavi() if c.nome == "Guida").chiave
    scelte = [
        {"chiave": guida, "codice_sito": 7, "origine": f"{BASE}/mistero.png"},
        {"chiave": "TAPPA:EG:SCOPERTA", "codice_sito": 5, "origine": f"{BASE}/tappa-b.png"},
    ]
    _aggiorna(capogruppo, scelte)
    voci = _voci(_json(capogruppo, "post", URL))
    assert voci[guida]["a_mano"] and voci[guida]["stato"] == "uguale"
    assert voci["TAPPA:EG:SCOPERTA"]["origine"].endswith("tappa-b.png")
    # Back to the name.
    _aggiorna(capogruppo, [{"chiave": "TAPPA:EG:SCOPERTA", "codice_sito": None}])
    tappa = DistintivoPP.objects.get(chiave="TAPPA:EG:SCOPERTA")
    assert not tappa.scelto_a_mano and tappa.origine.endswith("tappa-a.png")


def test_scelte_non_valide(sito, capogruppo):
    lettura = _json(capogruppo, "post", URL).json()["lettura"]["id"]
    url = f"{URL}/{lettura}/applica"
    for scelta in (
        {"chiave": "INVENTATA", "codice_sito": 7},
        {"chiave": "TAPPA:EG:SCOPERTA", "codice_sito": 999},
    ):
        assert _json(capogruppo, "post", url, {"scelte": [scelta]}).status_code == 400
    assert _json(capogruppo, "post", url).status_code == 200
    assert _json(capogruppo, "post", url).status_code == 400  # once only


def test_un_immagine_che_manca_non_ferma_le_altre(sito, capogruppo):
    sito["rotti"].add("cuoio.png")
    esito = _aggiorna(capogruppo)
    assert esito["lettura"]["non_scaricate"] == ["Lavoratore/ce in cuoio (Specialità E/G)"]
    assert esito["con_immagine"] == 5
    # It comes with the next update.
    sito["rotti"].clear()
    assert _aggiorna(capogruppo)["con_immagine"] == 6


def test_senza_risposta_resta_tutto(sito, capogruppo, monkeypatch):
    _aggiorna(capogruppo)

    def muto(url, **parametri):
        raise requests.ConnectionError

    monkeypatch.setattr(distintivi, "_get", muto)
    dati = _json(capogruppo, "post", URL).json()
    assert "non ha risposto" in dati["lettura"]["errore"] and dati["con_immagine"] == 6


def test_un_distintivo_tolto_dal_sito_tiene_la_sua_immagine(sito, capogruppo):
    _aggiorna(capogruppo)
    del sito["prodotti"][5]
    voci = _voci(_json(capogruppo, "post", URL))
    assert voci["SPECIALITA:EGSP001"]["stato"] == "resta"


def test_una_lettura_interrotta_si_chiude(capogruppo):
    lettura = LetturaDistintivi.objects.create()
    LetturaDistintivi.objects.update(avviata_il=lettura.avviata_il - timedelta(hours=1))
    assert "interrotta" in _json(capogruppo, "get", URL).json()["lettura"]["errore"]


def test_scarica_solo_dal_sito_dello_shop():
    for url in (
        "http://www.scoutshopcampania.it/a.png",
        "https://example.invalid/a.png",
        "https://www.scoutshopcampania.it.example.invalid/a.png",
    ):
        with pytest.raises(ValueError):
            distintivi._scarica(url)


def test_immagini_nella_scheda(sito, capogruppo, capo, ragazza):
    _aggiorna(capogruppo)
    url = f"/api/v1/persone/{ragazza.pk}/progressione"
    _json(capo, "post", f"{url}/sentiero", {"data": "2025-10-05"})
    scheda = _json(
        capo, "post", f"{url}/competenze", {"tipo": "SPECIALITA", "codice": "EGSP001"}
    ).json()
    assert scheda["periodi"][0]["tappe"][0]["immagine"].endswith(".webp")
    assert scheda["competenze"][0]["immagine"].endswith(".webp")
    assert scheda["periodi"][0]["immagine_promessa"] == ""  # none on the site


def test_ambiente_di_chi_e_salito_in_reparto(gruppo, reparto):
    branco = Unita.objects.create(gruppo=gruppo, nome="Branco", tipo=TipoUnita.BRANCO)
    persona = crea_persona("Lia", "Prova", data_nascita=nato_anni_fa(12))
    assert distintivi.ambiente_lc(persona) is None
    Appartenenza.objects.create(
        persona=persona,
        unita=branco,
        ruolo=RuoloAppartenenza.RAGAZZO,
        data_inizio=date(2024, 10, 1),
        data_fine=date(2025, 10, 1),
    )
    assert distintivi.ambiente_lc(persona) == "GIUNGLA"
    assert distintivi.chiave_tappa("LC", "SCOPERTA", None) == ""
    assert distintivi.chiave_tappa("RS", "SCOPERTA", None) == ""
