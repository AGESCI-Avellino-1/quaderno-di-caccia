"""Who gets into an account and how (DEC-575…DEC-578): invitations, personal link, technical
administrator, calendar address."""

from datetime import date, timedelta
from importlib import import_module

import pytest
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from django.conf import settings as impostazioni_django
from django.core import mail
from django.test import Client
from django.utils import timezone

from apps.accounts import senza_email
from apps.accounts.attivazione import LINK_AL_GIORNO
from apps.accounts.models import AzioneAccount, Invito, LinkAttivazione, User
from apps.anagrafica.models import (
    Appartenenza,
    AppartenenzaSquadriglia,
    Persona,
    RelazioneTutela,
    RuoloAppartenenza,
)
from apps.dispositivi.models import Dispositivo
from apps.eventi.models import CalendarioPersonale
from apps.impostazioni.models import Impostazioni
from apps.organizzazione.models import Incarico, RuoloIncarico, TipoUnita, Unita
from apps.permessi import policy
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db

PASSWORD = "Una-password-lunga-42"
JSON = "application/json"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi if isinstance(chi, User) else chi.utente)
    return client


def _invita(chi, persona, email):
    return _client(chi).post(
        "/api/v1/inviti", {"persona_id": persona.pk, "email": email}, content_type=JSON
    )


def _in_coca(persona, coca, **campi):
    return Appartenenza.objects.create(
        persona=persona,
        unita=coca,
        ruolo=RuoloAppartenenza.CAPO,
        data_inizio=campi.pop("data_inizio", INIZIO_ANNO),
        **campi,
    )


# --- Invitations (DEC-575) -------------------------------------------------------------------


def test_un_genitore_capo_lo_invitano_solo_i_capigruppo(
    capo, capogruppo, coca, gruppo, genitrice_senza_account
):
    lucia = genitrice_senza_account
    assert policy.puo_invitare(capo.utente, lucia)
    periodo = _in_coca(lucia, coca)
    assert not policy.puo_invitare(capo.utente, lucia)
    assert _invita(capo, lucia, "lucia@example.invalid").status_code == 403
    [saltata] = (
        _client(capo)
        .post("/api/v1/inviti/molti", {"persone": [lucia.pk]}, content_type=JSON)
        .json()["saltati"]
    )
    assert "la invitano i capigruppo" in saltata["motivo"]
    # The panel stays for the staff, without her address nor her invitations.
    panel = _client(capo).get(f"/api/v1/persone/{lucia.pk}/account").json()["persona"]
    assert panel["puo_invitare"] is False and panel["email"] is None and panel["inviti"] == []
    assert _invita(capogruppo, lucia, "lucia@example.invalid").status_code == 201
    # Neither the capo unità withdraws an invitation of the capigruppo.
    invito = Invito.objects.get()
    assert _client(capo).post(f"/api/v1/inviti/{invito.pk}/annulla").status_code == 404
    # Out of the Co.Ca.: a parent as the others.
    periodo.data_fine = date.today()
    periodo.save()
    assert policy.puo_invitare(capo.utente, lucia)
    # A role left open, or a period that starts later, count too.
    Incarico.objects.create(
        persona=lucia, ruolo=RuoloIncarico.TESORIERE_GRUPPO, gruppo=gruppo, data_inizio=INIZIO_ANNO
    )
    assert not policy.puo_invitare(capo.utente, lucia)
    Incarico.objects.all().filter(persona=lucia).delete()
    _in_coca(lucia, coca, data_inizio=date.today() + timedelta(days=5))
    assert not policy.puo_invitare(capo.utente, lucia)


def test_i_ruoli_dei_ragazzi_non_contano(capo, csq):
    Persona.objects.filter(pk=csq.pk).update(utente=None)
    csq.refresh_from_db()
    assert policy.puo_invitare(capo.utente, csq)


@pytest.mark.parametrize("ruolo", ["csq", "ragazza", "genitore", "estraneo"])
def test_gli_altri_non_invitano(request, ruolo, genitrice_senza_account):
    chi = request.getfixturevalue(ruolo)
    assert _invita(chi, genitrice_senza_account, "x@example.invalid").status_code == 403


def test_ex_capo_e_capo_in_attesa_non_invitano(capo, genitrice_senza_account):
    capo.codice_socio = "9123456789"
    capo.save()
    assert _invita(capo, genitrice_senza_account, "x@example.invalid").status_code == 403
    capo.codice_socio = "1234567"
    capo.save()
    assert policy.puo_invitare(capo.utente, genitrice_senza_account)
    Appartenenza.objects.filter(persona=capo).update(data_fine=date.today())
    assert _invita(capo, genitrice_senza_account, "x@example.invalid").status_code == 403


# --- An account already there, without a person ----------------------------------------------


@pytest.fixture
def account_solo(db):
    """Registered from the app, never linked to a card (DEC-573)."""
    utente = User.objects.create_user(email="lucia@example.invalid", password=PASSWORD)
    EmailAddress.objects.create(user=utente, email=utente.email, primary=True, verified=True)
    return utente


@pytest.fixture
def invito_lucia(capo, genitrice_senza_account, account_solo):
    assert _invita(capo, genitrice_senza_account, "lucia@example.invalid").status_code == 201
    return Invito.objects.get()


def _apri(client, invito):
    return client.post("/api/v1/inviti/accetta", {"token": invito.token}, content_type=JSON)


def _entra(client, email, password=PASSWORD):
    return client.post(
        "/_allauth/browser/v1/auth/login", {"email": email, "password": password}, content_type=JSON
    )


def test_chi_e_gia_entrato_si_collega_aprendo_l_invito(
    invito_lucia, account_solo, genitrice_senza_account, ragazza
):
    client = _client(account_solo)
    risposta = _apri(client, invito_lucia).json()
    assert risposta["collegato"] is True and risposta["account_esistente"] is True
    genitrice_senza_account.refresh_from_db()
    assert genitrice_senza_account.utente == account_solo
    invito_lucia.refresh_from_db()
    assert invito_lucia.usato_il is not None
    assert [t["id"] for t in client.get("/api/v1/io").json()["tutelati"]] == [ragazza.pk]


def test_chi_non_e_entrato_si_collega_all_accesso(
    invito_lucia, account_solo, genitrice_senza_account
):
    client = Client()
    risposta = _apri(client, invito_lucia).json()
    assert risposta["account_esistente"] is True and risposta["collegato"] is False
    genitrice_senza_account.refresh_from_db()
    assert genitrice_senza_account.utente is None
    assert _entra(client, "lucia@example.invalid").status_code == 200
    genitrice_senza_account.refresh_from_db()
    assert genitrice_senza_account.utente == account_solo


def test_entrare_con_un_altro_account_non_collega(
    invito_lucia, account_solo, genitrice_senza_account, estraneo
):
    altro = User.objects.create_user(email="altro@example.invalid", password=PASSWORD)
    EmailAddress.objects.create(user=altro, email=altro.email, primary=True, verified=True)
    client = _client(altro)
    assert _apri(client, invito_lucia).json()["collegato"] is False
    client = Client()
    _apri(client, invito_lucia)
    assert _entra(client, "altro@example.invalid").status_code == 200
    genitrice_senza_account.refresh_from_db()
    assert genitrice_senza_account.utente is None
    invito_lucia.refresh_from_db()
    assert invito_lucia.valido


def test_indirizzo_non_confermato_non_collega(invito_lucia, account_solo, genitrice_senza_account):
    EmailAddress.objects.update(verified=False)
    assert _apri(_client(account_solo), invito_lucia).json()["collegato"] is False
    genitrice_senza_account.refresh_from_db()
    assert genitrice_senza_account.utente is None


def test_mai_un_account_che_ha_gia_una_persona(
    invito_lucia, account_solo, genitrice_senza_account, capo, capogruppo
):
    estranea = crea_persona("Olga", "Altra")
    estranea.utente = account_solo
    estranea.save()
    assert _apri(_client(account_solo), invito_lucia).status_code == 409
    genitrice_senza_account.refresh_from_db()
    assert genitrice_senza_account.utente is None
    assert _invita(capogruppo, genitrice_senza_account, "lucia@example.invalid").status_code == 400
    # Nor one switched off.
    Persona.objects.filter(pk=estranea.pk).update(utente=None)
    User.objects.filter(pk=account_solo.pk).update(is_active=False)
    assert _invita(capogruppo, genitrice_senza_account, "lucia@example.invalid").status_code == 400


def test_mai_una_persona_che_ha_gia_un_account(invito_lucia, genitrice_senza_account, estraneo):
    altro = User.objects.create_user(email="nuovo@example.invalid", password=PASSWORD)
    Persona.objects.filter(pk=genitrice_senza_account.pk).update(utente=altro)
    assert _apri(Client(), invito_lucia).status_code == 409


def test_mentre_si_usa_l_app_al_posto_di_un_altro_non_si_collega(
    invito_lucia, account_solo, capogruppo, genitrice_senza_account
):
    client = _client(capogruppo)
    iniziata = client.post(
        "/api/v1/impersonazione",
        {"utente_id": account_solo.pk, "motivo": "Prova"},
        content_type=JSON,
    )
    assert iniziata.status_code == 201
    assert _apri(client, invito_lucia).status_code == 403
    genitrice_senza_account.refresh_from_db()
    assert genitrice_senza_account.utente is None


def test_ci_si_registra_solo_con_l_indirizzo_dell_invito(capo, genitrice_senza_account):
    assert _invita(capo, genitrice_senza_account, "lucia@example.invalid").status_code == 201
    client = Client()
    _apri(client, Invito.objects.get())
    dati = {"email": "altra@example.invalid", "password": PASSWORD}
    rifiutata = client.post("/_allauth/browser/v1/auth/signup", dati, content_type=JSON)
    assert rifiutata.status_code == 400 and b"arrivato l'invito" in rifiutata.content
    assert not User.objects.filter(email="altra@example.invalid").exists()
    dati["email"] = "Lucia@example.invalid"
    assert (
        client.post("/_allauth/browser/v1/auth/signup", dati, content_type=JSON).status_code == 200
    )
    genitrice_senza_account.refresh_from_db()
    assert genitrice_senza_account.utente is not None


# --- Personal link (DEC-576) -----------------------------------------------------------------


@pytest.fixture
def leo(reparto, squadriglia):
    """A 15-year-old of the patrol of `csq`, with an account without an email, and a parent."""
    persona = crea_persona(
        "Leo",
        "Lupo",
        senza_email.nuovo_indirizzo(),
        codice_socio="1234567",
        data_nascita=nato_anni_fa(15),
    )
    Appartenenza.objects.create(
        persona=persona, unita=reparto, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    AppartenenzaSquadriglia.objects.create(
        persona=persona, squadriglia=squadriglia, data_inizio=INIZIO_ANNO
    )
    madre = crea_persona("Pia", "Lupo", email="pia@example.invalid")
    RelazioneTutela.objects.create(tutore=madre, minore=persona, tipo="GENITORE")
    return persona


def _genera(chi, persona):
    return _client(chi).post(f"/api/v1/persone/{persona.pk}/link-attivazione")


def _cambia(link, persona):
    codice, segreto = link.rstrip("/").split("/")[-2:]
    return Client().post(
        "/api/v1/attivazione/password",
        {
            "codice_socio": codice,
            "segreto": segreto,
            "data_nascita": str(persona.data_nascita),
            "password": "Nuova-password-lunga-7",
        },
        content_type=JSON,
    )


def test_il_capo_squadriglia_solo_per_chi_non_ha_l_account(
    capo, capogruppo, csq, ragazza, genitore, estraneo, leo
):
    for chi in (csq, ragazza, genitore, estraneo):
        assert _genera(chi, leo).status_code == 404
    for chi in (capo, capogruppo):
        assert _genera(chi, leo).status_code == 200
    utente = leo.utente
    Persona.objects.filter(pk=leo.pk).update(utente=None)
    link = _genera(csq, leo).json()["link"]
    # The account comes meanwhile: the link of the capo squadriglia does not become a way in.
    Persona.objects.filter(pk=leo.pk).update(utente=utente)
    assert _cambia(link, leo).status_code == 400


def test_la_nuova_password_avvisa_i_genitori_e_resta_scritta(capo, leo):
    link = _genera(capo, leo).json()["link"]
    assert _cambia(link, leo).status_code == 200
    [messaggio] = mail.outbox
    assert messaggio.to == ["pia@example.invalid"]
    assert "Leo Lupo" in messaggio.subject and "Anna Capo" in messaggio.body
    azione = AzioneAccount.objects.get()
    assert (azione.tipo, azione.account_id, azione.fatta_da) == (
        "PASSWORD_DA_LINK",
        leo.utente_id,
        capo.utente,
    )


def test_un_tetto_ai_link_di_un_giorno(capo, capogruppo, leo):
    for _ in range(LINK_AL_GIORNO):
        assert _genera(capo, leo).status_code == 200
    rifiutato = _genera(capogruppo, leo)
    assert rifiutato.status_code == 400 and "riprova domani" in rifiutato.json()["detail"]
    LinkAttivazione.objects.update(creato_il=timezone.now() - timedelta(days=1, minutes=1))
    assert _genera(capo, leo).status_code == 200


def test_il_ragazzo_tesoriere_ha_il_link_solo_dai_capigruppo(capogruppo, capo, gruppo, leo):
    clan = Unita.objects.create(gruppo=gruppo, nome="Clan", tipo=TipoUnita.CLAN_FUOCO)
    Incarico.objects.create(
        persona=leo, ruolo=RuoloIncarico.TESORIERE_UNITA, unita=clan, data_inizio=INIZIO_ANNO
    )
    assert _genera(capo, leo).status_code == 404
    assert _genera(capogruppo, leo).status_code == 200


# --- Technical administrator (DEC-577) -------------------------------------------------------


@pytest.fixture
def tecnico(coca, gruppo):
    persona = crea_capo("Tea", "Tecnica", "tecnica@example.invalid")
    Incarico.objects.create(
        persona=persona, ruolo=RuoloIncarico.AMMINISTRATORE, gruppo=gruppo, data_inizio=INIZIO_ANNO
    )
    return persona


SOLA_LETTURA = [
    "accounts/user",
    "accounts/invito",
    "account/emailaddress",
    "socialaccount/socialaccount",
    "organizzazione/incarico",
    "anagrafica/appartenenzasquadriglia",
]


@pytest.mark.parametrize("percorso", SOLA_LETTURA)
def test_nell_amministrazione_si_guarda_e_basta(tecnico, percorso):
    superuser = User.objects.create_superuser("root@example.invalid", PASSWORD)
    for chi in (tecnico, superuser):
        client = _client(chi)
        assert client.get(f"/admin/{percorso}/").status_code == 200
        assert client.get(f"/admin/{percorso}/add/").status_code == 403
        assert client.post(f"/admin/{percorso}/add/", {}).status_code == 403


def test_nell_amministrazione_niente_password_ne_token(tecnico, capo, genitrice_senza_account):
    client = _client(tecnico)
    utente = capo.utente
    base = f"/admin/accounts/user/{utente.pk}"
    pagina = client.get(f"{base}/change/")
    assert pagina.status_code == 200 and utente.password not in pagina.content.decode()
    assert client.post(f"{base}/change/", {"amministratore_tecnico": "on"}).status_code == 403
    assert client.post(f"{base}/delete/", {"post": "yes"}).status_code == 403
    nuova = {"password1": PASSWORD, "password2": PASSWORD}
    assert client.post(f"{base}/password/", nuova).status_code == 403
    invito = Invito.objects.create(
        email="lucia@example.invalid", persona=genitrice_senza_account, creato_da=utente
    )
    pagina = client.get(f"/admin/accounts/invito/{invito.pk}/change/")
    assert pagina.status_code == 200 and invito.token not in pagina.content.decode()
    incarico = Incarico.objects.get(persona=capo)
    assert (
        client.post(
            f"/admin/organizzazione/incarico/{incarico.pk}/change/", {"ruolo": "CAPOGRUPPO"}
        ).status_code
        == 403
    )
    for altro in ("mfa/authenticator", "socialaccount/socialapp", "auth/group"):
        assert client.get(f"/admin/{altro}/").status_code == 404


def test_nell_amministrazione_la_scheda_non_cambia_account_ne_appartenenze(tecnico, ragazza):
    client = _client(tecnico)
    url = f"/admin/anagrafica/persona/{ragazza.pk}/change/"
    pagina = client.get(url)
    assert pagina.status_code == 200
    modulo = pagina.context["adminform"].form
    assert "cognome" in modulo.fields
    for campo in ("utente", "codice_socio", "abilitato_come_censito_il", "autoiscrizione_il"):
        assert campo not in modulo.fields
    # Its memberships and parents are shown, with nothing to write.
    for insieme in pagina.context["inline_admin_formsets"]:
        assert not (insieme.has_add_permission or insieme.has_change_permission)
        assert not insieme.has_delete_permission
    gestione = {
        f"{i.formset.prefix}-{campo}": valore
        for i in pagina.context["inline_admin_formsets"]
        for campo, valore in i.formset.management_form.initial.items()
    }
    dati = {k: modulo[k].value() for k in modulo.fields}
    dati = {k: v for k, v in dati.items() if v not in (None, "", False)}
    dati["data_nascita"] = f"{ragazza.data_nascita:%d/%m/%Y}"
    dati.update(gestione, cognome="Corretta", utente=tecnico.utente.pk)
    salvata = client.post(url, dati)
    assert salvata.status_code == 302, salvata.context["adminform"].form.errors
    ragazza.refresh_from_db()
    assert ragazza.cognome == "Corretta"
    assert ragazza.utente.email == "giulia@example.invalid"


def test_nell_amministrazione_niente_segreti_delle_impostazioni(tecnico):
    imp = Impostazioni.carica()
    imp.ia_chiave, imp.smtp_password = "segreto-ia", "segreto-smtp"
    imp.save()
    pagina = _client(tecnico).get(f"/admin/impostazioni/impostazioni/{imp.pk}/change/")
    assert pagina.status_code == 200
    assert b"segreto-" not in pagina.content
    assert "ia_indirizzo" not in pagina.context["adminform"].form.fields


def test_l_accesso_all_amministrazione_non_salta_il_secondo_fattore(tecnico):
    tecnico.utente.set_password(PASSWORD)
    tecnico.utente.save()
    dati = {"username": tecnico.utente.email, "password": PASSWORD}
    Authenticator.objects.create(user=tecnico.utente, type=Authenticator.Type.TOTP, data={})
    client = Client()
    risposta = client.post("/admin/login/?next=/admin/", dati)
    assert risposta.status_code == 200 and "app di autenticazione" in risposta.content.decode()
    assert client.get("/api/v1/io").status_code == 401
    # A passkey is a way in, not a second factor.
    Authenticator.objects.update(type=Authenticator.Type.WEBAUTHN)
    assert Client().post("/admin/login/?next=/admin/", dati).status_code == 302


def test_l_amministratore_non_usa_l_app_come_capogruppo(tecnico, capogruppo, capo, gruppo, coca):
    parroco = crea_capo("Pio", "Parroco", "pio@example.invalid")
    ae = Incarico.objects.create(
        persona=parroco, ruolo=RuoloIncarico.AE_GRUPPO, gruppo=gruppo, data_inizio=INIZIO_ANNO
    )
    client = _client(tecnico)
    for chi in (capogruppo, parroco):
        assert not policy.puo_impersonare(tecnico.utente, chi.utente)
        risposta = client.post(
            "/api/v1/impersonazione", {"persona_id": chi.pk, "motivo": "Prova"}, content_type=JSON
        )
        assert risposta.status_code == 403
        assert client.get(f"/api/v1/impersonazione/candidati?cerca={chi.nome}").json() == []
    assert policy.puo_impersonare(tecnico.utente, capo.utente)
    assert policy.puo_impersonare(capogruppo.utente, parroco.utente)
    # It ends at once if the other becomes one meanwhile.
    ae.delete()
    assert (
        client.post(
            "/api/v1/impersonazione",
            {"persona_id": parroco.pk, "motivo": "Prova"},
            content_type=JSON,
        ).status_code
        == 201
    )
    ae.pk = None
    ae.save(force_insert=True)
    assert client.get("/api/v1/io").json()["email"] == "tecnica@example.invalid"


def test_mentre_si_usa_l_app_al_posto_di_un_altro_niente_posta_ne_coda(tecnico, capogruppo, capo):
    client = _client(capogruppo)
    client.post(
        "/api/v1/impersonazione", {"persona_id": tecnico.pk, "motivo": "Prova"}, content_type=JSON
    )
    assert client.get("/mailpit/").status_code == 403
    for percorso in ("smtp", "manutenzione", "email-di-prova"):
        risposta = client.put(f"/api/v1/impostazioni/{percorso}", {}, content_type=JSON)
        assert risposta.json()["codice"] == "impersonazione"
    # A write the phone had waiting is the real user's own: never done as someone else.
    corpo = {"chiama": False, "whatsapp": False, "sms": False}
    accodata = client.post(
        "/api/v1/avvisi", corpo, content_type=JSON, headers={"Idempotency-Key": "a" * 36}
    )
    assert accodata.status_code == 403 and accodata.json()["codice"] == "impersonazione"


def _azione(chi, account, tipo, motivo="Capigruppo irraggiungibili", **altro):
    return _client(chi).post(
        f"/api/v1/amministrazione/account/{account.pk}",
        {"tipo": tipo, "motivo": motivo, **altro},
        content_type=JSON,
    )


def test_ogni_azione_avvisa_i_capigruppo(tecnico, capogruppo, genitore):
    assert _azione(tecnico, genitore.utente, "SBLOCCA").status_code == 200
    [messaggio] = mail.outbox
    assert messaggio.to == ["cg@example.invalid"]
    for testo in ("Tea Tecnica", "genitore@example.invalid", "Capigruppo irraggiungibili"):
        assert testo in messaggio.body
    mail.outbox.clear()
    link = _client(tecnico).post(
        f"/api/v1/amministrazione/account/{genitore.utente.pk}/link-password",
        {"motivo": "Senza posta"},
        content_type=JSON,
    )
    assert link.status_code == 200
    assert sorted(m.to[0] for m in mail.outbox) == [
        "cg@example.invalid",
        "genitore@example.invalid",
    ]
    assert not any(link.json()["link"] in m.body for m in mail.outbox)
    # A capogruppo whose address is changed is told at the one they had.
    mail.outbox.clear()
    _azione(tecnico, capogruppo.utente, "CAMBIA_EMAIL", email="altrove@example.invalid")
    avvisi = [m.to[0] for m in mail.outbox if "azione dell'amministratore" in m.subject]
    assert sorted(avvisi) == ["altrove@example.invalid", "cg@example.invalid"]


def test_nomina_d_emergenza(tecnico, capogruppo, capo, csq, ragazza, genitore, estraneo):
    for chi in (capo, capogruppo, csq, ragazza, genitore, estraneo):
        assert _azione(chi, capo.utente, "NOMINA_CAPOGRUPPO").status_code == 403
    # Not in the ordinary way while there is one.
    assert not policy.puo_nominare(tecnico.utente, RuoloIncarico.CAPOGRUPPO)
    assert _azione(tecnico, capo.utente, "NOMINA_CAPOGRUPPO", motivo=" ").status_code == 400
    # Neither oneself nor who is not a capo.
    for chi in (tecnico, genitore, csq):
        assert _azione(tecnico, chi.utente, "NOMINA_CAPOGRUPPO").status_code == 400
    assert not AzioneAccount.objects.exists() and mail.outbox == []
    assert _azione(tecnico, capo.utente, "NOMINA_CAPOGRUPPO").status_code == 200
    assert policy.e_capogruppo(capo.utente)
    azione = AzioneAccount.objects.get()
    assert (azione.tipo, azione.dettaglio) == ("NOMINA_CAPOGRUPPO", "Anna Capo")
    destinatari = sorted(m.to[0] for m in mail.outbox)
    # The new one: the notice about their account, and the one to the capigruppo.
    assert destinatari == ["capo@example.invalid", "capo@example.invalid", "cg@example.invalid"]


def test_nomina_d_emergenza_con_i_posti_di_chi_e_uscito(tecnico, capogruppo, capo, gruppo):
    secondo = crea_capo("Rita", "Uscita", "rita@example.invalid")
    Incarico.objects.create(
        persona=secondo, ruolo=RuoloIncarico.CAPOGRUPPO, gruppo=gruppo, data_inizio=INIZIO_ANNO
    )
    pieni = _azione(tecnico, capo.utente, "NOMINA_CAPOGRUPPO")
    assert pieni.status_code == 400 and "al massimo 2" in pieni.json()["detail"]
    Appartenenza.objects.filter(persona=secondo).update(data_fine=date.today())
    assert _azione(tecnico, capo.utente, "NOMINA_CAPOGRUPPO").status_code == 200
    assert Incarico.objects.get(persona=secondo).data_fine == timezone.localdate()
    assert Incarico.objects.get(persona=capogruppo).data_fine is None


def test_la_password_da_link_non_e_un_azione_dell_amministratore(tecnico, genitore):
    assert _azione(tecnico, genitore.utente, "PASSWORD_DA_LINK").status_code == 400


# --- Sessions ---------------------------------------------------------------------------------


def test_revocare_i_dispositivi_chiude_anche_i_browser_senza_dispositivo(
    tecnico, capogruppo, genitore, capo
):
    browser, altro = _client(genitore), _client(capo)
    calendario = _indirizzo(genitore)
    assert _azione(tecnico, genitore.utente, "REVOCA_DISPOSITIVI").status_code == 200
    assert browser.get("/api/v1/io").status_code == 401
    assert altro.get("/api/v1/io").status_code == 200
    assert Client().get(calendario).status_code == 404


def test_esci_dagli_altri_dispositivi(genitore, capo):
    qui, browser, telefono, altro = (
        _client(genitore), _client(genitore), _client(genitore), _client(capo)
    )  # fmt: skip
    telefono.post("/api/v1/dispositivi", {"nome": "Telefono"}, content_type=JSON)
    qui.post("/api/v1/dispositivi", {"nome": "Computer"}, content_type=JSON)
    elenco = qui.post("/api/v1/dispositivi/esci-dagli-altri").json()
    assert {d["nome"]: d["revocato_il"] is None for d in elenco} == {
        "Telefono": False,
        "Computer": True,
    }
    assert qui.get("/api/v1/io").status_code == 200
    assert altro.get("/api/v1/io").status_code == 200
    for chiuso in (browser, telefono):
        assert chiuso.get("/api/v1/io").status_code == 401


def test_solo_il_cookie_apre_l_api(genitore):
    """The store app's session token skipped the checks of our middlewares."""
    motore = import_module(impostazioni_django.SESSION_ENGINE)
    client = _client(genitore)
    chiave = client.cookies["sessionid"].value
    assert motore.SessionStore().exists(chiave)
    assert Client().get("/api/v1/io", headers={"X-Session-Token": chiave}).status_code == 401
    assert Client().get("/_allauth/app/v1/config").status_code == 404


# --- Calendar address (DEC-578) --------------------------------------------------------------


def _indirizzo(chi) -> str:
    url = _client(chi).get("/api/v1/calendario").json()["url"]
    return "/api/v1/calendario/" + url.rsplit("/", 1)[-1]


def test_il_calendario_cambia_con_la_revoca(genitore, capo):
    vecchio, di_un_altro = _indirizzo(genitore), _indirizzo(capo)
    assert Client().get(vecchio).status_code == 200
    client = _client(genitore)
    telefono = client.post("/api/v1/dispositivi", {"nome": "Telefono"}, content_type=JSON).json()
    client.post(f"/api/v1/dispositivi/{telefono['id']}/revoca")
    assert Client().get(vecchio).status_code == 404
    nuovo = _indirizzo(genitore)
    assert nuovo != vecchio and Client().get(nuovo).status_code == 200
    assert Client().get(di_un_altro).status_code == 200
    # Again only at a new revocation.
    client = _client(genitore)
    client.post(f"/api/v1/dispositivi/{telefono['id']}/revoca")
    assert _indirizzo(genitore) == nuovo


def test_il_calendario_cambia_con_la_password(capo, leo, genitore):
    vecchio = _indirizzo(leo)
    link = _genera(capo, leo).json()["link"]
    assert _cambia(link, leo).status_code == 200
    assert Client().get(vecchio).status_code == 404

    vecchio = _indirizzo(genitore)
    utente = User.objects.get(pk=genitore.utente_id)
    utente.save()  # nothing about the password
    assert utente.check_password("x") and _indirizzo(genitore) == vecchio
    client = _client(genitore)
    cambiata = client.post(
        "/_allauth/browser/v1/account/password/change",
        {"current_password": "x", "new_password": PASSWORD},
        content_type=JSON,
    )
    assert cambiata.status_code == 200, cambiata.content
    assert Client().get(vecchio).status_code == 404
    # Who never asked for the address does not get one.
    capo.utente.set_password(PASSWORD)
    capo.utente.save()
    assert not CalendarioPersonale.objects.filter(utente=capo.utente).exists()


def test_il_calendario_e_spento_per_chi_non_ha_piu_soci(genitore, ragazza, estraneo, csq):
    indirizzi = {chi.pk: _indirizzo(chi) for chi in (genitore, ragazza, estraneo, csq)}
    assert Client().get(indirizzi[estraneo.pk]).status_code == 404
    Appartenenza.objects.filter(persona=ragazza).update(data_fine=date.today())
    assert Client().get(indirizzi[ragazza.pk]).status_code == 404
    assert Client().get(indirizzi[genitore.pk]).status_code == 404
    assert Client().get(indirizzi[csq.pk]).status_code == 200


def test_dispositivo_di_un_altro_non_tocca_il_mio_calendario(genitore, capo, capogruppo):
    mio = _indirizzo(capo)
    altro = Dispositivo.objects.create(utente=genitore.utente, nome="Telefono")
    assert _client(capogruppo).post(f"/api/v1/dispositivi/{altro.pk}/revoca").status_code == 200
    assert Client().get(mio).status_code == 200


# --- Secrets follow no new address -----------------------------------------------------------


def test_la_chiave_dell_ia_non_segue_un_indirizzo_nuovo(capogruppo, settings):
    from cryptography.fernet import Fernet

    settings.QDC_CHIAVE_SEGRETI = Fernet.generate_key().decode()
    client = _client(capogruppo)

    def salva(indirizzo, chiave=""):
        return client.put(
            "/api/v1/impostazioni/ia",
            {"servizio": "openai", "indirizzo": indirizzo, "modello": "m", "chiave": chiave},
            content_type=JSON,
        )

    assert salva("https://uno.example.invalid/v1", "sk-1").json()["chiave_salvata"] is True
    assert salva("https://uno.example.invalid/v1").json()["chiave_salvata"] is True
    assert salva("https://due.example.invalid/v1").json()["chiave_salvata"] is False
    for vietato in (
        "http://due.example.invalid/v1",
        "http://localhost.example.invalid",
        "https://",
    ):
        assert salva(vietato, "sk-2").status_code == 400
    assert salva("http://localhost:11434/v1", "sk-2").json()["chiave_salvata"] is True


def test_la_password_della_posta_non_segue_un_server_nuovo(tecnico, settings):
    from cryptography.fernet import Fernet

    settings.QDC_CHIAVE_SEGRETI = Fernet.generate_key().decode()
    client = _client(tecnico)

    def salva(host, password=""):
        risposta = client.put(
            "/api/v1/impostazioni/smtp",
            {
                "modo": "SMTP", "host": host, "porta": 587, "sicurezza": "STARTTLS",
                "utente": "u", "password": password, "mittente": "", "gmail_client_id": "",
            },
            content_type=JSON,
        )  # fmt: skip
        assert risposta.status_code == 200, risposta.content
        return bool(Impostazioni.carica().smtp_password)

    assert salva("smtp.uno.invalid", "segreta") is True
    assert salva("SMTP.uno.invalid") is True
    assert salva("smtp.due.invalid") is False
