"""The badges to hand over (DEC-556): the two lists, who sees what, the deliveries and the
stocks."""

import json
from datetime import date, timedelta

import pytest
from django.test import Client

from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
from apps.cerimonie.condizioni import segni_di
from apps.diritti.servizi import cancella, fascicolo
from apps.fascicolo import trasferimento
from apps.impostazioni import funzioni
from apps.organizzazione.models import Incarico, RuoloIncarico, TipoUnita, Unita
from apps.permessi import policy
from apps.progressione.models import (
    ConsegnaDistintivo,
    DistintivoPP,
    PercorsoCompetenza,
    PeriodoBranca,
    Promessa,
    Tappa,
)
from apps.scoutshop.models import ArticoloShop, MovimentoScorta
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db
OGGI = date.today()
ALLEVATORE = {"tipo": "SPECIALITA", "codice": "EGSP001"}


def _chiama(chi, metodo, url, dati=None):
    client = Client()
    client.force_login(chi.utente)
    return getattr(client, metodo)(f"/api/v1{url}", dati or {}, content_type="application/json")


def _ok(risposta):
    assert risposta.status_code in (200, 201), risposta.content
    return risposta.json()


def _scheda(chi, persona):
    return _ok(_chiama(chi, "get", f"/persone/{persona.pk}/progressione"))


@pytest.fixture
def ragazza(ragazza, capo):
    """With her sentiero open and the badge of the Scoperta received."""
    scheda = _ok(
        _chiama(
            capo,
            "post",
            f"/persone/{ragazza.pk}/progressione/sentiero",
            {"data": str(OGGI - timedelta(days=300))},
        )
    )
    tappa = scheda["periodi"][0]["tappe"][0]["id"]
    _ok(_consegna(capo, "TAPPA", tappa))
    return ragazza


@pytest.fixture
def altro_capo(coca):
    return crea_capo("Luca", "Altrove", "luca@example.invalid")


@pytest.fixture
def vice(reparto, squadriglia):
    from apps.anagrafica.models import AppartenenzaSquadriglia

    persona = crea_persona("Vera", "Vice", "vice@example.invalid", data_nascita=nato_anni_fa(14))
    Appartenenza.objects.create(
        persona=persona, unita=reparto, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    AppartenenzaSquadriglia.objects.create(
        persona=persona, squadriglia=squadriglia, data_inizio=INIZIO_ANNO
    )
    Incarico.objects.create(
        persona=persona, ruolo=RuoloIncarico.VCSQ, squadriglia=squadriglia, data_inizio=INIZIO_ANNO
    )
    return persona


@pytest.fixture
def articolo(db):
    funzioni.imposta(funzioni.SCOUTSHOP, True)
    return ArticoloShop.objects.create(
        codice_sito=501, categoria="DISTINTIVI", nome="Specialità E/G Allevatore", prezzo="2.00"
    )


def _metti(articolo, unita, pezzi):
    MovimentoScorta.objects.create(
        articolo=articolo, unita=unita, quantita=pezzi, motivo="Conteggio"
    )


def _pezzi(articolo, unita):
    return sum(
        MovimentoScorta.objects.filter(articolo=articolo, unita=unita).values_list(
            "quantita", flat=True
        )
    )


def _consegna(chi, tipo, id_, modo="A_MANO", quando=OGGI):
    return _chiama(
        chi, "post", f"/distintivi/{tipo}/{id_}/consegna", {"data": str(quando), "modo": modo}
    )


def _conquista(chi, persona, comunicato=False, voce=ALLEVATORE):
    """Recorded directly, as already conquered."""
    scheda = _ok(
        _chiama(
            chi,
            "post",
            f"/persone/{persona.pk}/progressione/competenze",
            {**voce, "conquistata": {"data": str(OGGI)}, "comunicato": comunicato},
        )
    )
    return scheda["competenze"][-1]["id"]


def _in_verifica(capo, ragazza):
    scheda = _ok(
        _chiama(capo, "post", f"/persone/{ragazza.pk}/progressione/competenze", ALLEVATORE)
    )
    pk = scheda["competenze"][-1]["id"]
    for passo in ("avvia", "proponi_verifica"):
        _ok(_chiama(capo, "post", f"/competenze/{pk}/{passo}"))
    return pk


# --- Not told yet -------------------------------------------------------------------------------


def test_policy_per_ogni_ruolo(
    capo, capogruppo, altro_capo, csq, vice, ragazza, genitore, estraneo, reparto, coca
):
    for chi, vede in (
        (capo, True),
        (capogruppo, True),
        (altro_capo, True),
        (csq, False),
        (vice, False),
        (ragazza, False),
        (genitore, False),
        (estraneo, False),
    ):
        assert policy.vede_distintivi_da_comunicare(chi.utente) is vede
        assert policy.puo_vedere_consegne_unita(chi.utente, reparto) is vede
        assert _chiama(chi, "get", f"/unita/{reparto.pk}/distintivi").status_code == (
            200 if vede else 403
        )
        assert policy.puo_segnalare_distintivi(chi.utente, ragazza) is (chi == csq)
    assert not policy.puo_segnalare_distintivi(csq.utente, csq)  # her own: she proposes them
    assert not policy.puo_vedere_consegne_unita(capo.utente, coca)


def test_conquista_registrata_dallo_staff_nascosta(
    capo, altro_capo, ragazza, genitore, csq, reparto
):
    pk = _conquista(capo, ragazza)
    for chi in (ragazza, genitore, csq):
        scheda = _scheda(chi, ragazza)
        assert scheda["competenze"] == []
        # The tappe are not among what the CSQ reads (DEC-588).
        assert [d["tipo"] for d in scheda["distintivi"]] == ([] if chi == csq else ["TAPPA"])
        assert _chiama(chi, "put", f"/competenze/{pk}", {"carta": "x"}).status_code == 404
        if chi != csq:  # who does not read the file of the year
            anno = _ok(_chiama(chi, "get", f"/persone/{ragazza.pk}/fascicolo-anno"))
            assert "Allevatore" not in str(anno)
    assert "Allevatore" in str(_ok(_chiama(capo, "get", f"/persone/{ragazza.pk}/fascicolo-anno")))
    assert "Allevatore" not in str(fascicolo(ragazza))
    # Every capo sees it, only the staff of her unit manages it.
    voce = _scheda(altro_capo, ragazza)["competenze"][0]
    assert voce["da_comunicare"] and voce["stato"] == "RICONOSCIUTO"
    pagina = _ok(_chiama(altro_capo, "get", f"/unita/{reparto.pk}/distintivi"))
    assert not pagina["puo_gestire"]
    assert [d["nome"] for d in pagina["da_comunicare"]] == ["Allevatore"]
    assert _consegna(altro_capo, "COMPETENZA", pk).status_code == 403
    assert _consegna(ragazza, "COMPETENZA", pk).status_code == 403
    # Told: it moves to the other list and everybody reads it.
    _ok(_chiama(capo, "post", f"/distintivi/COMPETENZA/{pk}/comunica", {"comunicato": True}))
    assert _scheda(genitore, ragazza)["competenze"][0]["nome"] == "Allevatore"
    pagina = _ok(_chiama(capo, "get", f"/unita/{reparto.pk}/distintivi"))
    assert not pagina["da_comunicare"]
    assert "Allevatore" in [d["nome"] for d in pagina["comunicati"]]


def test_un_percorso_conquistato_resta_da_verificare_per_chi_non_lo_sa(capo, ragazza, genitore):
    pk = _in_verifica(capo, ragazza)
    _ok(_chiama(capo, "post", f"/competenze/{pk}/riconosci"))
    for chi in (ragazza, genitore):
        voce = _scheda(chi, ragazza)["competenze"][0]
        assert (voce["stato"], voce["riconosciuto"], voce["da_comunicare"]) == (
            "DA_VERIFICARE",
            None,
            False,
        )
    # Neither the answers of the API say more.
    risposta = _chiama(ragazza, "post", f"/competenze/{pk}/proponi_verifica")
    assert _ok(risposta)["competenze"][0]["stato"] == "DA_VERIFICARE"
    doppia = _chiama(ragazza, "post", f"/persone/{ragazza.pk}/progressione/competenze", ALLEVATORE)
    assert "già un percorso aperto" in doppia.json()["detail"]
    esportata = fascicolo(ragazza)["specialita_e_brevetti"][0]
    assert (esportata["Stato"], esportata["Conquistata"]) == ("Da verificare", "")


def test_quella_che_il_ragazzo_sa_gia(capo, ragazza):
    pk = _in_verifica(capo, ragazza)
    _ok(_chiama(capo, "post", f"/competenze/{pk}/riconosci", {"comunicato": True}))
    assert _scheda(ragazza, ragazza)["competenze"][0]["stato"] == "RICONOSCIUTO"
    da_ricevere = [d for d in _scheda(ragazza, ragazza)["distintivi"] if not d["consegnato"]]
    assert [d["nome"] for d in da_ricevere] == ["Allevatore"]


def test_tappa_nascosta(capo, ragazza, genitore):
    scoperta = Tappa.objects.get()
    _ok(_chiama(capo, "post", f"/progressione/tappe/{scoperta.pk}/riconosci", {"data": str(OGGI)}))
    for chi in (ragazza, genitore):
        tappe = _scheda(chi, ragazza)["periodi"][0]["tappe"]
        assert [(t["fase"], t["in_corso"], t["completata"]) for t in tappe] == [
            ("SCOPERTA", True, None)
        ]
    assert "tappa:EG:COMPETENZA" not in segni_di([ragazza.pk])[ragazza.pk]
    assert "Competenza" not in str(fascicolo(ragazza)["progressione_personale"])
    assert len(_scheda(capo, ragazza)["periodi"][0]["tappe"]) == 2
    nuova = Tappa.objects.get(fase="COMPETENZA")
    _ok(_consegna(capo, "TAPPA", nuova.pk))
    assert len(_scheda(ragazza, ragazza)["periodi"][0]["tappe"]) == 2
    assert "tappa:EG:COMPETENZA" in segni_di([ragazza.pk])[ragazza.pk]


def test_promessa_nascosta_e_promesse_di_prima(capo, ragazza, reparto):
    periodo = _scheda(capo, ragazza)["periodi"][0]["id"]
    _ok(_chiama(capo, "post", f"/progressione/periodi/{periodo}/promessa", {"data": str(OGGI)}))
    assert _scheda(ragazza, ragazza)["periodi"][0]["promessa"] is None
    assert _scheda(capo, ragazza)["periodi"][0]["promessa_da_comunicare"]
    assert "promessa" not in segni_di([ragazza.pk])[ragazza.pk]
    promessa = Promessa.objects.get()
    _ok(_consegna(capo, "PROMESSA", promessa.pk))
    assert _scheda(ragazza, ragazza)["periodi"][0]["promessa"]
    # The ones registered before count as handed over.
    Promessa.objects.update(distintivo_pregresso=True, distintivo_il=None)
    pagina = _ok(_chiama(capo, "get", f"/unita/{reparto.pk}/distintivi"))
    assert not pagina["comunicati"] and not pagina["da_comunicare"]


def test_momento_lc(coca, gruppo, genitore):
    branco = Unita.objects.create(gruppo=gruppo, nome="Seeonee", tipo=TipoUnita.BRANCO)
    akela = crea_capo("Akela", "Branco", "akela@example.invalid")
    Incarico.objects.create(
        persona=akela, ruolo=RuoloIncarico.CAPO_UNITA, unita=branco, data_inizio=INIZIO_ANNO
    )
    lupetto = crea_persona("Mowgli", "Lupo", "mowgli@example.invalid", data_nascita=nato_anni_fa(9))
    Appartenenza.objects.create(
        persona=lupetto, unita=branco, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    prima = str(OGGI - timedelta(days=200))
    _ok(_chiama(akela, "post", f"/persone/{lupetto.pk}/progressione/sentiero", {"data": prima}))
    tappa = Tappa.objects.get(periodo__persona=lupetto)
    # The badge comes with the recognition.
    assert _consegna(akela, "TAPPA", tappa.pk).status_code == 404
    _ok(
        _chiama(
            akela,
            "post",
            f"/progressione/tappe/{tappa.pk}/riconosci",
            {"data": str(OGGI), "storico": True},
        )
    )
    tappe = _scheda(lupetto, lupetto)["periodi"][0]["tappe"]
    assert [(t["fase"], t["in_corso"], t["completata"]) for t in tappe] == [
        ("SCOPERTA", True, None)
    ]
    da_dire = _ok(_chiama(akela, "get", f"/unita/{branco.pk}/distintivi"))["da_comunicare"]
    assert [d["nome"] for d in da_dire] == ["Lupo della legge"]


# --- Reported by the CSQ --------------------------------------------------------------------------


def test_il_csq_segnala_e_lo_staff_conferma(capo, csq, vice, ragazza, genitore):
    url = f"/persone/{ragazza.pk}/progressione/competenze"
    corpo = {**ALLEVATORE, "conquistata": {"data": str(OGGI)}}
    assert _chiama(vice, "post", url, corpo).status_code in (403, 404)
    scheda = _ok(_chiama(csq, "post", url, corpo))
    assert scheda["segnala"] and scheda["competenze"][0]["da_confermare"]
    pk = scheda["competenze"][0]["id"]
    assert _scheda(ragazza, ragazza)["competenze"] == []
    assert _scheda(genitore, ragazza)["competenze"] == []
    assert "Allevatore" not in str(fascicolo(ragazza))
    # Not a badge to hand over before the confirmation.
    assert _consegna(capo, "COMPETENZA", pk).status_code == 404
    _ok(_chiama(capo, "post", f"/competenze/{pk}/conferma"))
    assert _scheda(ragazza, ragazza)["competenze"][0]["stato"] == "RICONOSCIUTO"
    squadriglia = _ok(_chiama(csq, "get", "/squadriglie-guidate/distintivi"))[0]
    altri = [d["nome"] for d in squadriglia["distintivi"] if d["tipo"] not in ("CSQ", "VCSQ")]
    assert altri == ["Allevatore"]
    assert csq.pk not in [r["id"] for r in squadriglia["ragazzi"]]
    assert _ok(_chiama(vice, "get", "/squadriglie-guidate/distintivi")) == []


def test_quella_inserita_dal_ragazzo_la_vede(csq, ragazza):
    url = f"/persone/{ragazza.pk}/progressione/competenze"
    assert _ok(_chiama(ragazza, "post", url, ALLEVATORE))["competenze"][0]["da_confermare"]
    assert len(_scheda(ragazza, ragazza)["competenze"]) == 1


def test_il_csq_non_vede_quelle_da_comunicare(capo, csq, ragazza):
    _conquista(capo, ragazza)
    # Only their own barretta.
    viste = _ok(_chiama(csq, "get", "/squadriglie-guidate/distintivi"))[0]["distintivi"]
    assert [d["tipo"] for d in viste] == ["CSQ"]


# --- Deliveries and stocks --------------------------------------------------------------------------


def test_consegna_dal_deposito_e_annulla(capo, ragazza, genitore, articolo, reparto):
    _metti(articolo, reparto, 1)
    _metti(articolo, None, 1)
    pk = _conquista(capo, ragazza)
    voce = _ok(_chiama(capo, "get", f"/unita/{reparto.pk}/distintivi"))["da_comunicare"][0]
    assert voce["disponibili"] == {"unita": 1, "gruppo": 1}
    # It is there: not symbolic.
    simbolica = _consegna(capo, "COMPETENZA", pk, "SIMBOLICA")
    assert simbolica.status_code == 400 and "è in deposito" in simbolica.json()["detail"]
    scheda = _ok(_consegna(capo, "COMPETENZA", pk, "DEPOSITO"))
    # The unit's stock first; the families are never told of the stocks.
    assert (_pezzi(articolo, reparto), _pezzi(articolo, None)) == (0, 1)
    assert "Allevatore" in str(_scheda(genitore, ragazza)["competenze"])
    assert all(
        d["disponibili"] is None and d["dal_deposito"] == ""
        for d in _scheda(genitore, ragazza)["distintivi"]
    )
    data = next(d for d in scheda["distintivi"] if d["tipo"] == "COMPETENZA")
    assert data["dal_deposito"] == str(reparto) and data["consegnato"]["data"] == str(OGGI)
    assert ragazza.cognome not in str(
        list(MovimentoScorta.objects.values_list("motivo", flat=True))
    )
    assert _consegna(capo, "COMPETENZA", pk, "DEPOSITO").status_code == 400  # once only
    # Undone: the piece is back and the ragazza does not know, as before.
    _ok(_chiama(capo, "post", f"/distintivi/COMPETENZA/{pk}/annulla"))
    assert _pezzi(articolo, reparto) == 1
    assert PercorsoCompetenza.objects.get().da_comunicare
    assert _chiama(capo, "post", f"/distintivi/COMPETENZA/{pk}/annulla").status_code == 400


def test_dal_deposito_del_gruppo_se_l_unita_non_ne_ha(capo, ragazza, articolo, reparto):
    _metti(articolo, None, 1)
    pk = _conquista(capo, ragazza)
    _ok(_consegna(capo, "COMPETENZA", pk, "DEPOSITO"))
    assert (_pezzi(articolo, reparto), _pezzi(articolo, None)) == (0, 0)


def test_simbolica_poi_reale(capo, ragazza, articolo, reparto):
    pk = _conquista(capo, ragazza)
    assert _consegna(capo, "COMPETENZA", pk, "DEPOSITO").status_code == 400
    ieri = OGGI - timedelta(days=1)
    _ok(_consegna(capo, "COMPETENZA", pk, "SIMBOLICA", ieri))
    voce = _scheda(ragazza, ragazza)["competenze"][0]
    assert voce["simbolica"]["data"] == str(ieri) and voce["distintivo"] is None
    pagina = _ok(_chiama(capo, "get", f"/unita/{reparto.pk}/distintivi"))
    assert [d["nome"] for d in pagina["comunicati"]] == ["Allevatore"]
    assert _consegna(capo, "COMPETENZA", pk, "SIMBOLICA").status_code == 400
    _metti(articolo, reparto, 1)
    _ok(_consegna(capo, "COMPETENZA", pk, "DEPOSITO"))
    c = PercorsoCompetenza.objects.get()
    assert (c.simbolica_il, c.distintivo_il) == (ieri, OGGI)  # both dates stay
    # Undone one at a time.
    annulla = f"/distintivi/COMPETENZA/{pk}/annulla"
    _ok(_chiama(capo, "post", annulla))
    c.refresh_from_db()
    assert (c.simbolica_il, c.distintivo_il, c.da_comunicare) == (ieri, None, False)
    _ok(_chiama(capo, "post", annulla))
    c.refresh_from_db()
    assert c.simbolica_il is None and c.da_comunicare


def test_a_mano_non_tocca_il_deposito(capo, ragazza, articolo, reparto):
    """Handed over in the past, or outside the count."""
    _metti(articolo, reparto, 1)
    pk = _conquista(capo, ragazza, comunicato=True)
    _ok(
        _chiama(
            capo,
            "post",
            f"/distintivi/COMPETENZA/{pk}/consegna",
            {"data": f"{OGGI.year - 1}-01-01", "precisione": "ANNO", "modo": "A_MANO"},
        )
    )
    assert _pezzi(articolo, reparto) == 1
    assert PercorsoCompetenza.objects.get().precisione_distintivo == "ANNO"


def test_i_pezzi_prenotati_non_si_toccano(capo, ragazza, articolo, reparto, genitore):
    from apps.scoutshop.models import RichiestaShop, StatoRichiesta

    _metti(articolo, reparto, 1)
    RichiestaShop.objects.create(
        persona=ragazza,
        unita=reparto,
        articolo=articolo,
        nome_articolo=articolo.nome,
        quantita=1,
        prezzo="2.00",
        stato=StatoRichiesta.CONFERMATA,
        dal_deposito=True,
        deposito=reparto,
    )
    pk = _conquista(capo, ragazza)
    assert _consegna(capo, "COMPETENZA", pk, "DEPOSITO").status_code == 400


def test_abbinamento_scelto_a_mano_e_ordini_spenti(capo, ragazza, articolo, reparto):
    altro = ArticoloShop.objects.create(
        codice_sito=777, categoria="DISTINTIVI", nome="Un altro nome", prezzo="2.00"
    )
    _metti(altro, reparto, 3)
    DistintivoPP.objects.create(chiave="SPECIALITA:EGSP001", codice_sito=777, scelto_a_mano=True)
    _conquista(capo, ragazza)
    url = f"/unita/{reparto.pk}/distintivi"
    assert _ok(_chiama(capo, "get", url))["da_comunicare"][0]["disponibili"]["unita"] == 3
    funzioni.imposta(funzioni.SCOUTSHOP, False)
    pagina = _ok(_chiama(capo, "get", url))
    assert not pagina["con_deposito"] and pagina["da_comunicare"][0]["disponibili"] is None


# --- Leaving the group -------------------------------------------------------------------------------


def test_trasferimento_tiene_le_consegne(capo, ragazza):
    ragazza.codice_fiscale = "SPLGLI13A41A509X"
    ragazza.save()
    periodo = PeriodoBranca.objects.get()
    _ok(
        _chiama(
            capo,
            "post",
            f"/progressione/periodi/{periodo.pk}/promessa",
            {"data": str(OGGI), "comunicato": True},
        )
    )
    _conquista(capo, ragazza)
    altra = _conquista(capo, ragazza, voce={"tipo": "BREVETTO", "codice": "EGBR001"})
    _ok(_consegna(capo, "COMPETENZA", altra, "SIMBOLICA"))
    dati = json.loads(json.dumps(trasferimento.esporta(ragazza)))
    periodo.delete()
    trasferimento.importa(dati, capo.utente)
    assert not Promessa.objects.get().distintivo_pregresso
    nascosta, simbolica = PercorsoCompetenza.objects.order_by("tipo", "pk").reverse()
    assert nascosta.da_comunicare and not nascosta.simbolica_il
    assert simbolica.simbolica_il == OGGI and not simbolica.da_comunicare
    # A file made before this: its Promessa counts as handed over.
    PeriodoBranca.objects.all().delete()
    for chiave in ("distintivo_pregresso", "da_comunicare", "simbolica_il"):
        del dati["progressione"][0]["promessa"][chiave]
    trasferimento.importa(dati, capo.utente)
    assert Promessa.objects.get().distintivo_pregresso


def test_cancellazione(capo, ragazza, articolo, reparto):
    _metti(articolo, reparto, 1)
    _ok(_consegna(capo, "COMPETENZA", _conquista(capo, ragazza), "DEPOSITO"))
    Appartenenza.objects.filter(persona=ragazza).update(data_fine=OGGI)
    cancella(ragazza)
    assert not PercorsoCompetenza.objects.exists() and not ConsegnaDistintivo.objects.exists()
    assert _pezzi(articolo, reparto) == 0  # the stock keeps its count, without names


# --- The staff's units together, and on paper (DEC-559) -------------------------------------------


def _testo_pdf(risposta) -> str:
    import io
    import re

    import pikepdf

    assert risposta.status_code == 200, risposta.content
    with pikepdf.open(io.BytesIO(risposta.content)) as pdf:
        flussi = [p.Contents.read_bytes().decode("latin-1") for p in pdf.pages]
    pezzi = re.findall(r"\(((?:\\.|[^\\)])*)\) Tj", "\n".join(flussi))
    return re.sub(r"\\(.)", r"\1", " ".join(pezzi))


def test_le_unita_dello_staff_insieme_e_il_pdf(
    capo, csq, ragazza, genitore, estraneo, reparto, gruppo, articolo
):
    altro = Unita.objects.create(
        gruppo=gruppo, nome="Reparto Due", tipo=TipoUnita.REPARTO, collegata_a=reparto
    )
    reparto.collegata_a = altro
    reparto.save()
    luca = crea_persona("Luca", "Abete", data_nascita=nato_anni_fa(13))
    Appartenenza.objects.create(
        persona=luca, unita=altro, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    periodo = PeriodoBranca.objects.create(persona=luca, branca="EG", data_inizio=INIZIO_ANNO)
    Tappa.objects.create(periodo=periodo, fase="SCOPERTA", data_inizio=INIZIO_ANNO)
    Promessa.objects.create(periodo=periodo, data=OGGI, da_comunicare=True)
    pagina = _ok(_chiama(capo, "get", "/distintivi-da-consegnare"))
    assert [u["unita_id"] for u in pagina] == [reparto.pk, altro.pk]
    assert all(u["puo_gestire"] for u in pagina)
    totale = sum(len(u["comunicati"]) + len(u["da_comunicare"]) for u in pagina)
    assert _ok(_chiama(capo, "get", "/io"))["distintivi_da_consegnare"] == totale >= 2

    testo = _testo_pdf(_chiama(capo, "get", "/distintivi-da-consegnare.pdf"))
    assert testo.index("Promesse (1)") < testo.index("Tappe (")
    assert "Abete Luca" in testo and "* = Non ancora comunicato" in testo
    assert "Promessa *" in testo and "SD =" not in testo
    assert "Da preparare" in testo and "In deposito" in testo
    una = _testo_pdf(_chiama(capo, "get", f"/distintivi-da-consegnare.pdf?unita={reparto.pk}"))
    assert "Abete" not in una

    altro_capo = crea_capo("Ivo", "Altro", "ivo@example.invalid")
    for chi in (altro_capo, csq, ragazza, genitore, estraneo):
        assert policy.unita_distintivi_da_consegnare(chi.utente) == []
        assert _ok(_chiama(chi, "get", "/distintivi-da-consegnare")) == []
        assert _chiama(chi, "get", "/distintivi-da-consegnare.pdf").status_code == 403
        assert _ok(_chiama(chi, "get", "/io"))["distintivi_da_consegnare"] is None


def test_il_distintivo_della_tappa_nell_elenco_dell_unita(capo, ragazza, reparto):
    url = f"/unita/{reparto.pk}/progressione"
    assert _ok(_chiama(capo, "get", url))["ragazzi"][0]["immagine"] == ""
    fase = Tappa.objects.get(periodo__persona=ragazza, completata_il__isnull=True).fase
    DistintivoPP.objects.update_or_create(
        chiave=f"TAPPA:EG:{fase}", defaults={"immagine": "distintivi/prova.png"}
    )
    assert _ok(_chiama(capo, "get", url))["ragazzi"][0]["immagine"].endswith("/prova.png")


# --- The barretta of CSQ and VCSQ (DEC-560) ------------------------------------------------------------


def _barretta(chi, persona):
    trovate = [d for d in _scheda(chi, persona)["distintivi"] if d["tipo"] in ("CSQ", "VCSQ")]
    return trovate[0] if trovate else None


def test_la_barretta_si_chiede_da_sola_e_la_vedono_tutti(
    capo, csq, vice, ragazza, genitore, estraneo, reparto
):
    DistintivoPP.objects.create(chiave="INCARICO:VCSQ", immagine="distintivi/vice.png")
    unita = _ok(_chiama(capo, "get", f"/unita/{reparto.pk}/distintivi"))
    barrette = {(d["tipo"], d["id"]) for d in unita["comunicati"] if d["tipo"] in ("CSQ", "VCSQ")}
    assert barrette == {("CSQ", csq.pk), ("VCSQ", vice.pk)}
    assert not unita["da_comunicare"]
    da_consegnare = len(unita["comunicati"])
    assert _ok(_chiama(capo, "get", "/io"))["distintivi_da_consegnare"] == da_consegnare
    # In place of the vice's half star by the names; the CSQ's has no image yet.
    in_uso = _ok(_chiama(ragazza, "get", "/io"))["barrette"]
    assert list(in_uso) == ["vcsq"] and in_uso["vcsq"].endswith("/vice.png")
    vista = _barretta(vice, vice)
    assert vista["nome"] == "Vice capo squadriglia" and vista["immagine"].endswith("/vice.png")
    assert vista["conquistato"]["data"] == str(INIZIO_ANNO) and vista["disponibili"] is None
    squadriglia = _ok(_chiama(csq, "get", "/squadriglie-guidate/distintivi"))[0]["distintivi"]
    assert ("VCSQ", vice.pk) in {(d["tipo"], d["id"]) for d in squadriglia}
    assert "Incarichi di squadriglia (2)" in _testo_pdf(
        _chiama(capo, "get", "/distintivi-da-consegnare.pdf")
    )
    # Only the staff hands it over, and there is nothing to tell.
    for chi in (csq, vice, ragazza, genitore, estraneo):
        assert _consegna(chi, "VCSQ", vice.pk).status_code in (403, 404)
    comunica = _chiama(capo, "post", f"/distintivi/VCSQ/{vice.pk}/comunica", {"comunicato": False})
    assert comunica.status_code == 400
    assert _consegna(capo, "CSQ", ragazza.pk).status_code == 404  # no role, no barretta

    _ok(_consegna(capo, "VCSQ", vice.pk))
    assert _barretta(vice, vice)["consegnato"]["data"] == str(OGGI)
    assert _ok(_chiama(capo, "get", "/io"))["distintivi_da_consegnare"] == da_consegnare - 1


def test_la_consegna_mai_prima_dell_incarico(capo, vice):
    prima = _consegna(capo, "VCSQ", vice.pk, quando=INIZIO_ANNO - timedelta(days=1))
    assert prima.status_code == 400 and "prima dell'inizio" in prima.content.decode()
    anno = {"data": str(INIZIO_ANNO), "precisione": "ANNO", "modo": "A_MANO"}
    _ok(_chiama(capo, "post", f"/distintivi/VCSQ/{vice.pk}/consegna", anno))
    # The role is untouched.
    incarico = Incarico.objects.get(persona=vice)
    assert incarico.data_inizio == INIZIO_ANNO and incarico.data_fine is None


def test_barretta_dal_deposito_poi_l_incarico_cambia(capo, vice, reparto, squadriglia):
    funzioni.imposta(funzioni.SCOUTSHOP, True)
    pezzo = ArticoloShop.objects.create(
        codice_sito=11936, categoria="DISTINTIVI", nome="Barretta vice capo squadriglia", prezzo="2"
    )
    _metti(pezzo, reparto, 2)
    assert _barretta(capo, vice)["disponibili"] == {"unita": 2, "gruppo": 0}
    _ok(_consegna(capo, "VCSQ", vice.pk, "DEPOSITO"))
    assert _pezzi(pezzo, reparto) == 1
    _ok(_chiama(capo, "post", f"/distintivi/VCSQ/{vice.pk}/annulla"))
    assert _pezzi(pezzo, reparto) == 2 and _barretta(capo, vice)["consegnato"] is None
    _ok(_consegna(capo, "VCSQ", vice.pk, "DEPOSITO"))
    # Appointed CSQ: the new one is to hand over, the old one stays received.
    Incarico.objects.filter(persona=vice).update(data_fine=OGGI)
    Incarico.objects.create(
        persona=vice, ruolo=RuoloIncarico.CSQ, squadriglia=squadriglia, data_inizio=OGGI
    )
    voci = {d["tipo"]: d["consegnato"] for d in _scheda(capo, vice)["distintivi"]}
    assert voci["CSQ"] is None and voci["VCSQ"]["data"] == str(OGGI)
    # The role ends before the delivery: nothing left to hand over.
    Incarico.objects.filter(persona=vice).update(data_fine=OGGI)
    assert [d["tipo"] for d in _scheda(capo, vice)["distintivi"]] == ["VCSQ"]
    # Appointed again: the barretta is already theirs.
    Incarico.objects.create(
        persona=vice, ruolo=RuoloIncarico.VCSQ, squadriglia=squadriglia, data_inizio=OGGI
    )
    assert _barretta(capo, vice)["consegnato"]


def test_barretta_nei_diritti_dell_interessato(capo, vice):
    _ok(_consegna(capo, "VCSQ", vice.pk))
    assert fascicolo(vice)["barrette_di_squadriglia"][0]["Incarico"] == "Vice capo squadriglia"
    Appartenenza.objects.filter(persona=vice).update(data_fine=OGGI)
    cancella(vice)
    assert not vice.barrette.exists()


# --- The sheet: order, marks, pictures (DEC-563) ------------------------------------------------------


def _figura_di_prova() -> bytes:
    import io

    from PIL import Image

    uscita = io.BytesIO()
    Image.new("RGBA", (256, 256), (70, 45, 123, 128)).save(uscita, "WEBP")
    return uscita.getvalue()


def test_il_foglio_mette_vicini_i_distintivi_uguali(capo, ragazza, reparto, settings, tmp_path):
    import io

    import pikepdf
    from django.core.files.base import ContentFile

    settings.MEDIA_ROOT = tmp_path
    fasi = {"Abete": "SCOPERTA", "Betulla": "COMPETENZA", "Cedro": "SCOPERTA"}
    for cognome, fase in fasi.items():
        p = crea_persona("Ugo", cognome, data_nascita=nato_anni_fa(13))
        Appartenenza.objects.create(
            persona=p, unita=reparto, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
        )
        periodo = PeriodoBranca.objects.create(persona=p, branca="EG", data_inizio=INIZIO_ANNO)
        Tappa.objects.create(
            periodo=periodo,
            fase=fase,
            data_inizio=INIZIO_ANNO,
            simbolica_il=OGGI if cognome == "Cedro" else None,
        )
    testo = _testo_pdf(_chiama(capo, "get", "/distintivi-da-consegnare.pdf"))
    posti = [testo.index(f"{c} Ugo") for c in ("Betulla", "Abete", "Cedro")]
    assert posti == sorted(posti)  # Competenza, then the two Scoperta by surname
    assert "SD = Solo distintivo" in testo and "Scoperta (Tappa) (SD)" in testo
    assert "Non ancora comunicato" not in testo and "consegna simbolica" not in testo

    def figure(url: str) -> int:
        risposta = _chiama(capo, "get", url)
        with pikepdf.open(io.BytesIO(risposta.content)) as pdf:
            return sum(
                1
                for p in pdf.pages
                for i in p.get_images().values()
                if i.get("/Width") == 160 and "/SMask" in i
            )

    con = "/distintivi-da-consegnare.pdf?immagini=true"
    assert figure(con) == 0  # none loaded: the sheet as without
    distintivo, _ = DistintivoPP.objects.get_or_create(chiave="TAPPA:EG:SCOPERTA")
    distintivo.immagine.save("prova.webp", ContentFile(_figura_di_prova()), save=True)
    assert figure(con) == 1  # the same picture once in the file
    assert figure("/distintivi-da-consegnare.pdf") == 0
    distintivo.immagine.storage.delete(distintivo.immagine.name)
    assert figure(con) == 0  # a missing file never stops the sheet


# --- The Sentiero of the patrol, for its CSQ (DEC-564) ----------------------------------------------------


def test_il_sentiero_della_mia_squadriglia(
    capo, capogruppo, csq, vice, ragazza, genitore, estraneo, squadriglia
):
    url = "/squadriglie-guidate/sentiero"
    (mia,) = _ok(_chiama(csq, "get", url))
    assert mia["squadriglia_id"] == squadriglia.pk
    nomi = [r["persona_id"] for r in mia["ragazzi"]]
    assert nomi[0] == csq.pk and nomi[-1] == vice.pk and ragazza.pk in nomi
    for chi in (capo, capogruppo, vice, ragazza, genitore, estraneo):
        assert _ok(_chiama(chi, "get", url)) == []

    def riga():
        (sq,) = _ok(_chiama(csq, "get", url))
        return next(r for r in sq["ragazzi"] if r["persona_id"] == ragazza.pk)

    prima = riga()
    assert prima["sentiero_aperto"] and prima["tappa"]
    assert set(prima) == {
        "persona_id",
        "persona",
        "sentiero_aperto",
        "tappa",
        "immagine",
        "impegni_in_corso",
        "specialita",
    }
    # What the staff has not told yet does not show.
    periodo = PeriodoBranca.objects.get(persona=ragazza, data_fine__isnull=True)
    corrente = periodo.tappa_attuale()
    corrente.data_fine = corrente.completata_il = OGGI
    corrente.save()
    nuova = Tappa.objects.create(
        periodo=periodo, fase="RESPONSABILITA", data_inizio=OGGI, da_comunicare=True
    )
    assert riga()["tappa"] == prima["tappa"]
    nuova.da_comunicare = False
    nuova.save()
    assert riga()["tappa"] == nuova.get_fase_display()


def test_i_ragazzi_non_leggono_progressione_personale(capo, ragazza, genitore):
    url = f"/persone/{ragazza.pk}/fascicolo-anno"

    def titoli(chi) -> list[str]:
        return [s["titolo"] for s in _ok(_chiama(chi, "get", url))["sezioni"]]

    assert "Sentiero" in titoli(ragazza) and "Progressione Personale" not in titoli(ragazza)
    for chi in (capo, genitore):
        assert "Progressione Personale" in titoli(chi)
