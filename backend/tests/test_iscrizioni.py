"""Joining from the app with a registration code (DEC-120…DEC-127).

Codes reusable for a unit or personal; the parent registers a minor; the account waits
until the unit staff (capigruppo for the Co.Ca.) approves; the member gets a provisional
codice socio 9 + 9 digits; a capo not yet in BuonaStrada sees no sensitive data.
"""

from datetime import date, timedelta

import pytest
from django.contrib.sessions.backends.db import SessionStore
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.anagrafica import servizi as servizi_anagrafica
from apps.anagrafica.models import Appartenenza, Persona, RelazioneTutela, RuoloAppartenenza
from apps.anagrafica.servizi import (
    codice_fiscale_valido,
    e_codice_provvisorio,
    nuovo_codice_provvisorio,
)
from apps.core.models import FonteDato
from apps.iscrizioni import servizi
from apps.iscrizioni.models import CodiceIscrizione, StatoIscrizione, TipoCodice
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy
from tests.conftest import INIZIO_ANNO, crea_capo, nato_anni_fa

pytestmark = pytest.mark.django_db

CF_FIGLIO = "BNCMRA14A41A509Q"
CF_GENITORE = "BNCLGU80A01A509Z"
CF_CAPO = "VRDNNA90A41A509K"
DOMANI = date.today() + timedelta(days=1)
TRA_UN_MESE = date.today() + timedelta(days=30)


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi if isinstance(chi, User) else chi.utente)
    return client


def _post(client, url, dati=None):
    return client.post(url, dati or {}, content_type="application/json")


def _dati_figlio(**altri) -> dict:
    return {
        "nome": "Marta",
        "cognome": "Bianco",
        "data_nascita": nato_anni_fa(11).isoformat(),
        "codice_fiscale": CF_FIGLIO.lower(),
        "genitore_nome": "Luigi",
        "genitore_cognome": "Bianco",
        "genitore_codice_fiscale": CF_GENITORE,
        # Asked at once since DEC-264.
        "sesso": "F",
        "responsabilita": "UNICO_GENITORE",
        "genitore_cellulare": "3330000077",
        **altri,
    }


@pytest.fixture
def codice_reparto(reparto, capo):
    return CodiceIscrizione.objects.create(
        unita=reparto, tipo=TipoCodice.UNITA, scadenza=TRA_UN_MESE, creato_da=capo.utente
    )


@pytest.fixture
def genitore_nuovo(db) -> User:
    return User.objects.create_user(email="luigi.bianco@example.invalid", password="x")


@pytest.fixture
def richiesta(codice_reparto, genitore_nuovo):
    dati = servizi.DatiIscrizione(**{**_dati_figlio(), "data_nascita": nato_anni_fa(11)})
    return servizi.crea_richiesta(codice_reparto, dati, genitore_nuovo)


# --- Provisional codice socio ---------------------------------------------------------


def test_codice_provvisorio(db):
    primo, secondo = nuovo_codice_provvisorio(), nuovo_codice_provvisorio()
    assert (primo, secondo) == ("9000000001", "9000000002")
    assert e_codice_provvisorio(primo)
    assert not e_codice_provvisorio("9000001")  # a real BuonaStrada code
    assert not e_codice_provvisorio(None)


def test_formato_codice_fiscale():
    assert codice_fiscale_valido(CF_FIGLIO)
    assert not codice_fiscale_valido("RSSMRA")
    assert not codice_fiscale_valido(CF_FIGLIO.lower())


# --- Codes ----------------------------------------------------------------------------


def test_chi_crea_i_codici(reparto, coca, capo, capogruppo, ragazza, genitore, estraneo):
    staff = crea_capo("Elena", "Staff", "staff@example.invalid")
    Incarico.objects.create(
        persona=staff, ruolo=RuoloIncarico.STAFF, unita=reparto, data_inizio=INIZIO_ANNO
    )
    semplice = crea_capo("Carlo", "Semplice", "semplice@example.invalid")
    for chi in (capo, staff, capogruppo):
        assert policy.puo_creare_codici(chi.utente, reparto), chi
    for chi in (semplice, ragazza, genitore, estraneo):
        assert not policy.puo_creare_codici(chi.utente, reparto), chi
    assert policy.puo_creare_codici(capogruppo.utente, coca)
    assert not policy.puo_creare_codici(capo.utente, coca)  # capi: only capigruppo


def test_crea_codice_e_qr(reparto, capo, genitore):
    url = f"/api/v1/unita/{reparto.pk}/codici-iscrizione"
    creato = _post(_client(capo), url, {"tipo": "UNITA", "scadenza": TRA_UN_MESE.isoformat()})
    assert creato.status_code == 201
    codice = creato.json()
    assert len(codice["codice"]) == 8 and codice["link"].endswith(f"/iscrizione/{codice['codice']}")
    qr = _client(capo).get(f"/api/v1/codici-iscrizione/{codice['id']}/qr.svg")
    assert qr["Content-Type"] == "image/svg+xml" and b"<svg" in qr.content
    assert (
        _client(genitore).get(f"/api/v1/codici-iscrizione/{codice['id']}/qr.svg").status_code == 404
    )
    assert _client(genitore).get(url).json() == {"puo_creare": False, "codici": []}


def test_codici_non_validi(codice_reparto, reparto):
    client = Client()
    assert client.get(f"/api/v1/iscrizione/{codice_reparto.codice.lower()}").status_code == 200
    codice_reparto.attivo = False
    codice_reparto.save()
    assert client.get(f"/api/v1/iscrizione/{codice_reparto.codice}").status_code == 404
    personale = CodiceIscrizione.objects.create(
        unita=reparto, tipo=TipoCodice.PERSONALE, scadenza=TRA_UN_MESE, usi=1
    )
    assert not personale.valido  # already used
    scaduto = CodiceIscrizione.objects.create(
        unita=reparto, tipo=TipoCodice.UNITA, scadenza=date.today() - timedelta(days=1)
    )
    assert not scaduto.valido


# --- Asking -----------------------------------------------------------------------------


def test_senza_account_la_richiesta_aspetta_la_registrazione(codice_reparto, rf):
    client = Client()
    risposta = _post(client, f"/api/v1/iscrizione/{codice_reparto.codice}", _dati_figlio())
    assert risposta.json() == {"serve_account": True, "richiesta_id": None}

    # The sign-up (allauth) runs in the same session: the adapter turns it into a request.
    from apps.accounts.adapters import AccountAdapter

    richiesta_http = rf.post("/")
    richiesta_http.session = SessionStore(session_key=client.session.session_key)
    adapter = AccountAdapter()
    assert adapter.is_open_for_signup(richiesta_http)
    utente = User.objects.create_user(email="luigi.bianco@example.invalid")
    creata = servizi.richiesta_da_sessione(richiesta_http, utente)
    assert creata.codice_fiscale == CF_FIGLIO  # normalised
    assert creata.stato == StatoIscrizione.IN_ATTESA and creata.per_minore
    codice_reparto.refresh_from_db()
    assert codice_reparto.usi == 1


def test_con_account_il_genitore_iscrive_un_altro_figlio(codice_reparto, genitore):
    risposta = _post(
        _client(genitore), f"/api/v1/iscrizione/{codice_reparto.codice}", _dati_figlio()
    )
    assert risposta.json()["serve_account"] is False
    [mia] = _client(genitore).get("/api/v1/mie-iscrizioni").json()
    assert mia["stato"] == "IN_ATTESA" and mia["genitore"] == "Luigi Bianco"
    assert mia["email"] == ""  # never the parent's address


def test_dati_non_validi(codice_reparto, coca, capogruppo, ragazza):
    url = f"/api/v1/iscrizione/{codice_reparto.codice}"
    client = Client()
    assert _post(client, url, _dati_figlio(codice_fiscale="X")).status_code == 400
    assert _post(client, url, _dati_figlio(genitore_codice_fiscale="")).status_code == 400
    for nome in ("Vieni su esempio.it", "https://esempio", "a@esempio"):
        assert "solo il nome" in _post(client, url, _dati_figlio(nome=nome)).json()["detail"]
    gia = _dati_figlio(codice_fiscale="RSSGLI13E50A509A")
    ragazza.codice_fiscale = "RSSGLI13E50A509A"
    ragazza.save()
    assert "già" in _post(client, url, gia).json()["detail"]
    in_coca = CodiceIscrizione.objects.create(unita=coca, tipo="UNITA", scadenza=TRA_UN_MESE)
    minore = _post(client, f"/api/v1/iscrizione/{in_coca.codice}", _dati_figlio())
    assert minore.status_code == 400  # only adults in the Co.Ca.


# --- Approval ----------------------------------------------------------------------------


def test_lo_staff_approva_e_nasce_il_socio_provvisorio(
    richiesta, capo, reparto, django_capture_on_commit_callbacks
):
    url = f"/api/v1/iscrizioni/{richiesta.pk}/approva"
    assert _post(_client(capo), url).status_code == 400  # a deadline is needed
    with django_capture_on_commit_callbacks(execute=True):
        approvata = _post(_client(capo), url, {"scadenza_completamento": TRA_UN_MESE.isoformat()})
    assert approvata.status_code == 200
    assert approvata.json()["stato"] == "APPROVATA"

    figlia = Persona.objects.get(codice_fiscale=CF_FIGLIO)
    assert e_codice_provvisorio(figlia.codice_socio)
    appartenenza = Appartenenza.objects.attive().get(persona=figlia)
    assert (appartenenza.unita, appartenenza.ruolo, appartenenza.fonte) == (
        reparto,
        RuoloAppartenenza.RAGAZZO,
        FonteDato.APP,
    )
    genitore = Persona.objects.get(codice_fiscale=CF_GENITORE)
    assert genitore.utente == richiesta.utente and not genitore.codice_socio
    assert RelazioneTutela.objects.filter(tutore=genitore, minore=figlia).exists()
    assert policy.tutelati(richiesta.utente).filter(pk=figlia.pk).exists()
    [email] = mail.outbox
    assert email.to == ["luigi.bianco@example.invalid"] and "accolta" in email.subject


def test_rifiuto_con_motivo(richiesta, capo, django_capture_on_commit_callbacks):
    url = f"/api/v1/iscrizioni/{richiesta.pk}/rifiuta"
    assert _post(_client(capo), url, {"motivo": " "}).status_code == 400
    with django_capture_on_commit_callbacks(execute=True):
        rifiutata = _post(_client(capo), url, {"motivo": "Reparto al completo"})
    assert rifiutata.json()["stato"] == "RIFIUTATA"
    assert "Reparto al completo" in mail.outbox[0].body
    assert not Persona.objects.filter(codice_fiscale=CF_FIGLIO).exists()


def test_accogliere_e_tutto_o_niente(richiesta, capo, monkeypatch):
    prima = Persona.objects.count()

    def rotto(*args, **kwargs):
        raise RuntimeError("errore a metà")

    monkeypatch.setattr(servizi, "aggiorna_stato", rotto)
    with pytest.raises(RuntimeError):
        servizi.approva(richiesta, capo.utente, TRA_UN_MESE)
    richiesta.refresh_from_db()
    assert richiesta.stato == "IN_ATTESA" and Persona.objects.count() == prima
    assert mail.outbox == []


def test_una_decisione_sola(richiesta, capo, capogruppo):
    """Who opened the request before it was decided finds it decided."""
    copia = type(richiesta).objects.get(pk=richiesta.pk)
    servizi.approva(richiesta, capo.utente, TRA_UN_MESE)
    with pytest.raises(ValidationError, match="già stata decisa"):
        servizi.rifiuta(copia, capogruppo.utente, "Reparto al completo")
    copia.refresh_from_db()
    assert copia.stato == "APPROVATA" and not copia.motivo_rifiuto


def test_chi_approva(richiesta, capo, capogruppo, coca, genitore, estraneo):
    altro = crea_capo("Carlo", "Altro", "altro@example.invalid")
    url = f"/api/v1/iscrizioni/{richiesta.pk}/approva"
    for chi in (altro, genitore, estraneo):
        assert (
            _post(_client(chi), url, {"scadenza_completamento": DOMANI.isoformat()}).status_code
            == 404
        )
    assert [r["id"] for r in _client(capo).get("/api/v1/iscrizioni").json()] == [richiesta.pk]
    assert _client(altro).get("/api/v1/iscrizioni").json() == []
    assert _client(capogruppo).get("/api/v1/io").json()["iscrizioni_da_decidere"] == 1


# --- A capo not yet in BuonaStrada ------------------------------------------------------


@pytest.fixture
def capo_nuovo(coca, capogruppo):
    """A capo who joined the Co.Ca. from the app, approved by a capogruppo."""
    codice = CodiceIscrizione.objects.create(unita=coca, tipo="PERSONALE", scadenza=TRA_UN_MESE)
    utente = User.objects.create_user(email="anna.verdi@example.invalid", password="x")
    dati = servizi.DatiIscrizione(
        nome="Anna",
        cognome="Verdi",
        data_nascita=date(1990, 1, 1),
        codice_fiscale=CF_CAPO,
        sesso="F",
    )
    richiesta = servizi.crea_richiesta(codice, dati, utente)
    assert not policy.puo_approvare_iscrizione(
        crea_capo("Carlo", "Staff", "c@example.invalid").utente, coca
    )
    servizi.approva(richiesta, capogruppo.utente, TRA_UN_MESE)
    return Persona.objects.get(codice_fiscale=CF_CAPO)


def test_capo_in_attesa_senza_dati_delicati(capo_nuovo, ragazza, reparto, genitore):
    utente = capo_nuovo.utente
    assert policy.e_capo(utente) and policy.e_capo_in_attesa(utente)
    client = _client(utente)
    assert client.get(f"/api/v1/unita/{reparto.pk}").status_code == 200  # organisation: yes
    dettaglio = client.get(f"/api/v1/persone/{ragazza.pk}").json()
    assert dettaglio["nome"] == "Giulia" and dettaglio["cellulare"] is None
    assert client.get(f"/api/v1/persone/{ragazza.pk}/sanitarie").status_code == 404
    assert not policy.puo_scaricare_campo(utente)
    assert not policy.puo_vedere_deroghe_squadriglia(utente)
    assert not policy.puo_vedere_registro_accessi(utente)
    # Their own data: yes, flagged as provisional.
    proprio = client.get(f"/api/v1/persone/{capo_nuovo.pk}").json()
    assert proprio["codice_provvisorio"] is True
    assert client.get("/api/v1/io").json()["capo_in_attesa"] is True


def test_capo_in_attesa_anche_se_staff(capo_nuovo, ragazza, reparto):
    Incarico.objects.create(
        persona=capo_nuovo, ruolo=RuoloIncarico.STAFF, unita=reparto, data_inizio=INIZIO_ANNO
    )
    assert not policy.puo_modificare_sanitarie(capo_nuovo.utente, ragazza)
    assert policy.campi_correggibili(capo_nuovo.utente, ragazza) == set()
    assert not policy.puo_creare_codici(capo_nuovo.utente, reparto)


def test_con_il_codice_vero_vede_tutto(capo_nuovo, ragazza):
    capo_nuovo.codice_socio = "9000123"  # from BuonaStrada
    capo_nuovo.save()
    assert policy.e_capo_censito(capo_nuovo.utente)
    assert policy.puo_vedere_dati_sensibili(capo_nuovo.utente, ragazza)


def test_abilitato_come_censito_dal_capogruppo(
    capo_nuovo, capogruppo, capo, csq, ragazza, genitore, estraneo, gruppo
):
    # Joining complete outside the app, the code not yet in BuonaStrada (DEC-400).
    url = f"/api/v1/persone/{capo_nuovo.pk}/censito"
    for chi in (capo, csq, ragazza, genitore, estraneo, capo_nuovo):
        assert _post(_client(chi), url).status_code in (403, 404)
    assert (
        not _client(capo)
        .get(f"/api/v1/persone/{capo_nuovo.pk}")
        .json()["puo_abilitare_come_censito"]
    )
    assert not policy.puo_abilitare_come_censito(capogruppo.utente, capo)  # real code
    assert _post(_client(capogruppo), url).status_code == 204
    capo_nuovo.refresh_from_db()
    utente = User.objects.get(pk=capo_nuovo.utente_id)
    assert not policy.e_capo_in_attesa(utente) and policy.e_capo_censito(utente)
    assert policy.puo_vedere_dati_sensibili(utente, ragazza)
    assert _client(utente).get("/api/v1/io").json()["capo_in_attesa"] is False
    dettaglio = _client(capo).get(f"/api/v1/persone/{capo_nuovo.pk}").json()
    assert dettaglio["codice_provvisorio"] is True
    assert dettaglio["abilitato_come_censito_da"] == str(capogruppo)
    assert dettaglio["abilitato_come_censito_il"]

    # Taken back: waiting again.
    assert _client(capogruppo).delete(url).status_code == 204
    assert policy.e_capo_in_attesa(User.objects.get(pk=capo_nuovo.utente_id))
    assert _client(capo).delete(url).status_code == 403


def test_abilitato_anche_dall_assistente_di_gruppo_e_non_dopo_buonastrada(capo_nuovo, capo, gruppo):
    Incarico.objects.create(
        persona=capo, ruolo=RuoloIncarico.AE_GRUPPO, gruppo=gruppo, data_inizio=INIZIO_ANNO
    )
    url = f"/api/v1/persone/{capo_nuovo.pk}/censito"
    assert _post(_client(capo), url).status_code == 204
    capo_nuovo.codice_socio = "123987"  # BuonaStrada's code arrived
    capo_nuovo.save()
    assert _post(_client(capo), url).status_code == 403


def test_codice_socio_vero_scritto_dal_capogruppo(
    capo_nuovo, capogruppo, capo, csq, ragazza, genitore, estraneo
):
    """DEC-443: a capogruppo writes BuonaStrada's code before an export brings it; the
    capo is no longer waiting, and the code may be corrected until the import."""
    capo.codice_socio = "1234567"
    capo.save()
    url = f"/api/v1/persone/{capo_nuovo.pk}/codice-socio"
    for chi in (capo, csq, ragazza, genitore, estraneo, capo_nuovo):
        assert _put(_client(chi), url, {"codice": "123456"}).status_code in (403, 404)
    assert (
        not _client(capo)
        .get(f"/api/v1/persone/{capo_nuovo.pk}")
        .json()["puo_scrivere_codice_socio"]
    )
    assert not policy.puo_scrivere_codice_socio(capogruppo.utente, capo)  # real code
    gruppo = _client(capogruppo)
    assert gruppo.get(f"/api/v1/persone/{capo_nuovo.pk}").json()["puo_scrivere_codice_socio"]
    for sbagliato in ("12a456", "12345678901", "9000000123", capo.codice_socio):
        assert _put(gruppo, url, {"codice": sbagliato}).status_code == 400, sbagliato
    # A real code may start with 9 and be shorter than a provisional one.
    assert _put(gruppo, url, {"codice": " 9123456 "}).status_code == 204
    capo_nuovo.refresh_from_db()
    assert capo_nuovo.codice_socio == "9123456"
    utente = User.objects.get(pk=capo_nuovo.utente_id)
    assert not policy.e_capo_in_attesa(utente) and policy.e_capo_censito(utente)
    dettaglio = gruppo.get(f"/api/v1/persone/{capo_nuovo.pk}").json()
    assert dettaglio["codice_provvisorio"] is False
    assert dettaglio["codice_socio_a_mano_da"] == str(capogruppo)
    assert dettaglio["codice_socio_a_mano_il"]
    # Corrected until the import confirms it.
    assert _put(gruppo, url, {"codice": "9123457"}).status_code == 204
    capo_nuovo.refresh_from_db()
    assert capo_nuovo.codice_socio == "9123457"


def _importa_figlia(codice_socio: str, codice_fiscale: str = CF_FIGLIO, nome: str = "Marta"):
    from apps.importazione.buonastrada import leggi_ricerca_soci
    from apps.importazione.servizi import applica
    from tests.export_sintetico import costruisci_csv, riga

    export = [
        riga(
            **{
                "CODICE SOCIO": codice_socio,
                "NOME": nome,
                "COGNOME": "Bianco",
                "SESSO": "F",
                "DATA NASCITA": nato_anni_fa(12).strftime("%d/%m/%Y"),
                "CODICE FISCALE": codice_fiscale,
                "BRANCA": "Branca E/G",
                "TIPO UNITA": "REPARTO FEMMINILE",
                "CUN": "N",
            }
        )
    ]
    return applica(leggi_ricerca_soci(costruisci_csv(export)))


@pytest.mark.parametrize("da_buonastrada", ["9000078", "9000079"])
def test_l_importazione_conferma_o_corregge_il_codice_scritto(
    completata, capogruppo, da_buonastrada
):
    """DEC-443: the same code confirms it; another one wins, with a warning."""
    figlia = completata.persona
    servizi_anagrafica.scrivi_codice_socio(figlia, "9000078", capogruppo)
    riepilogo = _importa_figlia(da_buonastrada)
    figlia.refresh_from_db()
    completata.refresh_from_db()
    assert figlia.codice_socio == da_buonastrada
    assert figlia.codice_socio_a_mano_il is None and figlia.codice_socio_a_mano_da is None
    assert completata.stato == StatoIscrizione.RECEPITA
    avvisi = [a["messaggio"] for a in riepilogo.avvisi]
    if da_buonastrada == "9000078":
        assert not avvisi
    else:
        assert avvisi == [
            "Bianco Marta: il codice socio scritto a mano (9000078) è diverso da quello di "
            "BuonaStrada (9000079); vale quello di BuonaStrada."
        ]


def test_codice_scritto_che_in_buonastrada_e_di_un_altro(completata, capogruppo):
    """DEC-443: a mistyped code that is someone else's never makes the import take one
    person for the other: the code is freed and a provisional one comes back."""
    figlia = completata.persona
    servizi_anagrafica.scrivi_codice_socio(figlia, "9000080", capogruppo)
    riepilogo = _importa_figlia("9000080", codice_fiscale="RSSGLI14A41A509S", nome="Giulia")
    figlia.refresh_from_db()
    assert figlia.nome == "Marta" and figlia.codice_socio != "9000080"
    assert e_codice_provvisorio(figlia.codice_socio)
    assert figlia.codice_socio_a_mano_il is None
    assert Persona.objects.get(codice_socio="9000080").codice_fiscale == "RSSGLI14A41A509S"
    assert "in BuonaStrada è di un'altra persona" in riepilogo.avvisi[0]["messaggio"]


def test_un_adulto_con_account_si_iscrive_con_la_sua_email(coca, capogruppo, genitore):
    codice = CodiceIscrizione.objects.create(unita=coca, tipo="UNITA", scadenza=TRA_UN_MESE)
    dati = {
        "nome": "Mario",
        "cognome": "Genitore",
        "data_nascita": "1980-01-01",
        "codice_fiscale": "GNTMRA80A01A509X",
        "sesso": "M",
    }
    risposta = _post(_client(genitore), f"/api/v1/iscrizione/{codice.codice}", dati)
    assert risposta.json()["serve_account"] is False
    [mia] = _client(genitore).get("/api/v1/mie-iscrizioni").json()
    assert mia["email"] == "genitore@example.invalid"


# --- Completion, reminders, suspension (step 2) ----------------------------------------


@pytest.fixture(autouse=True)
def file_temporanei(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)


PDF = b"%PDF-1.4 modulo firmato"


def _carica(client, richiesta, contenuto=PDF, nome="consensi.pdf"):
    from django.core.files.uploadedfile import SimpleUploadedFile

    return client.post(
        f"/api/v1/iscrizioni/{richiesta.pk}/moduli", {"file": SimpleUploadedFile(nome, contenuto)}
    )


def _moduli_verificati(richiesta, famiglia, capo):
    assert _carica(_client(famiglia), richiesta).status_code == 200
    _privacy_verificata(richiesta, famiglia, capo)
    url = f"/api/v1/iscrizioni/{richiesta.pk}/verifica-moduli"
    return _post(_client(capo), url, {"consenso_iscrizione": True, "consenso_foto": False})


def _privacy_verificata(richiesta, famiglia, capo):
    """The privacy is AGESCI's form (DEC-447): uploaded by the family, checked by the capo."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.privacy.models import PrivacyFirmata

    persona = richiesta.persona
    url = f"/api/v1/persone/{persona.pk}/privacy/firmata"
    caricata = _client(famiglia).post(url, {"file": [SimpleUploadedFile("p.pdf", b"%PDF-1")]})
    assert caricata.status_code == 201, caricata.content
    firmata = PrivacyFirmata.objects.filter(persona=persona).first()
    valida = {"valida": True, "consenso_foto": False, "consenso_commerciale": False}
    verifica = _post(_client(capo), f"/api/v1/privacy/firmate/{firmata.pk}/verifica", valida)
    assert verifica.status_code == 200, verifica.content


@pytest.fixture
def approvata(richiesta, capo):
    servizi.approva(richiesta, capo.utente, TRA_UN_MESE)
    richiesta.refresh_from_db()
    mail.outbox.clear()
    return richiesta


DATI_COMPLETI = {
    "sesso": "F",
    "luogo_nascita": "Avellino",
    "indirizzo": "Via Roma",
    "civico": "1",
    "comune": "Avellino",
    "provincia": "av",
    "cap": "83100",
    "cellulare_genitore": "3471112222",
    "genitore_unico": True,
}


def _put(client, url, dati):
    return client.put(url, dati, content_type="application/json")


def test_la_famiglia_completa_i_dati(approvata, genitore_nuovo):
    client = _client(genitore_nuovo)
    url = f"/api/v1/iscrizioni/{approvata.pk}/completamento"
    stato = client.get(url).json()
    # Sex and the parent's mobile were given with the request (DEC-264).
    assert "Sesso" not in stato["richiesta"]["mancanti"]
    assert "Cellulare del genitore" not in stato["richiesta"]["mancanti"]
    assert "Indirizzo" in stato["richiesta"]["mancanti"]

    assert _put(client, url, {**DATI_COMPLETI, "cap": "831"}).status_code == 400
    completo = _put(client, url, DATI_COMPLETI).json()
    assert completo["provincia"] == "AV"
    assert completo["richiesta"]["mancanti"] == [
        "Moduli firmati da caricare",
        "Modulo privacy firmato da caricare",
    ]
    assert Persona.objects.get(codice_fiscale=CF_GENITORE).cellulare == "3471112222"


def test_chi_completa(approvata, capo, estraneo, genitore):
    url = f"/api/v1/iscrizioni/{approvata.pk}/completamento"
    assert _client(capo).get(url).status_code == 200  # who approves may help
    for chi in (estraneo, genitore):
        assert _client(chi).get(url).status_code == 404


def test_promemoria_e_sospensione(approvata, genitore_nuovo, capo):
    from django.core.management import call_command

    scadenza = approvata.scadenza_completamento
    call_command("promemoria_iscrizioni", oggi=scadenza - timedelta(days=8))
    assert mail.outbox == []
    call_command("promemoria_iscrizioni", oggi=scadenza - timedelta(days=7))
    [promemoria] = mail.outbox
    assert "completa" in promemoria.subject and promemoria.to == ["luigi.bianco@example.invalid"]
    call_command("promemoria_iscrizioni", oggi=scadenza - timedelta(days=3))
    assert len(mail.outbox) == 1  # once

    assert policy.persona_di(genitore_nuovo) is not None
    call_command("promemoria_iscrizioni", oggi=scadenza)
    approvata.refresh_from_db()
    assert approvata.stato == StatoIscrizione.SOSPESA
    assert "sospesa" in mail.outbox[-1].subject
    # Only that member is hidden from the family; the account works for the rest.
    assert policy.persona_di(genitore_nuovo) is not None
    client = _client(genitore_nuovo)
    figlia = approvata.persona
    assert client.get(f"/api/v1/persone/{figlia.pk}").status_code == 404
    assert _client(capo).get(f"/api/v1/persone/{figlia.pk}").json()["iscrizione_sospesa"]
    assert client.get("/api/v1/mie-iscrizioni").json()[0]["stato"] == "SOSPESA"

    # Completing late gives everything back.
    url = f"/api/v1/iscrizioni/{approvata.pk}/completamento"
    _put(client, url, DATI_COMPLETI)
    assert _moduli_verificati(approvata, genitore_nuovo, capo).json()["stato"] == "COMPLETATA"
    assert client.get(f"/api/v1/persone/{figlia.pk}").status_code == 200


def test_completa_non_sospende(approvata, genitore_nuovo, capo):
    from django.core.management import call_command

    servizi.completa(approvata, DATI_COMPLETI)
    _moduli_verificati(approvata, genitore_nuovo, capo)
    call_command("promemoria_iscrizioni", oggi=approvata.scadenza_completamento)
    approvata.refresh_from_db()
    assert approvata.stato == StatoIscrizione.COMPLETATA
    assert mail.outbox == []


def test_avviso_agli_approvatori(richiesta, capo, capogruppo):
    from django.core.management import call_command

    call_command("promemoria_iscrizioni")
    destinatari = sorted(m.to[0] for m in mail.outbox)
    assert destinatari == ["capo@example.invalid", "cg@example.invalid"]
    assert all("Marta" not in m.body for m in mail.outbox)  # no names by email
    call_command("promemoria_iscrizioni")
    assert len(mail.outbox) == 2  # once


# --- Signed forms (step 3) -------------------------------------------------------------


def test_modulistica_dei_capigruppo(capogruppo, capo, genitore):
    from django.core.files.uploadedfile import SimpleUploadedFile

    def carica(chi, contenuto=PDF):
        return _client(chi).post(
            "/api/v1/modulistica",
            {"titolo": "Consensi", "file": SimpleUploadedFile("c.pdf", contenuto)},
        )

    assert carica(capo).status_code == 403
    assert carica(capogruppo, b"non un pdf").status_code == 400
    modulo = carica(capogruppo).json()
    lista = _client(genitore).get("/api/v1/modulistica").json()
    assert lista["puo_gestire"] is False and [m["titolo"] for m in lista["moduli"]] == ["Consensi"]
    scaricato = _client(genitore).get(f"/api/v1/modulistica/{modulo['id']}/file")
    assert b"".join(scaricato.streaming_content).startswith(b"%PDF")
    _post(_client(capogruppo), f"/api/v1/modulistica/{modulo['id']}/attivo", {"attivo": False})
    assert _client(genitore).get("/api/v1/modulistica").json()["moduli"] == []


def test_scansioni_e_verifica(approvata, genitore_nuovo, capo, estraneo):
    from apps.permessi.models import AccessoDatoSensibile, Categoria

    famiglia = _client(genitore_nuovo)
    assert _carica(famiglia, approvata, b"MZ eseguibile", "virus.exe").status_code == 400
    caricato = _carica(famiglia, approvata, b"\x89PNG foto", "Marta Bianco.png").json()
    [allegato] = caricato["allegati"]
    assert allegato["nome_file"] == "Marta Bianco.png"
    salvato = approvata.allegati.get()
    assert "Marta" not in salvato.file.name  # stored under a random name

    url_file = f"/api/v1/moduli-firmati/{allegato['id']}/file"
    assert _client(estraneo).get(url_file).status_code == 404
    assert famiglia.get(url_file).status_code == 200
    assert not AccessoDatoSensibile.objects.filter(categoria=Categoria.MODULI).exists()
    assert _client(capo).get(url_file).status_code == 200
    assert AccessoDatoSensibile.objects.filter(
        categoria=Categoria.MODULI, utente=capo.utente
    ).exists()

    url = f"/api/v1/iscrizioni/{approvata.pk}/verifica-moduli"
    assert _post(famiglia, url, {"consenso_iscrizione": True}).status_code == 404  # not theirs
    verificata = _post(_client(capo), url, {"consenso_iscrizione": True, "consenso_riviste": True})
    assert "Verifica dei moduli da parte dei capi" not in verificata.json()["mancanti"]
    figlia = approvata.persona
    figlia.refresh_from_db()
    assert (figlia.consenso_iscrizione, figlia.consenso_foto, figlia.consenso_riviste) == (
        True,
        False,
        True,
    )
    # Verified forms stay; a new upload needs a new check.
    assert famiglia.delete(f"/api/v1/moduli-firmati/{allegato['id']}").status_code == 400
    _carica(famiglia, approvata)
    approvata.refresh_from_db()
    assert approvata.moduli_verificati_il is None


def test_dati_e_moduli_completano(approvata, genitore_nuovo, capo):
    _put(_client(genitore_nuovo), f"/api/v1/iscrizioni/{approvata.pk}/completamento", DATI_COMPLETI)
    risposta = _moduli_verificati(approvata, genitore_nuovo, capo).json()
    assert risposta["stato"] == "COMPLETATA" and risposta["mancanti"] == []


def test_fascicolo_e_cancellazione_includono_le_iscrizioni(approvata, genitore_nuovo, capogruppo):
    from apps.diritti.servizi import cancella, fascicolo
    from apps.iscrizioni.models import AllegatoIscrizione

    _carica(_client(genitore_nuovo), approvata)
    figlia = approvata.persona
    [voce] = fascicolo(figlia)["iscrizioni_dall_app"]
    assert voce["Moduli firmati"] == "consensi.pdf"
    percorso = approvata.allegati.get().file.path
    cancella(figlia)
    assert not AllegatoIscrizione.objects.exists()
    import os

    assert not os.path.exists(percorso)


# --- Into BuonaStrada (step 4) ----------------------------------------------------------


@pytest.fixture
def completata(approvata, genitore_nuovo, capo):
    servizi.completa(approvata, DATI_COMPLETI)
    _moduli_verificati(approvata, genitore_nuovo, capo)
    approvata.refresh_from_db()
    assert approvata.stato == StatoIscrizione.COMPLETATA
    return approvata


def test_elenco_ed_esportazioni_per_i_capigruppo(completata, capogruppo, capo):
    from io import BytesIO

    from openpyxl import load_workbook

    from apps.permessi.models import AccessoDatoSensibile, Azione, Categoria

    assert _client(capo).get("/api/v1/iscrizioni-buonastrada").status_code == 403
    assert _client(capo).get("/api/v1/iscrizioni-buonastrada.xlsx").status_code == 403
    client = _client(capogruppo)
    [voce] = client.get("/api/v1/iscrizioni-buonastrada").json()
    dati = dict(zip(voce["colonne"], voce["valori"], strict=True))
    assert dati["Codice fiscale"] == CF_FIGLIO and dati["Cellulare del genitore"] == "3471112222"
    assert dati["Consensi 2A/2B/2C/riviste"] == "sì/no/no/no"
    assert client.get("/api/v1/io").json()["iscrizioni_da_inserire"] == 1

    xlsx = client.get("/api/v1/iscrizioni-buonastrada.xlsx")
    foglio = load_workbook(BytesIO(xlsx.content)).active
    assert foglio["G2"].value == CF_FIGLIO and foglio["A1"].value == "Codice provvisorio"
    pdf = client.get("/api/v1/iscrizioni-buonastrada.pdf")
    assert pdf["Content-Type"] == "application/pdf" and pdf.content.startswith(b"%PDF")
    assert "attachment" in pdf["Content-Disposition"]
    assert client.get("/api/v1/iscrizioni-buonastrada.csv").status_code == 404
    assert (
        AccessoDatoSensibile.objects.filter(
            categoria=Categoria.ISCRIZIONI, azione=Azione.ESPORTAZIONE
        ).count()
        == 2
    )

    assert (
        _post(client, f"/api/v1/iscrizioni/{completata.pk}/inserita").json()["stato"] == "INSERITA"
    )
    assert _post(client, f"/api/v1/iscrizioni/{completata.pk}/inserita").status_code == 400


def test_pdf_con_caratteri_speciali(completata):
    from apps.iscrizioni.esportazione import pdf

    riga = servizi.riga_per_buonastrada(completata)
    riga[1] = "D'Amico <b>& Figli"
    assert pdf([riga]).startswith(b"%PDF")


def test_l_importazione_sostituisce_il_codice_provvisorio(completata, genitore_nuovo):
    from apps.importazione.buonastrada import leggi_ricerca_soci
    from apps.importazione.servizi import applica
    from tests.export_sintetico import costruisci_csv, riga

    figlia = completata.persona
    provvisorio = figlia.codice_socio
    # A go-ahead given meanwhile goes with the real code (DEC-400).
    figlia.abilitato_come_censito_il = timezone.now()
    figlia.save()
    export = [
        riga(
            **{
                "CODICE SOCIO": "9000077",
                "NOME": "Marta",
                "COGNOME": "Bianco",
                "SESSO": "F",
                "DATA NASCITA": figlia.data_nascita.strftime("%d/%m/%Y"),
                "CODICE FISCALE": CF_FIGLIO,
                "BRANCA": "Branca E/G",
                "TIPO UNITA": "REPARTO FEMMINILE",
                "CUN": "N",
            }
        )
    ]
    riepilogo = applica(leggi_ricerca_soci(costruisci_csv(export)))
    figlia.refresh_from_db()
    completata.refresh_from_db()
    assert figlia.codice_socio == "9000077"
    assert figlia.abilitato_come_censito_il is None
    assert completata.stato == StatoIscrizione.RECEPITA
    assert riepilogo.iscrizioni_recepite == [f"Bianco Marta: {provvisorio} → 9000077"]


def test_profilo_conta_i_moduli_da_verificare(approvata, genitore_nuovo, capo):
    assert _client(capo).get("/api/v1/io").json()["iscrizioni_da_verificare"] == 0
    _carica(_client(genitore_nuovo), approvata)
    _carica(_client(genitore_nuovo), approvata)  # two scans, one registration
    assert _client(capo).get("/api/v1/io").json()["iscrizioni_da_verificare"] == 1


# --- What BuonaStrada requires (DEC-124) ------------------------------------------------


def test_entrambi_i_genitori_servono_i_dati_dell_altro(approvata, genitore_nuovo):
    from apps.anagrafica.models import TipoTutela

    url = f"/api/v1/iscrizioni/{approvata.pk}/completamento"
    client = _client(genitore_nuovo)
    # Declared one parent at the request (DEC-264): the completion can still change it.
    senza_scelta = {k: v for k, v in DATI_COMPLETI.items() if k != "genitore_unico"}
    entrambi = {**senza_scelta, "genitore_unico": False}
    assert "Dati dell'altro genitore" in _put(client, url, entrambi).json()["richiesta"]["mancanti"]
    altro = {"nome": "Anna", "cognome": "Rossi", "codice_fiscale": "RSSNNA82A41A509B"}
    stato = _put(client, url, {**entrambi, "altro_genitore": altro}).json()
    assert {"Cellulare dell'altro genitore", "Email dell'altro genitore"} <= set(
        stato["richiesta"]["mancanti"]
    )
    completo = {**altro, "cellulare": "3480000001", "email": "anna.rossi@example.invalid"}
    stato = _put(client, url, {**entrambi, "altro_genitore": completo}).json()
    assert stato["altro_genitore"]["codice_fiscale"] == "RSSNNA82A41A509B"
    assert stato["richiesta"]["mancanti"] == [
        "Moduli firmati da caricare",
        "Modulo privacy firmato da caricare",
    ]
    figlia = approvata.persona
    assert sorted(figlia.tutori.values_list("tipo", flat=True)) == [TipoTutela.GENITORE] * 2

    sbagliato = {**completo, "codice_fiscale": CF_GENITORE}
    assert _put(client, url, {**entrambi, "altro_genitore": sbagliato}).status_code == 400


def test_genitore_singolo(approvata, genitore_nuovo):
    from apps.anagrafica.models import TipoTutela

    _put(_client(genitore_nuovo), f"/api/v1/iscrizioni/{approvata.pk}/completamento", DATI_COMPLETI)
    [tipo] = approvata.persona.tutori.values_list("tipo", flat=True)
    assert tipo == TipoTutela.UNICO_GENITORE


def test_email_del_ragazzo_non_quella_del_genitore(approvata, genitore_nuovo):
    url = f"/api/v1/iscrizioni/{approvata.pk}/completamento"
    dati = {**DATI_COMPLETI, "email": "LUIGI.bianco@example.invalid"}
    assert _put(_client(genitore_nuovo), url, dati).status_code == 400


def test_un_adulto_deve_dare_cellulare_ed_email(capo_nuovo, capogruppo):
    from apps.iscrizioni.models import RichiestaIscrizione

    richiesta = RichiestaIscrizione.objects.get(persona=capo_nuovo)
    capo_nuovo.email = ""
    capo_nuovo.save()
    assert {"Cellulare", "Email"} <= set(servizi.mancanti(richiesta))
    servizi.completa(
        richiesta, {**DATI_COMPLETI, "cellulare": "3401234567", "email": "a@example.invalid"}
    )
    assert "Cellulare" not in servizi.mancanti(richiesta)
    assert "Email" not in servizi.mancanti(richiesta)


def test_sospeso_solo_il_nuovo_figlio(codice_reparto, genitore, ragazza, capo):
    from django.core.management import call_command

    dati = servizi.DatiIscrizione(
        **{
            **_dati_figlio(genitore_codice_fiscale="GNTMRA80A01A509X"),
            "data_nascita": nato_anni_fa(11),
        }
    )
    genitore.codice_fiscale = "GNTMRA80A01A509X"
    genitore.save()
    richiesta = servizi.crea_richiesta(codice_reparto, dati, genitore.utente)
    servizi.approva(richiesta, capo.utente, DOMANI)
    call_command("promemoria_iscrizioni", oggi=DOMANI)
    richiesta.refresh_from_db()
    assert richiesta.stato == StatoIscrizione.SOSPESA

    client = _client(genitore)
    assert client.get(f"/api/v1/persone/{ragazza.pk}").status_code == 200  # the other child
    assert client.get(f"/api/v1/persone/{richiesta.persona_id}").status_code == 404


def test_un_adulto_sospeso_torna_in_attesa(capo_nuovo):
    from apps.iscrizioni.models import RichiestaIscrizione

    utente = capo_nuovo.utente
    RichiestaIscrizione.objects.filter(persona=capo_nuovo).update(stato=StatoIscrizione.SOSPESA)
    assert policy.persona_di(utente) is None
    assert not policy.e_capo(utente)


def test_contatti_propri_obbligatori_per_i_minori_in_clan(gruppo, capo, genitore_nuovo):
    from apps.organizzazione.models import Composizione, TipoUnita, Unita

    clan = Unita.objects.create(
        gruppo=gruppo, nome="Hirpinia", tipo=TipoUnita.CLAN_FUOCO, composizione=Composizione.MISTA
    )
    Incarico.objects.create(
        persona=capo, ruolo=RuoloIncarico.CAPO_UNITA, unita=clan, data_inizio=INIZIO_ANNO
    )
    codice = CodiceIscrizione.objects.create(unita=clan, tipo="UNITA", scadenza=TRA_UN_MESE)
    dati = servizi.DatiIscrizione(**{**_dati_figlio(), "data_nascita": nato_anni_fa(17)})
    richiesta = servizi.crea_richiesta(codice, dati, genitore_nuovo)
    servizi.approva(richiesta, capo.utente, TRA_UN_MESE)
    assert {"Cellulare", "Email"} <= set(servizi.mancanti(richiesta))


def test_contatti_propri_facoltativi_per_i_minori_in_reparto(approvata):
    assert not approvata.contatti_obbligatori
    assert "Cellulare" not in servizi.mancanti(approvata)


# --- Asked at once (DEC-264) ------------------------------------------------------------


def test_subito_sesso_e_responsabilita(codice_reparto, genitore_nuovo):
    url = f"/api/v1/iscrizione/{codice_reparto.codice}"
    client = _client(genitore_nuovo)
    for manca in ("sesso", "responsabilita", "genitore_cellulare"):
        dati = {k: v for k, v in _dati_figlio().items() if k != manca}
        assert _post(client, url, dati).status_code == 400, manca
    entrambi = _dati_figlio(responsabilita="GENITORI")
    assert "altro genitore" in _post(client, url, entrambi).json()["detail"]


def test_entrambi_i_genitori_dalla_richiesta(codice_reparto, genitore_nuovo, capo):
    from apps.anagrafica.models import TipoTutela

    dati = servizi.DatiIscrizione(
        **{
            **_dati_figlio(
                responsabilita="GENITORI",
                altro_nome="Anna",
                altro_cognome="Rossi",
                altro_codice_fiscale="RSSNNA82A41A509B",
                altro_cellulare="3480000001",
                altro_email="anna.rossi@example.invalid",
            ),
            "data_nascita": nato_anni_fa(11),
        }
    )
    richiesta = servizi.crea_richiesta(codice_reparto, dati, genitore_nuovo)
    figlia = servizi.approva(richiesta, capo.utente, TRA_UN_MESE)
    assert figlia.sesso == "F"
    tutori = {t.tutore.codice_fiscale: t for t in figlia.tutori.select_related("tutore")}
    assert tutori[CF_GENITORE].tutore.cellulare == "3330000077"
    assert tutori["RSSNNA82A41A509B"].tutore.email == "anna.rossi@example.invalid"
    assert {t.tipo for t in tutori.values()} == {TipoTutela.GENITORE}
    assert "Genitore singolo o entrambi i genitori" not in servizi.mancanti(richiesta)


def test_un_tutore(codice_reparto, genitore_nuovo, capo):
    from apps.anagrafica.models import TipoTutela

    dati = servizi.DatiIscrizione(
        **{**_dati_figlio(responsabilita="TUTORE"), "data_nascita": nato_anni_fa(11)}
    )
    richiesta = servizi.crea_richiesta(codice_reparto, dati, genitore_nuovo)
    figlia = servizi.approva(richiesta, capo.utente, TRA_UN_MESE)
    assert list(figlia.tutori.values_list("tipo", flat=True)) == [TipoTutela.TUTORE]


# --- A parent who becomes a capo (DEC-307) -------------------------------------------------


def test_il_capogruppo_porta_un_genitore_in_coca(
    capogruppo, capo, coca, genitore, ragazza, estraneo, csq
):
    url = f"/api/v1/persone/{genitore.pk}/coca"
    for chi in (capo, genitore, estraneo, csq, ragazza):
        assert _post(_client(chi), url).status_code == 403
    assert not policy.puo_portare_in_coca(capogruppo.utente, ragazza)  # not a parent
    dettaglio = _client(capogruppo).get(f"/api/v1/persone/{genitore.pk}").json()
    assert dettaglio["puo_portare_in_coca"] and not dettaglio["puo_annullare_coca"]

    assert _post(_client(capogruppo), url).status_code == 204
    genitore.refresh_from_db()
    assert e_codice_provvisorio(genitore.codice_socio)
    assert (
        Appartenenza.objects.attive()
        .filter(persona=genitore, unita=coca, ruolo=RuoloAppartenenza.CAPO, fonte=FonteDato.APP)
        .exists()
    )
    assert RelazioneTutela.objects.filter(tutore=genitore, minore=ragazza).exists()
    # A capo in attesa: no sensitive data of others.
    assert policy.e_capo_in_attesa(genitore.utente)
    assert not policy.puo_vedere_dati_sensibili(genitore.utente, capo)
    assert _post(_client(capogruppo), url).status_code == 403  # already in the Co.Ca.
    dettaglio = _client(capogruppo).get(f"/api/v1/persone/{genitore.pk}").json()
    assert dettaglio["puo_annullare_coca"] and not dettaglio["puo_portare_in_coca"]


def test_il_passaggio_si_annulla_finche_il_codice_e_provvisorio(
    capogruppo, capo, coca, reparto, genitore
):
    url = f"/api/v1/persone/{genitore.pk}/coca"
    _post(_client(capogruppo), url)
    Incarico.objects.create(
        persona=genitore, ruolo=RuoloIncarico.STAFF, unita=reparto, data_inizio=INIZIO_ANNO
    )
    assert _client(capo).delete(url).status_code == 403
    assert _client(capogruppo).delete(url).status_code == 204
    genitore.refresh_from_db()
    assert genitore.codice_socio is None
    assert not Appartenenza.objects.filter(persona=genitore, unita=coca).exists()
    assert not Incarico.objects.attivi().filter(persona=genitore).exists()
    assert _client(capogruppo).delete(url).status_code == 403  # nothing left to undo

    # Once BuonaStrada gives the real code, it stays.
    _post(_client(capogruppo), url)
    Persona.objects.filter(pk=genitore.pk).update(codice_socio="1234567")
    assert _client(capogruppo).delete(url).status_code == 403


# --- Someone the app already knows (DEC-573) -----------------------------------------------
# Writing a codice fiscale proves nothing: the card found gets no account, no data and no
# children from the registration. Who decides sees who it is; a capo links the parents.

CF_ALTRO = "RSSNNA82A41A509B"


def _nota(persona, codice_fiscale, **campi):
    for campo, valore in {"codice_fiscale": codice_fiscale, **campi}.items():
        setattr(persona, campo, valore)
    persona.save()
    return persona


def _richiesta(codice, utente, **altri):
    dati = {**_dati_figlio(**altri), "data_nascita": nato_anni_fa(11)}
    return servizi.crea_richiesta(codice, servizi.DatiIscrizione(**dati), utente)


def test_la_scheda_di_un_capo_senza_account_non_si_prende(
    codice_reparto, genitore_nuovo, capo, ragazza
):
    vittima = _nota(crea_capo("Greta", "Senzaccount"), CF_GENITORE, email="")
    richiesta = _richiesta(codice_reparto, genitore_nuovo)
    [vista] = _client(capo).get("/api/v1/iscrizioni").json()
    [trovata] = vista["trovate"]
    assert (trovata["ruolo"], trovata["cognome"]) == ("GENITORE", "Senzaccount")
    assert trovata["capo"] and trovata["dati_diversi"] and not trovata["collegabile"]
    # The family is not told.
    [mia] = _client(genitore_nuovo).get("/api/v1/mie-iscrizioni").json()
    assert mia["trovate"] == []

    servizi.approva(richiesta, capo.utente, TRA_UN_MESE)
    vittima.refresh_from_db()
    assert (vittima.utente_id, vittima.email, vittima.cellulare) == (None, "", "")
    assert policy.persona_di(genitore_nuovo) is None
    assert not policy.puo_vedere_sanitarie(genitore_nuovo, ragazza)
    assert not richiesta.persona.tutori.exists()
    assert "Conferma del genitore da parte dei capi" in servizi.mancanti(richiesta)


def test_il_capo_conferma_il_genitore(codice_reparto, genitore_nuovo, capo, estraneo):
    noto = _nota(estraneo, CF_GENITORE, cellulare="3331110000")
    richiesta = _richiesta(codice_reparto, genitore_nuovo)
    url = f"/api/v1/iscrizioni/{richiesta.pk}/collega-genitore"
    dati = {"ruolo": "GENITORE"}
    assert _post(_client(capo), url, dati).status_code == 400  # not accepted yet
    servizi.approva(richiesta, capo.utente, TRA_UN_MESE)
    for chi in (genitore_nuovo, estraneo):
        assert _post(_client(chi), url, dati).status_code == 404
    fatta = _post(_client(capo), url, dati)
    assert fatta.status_code == 200 and fatta.json()["trovate"][0]["collegata"]
    assert [t.tutore for t in richiesta.persona.tutori.all()] == [noto]
    assert _post(_client(capo), url, dati).status_code == 400  # once
    # What the family reads and writes never is of that card.
    completa = f"/api/v1/iscrizioni/{richiesta.pk}/completamento"
    client = _client(genitore_nuovo)
    assert client.get(completa).json()["cellulare_genitore"] == "3330000077"
    assert _put(client, completa, DATI_COMPLETI).status_code == 200
    noto.refresh_from_db()
    assert noto.cellulare == "3331110000"


def test_un_socio_di_un_altra_unita_non_cambia_famiglia(
    codice_reparto, genitore_nuovo, capo, ragazza, genitore, gruppo
):
    from apps.organizzazione.models import Composizione, TipoUnita, Unita

    clan = Unita.objects.create(
        gruppo=gruppo, nome="Clan", tipo=TipoUnita.CLAN_FUOCO, composizione=Composizione.MISTA
    )
    Incarico.objects.create(
        persona=capo, ruolo=RuoloIncarico.CAPO_UNITA, unita=clan, data_inizio=INIZIO_ANNO
    )
    codice = CodiceIscrizione.objects.create(unita=clan, tipo="UNITA", scadenza=TRA_UN_MESE)
    _nota(ragazza, CF_FIGLIO, indirizzo="Via Riservata")
    richiesta = _richiesta(codice, genitore_nuovo)
    [vista] = _client(capo).get("/api/v1/iscrizioni").json()
    assert vista["trovate"][0]["genitori"] == ["Mario Genitore"]
    servizi.approva(richiesta, capo.utente, TRA_UN_MESE)
    assert [t.tutore for t in ragazza.tutori.all()] == [genitore]
    assert not policy.tutelati(genitore_nuovo).exists()
    client, url = _client(genitore_nuovo), f"/api/v1/iscrizioni/{richiesta.pk}/completamento"
    letto = client.get(url)
    assert "3330000000" not in letto.content.decode() and "Riservata" not in letto.content.decode()
    assert letto.json()["richiesta"]["dati_dai_capi"]
    assert letto.json()["richiesta"]["persona_id"] is None
    altro = {"nome": "Anna", "cognome": "Rossi", "codice_fiscale": CF_ALTRO}
    cambiati = {**DATI_COMPLETI, "genitore_unico": False, "altro_genitore": altro}
    assert _put(client, url, cambiati).status_code == 400
    ragazza.refresh_from_db()
    assert (ragazza.indirizzo, ragazza.cellulare) == ("Via Riservata", "3330000000")
    assert ragazza.tutori.count() == 1


def test_l_altro_genitore_gia_noto_non_si_legge(approvata, genitore_nuovo, capo, estraneo):
    noto = _nota(estraneo, CF_ALTRO, cellulare="3339999999", email="")
    url, client = f"/api/v1/iscrizioni/{approvata.pk}/completamento", _client(genitore_nuovo)
    altro = {
        "nome": "Anna",
        "cognome": "Rossi",
        "codice_fiscale": CF_ALTRO,
        "cellulare": "3480000001",
        "email": "scelta@example.invalid",
    }
    dati = {**DATI_COMPLETI, "genitore_unico": False, "altro_genitore": altro}
    letto = _put(client, url, dati).json()
    assert letto["altro_genitore"] == altro  # only what was written
    assert "Conferma dell'altro genitore da parte dei capi" in letto["richiesta"]["mancanti"]
    noto.refresh_from_db()
    assert (noto.email, noto.cellulare) == ("", "3339999999")
    assert not policy.tutelati(noto.utente).exists()
    collega = f"/api/v1/iscrizioni/{approvata.pk}/collega-genitore"
    assert _post(_client(capo), collega, {"ruolo": "ALTRO"}).status_code == 200
    # Confirmed by a capo: the family changing its mind does not take it away.
    nuovo = {**altro, "nome": "Sara", "cognome": "Verdi", "codice_fiscale": "VRDSRA82A41A509J"}
    assert _put(client, url, {**dati, "altro_genitore": nuovo}).status_code == 200
    assert approvata.persona.tutori.filter(tutore=noto).exists()


def test_chi_ha_chiesto_legge_solo_finche_e_da_completare(approvata, genitore_nuovo, capo):
    url = f"/api/v1/iscrizioni/{approvata.pk}/completamento"
    assert _client(genitore_nuovo).get(url).status_code == 200
    approvata.stato = StatoIscrizione.COMPLETATA
    approvata.save()
    assert _client(genitore_nuovo).get(url).status_code == 404
    assert _client(genitore_nuovo).get(url.replace("completamento", "moduli")).status_code == 404
    assert _client(capo).get(url).status_code == 200


# --- Roles that no longer count, or not yet (DEC-574) --------------------------------------


def test_gli_incarichi_di_chi_non_e_piu_capo_non_contano(capo, capogruppo, ragazza, reparto):
    assert policy.e_capogruppo(capogruppo.utente) and policy.e_staff(capo.utente, reparto)
    Appartenenza.objects.filter(persona__in=[capo, capogruppo]).update(data_fine=date.today())
    assert not policy.e_capogruppo(capogruppo.utente)
    assert not policy.e_staff(capo.utente, reparto)
    assert not policy.puo_vedere_sanitarie(capo.utente, ragazza)
    assert _client(capogruppo).get(f"/api/v1/persone/{ragazza.pk}/fascicolo").status_code != 200


def test_gli_incarichi_di_un_capo_in_attesa_non_aprono_nulla(capogruppo, reparto, ragazza):
    capogruppo.codice_socio = nuovo_codice_provvisorio()
    capogruppo.save()
    Incarico.objects.create(
        persona=capogruppo, ruolo=RuoloIncarico.CAPO_UNITA, unita=reparto, data_inizio=INIZIO_ANNO
    )
    utente = capogruppo.utente
    assert policy.e_capo(utente) and not policy.e_capogruppo(utente)
    assert not policy.e_staff(utente, reparto)
    assert _client(capogruppo).get(f"/api/v1/persone/{ragazza.pk}/fascicolo").status_code != 200
    capogruppo.abilitato_come_censito_il = timezone.now()  # let in by another capogruppo
    capogruppo.save()
    assert policy.e_capogruppo(utente) and policy.e_staff(utente, reparto)


def test_il_csq_con_codice_provvisorio_guida_la_squadriglia(ragazza, squadriglia):
    ragazza.codice_socio = nuovo_codice_provvisorio()
    ragazza.save()
    Incarico.objects.create(
        persona=ragazza, ruolo=RuoloIncarico.CSQ, squadriglia=squadriglia, data_inizio=INIZIO_ANNO
    )
    assert list(policy.squadriglie_guidate(ragazza.utente)) == [squadriglia]
    Appartenenza.objects.filter(persona=ragazza).update(data_fine=date.today())
    assert not policy.squadriglie_guidate(ragazza.utente).exists()
