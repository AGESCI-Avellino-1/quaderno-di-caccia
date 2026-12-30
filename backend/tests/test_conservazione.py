"""The retention table (DEC-584). The terms are proposed: here only the mechanism."""

import json
from datetime import date, timedelta
from io import StringIO
from pathlib import Path

import pytest
from auditlog.models import LogEntry
from axes.models import AccessAttempt
from django.apps import apps
from django.contrib.sessions.models import Session
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import Invito, LinkAttivazione, User
from apps.anagrafica.models import Appartenenza, Persona, RelazioneTutela
from apps.archivio import drive
from apps.archivio.models import Archiviazione
from apps.core import conservazione
from apps.core.models import RichiestaIdempotente
from apps.dispositivi.models import Dispositivo
from apps.eventi.models import Evento, Partecipazione
from apps.importazione.models import ImportazioneBuonaStrada
from apps.iscrizioni.models import AllegatoIscrizione, CodiceIscrizione, RichiestaIscrizione
from apps.permessi.models import AccessoDatoSensibile
from apps.quote.models import TipoQuota
from apps.sanitaria.models import ReperibilitaEvento
from tests.conftest import crea_persona

pytestmark = pytest.mark.django_db

REGOLE = {r.chiave: r for r in conservazione.REGOLE}


def _invecchia(oggetto, campo: str, giorni: int):
    """`auto_now` fields are written with an update."""
    quando = timezone.now() - timedelta(days=giorni)
    type(oggetto)._base_manager.filter(pk=oggetto.pk).update(**{campo: quando})
    return oggetto


def _togli(chiave: str) -> int:
    regola = REGOLE[chiave]
    scaduti = regola.scaduti(timezone.now())
    attesi = scaduti.count()
    tolti = regola.togli(scaduti)
    assert tolti == attesi
    assert regola.scaduti(timezone.now()).count() == 0
    return tolti


def _evento(giorni: int) -> Evento:
    fine = timezone.now() - timedelta(days=giorni)
    return Evento.objects.create(
        titolo="Uscita", tipo="USCITA", livello="UNITA", inizio=fine, fine=fine
    )


# --- The table is whole -------------------------------------------------------------------------


def test_ogni_dato_ha_un_termine_o_un_motivo():
    """A new model: say in `conservazione.REGOLE` how long it lasts and who removes it, or in
    `ESENTI` why it holds nothing about people."""
    tutti = {m._meta.label for m in apps.get_models()}
    nella_tabella = {m for r in conservazione.REGOLE for m in r.modelli}
    esenti = set(conservazione.ESENTI)
    assert tutti - nella_tabella - esenti == set()
    assert (nella_tabella | esenti) - tutti == set(), "non esistono più"
    assert nella_tabella & esenti == set()


def test_chi_e_legato_a_una_persona_non_e_esente():
    """Exempt by mistake: a model that belongs to a person cannot be."""
    from django.db import models

    for etichetta in conservazione.ESENTI:
        for f in apps.get_model(etichetta)._meta.concrete_fields:
            if f.is_relation and f.related_model is Persona:
                assert f.remote_field.on_delete is models.SET_NULL, f"{etichetta}.{f.name}"


def test_ogni_regola_e_spiegata():
    assert len(REGOLE) == len(conservazione.REGOLE)
    for r in conservazione.REGOLE:
        assert r.dato and r.quanto and r.chi and r.perche and r.modelli
        assert (r.scaduti is None) == (r.togli is None)
        # What the command would remove is still to be approved.
        assert (r.stato == conservazione.DA_APPROVARE) == (r.scaduti is not None)
    assert conservazione.tabella().count("\n") == len(REGOLE) + 1


def test_non_e_programmato():
    """Until the terms are approved."""
    cartella_deploy = Path(__file__).resolve().parents[2] / "deploy"
    for file in cartella_deploy.rglob("*"):
        if file.is_file():
            assert "applica_conservazione" not in file.read_text(errors="ignore"), file


# --- The command --------------------------------------------------------------------------------


def test_di_norma_conta_e_non_tocca_niente(ragazza):
    partecipazione = Partecipazione.objects.create(
        evento=_evento(400), persona=ragazza, motivo="Febbre"
    )
    solo = _invecchia(crea_persona("Rosa", "Dimenticata"), "aggiornato_il", 400)
    prima = {m: m._base_manager.count() for m in apps.get_models()}
    uscita = StringIO()
    call_command("applica_conservazione", stdout=uscita)
    assert {m: m._base_manager.count() for m in apps.get_models()} == prima
    partecipazione.refresh_from_db()
    solo.refresh_from_db()
    assert partecipazione.motivo == "Febbre" and solo.nome == "Rosa"
    testo = uscita.getvalue()
    assert "non è stato cancellato niente" in testo
    assert f"{1:>7}  {REGOLE['motivi_assenze'].dato}" in testo
    assert f"{1:>7}  {REGOLE['senza_legami'].dato}" in testo
    for nome in ("Rosa", "Dimenticata", "Giulia", "Febbre"):
        assert nome not in testo


def test_applica_toglie_solo_cio_che_e_scaduto(ragazza):
    vecchia = Partecipazione.objects.create(evento=_evento(400), persona=ragazza, motivo="Febbre")
    recente = Partecipazione.objects.create(evento=_evento(300), persona=ragazza, motivo="Gita")
    uscita = StringIO()
    call_command("applica_conservazione", "--applica", stdout=uscita)
    vecchia.refresh_from_db()
    recente.refresh_from_db()
    assert vecchia.motivo == "" and recente.motivo == "Gita"
    assert "Febbre" not in uscita.getvalue() and "Cancellati." in uscita.getvalue()
    ragazza.refresh_from_db()
    assert ragazza.nome == "Giulia"  # nobody of the group is touched


def test_la_tabella_si_legge():
    uscita = StringIO()
    call_command("applica_conservazione", "--tabella", stdout=uscita)
    assert "| Dato | Quanto |" in uscita.getvalue()


# --- Rule by rule -------------------------------------------------------------------------------


def _importazione(stato, giorni, nome) -> ImportazioneBuonaStrada:
    quando = timezone.now() - timedelta(days=giorni)
    importazione = ImportazioneBuonaStrada.objects.create(
        file=ContentFile(b"dati", name=nome),
        nome_file=nome,
        sha256=nome,
        stato=stato,
        riepilogo={"nuovi": ["Rossi Maria"]},
        applicata_il=quando if stato == "APPLICATA" else None,
    )
    return _invecchia(importazione, "creato_il", giorni)


def test_gli_export_di_buonastrada():
    """The last applied stays however old: the comparison with BuonaStrada reads it."""
    file = {
        nome: _importazione(stato, giorni, nome).file.name
        for stato, giorni, nome in (
            ("APPLICATA", 500, "superato.csv"),
            ("APPLICATA", 200, "ultimo.csv"),
            ("ANTEPRIMA", 8, "anteprima.csv"),
            ("ANNULLATA", 8, "annullata.csv"),
            ("ANTEPRIMA", 2, "di-oggi.csv"),
        )
    }
    assert all(default_storage.exists(f) for f in file.values())
    assert _togli("buonastrada_superati") == 1
    assert _togli("buonastrada_anteprime") == 2
    assert {nome for nome, f in file.items() if default_storage.exists(f)} == {
        "ultimo.csv",
        "di-oggi.csv",
    }
    superato = ImportazioneBuonaStrada.objects.get(nome_file="superato.csv")
    assert superato.riepilogo == {} and not superato.file and superato.applicata_il
    assert ImportazioneBuonaStrada.objects.get(nome_file="ultimo.csv").riepilogo


def test_un_solo_export_applicato_resta():
    _importazione("APPLICATA", 900, "unico.csv")
    assert _togli("buonastrada_superati") == 0


def test_risposte_offline_piu_della_finestra(settings, capo):
    def riga(chiave, giorni):
        return _invecchia(
            RichiestaIdempotente.objects.create(
                utente=capo.utente, chiave=chiave, metodo="POST", percorso="/x", stato_http=200
            ),
            "creato_il",
            giorni,
        )

    riga("a", 40)
    riga("b", 20)
    settings.QDC_OFFLINE_GIORNI = 30  # a longer window lengthens the term
    assert _togli("risposte_offline") == 0
    settings.QDC_OFFLINE_GIORNI = 14
    assert _togli("risposte_offline") == 1
    assert RichiestaIdempotente.objects.get().chiave == "b"


def test_registri(ragazza, capo):
    """Accounts keep their history longer than the rest."""
    for giorni in (3700, 3600):
        accesso = AccessoDatoSensibile.objects.create(
            persona=ragazza, utente=capo.utente, categoria="SANITARIE", azione="LETTURA"
        )
        _invecchia(accesso, "creato_il", giorni)
    assert _togli("registro_accessi") == 1

    tipo = TipoQuota.objects.create(nome="Censimento", anno=2026, importo=50)
    di_persona = LogEntry.objects.get_for_object(ragazza)
    di_quota = LogEntry.objects.get_for_object(tipo)
    LogEntry.objects.update(timestamp=timezone.now() - timedelta(days=1200))
    assert di_persona.exists() and di_quota.exists()
    _togli("storico_modifiche")
    assert not di_persona.all().exists() and di_quota.all().exists()
    assert _togli("storico_contabile") == 0
    LogEntry.objects.update(timestamp=timezone.now() - timedelta(days=4100))
    assert _togli("storico_contabile") >= 1


def test_accessi_e_dispositivi(capo):
    ora = timezone.now()
    for chiave, giorni in (("vecchia", -1), ("viva", 5)):
        Session.objects.create(
            session_key=chiave, session_data="x", expire_date=ora + timedelta(days=giorni)
        )
    assert _togli("sessioni") == 1
    tentativo = AccessAttempt.objects.create(username="a@example.invalid", failures_since_start=1)
    AccessAttempt.objects.filter(pk=tentativo.pk).update(attempt_time=ora - timedelta(days=200))
    assert _togli("tentativi_falliti") == 1
    Dispositivo.objects.create(
        utente=capo.utente, nome="Perso", revocato_il=ora - timedelta(days=400)
    )
    Dispositivo.objects.create(utente=capo.utente, nome="In uso")
    assert _togli("dispositivi_revocati") == 1
    assert Dispositivo.objects.get().nome == "In uso"


def test_inviti_e_link(ragazza, genitore):
    """The one with the parent's consent is the proof of it."""
    ora = timezone.now()
    vecchio = ora - timedelta(days=500)

    def invito(email, **campi):
        return Invito.objects.create(persona=ragazza, email=email, scadenza=vecchio, **campi)

    invito("mai-usato@example.invalid")
    invito("usato@example.invalid", usato_il=vecchio)
    invito(
        "consenso@example.invalid",
        usato_il=vecchio,
        consenso_genitore_da=genitore,
        consenso_genitore_il=vecchio,
    )
    Invito.objects.create(persona=ragazza, email="valido@example.invalid", scadenza=ora)
    assert _togli("inviti") == 2
    assert set(Invito.objects.values_list("email", flat=True)) == {
        "consenso@example.invalid",
        "valido@example.invalid",
    }
    LinkAttivazione.objects.create(persona=ragazza, impronta="a", scadenza=vecchio)
    LinkAttivazione.objects.create(persona=ragazza, impronta="b", scadenza=ora)
    assert _togli("link_personali") == 1
    assert "mai-usato" not in str(list(LogEntry.objects.values_list("changes", "object_repr")))


def _richiesta(unita, codice, stato, giorni=400, **campi) -> RichiestaIscrizione:
    return RichiestaIscrizione.objects.create(
        codice=codice,
        unita=unita,
        nome="Piera",
        cognome="Respinta",
        data_nascita=date(2014, 1, 1),
        codice_fiscale="RSPPRI14A41A509X",
        stato=stato,
        decisa_il=timezone.now() - timedelta(days=giorni) if stato != "IN_ATTESA" else None,
        **campi,
    )


def test_iscrizioni_rifiutate_con_i_file(reparto):
    codice = CodiceIscrizione.objects.create(
        unita=reparto, tipo="PERSONALE", scadenza=date.today() - timedelta(days=60)
    )
    rifiutata = _richiesta(reparto, codice, "RIFIUTATA")
    _richiesta(reparto, codice, "RIFIUTATA", giorni=30)
    allegato = AllegatoIscrizione.objects.create(
        richiesta=rifiutata,
        file=ContentFile(b"%PDF", name="modulo.pdf"),
        nome_file="Respinta.pdf",
        tipo_contenuto="application/pdf",
    )
    assert default_storage.exists(allegato.file.name)
    assert _togli("iscrizioni_rifiutate") == 1
    assert (
        not default_storage.exists(allegato.file.name) and RichiestaIscrizione.objects.count() == 1
    )
    assert not LogEntry.objects.get_for_model(AllegatoIscrizione).exists()


def test_i_dati_proposti_di_un_codice_scaduto(reparto):
    """Not while somebody waits for an answer."""

    def codice(giorni):
        return CodiceIscrizione.objects.create(
            unita=reparto,
            tipo="PERSONALE",
            scadenza=date.today() - timedelta(days=giorni),
            dati_proposti={"nome": "Piera"},
        )

    scaduto, in_attesa, recente = codice(60), codice(60), codice(10)
    _richiesta(reparto, in_attesa, "IN_ATTESA")
    assert _togli("dati_dei_codici") == 1
    for c in (scaduto, in_attesa, recente):
        c.refresh_from_db()
    assert not scaduto.dati_proposti and in_attesa.dati_proposti and recente.dati_proposti


def test_contatto_di_un_evento(ragazza):
    for giorni in (40, 10):
        ReperibilitaEvento.objects.create(
            persona=ragazza, evento=_evento(giorni), nome="Zia Carla", telefono="3331112223"
        )
    assert _togli("reperibilita") == 1


def test_archivi_sul_drive(monkeypatch):
    """The Drive refuses one: it waits, the others go. The name stays to recognise them."""
    tolti = []

    def cancella(file_id):
        if file_id == "rotto":
            raise drive.ErroreDrive("No.")
        tolti.append(file_id)

    monkeypatch.setattr(drive, "cancella", cancella)
    for file_id, giorni in (("vecchio", 3700), ("rotto", 3700), ("recente", 3000)):
        _invecchia(
            Archiviazione.objects.create(
                nome="Piera Uscita", file_drive=file_id, nome_file="a.zip", md5="x", dimensione=1
            ),
            "creato_il",
            giorni,
        )
    regola = REGOLE["archivi_drive"]
    assert regola.togli(regola.scaduti(timezone.now())) == 1
    assert tolti == ["vecchio"]
    assert Archiviazione.objects.filter(nome="Piera Uscita").count() == 3
    assert set(Archiviazione.objects.values_list("file_drive", flat=True)) == {
        "",
        "rotto",
        "recente",
    }


def test_persone_senza_legami(ragazza, genitore, capo, reparto):
    def sola(nome, giorni=400):
        return _invecchia(crea_persona(nome, "Sola"), "aggiornato_il", giorni)

    dimenticata, recente, tolta_da_poco, uscita, invitata = (
        sola("Rosa"),
        sola("Bice", 100),
        sola("Carla"),
        sola("Dina"),
        sola("Elsa"),
    )
    RelazioneTutela.objects.create(tutore=tolta_da_poco, minore=ragazza, tipo="ALTRO")
    RelazioneTutela.objects.get(tutore=tolta_da_poco).delete()
    Appartenenza.objects.create(
        persona=uscita,
        unita=reparto,
        ruolo="RAGAZZO",
        data_inizio=date(2010, 10, 1),
        data_fine=date(2011, 10, 1),
    )
    Invito.objects.create(
        persona=invitata, email="e@example.invalid", scadenza=timezone.now() + timedelta(days=5)
    )
    for p in Persona.objects.all():
        _invecchia(p, "aggiornato_il", 100 if p == recente else 400)
    assert _togli("senza_legami") == 1
    dimenticata.refresh_from_db()
    assert dimenticata.nome == "Persona"
    assert Persona.objects.filter(cognome__startswith="cancellata n. ").count() == 1


def test_account_senza_persona(capo):
    vecchio = timezone.now() - timedelta(days=400)

    def account(email, **campi):
        utente = User.objects.create_user(email=email, **campi)
        User.objects.filter(pk=utente.pk).update(date_joined=vecchio)

    account("orfano@example.invalid")
    account("tecnico@example.invalid", amministratore_tecnico=True)
    User.objects.create_user(email="nuovo@example.invalid")
    User.objects.filter(pk=capo.utente_id).update(date_joined=vecchio)
    assert _togli("account_senza_persona") == 1
    assert not User.objects.filter(email="orfano@example.invalid").exists()
    assert User.objects.filter(email="tecnico@example.invalid").exists()
    assert "orfano" not in json.dumps(list(LogEntry.objects.values_list("changes", flat=True)))


@pytest.mark.parametrize("chiave", [r.chiave for r in conservazione.REGOLE if r.scaduti])
def test_ogni_regola_gira_anche_a_vuoto(chiave, ragazza, genitore, capogruppo):
    """On the group of today nothing is past its term, and no query is wrong."""
    assert _togli(chiave) == 0
