"""The file of who has completed the census, for BuonaStrada, and the account's email in the
registry (DEC-548)."""

import importlib
import io
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.apps import apps as django_apps
from django.core.files.base import ContentFile
from django.test import Client
from django.utils import timezone
from openpyxl import load_workbook

from apps.accounts.models import Invito, User
from apps.accounts.senza_email import nuovo_indirizzo
from apps.accounts.servizi import email_nella_scheda
from apps.anagrafica import eccezioni
from apps.anagrafica.models import Appartenenza, CorrezioneAnagrafica, Persona
from apps.anagrafica.servizi import correggi_campo, inoltra_correzione
from apps.core.anno import AnnoAssociativo
from apps.importazione import confronto
from apps.importazione.buonastrada import leggi_ricerca_soci
from apps.importazione.models import ImportazioneBuonaStrada
from apps.importazione.servizi import applica
from apps.organizzazione.models import Incarico, RuoloIncarico, TipoUnita, Unita
from apps.permessi.models import AccessoDatoSensibile, Azione
from apps.quote.models import CategoriaQuota, Pagamento, Quota, TipoQuota
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona
from tests.export_sintetico import costruisci_csv, righe_standard

pytestmark = pytest.mark.django_db
URL = "/api/v1/censimento-buonastrada.xlsx"
CENSIMENTO = "/api/v1/censimento"


@pytest.fixture(autouse=True)
def _file(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _importa(righe=None) -> ImportazioneBuonaStrada:
    """An applied import with its file, everybody still to renew this year."""
    contenuto = costruisci_csv(
        [r | {"CODICE STATUS SOCIO": "S"} for r in (righe or righe_standard()[:4])]
    )
    applica(leggi_ricerca_soci(contenuto))
    return ImportazioneBuonaStrada.objects.create(
        file=ContentFile(contenuto, "export.csv"),
        nome_file="export.csv",
        sha256="x",
        stato="APPLICATA",
        applicata_il=timezone.now(),
        dati_aggiornati_al=date(2026, 11, 3),
    )


def _completa(persona):
    """Digital privacy done and the census fee with nothing left to pay."""
    persona.gestione_digitale = True
    persona.save()
    anno = AnnoAssociativo.corrente()
    tipo, _ = TipoQuota.objects.get_or_create(
        nome="Censimento",
        categoria=CategoriaQuota.CENSIMENTO,
        anno=anno.anno_fine,
        defaults={"importo": Decimal("0"), "scadenza": anno.inizio},
    )
    Quota.objects.create(
        tipo=tipo,
        persona=persona,
        periodo=anno.inizio,
        scadenza=anno.inizio,
        importo=Decimal("0"),
    )
    assert not Pagamento.objects.exists()


@pytest.fixture
def importati(db):
    _importa()
    return {p.nome: p for p in Persona.objects.all()}


@pytest.fixture
def cg(importati):
    """A capogruppo in the imported group."""
    persona = crea_capo("Bruno", "Gruppo", "cg@example.invalid")
    Incarico.objects.create(
        persona=persona,
        ruolo=RuoloIncarico.CAPOGRUPPO,
        gruppo=Unita.objects.first().gruppo,
        data_inizio=INIZIO_ANNO,
    )
    return persona


def _libro(chi):
    risposta = _client(chi).get(URL)
    assert risposta.status_code == 200, risposta.content
    return load_workbook(io.BytesIO(risposta.content))


def _soci(libro) -> dict[str, dict]:
    intestazione, *righe = libro["Soci"].iter_rows()
    nomi = [c.value for c in intestazione]
    righe = [dict(zip(nomi, r, strict=True)) for r in righe]
    return {r["Nome"].value: r for r in righe}


def _cambi(libro) -> list[tuple]:
    return list(libro["Dati cambiati"].iter_rows(min_row=2, values_only=True))


def test_solo_chi_ha_completato_e_senza_cambi_niente_in_evidenza(cg, importati):
    _completa(importati["Giulia"])
    # Changed, but not completed: out of both sheets.
    correggi_campo(importati["Luca"], "cellulare", "3339999999")
    libro = _libro(cg)
    assert set(_soci(libro)) == {"Giulia"}
    assert _cambi(libro) == []
    giulia = _soci(libro)["Giulia"]
    assert giulia["Inserito su BuonaStrada"].value == "no"
    assert giulia["Codice fiscale"].value == "RSSGLI13E50A509A"
    assert giulia["Data di nascita"].value == "10/05/2013"
    assert giulia["Consenso commerciale (2C)"].value == "no"
    assert {giulia[f"Genitore {n}: nome"].value for n in (1, 2)} == {"Mario", "Anna Maria"}
    assert all(c.fill.fill_type is None and c.comment is None for c in giulia.values())


def test_i_cambi_dall_ultima_importazione(cg, importati):
    giulia, mario = importati["Giulia"], importati["Mario"]
    _completa(giulia)
    prima = giulia.cellulare
    # Already forwarded: BuonaStrada has not brought it back yet.
    inoltra_correzione(correggi_campo(giulia, "cellulare", "3339999999"), cg.utente)
    # Changed without any correction.
    Persona.objects.filter(pk=mario.pk).update(email="nuova@example.invalid")
    libro = _libro(cg)
    riga = _soci(libro)["Giulia"]
    assert riga["Cellulare"].value == "3339999999"
    assert riga["Cellulare"].fill.fgColor.rgb.endswith("FFE08A")
    assert riga["Cellulare"].comment.text == f"Su BuonaStrada: {prima or 'vuoto'}"
    assert riga["Cognome"].fill.fill_type is None
    [n] = [n for n in (1, 2) if riga[f"Genitore {n}: nome"].value == "Mario"]
    assert riga[f"Genitore {n}: email"].comment.text.endswith("mario.rossi@example.invalid")
    assert riga["Dati cambiati"].value == "Cellulare; Email di Rossi Mario"
    assert [v[3:] for v in _cambi(libro)] == [
        ("socio/a", "Cellulare", prima or None, "3339999999"),
        ("Rossi Mario", "Email", "mario.rossi@example.invalid", "nuova@example.invalid"),
    ]
    # Once an import brings the new values they are no longer changes.
    righe = righe_standard()[:4]
    righe[0]["CELLULARE"] = "3339999999"
    for r in righe[:2]:
        r["RESP.GENITORIALE DATI"] = r["RESP.GENITORIALE DATI"].replace("mario.rossi@", "nuova@")
    _importa(righe)
    assert _cambi(_libro(cg)) == []


def test_genitore_aggiunto_corretto_o_tolto(cg, importati):
    giulia, mario = importati["Giulia"], importati["Mario"]
    _completa(giulia)
    Persona.objects.filter(pk=mario.pk).update(codice_fiscale="RSSMRA80A02A509L")
    giulia.tutori.filter(tutore__nome="Anna Maria").delete()
    nuovo = crea_persona("Ivo", "Tutore")
    giulia.tutori.create(tutore=nuovo, tipo="TUTORE")
    voci = [v[3:] for v in _cambi(_libro(cg))]
    # A corrected codice fiscale is a change of that parent, not another one.
    assert ("Rossi Mario", "Codice fiscale", "RSSMRA80A01A509K", "RSSMRA80A02A509L") in voci
    assert ("Tutore Ivo", "Responsabilità genitoriale", "non c'è", "aggiunto") in voci
    assert ("De Luca Anna Maria", "Responsabilità genitoriale", "c'è", "non c'è più") in voci
    assert len(voci) == 3


def test_unita_cambiata_nuovo_socio_ed_eccezione(cg, importati):
    giulia, paolo = importati["Giulia"], importati["Paolo"]
    clan = Unita.objects.get(tipo=TipoUnita.CLAN_FUOCO)
    reparto = giulia.appartenenze.get().unita
    for persona in (giulia, paolo):
        _completa(persona)
    ieri = date.today() - timedelta(days=1)
    giulia.appartenenze.update(data_fine=ieri)
    Appartenenza.objects.create(persona=giulia, unita=clan, ruolo="RAGAZZO", data_inizio=ieri)
    nuova = crea_persona("Nora", "Nuova", data_nascita=date(2015, 1, 1), codice_socio="9000000007")
    Appartenenza.objects.create(persona=nuova, unita=reparto, ruolo="RAGAZZO", data_inizio=ieri)
    _completa(nuova)
    libro = _libro(cg)
    assert ("socio/a", "Unità", str(reparto), str(clan)) in [v[3:] for v in _cambi(libro)]
    riga = _soci(libro)["Nora"]
    assert riga["Codice socio"].value == "9000000007 (provvisorio)"
    assert "nuovo/a" in riga["Dati cambiati"].value
    assert riga["Cognome"].fill.fgColor.rgb.endswith("FFE08A")
    # Registered there on purpose (DEC-549): the census unit, not a change.
    eccezioni.registra(giulia, reparto, "Passaggio anticipato", cg.utente)
    libro = _libro(cg)
    assert _soci(libro)["Giulia"]["Unità"].value == str(reparto)
    assert [v for v in _cambi(libro) if v[2] == "Rossi Giulia"] == []


def test_inserito_a_mano_o_dall_export(cg, importati):
    giulia, paolo = importati["Giulia"], importati["Paolo"]
    for persona in (giulia, paolo):
        _completa(persona)
    client = _client(cg)

    def salva(**valori):
        riga = {"persona_id": giulia.pk, "modo": "DIGITALE", **valori}
        risposta = client.put(CENSIMENTO, {"righe": [riga]}, "application/json")
        assert risposta.status_code == 200
        return next(r for r in risposta.json()["righe"] if r["persona_id"] == giulia.pk)

    assert salva(inserito_su_buonastrada=True)["inserito_su_buonastrada"]
    # A page not updated yet does not send it: the mark stays.
    assert salva()["inserito_su_buonastrada"]
    libro = _libro(cg)
    assert _soci(libro)["Giulia"]["Inserito su BuonaStrada"].value == "sì"
    # Always everybody, who is still to enter first.
    assert list(_soci(libro)) == ["Paolo", "Giulia"]
    assert not salva(inserito_su_buonastrada=False)["inserito_su_buonastrada"]
    # Registered this year by an export: by itself.
    Persona.objects.filter(pk=giulia.pk).update(censito_nel=AnnoAssociativo.corrente().anno_fine)
    riga = salva(inserito_su_buonastrada=False)
    assert riga["inserito_su_buonastrada"] and riga["inserito_da_export"]


def test_chi_lo_scarica_e_il_registro(
    capo, capogruppo, csq, ragazza, genitore, estraneo, coca, gruppo
):
    delegato = crea_capo("Dario", "Delegato", "delegato@example.invalid")
    Incarico.objects.create(
        persona=delegato,
        ruolo=RuoloIncarico.DELEGATO_CENSIMENTI,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert _client(chi).get(URL).status_code == 403
    assert Client().get(URL).status_code == 401
    assert not AccessoDatoSensibile.objects.exists()
    _completa(ragazza)
    for chi in (capogruppo, delegato):
        assert _client(chi).get(URL).status_code == 200
    accessi = AccessoDatoSensibile.objects.filter(
        utente=delegato.utente, azione=Azione.ESPORTAZIONE
    )
    assert {a.persona for a in accessi} == {ragazza, genitore}


def test_senza_importazione_o_senza_file(capogruppo, ragazza):
    _completa(ragazza)
    assert confronto.ultimo() is None
    libro = _libro(capogruppo)
    assert _cambi(libro) == [] and set(_soci(libro)) == {"Giulia"}
    assert "non c'è un'importazione" in str(list(libro["Informazioni"].values))
    ImportazioneBuonaStrada.objects.create(
        file="importazioni/sparito.csv", stato="APPLICATA", applicata_il=timezone.now()
    )
    assert confronto.ultimo() is None
    assert _client(capogruppo).get(URL).status_code == 200


def test_niente_scheda_medica_ne_importi(capogruppo, ragazza):
    from apps.sanitaria.models import InformazioniSanitarie

    _completa(ragazza)
    info = InformazioniSanitarie.objects.create(persona=ragazza)
    info.allergie.create(sostanza="Arachidi")
    testo = str([list(f.values) for f in _libro(capogruppo)]).lower()
    for vietato in ("arachidi", "medic", "sanitar", "€", "importo"):
        assert vietato not in testo


# --- The account's email in the registry ---------------------------------------------------


def _con_account(persona, email):
    persona.utente = User.objects.create_user(email=email, password="x")  # noqa: S106
    persona.save()


def test_l_email_dell_account_diventa_quella_della_persona(genitrice_senza_account):
    persona = genitrice_senza_account
    _con_account(persona, "Lucia.nuova@example.invalid")
    email_nella_scheda(persona, persona.utente)
    persona.refresh_from_db()
    assert persona.email == "Lucia.nuova@example.invalid"
    correzione = CorrezioneAnagrafica.objects.get()
    assert (correzione.valore_precedente, correzione.stato) == (
        "lucia@example.invalid",
        "IN_ATTESA",
    )
    # The same address in another case is no change.
    persona.utente.email = "LUCIA.NUOVA@example.invalid"
    email_nella_scheda(persona, persona.utente)
    assert CorrezioneAnagrafica.objects.count() == 1


def test_mai_l_indirizzo_interno_ne_quello_di_un_altro(genitrice_senza_account, ragazza):
    persona = genitrice_senza_account
    _con_account(persona, nuovo_indirizzo())
    email_nella_scheda(persona, None)
    persona.utente.email = ragazza.email
    email_nella_scheda(persona, None)
    persona.refresh_from_db()
    assert persona.email == "lucia@example.invalid"
    assert not CorrezioneAnagrafica.objects.exists()


def test_creando_l_account_dall_invito(capo, genitrice_senza_account):
    client = _client(capo)
    risposta = client.post(
        "/api/v1/inviti",
        {"persona_id": genitrice_senza_account.pk, "email": "altra@example.invalid"},
        "application/json",
    )
    nuovo = Client()
    nuovo.post(
        "/api/v1/inviti/accetta",
        {"token": Invito.objects.get(pk=risposta.json()["id"]).token},
        "application/json",
    )
    esito = nuovo.post(
        "/_allauth/browser/v1/auth/signup",
        {"email": "altra@example.invalid", "password": "una-Password-lunga-9"},
        "application/json",
    )
    assert esito.status_code == 200, esito.content
    genitrice_senza_account.refresh_from_db()
    assert genitrice_senza_account.utente.email == "altra@example.invalid"
    assert genitrice_senza_account.email == "altra@example.invalid"
    assert CorrezioneAnagrafica.objects.get().richiesta_da == genitrice_senza_account.utente


def test_gli_account_che_ci_sono_gia(genitrice_senza_account, ragazza, estraneo):
    """The migration: like the service, on who already has an account."""
    _con_account(genitrice_senza_account, "account@example.invalid")
    ragazza.utente.email = nuovo_indirizzo()
    ragazza.utente.save()
    migrazione = importlib.import_module("apps.anagrafica.migrations.0027_email_degli_account")
    migrazione.email_degli_account(django_apps, None)
    migrazione.email_degli_account(django_apps, None)  # nothing more the second time
    genitrice_senza_account.refresh_from_db()
    ragazza.refresh_from_db()
    estraneo.refresh_from_db()
    assert genitrice_senza_account.email == "account@example.invalid"
    assert ragazza.email == "giulia@example.invalid"
    assert estraneo.email == "estraneo@example.invalid"  # it was empty
    assert set(CorrezioneAnagrafica.objects.values_list("persona__nome", "valore_precedente")) == {
        ("Lucia", "lucia@example.invalid"),
        ("Ugo", ""),
    }
