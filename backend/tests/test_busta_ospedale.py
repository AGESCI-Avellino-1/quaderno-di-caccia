"""The envelope for the hospital (DEC-595) and the fingerprint of the permissions (DEC-594)."""

from datetime import date, datetime, time, timedelta
from unittest import mock

import pytest
from django.core.files.base import ContentFile
from django.test import Client
from django.utils import timezone

from apps.archivio import drive
from apps.eventi.models import Evento
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy
from apps.permessi.impronta import impronta_permessi
from apps.permessi.models import AccessoDatoSensibile, Azione
from apps.sanitaria import busta
from apps.sanitaria.allegati import nome_sul_drive
from apps.sanitaria.models import AllegatoSanitario, InformazioniSanitarie, ReperibilitaEvento
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db

PDF = b"%PDF-1.4 tessera"


@pytest.fixture
def con_drive(settings):
    settings.QDC_DRIVE_CREDENZIALI = "/credenziali.json"
    settings.QDC_DRIVE_CARTELLA = "cartella"


@pytest.fixture
def altro_capo(coca):
    return crea_capo("Dina", "Altra", "altra@example.invalid")


def _client(chi, dispositivo=True) -> Client:
    client = Client()
    client.force_login(chi.utente)
    if dispositivo:
        client.post("/api/v1/dispositivi", {"nome": "Prova"}, content_type="application/json")
    return client


def _giorno(giorni: int, ora: int) -> datetime:
    return datetime.combine(
        timezone.localdate() + timedelta(days=giorni), time(ora), timezone.get_current_timezone()
    )


@pytest.fixture
def uscita(reparto, ragazza):
    def crea(dal=1, al=2, **campi) -> Evento:
        evento = Evento.objects.create(
            titolo="Uscita di primavera",
            tipo=campi.pop("tipo", "USCITA"),
            livello="UNITA",
            inizio=_giorno(dal, 9),
            fine=_giorno(al, 18),
            **campi,
        )
        evento.unita.add(reparto)
        evento.partecipazioni.create(persona=ragazza, stato="INVITATO")
        return evento

    return crea


def _url(evento, coda="") -> str:
    return f"/api/v1/eventi/{evento.pk}/busta{coda}"


def _allegato(persona, tipo="TESSERA", salvato_su="", **campi) -> AllegatoSanitario:
    allegato = AllegatoSanitario.objects.create(
        persona=persona,
        tipo=tipo,
        tipo_contenuto="application/pdf",
        nome_file="t.pdf",
        salvato_su=salvato_su,
        verificato_il=timezone.now() if salvato_su else None,
        **campi,
    )
    if not salvato_su:
        allegato.file.save("t.pdf", ContentFile(PDF))
    return allegato


def test_schede_complete_e_registro(uscita, ragazza, genitore, capo):
    InformazioniSanitarie.objects.create(
        persona=ragazza, tessera_sanitaria="80380000000000000000", medico_curante="Dott. Prova"
    )
    evento = uscita()
    ReperibilitaEvento.objects.create(
        evento=evento, persona=ragazza, nome="Zia Pina", telefono="333111"
    )
    collega = crea_capo("Carlo", "Collega")
    evento.partecipazioni.create(persona=collega, stato="INVITATO")
    evento.conferme_capi.create(persona=collega)
    risposta = _client(capo).get(_url(evento))
    assert risposta.status_code == 200, risposta.content
    dati = risposta.json()
    schede = {p["id"]: p for p in dati["persone"]}
    scheda = schede[ragazza.pk]
    assert scheda["sanitarie"]["tessera_sanitaria"] == "80380000000000000000"
    assert scheda["sanitarie"]["medico_curante"] == "Dott. Prova"
    assert scheda["reperibilita_evento"] == {"nome": "Zia Pina", "telefono": "333111"}
    assert "Mario" in str(scheda["sanitarie"])  # the parents with their phones
    # The capi's forms too, never their documents.
    assert schede[collega.pk]["capo"]
    assert {s["persona_id"] for s in dati["scansioni"]}.isdisjoint({collega.pk})
    # Deleted the first moment of the day after the end.
    scade = datetime.fromisoformat(dati["scade_il"])
    assert timezone.localtime(scade).date() == timezone.localdate(evento.fine) + timedelta(days=1)
    for persona in (ragazza, collega):
        righe = AccessoDatoSensibile.objects.filter(
            persona=persona, azione=Azione.SCARICO_OFFLINE, utente=capo.utente
        )
        assert righe.count() == 1


def test_i_capi_non_confermati_sono_elencati(uscita, ragazza, capo):
    evento = uscita()
    for nome, confermato in (("Carlo", True), ("Dina", False)):
        collega = crea_capo(nome, "Collega")
        evento.partecipazioni.create(persona=collega, stato="INVITATO")
        if confermato:
            evento.conferme_capi.create(persona=collega)
    dati = _client(capo).get(_url(evento)).json()
    assert {p["nome"] for p in dati["persone"]} == {ragazza.nome, "Carlo"}
    # The capo unità, of the staff, has not confirmed either.
    mancano = {c["nome"]: c["motivo"] for c in dati["capi_senza_scheda"]}
    assert set(mancano) == {"Dina", capo.nome}
    assert "confermato" in mancano["Dina"]


@pytest.mark.parametrize(
    ("dal", "al", "atteso"), [(4, 5, 403), (3, 4, 200), (-1, 0, 200), (-2, -1, 403)]
)
def test_in_quali_giorni(dal, al, atteso, uscita, capo):
    evento = uscita(dal, al)
    client = _client(capo)
    assert client.get(_url(evento)).status_code == atteso
    dettaglio = client.get(f"/api/v1/eventi/{evento.pk}").json()["busta"]
    assert dettaglio["aperta"] is (atteso == 200)
    assert dettaglio["dal"] == (timezone.localdate() + timedelta(days=dal - 3)).isoformat()


def test_chi_la_scarica(uscita, capo, altro_capo, capogruppo, csq, ragazza, genitore, estraneo):
    evento = uscita()
    for chi in (capo, capogruppo):
        assert _client(chi).get(_url(evento)).status_code == 200
    for chi in (altro_capo, csq, ragazza, genitore, estraneo):
        client = _client(chi)
        assert client.get(_url(evento)).status_code in (403, 404), chi
        assert client.get(_url(evento, "/stato")).json() == {"valida": False, "scade_il": None}
        dettaglio = client.get(f"/api/v1/eventi/{evento.pk}")
        assert dettaglio.status_code == 404 or dettaglio.json()["busta"] is None
    # A capo not yet in BuonaStrada, one who left.
    capo.codice_socio = "9000000031"
    capo.save()
    assert _client(capo).get(_url(evento)).status_code == 403


def test_mai_per_una_riunione_o_un_evento_annullato(uscita, capogruppo):
    client = _client(capogruppo)
    assert client.get(_url(uscita(tipo="RIUNIONE"))).status_code == 403
    assert client.get(_url(uscita(annullato_il=timezone.now()))).status_code == 403


def test_solo_su_un_dispositivo_protetto_e_mai_al_posto_di_un_altro(uscita, capo, capogruppo):
    evento = uscita()
    assert _client(capo, dispositivo=False).get(_url(evento)).status_code == 403
    client = _client(capogruppo)
    avvio = client.post(
        "/api/v1/impersonazione",
        {"persona_id": capo.pk, "motivo": "Prova della busta per l'ospedale"},
        content_type="application/json",
    )
    assert avvio.status_code in (200, 201), avvio.content
    for coda in ("", "/stato", "/scansioni/1"):
        assert client.get(_url(evento, coda)).status_code == 403
    assert not AccessoDatoSensibile.objects.filter(azione=Azione.SCARICO_OFFLINE).exists()


def test_stato_quando_l_incarico_finisce(uscita, capo):
    evento = uscita()
    client = _client(capo)
    stato = client.get(_url(evento, "/stato")).json()
    assert stato["valida"] and stato["scade_il"]
    Incarico.objects.filter(persona=capo).update(data_fine=date.today())
    assert client.get(_url(evento, "/stato")).json() == {"valida": False, "scade_il": None}
    assert client.get(_url(evento)).status_code == 403
    assert not client.get("/api/v1/eventi/999999/busta/stato").json()["valida"]


def test_scansione_ancora_sul_server(uscita, ragazza, capo, estraneo):
    allegato = _allegato(ragazza)
    _allegato(ragazza, tipo="DOC_GENITORE")
    evento = uscita()
    client = _client(capo)
    voci = {s["tipo"]: s for s in client.get(_url(evento)).json()["scansioni"]}
    assert set(voci) == {"TESSERA", "DOCUMENTO"}
    assert voci["TESSERA"]["id"] == allegato.pk and voci["TESSERA"]["motivo"] == ""
    assert voci["DOCUMENTO"]["id"] is None and voci["DOCUMENTO"]["motivo"]
    risposta = client.get(_url(evento, f"/scansioni/{allegato.pk}"))
    assert risposta.status_code == 200 and risposta.content == PDF
    assert risposta["Cache-Control"] == "no-store"
    assert "Giulia" not in risposta["Content-Disposition"]
    # Still one row for the whole download.
    assert AccessoDatoSensibile.objects.filter(persona=ragazza).count() == 1
    # A scan asked on its own is recorded as well.
    AccessoDatoSensibile.objects.all().delete()
    assert client.get(_url(evento, f"/scansioni/{allegato.pk}")).status_code == 200
    assert AccessoDatoSensibile.objects.filter(persona=ragazza).count() == 1


def test_solo_i_documenti_dei_partecipanti(uscita, csq, ragazza, capo):
    evento = uscita()
    evento.partecipazioni.filter(persona=csq).delete()
    del_genitore = _allegato(ragazza, tipo="DOC_GENITORE")
    di_un_altro = _allegato(crea_persona("Tea", "Altrove", data_nascita=nato_anni_fa(12)))
    client = _client(capo)
    for allegato in (del_genitore, di_un_altro):
        assert client.get(_url(evento, f"/scansioni/{allegato.pk}")).status_code == 404


def test_dal_drive_con_l_id(uscita, ragazza, capo, con_drive):
    allegato = _allegato(ragazza, salvato_su="DRIVE", id_drive="abc")
    evento = uscita()
    with (
        mock.patch.object(drive, "leggi", return_value=iter([PDF[:5], PDF[5:]])) as leggi,
        mock.patch.object(drive, "trova") as trova,
    ):
        risposta = _client(capo).get(_url(evento, f"/scansioni/{allegato.pk}"))
    assert risposta.content == PDF
    leggi.assert_called_once_with("abc")
    trova.assert_not_called()
    allegato.refresh_from_db()
    assert not allegato.file  # no other copy on the server


def test_dal_drive_per_nome(uscita, ragazza, capo, con_drive):
    """Saved before the app kept the id: found by the name of that day, then kept."""
    allegato = _allegato(ragazza, salvato_su="DRIVE")
    allegato.verificato_il = timezone.now() - timedelta(days=40)
    allegato.save()
    giorno = timezone.localdate() - timedelta(days=40)
    _allegato(ragazza, tipo="DOCUMENTO", salvato_su="DRIVE", id_drive="gia-suo")
    evento = uscita()
    with (
        mock.patch.object(drive, "leggi", return_value=iter([PDF])),
        mock.patch.object(drive, "trova", return_value=["gia-suo", "trovato"]) as trova,
    ):
        assert _client(capo).get(_url(evento, f"/scansioni/{allegato.pk}")).content == PDF
    nome, cartella = trova.call_args.args
    assert nome == nome_sul_drive(allegato) and f"{giorno:%Y-%m-%d}" in nome
    assert cartella == "cartella"
    allegato.refresh_from_db()
    assert allegato.id_drive == "trovato"


def test_due_soci_con_lo_stesso_nome(ragazza, con_drive):
    """The name alone does not say whose it is: better missing than someone else's."""
    allegato = _allegato(ragazza, salvato_su="DRIVE")
    omonima = crea_persona(ragazza.nome, ragazza.cognome, data_nascita=nato_anni_fa(9))
    _allegato(omonima, salvato_su="DRIVE")
    with mock.patch.object(drive, "trova") as trova, pytest.raises(busta.ScansioneMancante):
        busta.leggi(allegato)
    trova.assert_not_called()


def test_drive_che_non_risponde(uscita, ragazza, capo, con_drive):
    import requests

    allegato = _allegato(ragazza, salvato_su="DRIVE", id_drive="abc")
    evento = uscita()
    client = _client(capo)
    assert client.get(_url(evento)).status_code == 200  # the forms come anyway
    for errore in (drive.ErroreDrive("Il Drive non va."), requests.ConnectionError()):
        with mock.patch.object(drive, "leggi", side_effect=errore):
            risposta = client.get(_url(evento, f"/scansioni/{allegato.pk}"))
        assert risposta.status_code == 424 and risposta.json()["detail"]


def test_scansioni_mancanti(uscita, ragazza, capo, settings):
    settings.QDC_DRIVE_CREDENZIALI = ""
    _allegato(ragazza, salvato_su="COMPUTER")
    _allegato(ragazza, tipo="DOCUMENTO", salvato_su="DRIVE", id_drive="abc")
    voci = {s["tipo"]: s for s in _client(capo).get(_url(uscita())).json()["scansioni"]}
    assert voci["TESSERA"]["id"] is None and "computer" in voci["TESSERA"]["motivo"]
    assert voci["DOCUMENTO"]["id"] is None and "Drive" in voci["DOCUMENTO"]["motivo"]


def test_cerca_sul_drive_il_nome_esatto(con_drive):
    risposta = mock.Mock(status_code=200)
    risposta.json.return_value = {
        "files": [{"id": "1", "name": "D'Amico \\ x"}, {"id": "2", "name": "d'amico \\ x"}]
    }
    with (
        mock.patch.object(drive, "_autorizzazione", return_value={}),
        mock.patch.object(drive.requests, "get", return_value=risposta) as get,
    ):
        assert drive.trova("D'Amico \\ x", "cartella") == ["1"]
        assert "name = 'D\\'Amico \\\\ x' and" in get.call_args.kwargs["params"]["q"]
        risposta.status_code = 500
        with pytest.raises(drive.ErroreDrive):
            drive.trova("x", "cartella")


def test_impronta_dei_permessi(capo, altro_capo, genitore, ragazza, reparto):
    """It changes with roles, units and children, and only then (DEC-594)."""

    def impronta(chi) -> str:
        return _client(chi, dispositivo=False).get("/api/v1/io").json()["impronta_permessi"]

    prima = {chi.pk: impronta(chi) for chi in (capo, altro_capo, genitore)}
    assert len(set(prima.values())) == 3
    assert impronta(capo) == prima[capo.pk] == impronta_permessi(capo.utente)
    # A role that ends, a role that starts.
    Incarico.objects.filter(persona=capo).update(data_fine=date.today())
    assert impronta(capo) != prima[capo.pk]
    Incarico.objects.create(
        persona=altro_capo, ruolo=RuoloIncarico.STAFF, unita=reparto, data_inizio=INIZIO_ANNO
    )
    assert impronta(altro_capo) != prima[altro_capo.pk]
    # A child who is no longer theirs.
    assert impronta(genitore) == prima[genitore.pk]
    from apps.anagrafica.models import RelazioneTutela

    RelazioneTutela.objects.filter(tutore=genitore).delete()
    assert not policy.tutelati(genitore.utente).exists()
    assert impronta(genitore) != prima[genitore.pk]
