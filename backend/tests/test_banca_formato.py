"""Another bank's statement with the account's own format, and the optional AI (DEC-503).
Every file here is invented."""

import io
import json
from datetime import date, datetime
from decimal import Decimal

import openpyxl
import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from apps.banca import configurabile, ia, servizi
from apps.banca.models import FormatoEstratto, RigaBanca
from apps.cassa.models import Cassa, TipoCassa
from apps.impostazioni import funzioni, segreti
from apps.impostazioni.models import Impostazioni
from apps.organizzazione.models import Incarico, RuoloIncarico
from tests.conftest import INIZIO_ANNO, crea_capo
from tests.estratto_sintetico import bonifico_ricevuto, costruisci_xlsx, movimento

pytestmark = pytest.mark.django_db

# A CSV with ";", two lines before the header, newest first, a balance per line.
CSV = (
    b"Banca Inventata S.p.A.;;;;\n"
    b"Conto di Gruppo Prova 1;IT00X0000000000000000000000;;;\n"
    b"Data;Valuta;Causale;Importo;Saldo\n"
    b"20/01/2026;20/01/2026;CANONE MENSILE;-5,00;1.035,00\n"
    b"15/01/2026;15/01/2026;BONIFICO DA MARIO ROSSI CENSIMENTO GIULIA;40,00;1.040,00\n"
    b"10/01/2026;10/01/2026;SALDO PRECEDENTE RETTIFICA;0,00;1.000,00\n"
    b"Totale;;;35,00;\n"
)
FORMATO_CSV = {
    "riga_intestazione": 3,
    "colonna_data": "Data",
    "colonna_descrizione": "Causale",
    "colonna_importo": "Importo",
    "colonna_data_valuta": "Valuta",
    "colonna_saldo": "Saldo",
    "formato_data": "%d/%m/%Y",
    "separatore_decimali": ",",
}


def _xlsx_altra_banca() -> bytes:
    """Money in and out in two columns, dates as Excel dates, no balances."""
    libro = openpyxl.Workbook()
    foglio = libro.active
    foglio.append(["Movimenti del conto"])
    foglio.append(["Data operazione", "Descrizione", "Dettagli", "Entrate", "Uscite"])
    foglio.append([datetime(2026, 2, 1), "BONIFICO", "DA LUCA BIANCHI QUOTA", 30, None])
    foglio.append([datetime(2026, 2, 3), "PAGAMENTO POS", "NEGOZIO", None, 12.5])
    uscita = io.BytesIO()
    libro.save(uscita)
    return uscita.getvalue()


FORMATO_XLSX = {
    "riga_intestazione": 2,
    "colonna_data": "Data operazione",
    "colonna_descrizione": "Descrizione",
    "colonna_dettaglio": "Dettagli",
    "colonna_accrediti": "Entrate",
    "colonna_addebiti": "Uscite",
}


@pytest.fixture
def banca(gruppo):
    return Cassa.objects.create(
        nome="Conto bancario",
        tipo=TipoCassa.BANCA,
        saldo_iniziale=Decimal("1000"),
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def tesoriere_gruppo(coca, gruppo):
    persona = crea_capo("Teresa", "Tesoriera", "tg@example.invalid")
    Incarico.objects.create(
        persona=persona,
        ruolo=RuoloIncarico.TESORIERE_GRUPPO,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    return persona


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _salva(chi, banca, formato):
    return _client(chi).put(
        f"/api/v1/banca/{banca.pk}/formato", formato, content_type="application/json"
    )


def _carica(chi, banca, contenuto, nome="estratto.csv", **saldi):
    file = SimpleUploadedFile(nome, contenuto)
    return _client(chi).post(f"/api/v1/banca/{banca.pk}/estratti", {"file": file, **saldi})


# --- Reading --------------------------------------------------------------------------------------


def test_csv_con_saldi_dal_piu_recente(banca):
    formato = FormatoEstratto(cassa=banca, **FORMATO_CSV)
    letto = configurabile.leggi(CSV, formato)
    # Oldest first; the zero line and the total are not movements.
    assert [m.importo for m in letto.movimenti] == [Decimal("40.00"), Decimal("-5.00")]
    assert (letto.saldo_iniziale, letto.saldo_finale) == (Decimal("1000.00"), Decimal("1035.00"))
    assert letto.data_finale == date(2026, 1, 20)
    assert letto.movimenti[0].data_valuta == date(2026, 1, 15)
    sbagliato = CSV.replace(b"1.035,00", b"1.036,00")
    with pytest.raises(ValidationError, match="non tornano"):
        configurabile.leggi(sbagliato, formato)
    altro = FormatoEstratto(cassa=banca, **{**FORMATO_CSV, "colonna_importo": "Ammontare"})
    with pytest.raises(ValidationError, match="Ammontare"):
        configurabile.leggi(CSV, altro)


@pytest.mark.parametrize(
    "scritto, letto",
    [("1.234,56", "1234.56"), ("-12,30", "-12.30"), ("12,30-", "-12.30"), ("€ 5", "5.00")],
)
def test_importi(scritto, letto):
    assert configurabile.numero(scritto) == Decimal(letto)


def test_formato_controllato(banca, capogruppo, capo, tesoriere_gruppo):
    assert _salva(capo, banca, FORMATO_CSV).status_code == 403
    senza_importi = {**FORMATO_CSV, "colonna_importo": ""}
    assert _salva(capogruppo, banca, senza_importi).status_code == 400
    tutti = {**FORMATO_CSV, "colonna_accrediti": "A", "colonna_addebiti": "B"}
    assert _salva(capogruppo, banca, tutti).status_code == 400
    risposta = _salva(tesoriere_gruppo, banca, FORMATO_CSV)
    assert risposta.status_code == 200, risposta.content
    assert risposta.json()["formato"]["colonna_saldo"] == "Saldo"
    assert not risposta.json()["ia"]  # the AI is off


def test_caricare_con_il_formato_del_conto(banca, capogruppo):
    assert _carica(capogruppo, banca, CSV).status_code == 400  # unknown, no format yet
    _salva(capogruppo, banca, FORMATO_CSV)
    risposta = _carica(capogruppo, banca, CSV)
    assert risposta.status_code == 201, risposta.content
    assert risposta.json()["formato"] == "configurato"
    assert not risposta.json()["senza_controllo_saldi"]
    assert RigaBanca.objects.filter(cassa=banca).count() == 2
    assert servizi.verifica_saldo(banca)["banca"] == Decimal("1035.00")


def test_excel_senza_saldi(banca, capogruppo):
    _salva(capogruppo, banca, FORMATO_XLSX)
    contenuto = _xlsx_altra_banca()
    # Balances written by hand must match the lines.
    sbagliati = _carica(
        capogruppo, banca, contenuto, "e.xlsx", saldo_iniziale="100", saldo_finale="200"
    )
    assert sbagliati.status_code == 400 and "saldi che hai scritto" in sbagliati.json()["detail"]
    solo_uno = _carica(capogruppo, banca, contenuto, "e.xlsx", saldo_iniziale="100")
    assert solo_uno.status_code == 400
    giusti = _carica(
        capogruppo, banca, contenuto, "e.xlsx", saldo_iniziale="100", saldo_finale="117.50"
    )
    assert giusti.status_code == 201, giusti.content
    righe = RigaBanca.objects.filter(cassa=banca).order_by("data")
    assert [r.importo for r in righe] == [Decimal("30.00"), Decimal("-12.50")]
    assert righe[0].dettaglio == "DA LUCA BIANCHI QUOTA"


def test_excel_senza_saldi_e_senza_controllo(banca, capogruppo):
    _salva(capogruppo, banca, FORMATO_XLSX)
    risposta = _carica(capogruppo, banca, _xlsx_altra_banca(), "e.xlsx")
    assert risposta.status_code == 201 and risposta.json()["senza_controllo_saldi"]
    assert servizi.verifica_saldo(banca) is None  # nothing to compare


def test_il_file_di_intesa_resta_di_intesa(banca, capogruppo):
    # With a format on the account, Intesa's file is still read as Intesa's.
    _salva(capogruppo, banca, FORMATO_XLSX)
    bonifico = movimento(
        date(2026, 1, 15), "ACCREDITO BEU", "40", bonifico_ricevuto("QUOTA", "ROSSI MARIO")
    )
    risposta = _carica(capogruppo, banca, costruisci_xlsx("1000", [bonifico]), "intesa.xlsx")
    assert risposta.status_code == 201 and risposta.json()["formato"] == "banca"
    # An Intesa file whose balances do not add up keeps its own message.
    rotto = costruisci_xlsx("1000", [bonifico], saldo_finale="999")
    risposta = _carica(capogruppo, banca, rotto, "intesa.xlsx")
    assert risposta.status_code == 400 and "non tornano" in risposta.json()["detail"]


def test_anteprima(banca, capogruppo, capo):
    url = f"/api/v1/banca/{banca.pk}/formato/anteprima"
    file = SimpleUploadedFile("e.csv", CSV)
    assert _client(capo).post(url, {"file": file}).status_code == 403
    vuota = _client(capogruppo).post(url, {"file": SimpleUploadedFile("e.csv", CSV)}).json()
    assert vuota["inizio"][2] == ["Data", "Valuta", "Causale", "Importo", "Saldo"]
    assert vuota["movimenti"] == []
    con = _client(capogruppo).post(url, {"file": SimpleUploadedFile("e.csv", CSV), **FORMATO_CSV})
    dati = con.json()
    assert dati["letti"] == 2 and not dati["errore"]
    assert dati["intestazioni"] == ["Data", "Valuta", "Causale", "Importo", "Saldo"]
    assert dati["movimenti"][0]["importo"] == "40.00"
    assert FormatoEstratto.objects.count() == 0  # nothing stored


# --- The optional AI ------------------------------------------------------------------------------


def test_cosa_esce_verso_l_ia():
    dati = ia.campione(CSV)
    assert dati["riga_intestazione"] == 3
    assert dati["intestazioni"] == ["Data", "Valuta", "Causale", "Importo", "Saldo"]
    assert dati["esempi"][0] == ["20/01/2026", "20/01/2026", "testo", "-5,00", "1.035,00"]
    uscita = json.dumps(dati)
    # The lines above the header (bank, account) and every text of the lines stay here.
    for privato in ("ROSSI", "GIULIA", "IT00X", "Gruppo Prova", "CANONE"):
        assert privato not in uscita
    assert ia.maschera("IT60X0542811101000000123456") == "testo"
    assert ia.maschera("12345678901234") == "testo"  # an account number, not an amount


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


def test_una_riga_del_file_non_e_un_intestazione(ragazza, ia_accesa, monkeypatch):
    """What looks like a movement, or names someone, is never sent as the headers."""
    monkeypatch.setattr(ia, "_chiedi", lambda *a: pytest.fail("asked"))
    movimento = b"20/01/2026;BONIFICO;DA QUALCUNO;40,00\n"
    titolare = b"Conto;Filiale;Esploratrice Giulia;Euro\n"
    for contenuto in (movimento * 3, b"Conto IT60X;n. 123456;Via Finta;x\n" + movimento):
        with pytest.raises(ValidationError, match="indica tu le colonne"):
            ia.proponi(contenuto)
    with pytest.raises(ValidationError, match="c'è un nome"):
        ia.proponi(titolare + movimento)


def test_proposta_di_claude(monkeypatch, banca, capogruppo, ia_accesa):
    import anthropic

    chiamate = []

    class _Finto:
        def __init__(self, **opzioni):
            chiamate.append(opzioni)
            self.beta = self
            self.messages = self

        def create(self, **richiesta):
            chiamate.append(richiesta)
            return _Risposta(
                json.dumps(
                    {
                        **{c: "" for c in ia.CAMPI_COLONNA},
                        "colonna_data": "Data",
                        "colonna_descrizione": "Causale",
                        "colonna_importo": "Importo",
                        "colonna_saldo": "Saldo",
                        "colonna_dettaglio": "Inventata",  # not a header: dropped
                        "formato_data": "%d/%m/%Y",
                        "separatore_decimali": ",",
                    }
                )
            )

    monkeypatch.setattr(anthropic, "Anthropic", _Finto)
    url = f"/api/v1/banca/{banca.pk}/formato/proposta"
    risposta = _client(capogruppo).post(url, {"file": SimpleUploadedFile("e.csv", CSV)})
    assert risposta.status_code == 200, risposta.content
    dati = risposta.json()
    assert dati["proposta"]["colonna_importo"] == "Importo"
    assert dati["proposta"]["colonna_dettaglio"] == ""
    assert dati["proposta"]["riga_intestazione"] == 3
    assert dati["letti"] == 2  # the preview with the proposal
    opzioni, richiesta = chiamate
    assert opzioni["api_key"] == "chiave-finta"
    assert richiesta["model"] == ia.MODELLO_CLAUDE
    assert richiesta["output_config"]["format"]["type"] == "json_schema"
    assert richiesta["fallbacks"] == "default"
    assert "ROSSI" not in richiesta["messages"][0]["content"]
    assert FormatoEstratto.objects.count() == 0  # to check, not saved


def test_proposta_compatibile_openai(monkeypatch, banca, capogruppo, ia_accesa):
    imp = Impostazioni.carica()
    imp.ia_servizio, imp.ia_modello = "openai", "modello-locale"
    imp.ia_indirizzo = "http://localhost:11434/v1"
    imp.save()
    inviato = {}

    class _Http:
        status_code = 200

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps({"colonna_data": "Data", "formato_data": "x"})
                        }
                    }
                ]
            }

    def post(url, json, headers, timeout):
        inviato.update(url=url, corpo=json, headers=headers)
        return _Http()

    monkeypatch.setattr(ia.requests, "post", post)
    url = f"/api/v1/banca/{banca.pk}/formato/proposta"
    dati = _client(capogruppo).post(url, {"file": SimpleUploadedFile("e.csv", CSV)}).json()
    assert inviato["url"] == "http://localhost:11434/v1/chat/completions"
    assert inviato["corpo"]["model"] == "modello-locale"
    assert inviato["headers"] == {"Authorization": "Bearer chiave-finta"}
    assert dati["proposta"]["colonna_data"] == "Data"
    assert dati["proposta"]["formato_data"] == "%d/%m/%Y"  # an unknown format is replaced
    assert dati["errore"]  # no amounts proposed: the treasurer completes it


def test_ia_spenta_o_senza_servizio(banca, capogruppo):
    url = f"/api/v1/banca/{banca.pk}/formato/proposta"
    file = SimpleUploadedFile("e.csv", CSV)
    assert _client(capogruppo).post(url, {"file": file}).status_code == 404
    funzioni.imposta(funzioni.IA_ESTRATTO, True)
    risposta = _client(capogruppo).post(url, {"file": SimpleUploadedFile("e.csv", CSV)})
    assert risposta.status_code == 400 and "non è impostato" in risposta.json()["detail"]


def test_impostazioni_dell_ia(capogruppo, capo):
    url = "/api/v1/impostazioni/ia"
    assert _client(capo).get(url).status_code == 403
    corpo = {"servizio": "anthropic", "chiave": "sk-segreta"}
    risposta = _client(capogruppo).put(url, corpo, content_type="application/json")
    assert risposta.status_code == 200, risposta.content
    assert risposta.json()["chiave_salvata"] and "sk-segreta" not in risposta.content.decode()
    assert segreti.decifra(Impostazioni.carica().ia_chiave) == "sk-segreta"
    # Another service without a key: the old key goes.
    altro = {"servizio": "openai", "modello": "m", "indirizzo": "https://esempio.invalid/v1"}
    risposta = _client(capogruppo).put(url, altro, content_type="application/json")
    assert not risposta.json()["chiave_salvata"]
    senza_modello = {"servizio": "openai"}
    assert (
        _client(capogruppo).put(url, senza_modello, content_type="application/json").status_code
        == 400
    )
    brutto = {**altro, "indirizzo": "ftp://x"}
    assert _client(capogruppo).put(url, brutto, content_type="application/json").status_code == 400
