"""Admission as the national guidelines want it (DEC-479…DEC-482): the order proposed in
the waiting list, the Co.Ca.'s decision, the fees in the welcome email, the staff next to
the maximums."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.attesa import servizi as attesa
from apps.core.anno import AnnoAssociativo
from apps.eventi.models import Cerchia, Evento, Livello, TipoEvento
from apps.iscrizioni import servizi
from apps.iscrizioni.models import CodiceIscrizione, TipoCodice
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.quote.models import CategoriaQuota, Destinatari, TipoQuota
from tests.conftest import nato_anni_fa

pytestmark = pytest.mark.django_db


def _voce(anni: int, **altri) -> attesa.DatiAttesa:
    return attesa.DatiAttesa(
        nome=altri.pop("nome", "Marta"),
        cognome="Verdi",
        sesso=altri.pop("sesso", "F"),
        data_nascita=nato_anni_fa(anni),
        luogo_nascita="Avellino",
        da_se=False,
        contatto_nome="Carla",
        contatto_cognome="Verdi",
        telefono=altri.pop("telefono", "3330000099"),
        email=altri.pop("email", "carla.verdi@example.invalid"),
        indirizzo="Via Roma 1",
        comune="Avellino",
        provincia="AV",
        cap="83100",
        **altri,
    )


# --- The order the guidelines propose (DEC-479) ---------------------------------------------


def test_ordine_proposto(reparto, ragazza, genitore, capo):
    genitore.cellulare = "333 1234567"
    genitore.save()
    piu_grande = attesa.inserisci(_voce(14, nome="Anna"))
    senza_legami = attesa.inserisci(_voce(11, nome="Bea"))
    sorella = attesa.inserisci(_voce(11, nome="Carla", telefono="+39 3331234567"))
    amica = attesa.inserisci(_voce(11, nome="Dora", conosce="Giulia del reparto"))
    ordine = attesa.ordine_proposto(
        [piu_grande, senza_legami, sorella, amica], AnnoAssociativo.corrente().successivo()
    )
    nomi = [v.nome for v, _ in ordine]
    # More years in the group first; then sisters and friends, by date; then the others.
    assert nomi == ["Carla", "Dora", "Bea", "Anna"]
    precedenza = dict((v.nome, p) for v, p in ordine)
    assert precedenza["Carla"].fratelli == [f"{ragazza.nome} {ragazza.cognome}"]
    client = Client()
    client.force_login(capo.utente)
    voci = client.get("/api/v1/attesa").json()["voci"]
    assert [v["nome"] for v in voci] == nomi
    assert voci[1]["conosce"] == "Giulia del reparto"


def test_la_domanda_facoltativa_dal_modulo_pubblico(reparto):
    from django.core.cache import cache

    cache.clear()
    dati = _voce(11).__dict__ | {"data_nascita": nato_anni_fa(11).isoformat(), "privacy": True}
    dati["conosce"] = "La famiglia Rossi"
    risposta = Client().post("/api/v1/lista-attesa", dati, content_type="application/json")
    assert risposta.status_code == 201, risposta.content
    from apps.attesa.models import InAttesa

    assert InAttesa.objects.get().conosce == "La famiglia Rossi"


# --- The Co.Ca.'s decision and the welcome email (DEC-480, DEC-481) --------------------------


@pytest.fixture
def riunione_coca(coca):
    ieri = timezone.now() - timedelta(days=1)
    evento = Evento.objects.create(
        titolo="Co.Ca.",
        tipo=TipoEvento.RIUNIONE,
        livello=Livello.UNITA,
        cerchia=Cerchia.TUTTI,
        inizio=ieri,
        fine=ieri + timedelta(hours=2),
    )
    evento.unita.add(coca)
    return evento


@pytest.fixture
def richiesta(reparto, capo):
    codice = CodiceIscrizione.objects.create(
        unita=reparto,
        tipo=TipoCodice.UNITA,
        scadenza=date.today() + timedelta(days=30),
        creato_da=capo.utente,
    )
    famiglia = User.objects.create_user(email="luigi.bianco@example.invalid", password="x")
    from tests.test_iscrizioni import _dati_figlio

    dati = servizi.DatiIscrizione(**{**_dati_figlio(), "data_nascita": nato_anni_fa(11)})
    return servizi.crea_richiesta(codice, dati, famiglia)


def test_accolta_con_la_delibera_e_le_quote(
    richiesta, riunione_coca, capo, django_capture_on_commit_callbacks
):
    TipoQuota.objects.create(
        nome="Censimento",
        categoria=CategoriaQuota.CENSIMENTO,
        anno=AnnoAssociativo.corrente().anno_fine,
        importo=Decimal("45"),
        destinatari=Destinatari.TUTTI,
        scadenza=date.today() + timedelta(days=20),
    )
    client = Client()
    client.force_login(capo.utente)
    riunioni = client.get("/api/v1/iscrizioni/riunioni-coca").json()
    assert [r["id"] for r in riunioni] == [riunione_coca.pk]
    risposta = client.post(
        f"/api/v1/iscrizioni/{richiesta.pk}/ordine-del-giorno",
        {"riunione_id": riunione_coca.pk},
        content_type="application/json",
    )
    assert risposta.status_code == 204
    riunione_coca.refresh_from_db()
    assert "Iscrizione di Marta Bianco" in riunione_coca.ordine_del_giorno
    with django_capture_on_commit_callbacks(execute=True):
        risposta = client.post(
            f"/api/v1/iscrizioni/{richiesta.pk}/approva",
            {
                "scadenza_completamento": str(date.today() + timedelta(days=15)),
                "delibera_id": riunione_coca.pk,
            },
            content_type="application/json",
        )
    assert risposta.status_code == 200, risposta.content
    assert risposta.json()["delibera"].startswith("Co.Ca. del ")
    (email,) = [m for m in mail.outbox if "accolta" in m.subject]
    assert "Censimento" in email.body and "45,00" in email.body and "mie-quote" in email.body


def test_la_delibera_e_una_riunione_della_coca(richiesta, capo, reparto):
    altra = Evento.objects.create(
        titolo="Riunione di reparto",
        tipo=TipoEvento.RIUNIONE,
        livello=Livello.UNITA,
        inizio=timezone.now() - timedelta(days=1),
        fine=timezone.now(),
    )
    altra.unita.add(reparto)
    client = Client()
    client.force_login(capo.utente)
    risposta = client.post(
        f"/api/v1/iscrizioni/{richiesta.pk}/rifiuta",
        {"motivo": "Al completo", "delibera_id": altra.pk},
        content_type="application/json",
    )
    assert risposta.status_code == 404


# --- Staff next to the maximums (DEC-482) -----------------------------------------------------


def test_staff_e_formazione_nei_criteri(capogruppo, capo, reparto):
    capo.livello_formazione = 3
    capo.save()
    client = Client()
    client.force_login(capogruppo.utente)
    unita = client.get("/api/v1/criteri-ammissione").json()["unita"]
    voce = next(u for u in unita if u["id"] == reparto.pk)
    assert {"nome": f"{capo.nome} {capo.cognome}", "livello_formazione": 3} in voce["staff"]
    assert Incarico.objects.filter(persona=capo, ruolo=RuoloIncarico.CAPO_UNITA).exists()
