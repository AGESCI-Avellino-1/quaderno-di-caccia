"""Looking at the app as someone else, view only, for the capigruppo (DEC-528)."""

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.accounts import gestione
from apps.impersonazione.models import Impersonazione, Visione
from apps.permessi import policy
from apps.permessi.models import AccessoDatoSensibile, Categoria, registra_accessi

pytestmark = pytest.mark.django_db


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _guarda(client, persona, ruolo=""):
    return client.post(
        "/api/v1/visione",
        {"persona_id": persona.pk, "ruolo": ruolo},
        content_type="application/json",
    )


def test_solo_i_capigruppo(capogruppo, capo, csq, ragazza, genitore, estraneo):
    assert policy.puo_vedere_come(capogruppo.utente, ragazza)
    assert not policy.puo_vedere_come(capogruppo.utente, capogruppo)  # not oneself
    for chi in (capo, csq, ragazza, estraneo):
        assert not policy.puo_vedere_come(chi.utente)
        assert _guarda(_client(chi), ragazza).status_code == 403
        assert _client(chi).get("/api/v1/visione/ruoli").status_code == 403
    assert _client(capogruppo).get("/api/v1/io").json()["puo_vedere_come"]
    assert not _client(capo).get("/api/v1/io").json()["puo_vedere_come"]


def test_si_guarda_come_l_altro_senza_salvare_niente(capogruppo, ragazza, reparto):
    client = _client(capogruppo)
    assert _guarda(client, ragazza).status_code == 201
    io = client.get("/api/v1/io").json()
    assert io["persona"]["id"] == ragazza.pk and io["capo"] is False
    assert io["impersonazione"]["solo_visione"] is True
    assert io["impersonazione"]["impersonato"] == "Giulia Esploratrice"
    assert client.get("/api/v1/eventi").status_code == 200
    # Every write is refused by the server, whatever it is.
    for risposta in (
        client.put("/api/v1/io/telefono", {}, content_type="application/json"),
        client.post(
            f"/api/v1/persone/{ragazza.pk}/progressione/mete",
            {"testo": "x"},
            content_type="application/json",
        ),
        client.post("/api/v1/impersonazione", {}, content_type="application/json"),
        client.post("/api/v1/visione", {}, content_type="application/json"),
    ):
        assert risposta.status_code == 403
        assert risposta.json()["codice"] == "solo_visione"
    # Downloads kept on the device stay out, like impersonation.
    assert client.get("/api/v1/dispositivi").status_code == 403
    # "Torna a te".
    assert client.post("/api/v1/impersonazione/fine").status_code == 200
    io = client.get("/api/v1/io").json()
    assert io["persona"]["id"] == capogruppo.pk and io["impersonazione"] is None
    visione = Visione.objects.get()
    assert visione.finita_il is not None and visione.nome_persona == "Giulia Esploratrice"
    # Nothing in the person's own list: nothing was done in their name.
    assert not Impersonazione.objects.exists()


def test_una_persona_senza_account(capogruppo, genitrice_senza_account, ragazza):
    client = _client(capogruppo)
    assert _guarda(client, genitrice_senza_account).status_code == 201
    io = client.get("/api/v1/io").json()
    assert io["persona"]["id"] == genitrice_senza_account.pk
    assert ragazza.pk in [t["id"] if isinstance(t, dict) else t for t in io["tutelati"]]
    # The stand-in account is nobody's: never listed, never impersonated.
    sostituto = policy.EMAIL_VISIONE
    assert sostituto not in [u["email"] for u in gestione.elenco()]
    from apps.accounts.models import User

    assert not policy.puo_impersonare(capogruppo.utente, User.objects.get(email=sostituto))
    assert not User.objects.get(email=sostituto).has_usable_password()


def test_ruoli_con_persone_di_esempio(capogruppo, csq, ragazza, genitore, reparto):
    ruoli = {r["chiave"]: r for r in _client(capogruppo).get("/api/v1/visione/ruoli").json()}
    assert {e["persona_id"] for e in ruoli["eg"]["esempi"]} == {ragazza.pk, csq.pk}
    assert [e["persona_id"] for e in ruoli["csq"]["esempi"]] == [csq.pk]
    assert genitore.pk in [e["persona_id"] for e in ruoli["genitore"]["esempi"]]
    assert _guarda(_client(capogruppo), csq, "Capo squadriglia").status_code == 201
    assert Visione.objects.get().ruolo == "Capo squadriglia"
    trovate = _client(capogruppo).get("/api/v1/visione/persone?cerca=giul").json()
    assert [p["persona_id"] for p in trovate] == [ragazza.pk]


def test_registri(capogruppo, capo, ragazza, rf):
    client = _client(capogruppo)
    _guarda(client, ragazza)
    assert [v["persona"] for v in _client(capo).get("/api/v1/visioni").json()] == [
        "Giulia Esploratrice"
    ]
    assert _client(ragazza).get("/api/v1/impersonazioni/mie").json() == []
    # A read of sensitive data while looking stays under the capogruppo.
    richiesta = rf.get("/")
    richiesta.auth = ragazza.utente
    richiesta.impersonatore = capogruppo.utente
    registra_accessi(richiesta, [ragazza], Categoria.SANITARIE, "LETTURA")
    accesso = AccessoDatoSensibile.objects.get()
    assert accesso.utente == capogruppo.utente


def test_finisce_da_sola_o_se_non_e_piu_capogruppo(capogruppo, ragazza):
    client = _client(capogruppo)
    _guarda(client, ragazza)
    Visione.objects.update(scade_il=timezone.now() - timedelta(seconds=1))
    assert client.get("/api/v1/io").json()["persona"]["id"] == capogruppo.pk
    _guarda(client, ragazza)
    from apps.organizzazione.models import Incarico

    Incarico.objects.filter(persona=capogruppo).update(data_fine=timezone.localdate())
    assert client.get("/api/v1/io").json()["persona"]["id"] == capogruppo.pk
