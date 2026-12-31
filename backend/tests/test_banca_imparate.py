"""The bank statement: what the treasurer chose last time and the AI's categories (DEC-513)."""

import json
from datetime import date
from decimal import Decimal

import pytest
from django.test import Client

from apps.banca import ia, servizi
from apps.banca.models import RigaBanca, VoceImparata
from apps.cassa.catalogo import ENTRATA, USCITA, catalogo_del_giorno
from apps.cassa.models import Cassa, TipoCassa
from apps.impostazioni import funzioni, segreti
from apps.impostazioni.models import Impostazioni
from tests.conftest import INIZIO_ANNO
from tests.estratto_sintetico import costruisci_xlsx, movimento

pytestmark = pytest.mark.django_db

GENNAIO = date(2026, 1, 15)
FEBBRAIO = date(2026, 2, 16)


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


@pytest.fixture
def banca(gruppo):
    return Cassa.objects.create(
        nome="Conto bancario",
        tipo=TipoCassa.BANCA,
        saldo_iniziale=Decimal("1000"),
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def contanti(reparto):
    return Cassa.objects.create(
        nome="Contanti reparto",
        tipo=TipoCassa.CONTANTI,
        unita=reparto,
        data_saldo_iniziale=INIZIO_ANNO,
    )


def _abbonamento(giorno: date, codice: str) -> tuple:
    return movimento(
        giorno,
        "ADDEBITO DIRETTO SDD",
        "-12.50",
        f"ABBONAMENTO SALA RIUNIONI RIF. {codice} DEL {giorno:%d/%m/%Y}",
    )


def _voce(lato: str, giorno: date = GENNAIO) -> str:
    return next(v.id for v in catalogo_del_giorno(giorno).voci if v.lato == lato and v.a_mano)


def _carica(banca, chi, *movimenti):
    servizi.carica(banca, costruisci_xlsx("1000", list(movimenti)), chi.utente)


def _righe(chi, banca) -> dict:
    risposta = _client(chi).get(f"/api/v1/banca/{banca.pk}/righe")
    assert risposta.status_code == 200, risposta.content
    return {r["id"]: r for r in risposta.json()["righe"]}


def test_stesso_testo_senza_date_e_numeri(banca, capogruppo):
    _carica(
        banca,
        capogruppo,
        _abbonamento(GENNAIO, "A1234"),
        _abbonamento(FEBBRAIO, "B9876"),
        movimento(GENNAIO, "ACCREDITO", "12.50", "ABBONAMENTO SALA RIUNIONI"),
    )
    gennaio, febbraio = RigaBanca.objects.filter(importo__lt=0).order_by("data")
    entrata = RigaBanca.objects.get(importo__gt=0)
    assert servizi.impronta_testo(gennaio) == servizi.impronta_testo(febbraio)
    # Money in and money out never match.
    assert servizi.impronta_testo(entrata) != servizi.impronta_testo(gennaio)


def test_proposta_come_l_ultima_volta(banca, capogruppo, reparto):
    _carica(banca, capogruppo, _abbonamento(GENNAIO, "A1234"))
    voce = _voce(USCITA)
    risposta = _client(capogruppo).post(
        f"/api/v1/banca/righe/{RigaBanca.objects.get().pk}/conferma",
        {"azione": "movimento", "voce_id": voce, "unita_id": reparto.pk, "descrizione": "Sala"},
        content_type="application/json",
    )
    assert risposta.status_code == 200, risposta.content
    imparata = VoceImparata.objects.get()
    # The text is not kept, only its fingerprint.
    assert "ABBONAMENTO" not in imparata.impronta

    _carica(banca, capogruppo, _abbonamento(FEBBRAIO, "B9876"))
    riga = RigaBanca.objects.get(data=FEBBRAIO)
    proposta = _righe(capogruppo, banca)[riga.pk]["imparata"]
    assert proposta == {
        "azione": "movimento",
        "voce_id": voce,
        "unita_id": reparto.pk,
        "altra_cassa_id": None,
        "descrizione": "Sala",
    }
    # Nothing recorded by itself.
    assert riga.confermata_il is None
    _client(capogruppo).post(
        f"/api/v1/banca/righe/{riga.pk}/conferma",
        {"azione": "movimento", **{k: proposta[k] for k in ("voce_id", "unita_id", "descrizione")}},
        content_type="application/json",
    )
    assert VoceImparata.objects.get().volte == 2


def test_giroconto_come_l_ultima_volta(banca, contanti, capogruppo):
    prelievo = "PRELIEVO CARTA DEBITO"
    _carica(
        banca,
        capogruppo,
        movimento(GENNAIO, prelievo, "-50", "CARTA 1111 DEL 15/01/2026"),
        movimento(FEBBRAIO, prelievo, "-80", "CARTA 1111 DEL 16/02/2026"),
    )
    primo, secondo = RigaBanca.objects.order_by("data")
    servizi.nuovo_movimento(
        primo, utente=capogruppo.utente, descrizione="Prelievo", cassa_destinazione=contanti
    )
    proposta = servizi.imparata(secondo)
    assert proposta.azione == VoceImparata.Azione.GIROCONTO
    assert proposta.altra_cassa == contanti
    # A box no longer active is not proposed.
    contanti.attiva = False
    contanti.save()
    assert servizi.imparata(secondo) is None


def test_anonimo(ragazza, genitore):
    nomi = ia.nomi_del_gruppo()
    testo = ia.anonimo(
        "Bonifico da MARIO GENITORE per Giulia Esploratrice IT60X0542811101000000123456 "
        "CF RSSMRA80A01H501U mario@example.invalid rif 1234567 quota 40",
        nomi,
    )
    for vietato in ("MARIO", "GENITORE", "GIULIA", "ESPLORATRICE", "IT60", "RSSMRA", "1234567"):
        assert vietato not in testo
    assert "EXAMPLE" not in testo
    assert "QUOTA 40" in testo and "[persona]" in testo and "[numero]" in testo


@pytest.mark.parametrize(
    "scritto",
    [
        "IT60 X054 2811 1010 0000 0123 456",
        "IT 60 X 05428 11101 000000123456",
        "IT60-X054-2811-1010-0000-0123-456",
        "DE89 3704 0044 0532 0130 00",
        "333 123 4567",
        "+39 333-1234567",
        "(0825) 12.34.56",
        "4000 1234 5678 9010",
        "4000-12XX-XXXX-9010",
        "4000 **** **** 9010",
        "RSS MRA 80A01 H501U",
    ],
)
def test_anonimo_toglie_i_numeri_scritti_a_gruppi(scritto):
    testo = ia.anonimo(f"BONIFICO {scritto} QUOTA CAMPO", set())
    assert testo in ("BONIFICO [numero] QUOTA CAMPO", "BONIFICO ([numero] QUOTA CAMPO")


def test_anonimo_lascia_il_testo_utile():
    testo = "PAGAMENTO QUOTA CAMPO 40,00 EURO N. 12 DEL 2027"
    assert ia.anonimo(testo, set()) == testo


def test_anonimo_nomi_corti_e_composti(db):
    from tests.conftest import crea_persona

    for nome, cognome in (("Bo", "Li"), ("Anna", "D'Amico"), ("Ugo", "De Luca")):
        crea_persona(nome, cognome)
    nomi = ia.nomi_del_gruppo()
    assert ia.anonimo("DA LI BO QUOTA", nomi) == "DA [persona] QUOTA"
    assert ia.anonimo("DA DAMICO ANNA", nomi) == "DA [persona]"
    assert ia.anonimo("DA DELUCA UGO", nomi) == "DA [persona]"
    # The words of every text stay, though they are part of a surname.
    assert ia.anonimo("SPESE DI CASSA", nomi) == "SPESE DI CASSA"


@pytest.fixture
def ia_accesa(db):
    funzioni.imposta(funzioni.IA_ESTRATTO, True)
    imp = Impostazioni.carica()
    imp.ia_servizio = "anthropic"
    imp.ia_chiave = segreti.cifra("chiave-finta")
    imp.save()


class _Blocco:
    type = "text"

    def __init__(self, testo):
        self.text = testo


class _Risposta:
    stop_reason = "end_turn"

    def __init__(self, testo):
        self.content = [_Blocco(testo)]


def test_voci_proposte_dall_ia(monkeypatch, banca, capogruppo, capo, ragazza, ia_accesa):
    import anthropic

    _carica(
        banca,
        capogruppo,
        movimento(GENNAIO, "PAGAMENTO POS", "-30", "FERRAMENTA DI GIULIA ESPLORATRICE"),
        movimento(GENNAIO, "PAGAMENTO POS", "-20", "CARTOLERIA CENTRALE"),
        # The bank charges: the app proposes them already, not sent.
        movimento(GENNAIO, "CANONE MENSILE BASE E SERVIZI AGGIUNTIVI", "-5", "CANONE"),
    )
    uscita, entrata = _voce(USCITA), _voce(ENTRATA)
    chiamate = []

    class _Finto:
        def __init__(self, **opzioni):
            self.beta = self
            self.messages = self

        def create(self, **richiesta):
            chiamate.append(richiesta)
            # The first on the right side, the second an income: dropped.
            proposte = [{"n": 1, "voce_id": uscita}, {"n": 2, "voce_id": entrata}]
            return _Risposta(json.dumps({"proposte": proposte}))

    monkeypatch.setattr(anthropic, "Anthropic", _Finto)
    url = f"/api/v1/banca/{banca.pk}/righe/proposte-ia"
    assert _client(capo).post(url).status_code == 403
    risposta = _client(capogruppo).post(url)
    assert risposta.status_code == 200, risposta.content
    (richiesta,) = chiamate
    domanda = richiesta["messages"][0]["content"]
    assert "ESPLORATRICE" not in domanda and "GIULIA" not in domanda
    assert "CANONE" not in domanda
    assert len(json.loads(domanda)["righe"]) == 2
    ferramenta = RigaBanca.objects.get(importo=Decimal("-30"))
    assert risposta.json()["proposte"] == [{"riga_id": ferramenta.pk, "voce_id": uscita}]
    assert not RigaBanca.objects.exclude(confermata_il=None).exists()
    assert _righe(capogruppo, banca)[ferramenta.pk]["imparata"] is None


def test_ia_spenta(banca, capogruppo):
    url = f"/api/v1/banca/{banca.pk}/righe/proposte-ia"
    assert _client(capogruppo).post(url).status_code == 404
    assert _client(capogruppo).get(f"/api/v1/banca/{banca.pk}/righe").json()["ia"] is False
