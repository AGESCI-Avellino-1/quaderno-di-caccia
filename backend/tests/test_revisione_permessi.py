"""Independent review of the permissions (30/12/2026): the holes it found stay closed."""

import re
from datetime import date, timedelta

import pytest
from django.core import mail
from django.test import Client

from apps.accounts.models import Invito, User
from apps.anagrafica.models import Appartenenza, RelazioneTutela
from apps.anagrafica.servizi import nuovo_codice_provvisorio
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy
from tests.conftest import INIZIO_ANNO, crea_capo, nato_anni_fa

pytestmark = pytest.mark.django_db
J = "application/json"
AUTH = "/_allauth/browser/v1/auth"
PW = "Una-Frase-Lunga-91"


def _c(chi) -> Client:
    c = Client()
    c.force_login(chi if isinstance(chi, User) else chi.utente)
    return c


def _codice(reparto, capo):
    from apps.iscrizioni.models import CodiceIscrizione, TipoCodice

    return CodiceIscrizione.objects.create(
        unita=reparto,
        tipo=TipoCodice.UNITA,
        scadenza=date.today() + timedelta(days=30),
        creato_da=capo.utente,
    )


def _estraneo_si_registra(codice, email):
    """Who has a unit's registration code signs up with someone else's address."""
    ladro = Client()
    ladro.post(
        f"/api/v1/iscrizione/{codice.codice}",
        {
            "nome": "Finto",
            "cognome": "Inventato",
            "data_nascita": nato_anni_fa(11).isoformat(),
            "codice_fiscale": "BNCMRA14A41A509Q",
            "sesso": "F",
            "responsabilita": "UNICO_GENITORE",
            "genitore_nome": "Luigi",
            "genitore_cognome": "Bianco",
            "genitore_codice_fiscale": "BNCLGU80A01A509Z",
            "genitore_cellulare": "3330000077",
        },
        content_type=J,
    )
    ladro.post(f"{AUTH}/signup", {"email": email, "password": PW}, content_type=J)
    return ladro


def test_ex_capo_genitore_cambia_ancora_il_suo_avviso(coca, reparto, ragazza):
    from django.utils import timezone

    from apps.bacheca.models import Avviso, Destinatari

    ex = crea_capo("Elena", "Ex", "ex@example.invalid")
    RelazioneTutela.objects.create(tutore=ex, minore=ragazza, tipo="GENITORE")
    avviso = Avviso.objects.create(
        titolo="Uscita",
        testo="<p>ciao</p>",
        unita=reparto,
        destinatari=Destinatari.GENITORI,
        autore=ex.utente,
        scade_il=date.today() + timedelta(days=20),
        pubblicato_il=timezone.now(),
    )
    Appartenenza.objects.filter(persona=ex).update(data_fine=date.today())
    assert not policy.e_capo(ex.utente)
    c = _c(ex)
    r = c.get("/api/v1/avvisi")
    r = c.delete(f"/api/v1/avvisi/{avviso.pk}")
    assert r.status_code in (403, 404)


def test_capo_in_attesa_nelle_mailing_list(coca, reparto, ragazza, genitore):
    from types import SimpleNamespace

    from apps.gruppi_google import membri
    from apps.gruppi_google.models import TipoLista

    nuovo = crea_capo("Nino", "Nuovo", "nino@example.invalid")
    nuovo.codice_socio = nuovo_codice_provvisorio()
    nuovo.save()
    Incarico.objects.create(
        persona=nuovo, ruolo=RuoloIncarico.STAFF, unita=reparto, data_inizio=INIZIO_ANNO
    )
    lista = SimpleNamespace(
        tipo=next(t for t in TipoLista if "GENITORI" in t.name and t != TipoLista.TUTTI_GENITORI),
        prefisso=SimpleNamespace(unita_id=reparto.pk, altra_unita_id=None),
    )
    posti = {p.persona.pk: p.ruolo for p in membri.posti(lista)}
    assert nuovo.pk not in posti


def test_capo_in_attesa_non_riceve_le_email_dello_shop(coca, reparto):
    from apps.scoutshop.servizi import staff_da_avvisare

    nuovo = crea_capo("Nino", "Nuovo", "nino@example.invalid")
    nuovo.codice_socio = nuovo_codice_provvisorio()
    nuovo.save()
    Incarico.objects.create(
        persona=nuovo, ruolo=RuoloIncarico.STAFF, unita=reparto, data_inizio=INIZIO_ANNO
    )
    assert nuovo not in staff_da_avvisare(reparto.pk)


def _entra_con_il_codice(client, email):
    mail.outbox.clear()
    client.post(f"{AUTH}/code/request", {"email": email}, content_type=J)
    codice = re.search(r"\b[A-Z0-9]{4}-?[A-Z0-9]{2,4}\b", mail.outbox[-1].body).group(0)
    return client.post(f"{AUTH}/code/confirm", {"code": codice}, content_type=J)


def test_account_preparato_da_un_estraneo(coca, reparto, capo, ragazza, genitrice_senza_account):
    """Who signs up with somebody else's address and waits for their invitation (DEC-575)."""
    from allauth.account.models import EmailAddress
    from allauth.mfa.models import Authenticator

    lei_persona = genitrice_senza_account
    _estraneo_si_registra(_codice(reparto, capo), lei_persona.email)
    account = User.objects.get(email=lei_persona.email)
    EmailAddress.objects.create(user=account, email="ladro@example.invalid", verified=True)
    Authenticator.objects.create(
        user=account, type=Authenticator.Type.WEBAUTHN, data={"name": "Mac"}
    )
    dentro = _c(account)
    assert dentro.get("/api/v1/io").status_code == 200
    _c(capo).post(
        "/api/v1/inviti",
        {"persona_id": lei_persona.pk, "email": lei_persona.email},
        content_type=J,
    )
    lei = Client()
    token = Invito.objects.get(persona=lei_persona).token
    lei.post("/api/v1/inviti/accetta", {"token": token}, content_type=J)
    assert _entra_con_il_codice(lei, lei_persona.email).status_code == 200
    lei_persona.refresh_from_db()
    assert lei_persona.utente_id == account.pk
    # She is in; nothing the stranger prepared opens the account.
    assert lei.get(f"/api/v1/persone/{ragazza.pk}/sanitarie").status_code == 200
    assert dentro.get("/api/v1/io").status_code == 401
    ladro = Client()
    r = ladro.post(f"{AUTH}/login", {"email": lei_persona.email, "password": PW}, content_type=J)
    assert r.status_code != 200
    assert ladro.get(f"/api/v1/persone/{ragazza.pk}/sanitarie").status_code == 401
    assert not Authenticator.objects.filter(user=account).exists()
    assert list(EmailAddress.objects.filter(user=account).values_list("email", flat=True)) == [
        lei_persona.email
    ]


def test_chi_entra_con_la_sua_password_la_tiene(coca, reparto, capo, genitrice_senza_account):
    from allauth.account.models import EmailAddress

    persona = genitrice_senza_account
    account = User.objects.create_user(email=persona.email, password=PW)
    EmailAddress.objects.create(user=account, email=persona.email, verified=True, primary=True)
    invito = Invito.objects.create(persona=persona, email=persona.email, creato_da=capo.utente)
    lei = Client()
    lei.post("/api/v1/inviti/accetta", {"token": invito.token}, content_type=J)
    r = lei.post(f"{AUTH}/login", {"email": persona.email, "password": PW}, content_type=J)
    assert r.status_code == 200
    persona.refresh_from_db()
    account.refresh_from_db()
    assert persona.utente_id == account.pk and account.check_password(PW)


def test_estraneo_diventa_capogruppo(coca, gruppo, reparto, capo, capogruppo, ragazza):
    """The same as above, for a capogruppo without an account."""
    vittima = crea_capo("Greta", "Senzaccount")
    vittima.email = "greta@example.invalid"
    vittima.save()
    Incarico.objects.create(
        persona=vittima, ruolo=RuoloIncarico.CAPOGRUPPO, gruppo=gruppo, data_inizio=INIZIO_ANNO
    )
    _estraneo_si_registra(_codice(reparto, capo), vittima.email)
    r = _c(capogruppo).post(
        "/api/v1/inviti", {"persona_id": vittima.pk, "email": vittima.email}, content_type=J
    )
    assert r.status_code == 201, r.content
    lei = Client()
    lei.post(
        "/api/v1/inviti/accetta",
        {"token": Invito.objects.get(persona=vittima).token},
        content_type=J,
    )
    mail.outbox.clear()
    lei.post(f"{AUTH}/code/request", {"email": vittima.email}, content_type=J)
    codice = re.search(r"\b[A-Z0-9]{4}-?[A-Z0-9]{2,4}\b", mail.outbox[-1].body).group(0)
    lei.post(f"{AUTH}/code/confirm", {"code": codice}, content_type=J)
    ladro = Client()
    r = ladro.post(f"{AUTH}/login", {"email": vittima.email, "password": PW}, content_type=J)
    assert r.status_code != 200
    f = ladro.get(f"/api/v1/persone/{ragazza.pk}/fascicolo")
    assert f.status_code != 200


def test_storico_mete_riservate_e_sintesi(capo, ragazza, reparto):
    from auditlog.models import LogEntry

    r = _c(capo).post(
        f"/api/v1/persone/{ragazza.pk}/progressione/apri",
        {"data": date.today().isoformat()},
        content_type=J,
    )
    from apps.core.date_parziali import DataParziale  # noqa: F401
    from apps.progressione import servizi

    if r.status_code not in (200, 201):
        servizi.apri_sentiero(ragazza, DataParziale.giorno(date.today()), capo.utente)
    r = _c(capo).post(
        f"/api/v1/persone/{ragazza.pk}/progressione/mete",
        {"testo": "META-RISERVATA-X", "riservata": True},
        content_type=J,
    )
    trovate = [e for e in LogEntry.objects.all() if "META-RISERVATA-X" in str(e.changes)]
    assert not trovate


def test_uscita_annullata_riapre_gli_incarichi(
    coca, reparto, capo, capogruppo, django_capture_on_commit_callbacks
):
    from apps.anagrafica import uscita

    prima = set(Incarico.objects.attivi().filter(persona=capo).values_list("pk", flat=True))
    with django_capture_on_commit_callbacks(execute=True):
        u = uscita.registra(capo, date.today(), capogruppo.utente, [])
    assert not Incarico.objects.attivi().filter(persona=capo).exists()
    with django_capture_on_commit_callbacks(execute=True):
        uscita.annulla(u, capogruppo.utente)
    dopo = set(Incarico.objects.attivi().filter(persona=capo).values_list("pk", flat=True))
    assert dopo == prima and prima


def test_passaggio_annullato_riapre_il_csq(
    gruppo, coca, reparto, csq, capo, django_capture_on_commit_callbacks
):
    from apps.organizzazione.models import Composizione, TipoUnita, Unita
    from apps.progressione import servizi
    from apps.progressione.models import Passaggio, PassaggioPersona

    clan = Unita.objects.create(
        gruppo=gruppo, nome="Clan", tipo=TipoUnita.CLAN_FUOCO, composizione=Composizione.MISTA
    )
    prima = set(Incarico.objects.attivi().filter(persona=csq).values_list("pk", flat=True))
    p = Passaggio.objects.create(
        unita_origine=reparto, unita_destinazione=clan, data=date.today(), preparato_da=capo.utente
    )
    PassaggioPersona.objects.create(passaggio=p, persona=csq)
    with django_capture_on_commit_callbacks(execute=True):
        servizi.esegui_passaggio(p, capo.utente)
    assert not Incarico.objects.attivi().filter(persona=csq).exists()
    p.refresh_from_db()
    with django_capture_on_commit_callbacks(execute=True):
        servizi.annulla_esecuzione(p, "sbagliato", capo.utente)
    dopo = set(Incarico.objects.attivi().filter(persona=csq).values_list("pk", flat=True))
    assert dopo == prima and prima


def test_ripetizione_dopo_l_uscita_non_da_il_corpo(capo, ragazza):
    import uuid

    c, k = _c(capo), str(uuid.uuid4())
    url = f"/api/v1/persone/{ragazza.pk}/sanitarie"
    r = c.put(
        url,
        {
            "allergie": [
                {
                    "tipo": "ALIMENTARE",
                    "sostanza": "arachidi-di-prova",
                    "gravita": "GRAVE",
                    "reazione": "shock",
                    "cosa_fare": "adrenalina",
                }
            ],
            "nessun_farmaco": True,
        },
        content_type=J,
        headers={"Idempotency-Key": k},
    )
    assert r.status_code == 200, r.content
    Incarico.objects.filter(persona=capo).update(data_fine=date.today())
    Appartenenza.objects.filter(persona=capo).update(data_fine=date.today())
    r = c.put(url, {}, content_type=J, headers={"Idempotency-Key": k})
    assert b"arachidi" not in r.content
