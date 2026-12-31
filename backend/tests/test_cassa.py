"""Cash book: boxes, movements, reversals, cash checks, refunds, fee payments,
Modello D totals (DEC-11, DEC-85…DEC-88).

Movements are dated in the past year 2025/26 (memberships start on 1 October 2025).
"""

import base64
from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.test import Client

from apps.accounts.models import User
from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
from apps.cassa import servizi
from apps.cassa.catalogo import TRATTENUTA_PAYPAL, catalogo, voce_quota, voce_rimborsi
from apps.cassa.models import Cassa, Movimento, SpesaAnticipata, TipoCassa, TipoMovimento
from apps.core.anno import AnnoAssociativo
from apps.impostazioni.posta import SEMPRE
from apps.organizzazione.models import Composizione, Incarico, RuoloIncarico, TipoUnita, Unita
from apps.permessi import policy
from apps.quote import servizi as quote
from apps.quote.models import CategoriaQuota, Destinatari, MetodoPagamento, Quota, TipoQuota
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db

ANNO = AnnoAssociativo(2026)
GENNAIO = date(2026, 1, 15)
SPESA = catalogo().cerca("U", "A.1").id  # materials
JPEG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 20).decode()


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi if isinstance(chi, User) else chi.utente)
    return client


def _post(chi, url, dati=None):
    return _client(chi).post(url, dati or {}, content_type="application/json")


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
        saldo_iniziale=Decimal("50"),
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def clan(gruppo):
    return Unita.objects.create(
        gruppo=gruppo, nome="Hirpinia", tipo=TipoUnita.CLAN_FUOCO, composizione=Composizione.MISTA
    )


@pytest.fixture
def contanti_clan(clan):
    return Cassa.objects.create(
        nome="Contanti clan",
        tipo=TipoCassa.CONTANTI,
        unita=clan,
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def tesoriere_rs(clan):
    persona = crea_persona("Rita", "Rover", "rita@example.invalid", data_nascita=nato_anni_fa(19))
    Appartenenza.objects.create(
        persona=persona, unita=clan, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    Incarico.objects.create(
        persona=persona, ruolo=RuoloIncarico.TESORIERE_UNITA, unita=clan, data_inizio=INIZIO_ANNO
    )
    return persona


@pytest.fixture
def staff(reparto, coca):
    persona = crea_capo("Elena", "Staff", "staff@example.invalid")
    Incarico.objects.create(
        persona=persona, ruolo=RuoloIncarico.STAFF, unita=reparto, data_inizio=INIZIO_ANNO
    )
    return persona


def _uscita(cassa, importo="20", utente=None, **campi):
    return servizi.registra(
        cassa=cassa,
        tipo=TipoMovimento.USCITA,
        data=campi.pop("data", GENNAIO),
        importo=Decimal(importo),
        descrizione=campi.pop("descrizione", "Cancelleria"),
        voce_id=campi.pop("voce_id", SPESA),
        utente=utente,
        **campi,
    )


# --- Catalog -----------------------------------------------------------------------------------


def test_catalogo_voci_scout_o_ministeriali():
    voci = catalogo().voci
    assert not any(v.riga == "A.5" and v.lato == "E" for v in voci)  # 5x1000: grey
    assert not any(v.riga == "A.4" and v.lato == "U" for v in voci)  # staff: grey
    assert voce_quota("MENSILE").riga == "A.2"
    assert voce_rimborsi().nome == "Rimborsi spese volontari"


# --- Movements and balances --------------------------------------------------------------------


def test_saldi_con_uscite_giroconti_e_storni(banca, contanti, capogruppo, reparto):
    _uscita(contanti, "20")
    servizi.registra(
        cassa=banca,
        tipo=TipoMovimento.GIROCONTO,
        data=GENNAIO,
        importo=Decimal("100"),
        descrizione="Prelievo per la cassa del reparto",
        cassa_destinazione=contanti,
        unita=reparto,
        utente=capogruppo.utente,
    )
    assert contanti.saldo() == Decimal("130")
    assert banca.saldo() == Decimal("900")
    sbagliata = _uscita(contanti, "15")
    servizi.storna(sbagliata, capogruppo.utente, "Importo sbagliato")
    assert contanti.saldo() == Decimal("130")
    with pytest.raises(ValidationError, match="già stornato"):
        servizi.storna(sbagliata, capogruppo.utente, "Di nuovo")
    with pytest.raises(ValidationError, match="motivo"):
        servizi.storna(_uscita(contanti, "1"), capogruppo.utente, " ")


def test_regole_dei_movimenti(banca, contanti, reparto):
    with pytest.raises(ValidationError, match="voce"):
        _uscita(contanti, voce_id=voce_quota("GRUPPO").id)  # an income category
    with pytest.raises(ValidationError, match="futuro"):
        _uscita(contanti, data=date(2999, 1, 1))
    with pytest.raises(ValidationError, match="saldo iniziale"):
        _uscita(contanti, data=date(2025, 9, 1))
    with pytest.raises(ValidationError, match="positivo"):
        _uscita(contanti, "-5")
    cassa = Cassa(nome="X", tipo=TipoCassa.BANCA, unita=reparto, data_saldo_iniziale=INIZIO_ANNO)
    with pytest.raises(ValidationError, match="unità si indicano sui movimenti"):
        cassa.full_clean()


def test_contanti_sempre_dell_unita_della_cassa(contanti, clan):
    movimento = _uscita(contanti, unita=clan)
    assert movimento.unita == contanti.unita


def test_uscita_senza_giustificativo_segnalata(contanti):
    senza = _uscita(contanti)
    con = _uscita(contanti, giustificativo=servizi.giustificativo_da_testo(JPEG))
    assert senza.senza_giustificativo and not con.senza_giustificativo
    assert con.giustificativo.name.endswith(".jpg")
    with pytest.raises(ValidationError, match="foto"):
        servizi.giustificativo_da_testo(base64.b64encode(b"<html>").decode())


def test_trattenuta_paypal_senza_giustificativo_non_segnalata(contanti):
    trattenuta = _uscita(contanti, "2.46", voce_id=TRATTENUTA_PAYPAL)
    assert not trattenuta.senza_giustificativo


def test_verifica_con_differenza_registra_la_rettifica(contanti, capo):
    _uscita(contanti, "20")
    with pytest.raises(ValidationError, match="differisce di -5,00 €"):
        servizi.verifica(
            contanti, data=GENNAIO, saldo_contato=Decimal("25"), motivo="", utente=capo.utente
        )
    esito = servizi.verifica(
        contanti,
        data=GENNAIO,
        saldo_contato=Decimal("25"),
        motivo="Resto sbagliato",
        utente=capo.utente,
    )
    assert esito.saldo_app == Decimal("30") and esito.differenza == Decimal("-5")
    assert esito.rettifica.tipo == TipoMovimento.RETTIFICA
    with pytest.raises(ValidationError, match="nuova verifica"):
        servizi.storna(esito.rettifica, capo.utente, "Errore")
    assert contanti.saldo() == Decimal("25")
    pari = servizi.verifica(
        contanti, data=GENNAIO, saldo_contato=Decimal("25"), motivo="", utente=capo.utente
    )
    assert pari.rettifica is None


# --- Refunds to capi (DEC-86) ------------------------------------------------------------------


def test_spesa_anticipata_diventa_uscita_al_rimborso(contanti, staff, capo, reparto):
    spesa = SpesaAnticipata.objects.create(
        capo=staff, data=GENNAIO, importo=Decimal("12.50"), descrizione="Corde", unita=reparto
    )
    assert contanti.saldo() == Decimal("50")  # nothing yet
    movimento = servizi.rimborsa(spesa, contanti, capo.utente, GENNAIO)
    assert movimento.voce_nome == "Rimborsi spese volontari"
    assert contanti.saldo() == Decimal("37.50")
    with pytest.raises(ValidationError, match="già stata rimborsata"):
        servizi.rimborsa(spesa, contanti, capo.utente, GENNAIO)


# --- Fee payments enter by themselves ----------------------------------------------------------


@pytest.fixture
def quote_ragazza(reparto, ragazza):
    censimento = TipoQuota.objects.create(
        nome="Censimento",
        categoria=CategoriaQuota.CENSIMENTO,
        anno=2026,
        importo=Decimal("40"),
        destinatari=Destinatari.TUTTI,
        scadenza=date(2025, 11, 30),
    )
    mensile = TipoQuota.objects.create(
        nome="Mensile",
        categoria=CategoriaQuota.MENSILE,
        anno=2026,
        importo=Decimal("10"),
        destinatari=Destinatari.RAGAZZI,
        mesi=[10],
        giorno_scadenza=10,
    )
    quote.emetti(censimento, oggi=GENNAIO)
    quote.emetti(mensile, oggi=GENNAIO)
    return Quota.objects.get(tipo=censimento, persona=ragazza), Quota.objects.get(
        tipo=mensile, persona=ragazza
    )


def _paga(righe, metodo, utente, **campi):
    return quote.registra_pagamento(
        data=GENNAIO,
        metodo=metodo,
        versato_da="Mario Genitore",
        righe=[quote.Riga(q, Decimal(i)) for q, i in righe],
        utente=utente,
        **campi,
    )


def test_pagamento_in_contanti_nella_cassa_dell_unita_per_voce(
    quote_ragazza, banca, contanti, staff, reparto
):
    censimento, mensile = quote_ragazza
    pagamento = _paga([(censimento, "40"), (mensile, "10")], MetodoPagamento.CONTANTI, staff.utente)
    movimenti = {m.voce_id: m for m in pagamento.movimenti.all()}
    assert set(movimenti) == {voce_quota("CENSIMENTO").id, voce_quota("MENSILE").id}
    assert all(m.cassa == contanti and m.unita == reparto for m in movimenti.values())
    assert contanti.saldo() == Decimal("100")
    quote.annulla_pagamento(pagamento, staff.utente, "Errore")
    assert contanti.saldo() == Decimal("50")
    assert Movimento.objects.filter(storno_di__isnull=False).count() == 2


def test_bonifico_nel_conto_e_cassa_scelta(quote_ragazza, banca, contanti, staff):
    censimento, mensile = quote_ragazza
    _paga([(censimento, "40")], MetodoPagamento.BONIFICO, staff.utente)
    assert banca.saldo() == Decimal("1040")
    _paga([(mensile, "10")], MetodoPagamento.CONTANTI, staff.utente, cassa=banca)
    assert banca.saldo() == Decimal("1050")


def test_modello_d(quote_ragazza, banca, contanti, staff, capo):
    censimento, _ = quote_ragazza
    _paga([(censimento, "40")], MetodoPagamento.BONIFICO, staff.utente)
    _uscita(contanti, "20")
    servizi.verifica(
        contanti, data=GENNAIO, saldo_contato=Decimal("29"), motivo="Ammanco", utente=capo.utente
    )
    totali = servizi.modello_d(ANNO)
    righe = {(r["lato"], r["riga"]): r["totale"] for r in totali["righe"]}
    assert righe[("E", "A.1")] == Decimal("40")
    assert righe[("U", "A.1")] == Decimal("20")
    # The shortfall is an outflow in A.5 (DEC-469).
    assert righe[("U", "A.5")] == Decimal("1")
    assert totali["entrate"] == Decimal("40") and totali["uscite"] == Decimal("21")
    assert totali["rettifiche"] == Decimal("-1")


# --- Who sees and does what ------------------------------------------------------------------


def test_chi_registra_e_chi_vede(
    banca, contanti, contanti_clan, capo, capogruppo, staff, tesoriere_rs, ragazza, clan, reparto
):
    from apps.permessi import policy

    assert policy.puo_registrare_in_cassa(capo.utente, contanti)  # capo unità
    assert not policy.puo_registrare_in_cassa(staff.utente, contanti)
    assert policy.puo_registrare_in_cassa(tesoriere_rs.utente, contanti_clan)
    assert not policy.puo_registrare_in_cassa(tesoriere_rs.utente, contanti)
    assert policy.puo_registrare_in_cassa(capogruppo.utente, contanti_clan)
    assert policy.puo_registrare_in_cassa(capo.utente, banca)  # for the reparto only
    assert policy.puo_registrare_movimenti(capo.utente, reparto.pk)
    assert not policy.puo_registrare_movimenti(capo.utente, clan.pk)
    assert not policy.puo_registrare_movimenti(capo.utente, None)  # group movements
    assert policy.unita_cassa_visibili(staff.utente) is None  # the Co.Ca. sees all
    assert policy.unita_cassa_visibili(tesoriere_rs.utente) == {clan.pk}
    assert not policy.puo_vedere_cassa(ragazza.utente)


def test_api_movimento_offline_con_foto_e_visibilita(
    banca, contanti, contanti_clan, capo, tesoriere_rs, ragazza, reparto, clan
):
    corpo = {
        "cassa_id": banca.pk,
        "tipo": "USCITA",
        "data": "2026-01-15",
        "importo": "30.00",
        "descrizione": "Benzina uscita",
        "voce_id": catalogo().cerca("U", "A.2").id,
        "unita_id": reparto.pk,
        "giustificativo": JPEG,
    }
    risposta = _post(capo, "/api/v1/movimenti", corpo)
    assert risposta.status_code == 201, risposta.content
    movimento = risposta.json()
    assert movimento["ha_giustificativo"] and not movimento["senza_giustificativo"]
    assert _post(capo, "/api/v1/movimenti", {**corpo, "unita_id": clan.pk}).status_code == 403
    assert _post(ragazza, "/api/v1/movimenti", corpo).status_code == 403

    _uscita(contanti_clan, "5", descrizione="Spesa clan")
    del_rs = _client(tesoriere_rs).get("/api/v1/movimenti?anno=2026").json()
    assert [m["descrizione"] for m in del_rs] == ["Spesa clan"]
    casse = {c["nome"]: c for c in _client(tesoriere_rs).get("/api/v1/casse").json()}
    assert casse["Conto bancario"]["saldo"] is None  # the shared account's balance
    assert casse["Contanti clan"]["saldo"] == "-5.00"
    assert "Contanti reparto" not in casse
    assert _client(tesoriere_rs).get("/api/v1/modello-d?anno=2026").status_code == 403

    foto = _client(capo).get(f"/api/v1/movimenti/{movimento['id']}/giustificativo")
    assert foto.status_code == 200
    vietata = _client(tesoriere_rs).get(f"/api/v1/movimenti/{movimento['id']}/giustificativo")
    assert vietata.status_code == 404


def test_api_storno_di_un_incasso_di_quote_no(quote_ragazza, banca, staff, capogruppo):
    censimento, _ = quote_ragazza
    pagamento = _paga([(censimento, "40")], MetodoPagamento.BONIFICO, staff.utente)
    movimento = pagamento.movimenti.get()
    risposta = _post(capogruppo, f"/api/v1/movimenti/{movimento.pk}/storno", {"motivo": "x"})
    assert risposta.status_code == 400
    assert "annulla il pagamento" in risposta.json()["detail"]


def test_api_spese_anticipate(contanti, staff, capo, reparto):
    risposta = _post(
        staff,
        "/api/v1/spese-anticipate",
        {"data": "2026-01-15", "importo": "8.00", "descrizione": "Nastro", "unita_id": reparto.pk},
    )
    assert risposta.status_code == 201, risposta.content
    spesa = risposta.json()
    assert spesa["stato"] == "da_rimborsare" and not spesa["puo_rimborsare"]
    da_capo = _client(capo).get("/api/v1/spese-anticipate").json()
    assert da_capo[0]["puo_rimborsare"]
    fatto = _post(
        capo, f"/api/v1/spese-anticipate/{spesa['id']}/rimborsa", {"cassa_id": contanti.pk}
    )
    assert fatto.json()["stato"] == "rimborsata"
    assert contanti.saldo() == Decimal("42")


def test_chi_ha_registrato_annulla_finche_non_c_e_una_verifica(
    quote_ragazza, contanti, staff, capo
):
    from apps.permessi import policy

    censimento, mensile = quote_ragazza
    primo = _paga([(censimento, "40")], MetodoPagamento.CONTANTI, staff.utente)
    assert policy.puo_annullare_pagamento(staff.utente, primo)
    assert not policy.puo_annullare_pagamento(capo.utente, primo)  # not theirs
    servizi.verifica(
        contanti, data=GENNAIO, saldo_contato=contanti.saldo(GENNAIO), motivo="", utente=capo.utente
    )
    assert not policy.puo_annullare_pagamento(staff.utente, primo)


def test_pagamenti_registrati_prima_delle_casse(quote_ragazza, staff, capogruppo, reparto):
    censimento, _ = quote_ragazza
    vecchio = _paga([(censimento, "40")], MetodoPagamento.CONTANTI, staff.utente)
    assert not vecchio.movimenti.exists()  # no box yet
    contanti = Cassa.objects.create(
        nome="Contanti", tipo=TipoCassa.CONTANTI, unita=reparto, data_saldo_iniziale=INIZIO_ANNO
    )
    url = "/api/v1/pagamenti-fuori-prima-nota"
    assert _client(staff).get(url).status_code == 403
    assert _client(capogruppo).get(url).json() == {"pagamenti": 1, "importo": "40.00"}
    assert _post(capogruppo, url, {}).json() == {"riportati": 1}
    assert contanti.saldo() == Decimal("40")
    assert vecchio.movimenti.get().data == GENNAIO
    assert _post(capogruppo, url, {}).json() == {"riportati": 0}


# --- Expenses to refund: menu and alerts (DEC-379, DEC-385, DEC-386) -----------------------------


@pytest.fixture
def tesoriere_reparto(reparto, coca):
    capo_t = crea_capo("Tea", "Tesoriera", "tea@example.invalid")
    Incarico.objects.create(
        persona=capo_t, ruolo=RuoloIncarico.TESORIERE_UNITA, unita=reparto, data_inizio=INIZIO_ANNO
    )
    return capo_t


@pytest.fixture
def tesoriere_gruppo(gruppo, coca):
    capo_t = crea_capo("Gino", "Tesoriere", "gino@example.invalid")
    Incarico.objects.create(
        persona=capo_t, ruolo=RuoloIncarico.TESORIERE_GRUPPO, gruppo=gruppo, data_inizio=INIZIO_ANNO
    )
    return capo_t


def _spesa(unita=None, capo=None):
    return SpesaAnticipata.objects.create(
        capo=capo or crea_capo("Paga", "Tutto", "paga@example.invalid"),
        data=GENNAIO,
        importo=Decimal("12.50"),
        descrizione="Corde",
        unita=unita,
    )


def _da_avvisare(unita=None):
    return {p.pk for p in policy.da_avvisare_per_spesa(unita.pk if unita else None)}


def test_avviso_al_tesoriere_dell_unita_non_al_capo_unita(
    capo, tesoriere_reparto, tesoriere_gruppo, capogruppo, reparto
):
    assert _da_avvisare(reparto) == {tesoriere_reparto.pk}


def test_senza_tesoriere_avviso_al_capo_unita(capo, tesoriere_gruppo, reparto):
    assert _da_avvisare(reparto) == {capo.pk}


def test_tesoriere_ragazzo_non_avvisato(tesoriere_rs, tesoriere_gruppo, capogruppo, clan):
    # They cannot see it (DEC-386): with no capo unità, on to the group.
    assert _da_avvisare(clan) == {tesoriere_gruppo.pk}
    Incarico.objects.create(
        persona=capogruppo, ruolo=RuoloIncarico.CAPO_UNITA, unita=clan, data_inizio=INIZIO_ANNO
    )
    assert _da_avvisare(clan) == {capogruppo.pk}


def test_spesa_del_gruppo_ai_tesorieri_o_ai_capigruppo(capo, capogruppo, gruppo, coca):
    assert _da_avvisare() == {capogruppo.pk}
    tesoriere = crea_capo("Gino", "Tesoriere", "gino@example.invalid")
    Incarico.objects.create(
        persona=tesoriere,
        ruolo=RuoloIncarico.TESORIERE_GRUPPO,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    assert _da_avvisare() == {tesoriere.pk}


def test_capo_in_attesa_non_avvisato(capo, tesoriere_reparto, tesoriere_gruppo, reparto):
    tesoriere_reparto.codice_socio = "9000000001"
    tesoriere_reparto.save(update_fields=["codice_socio"])
    assert _da_avvisare(reparto) == {capo.pk}


def test_registrare_una_spesa_avvisa_con_email_sempre_inviata(
    staff, tesoriere_reparto, reparto, mailoutbox, django_capture_on_commit_callbacks, monkeypatch
):
    avvisati = []
    monkeypatch.setattr(servizi, "notifica", lambda *a: avvisati.append(a))
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _post(
            staff,
            "/api/v1/spese-anticipate",
            {
                "data": "2026-01-15",
                "importo": "8.00",
                "descrizione": "Nastro",
                "unita_id": reparto.pk,
            },
        )
    assert risposta.status_code == 201, risposta.content
    assert [m.to for m in mailoutbox] == [[tesoriere_reparto.utente.email]]
    assert "Nastro" in mailoutbox[0].body
    assert "spesa_da_rimborsare" in SEMPRE
    categoria, persone, titolo, percorso = avvisati[0]
    # Read on a locked phone: no name, no amount.
    assert titolo == "Spesa da rimborsare" and percorso == "/spese-da-rimborsare"
    assert [p.pk for p in persone] == [tesoriere_reparto.pk]


def test_voce_e_contatore_solo_per_chi_rimborsa(
    capo,
    staff,
    tesoriere_reparto,
    tesoriere_gruppo,
    tesoriere_rs,
    ragazza,
    genitore,
    estraneo,
    reparto,
    clan,
):
    _spesa(reparto, capo=staff)
    _spesa(clan, capo=staff)
    _spesa(capo=staff)
    respinta = _spesa(reparto, capo=staff)
    servizi.respingi(respinta, "Doppia")

    def profilo(chi):
        dati = _client(chi).get("/api/v1/io").json()
        return dati["rimborsa_spese"], dati["spese_da_rimborsare"]

    assert profilo(tesoriere_reparto) == (True, 1)
    assert profilo(capo) == (True, 1)  # capo unità of the reparto
    assert profilo(tesoriere_gruppo) == (True, 3)
    for chi in (staff, tesoriere_rs, ragazza, genitore, estraneo):
        assert profilo(chi) == (False, 0)


def test_tesoriere_ragazzo_non_rimborsa_le_spese_dei_capi(tesoriere_rs, contanti_clan, staff, clan):
    spesa = _spesa(clan, capo=staff)
    assert _client(tesoriere_rs).get("/api/v1/spese-anticipate").json() == []
    risposta = _post(
        tesoriere_rs,
        f"/api/v1/spese-anticipate/{spesa.pk}/rimborsa",
        {"cassa_id": contanti_clan.pk},
    )
    assert risposta.status_code == 404


def test_correggere_il_saldo_iniziale_dopo_i_movimenti(contanti, capogruppo, capo):
    """DEC-491: with a reason; never the date, never after a cash check."""
    _uscita(contanti, "10")
    url = f"/api/v1/casse/{contanti.pk}"
    corpo = {
        "nome": contanti.nome,
        "tipo": "CONTANTI",
        "unita_id": contanti.unita_id,
        "saldo_iniziale": "0",
        "data_saldo_iniziale": str(contanti.data_saldo_iniziale),
    }
    client = _client(capogruppo)
    risposta = client.put(url, corpo, content_type="application/json")
    assert risposta.status_code == 400 and "perché" in risposta.json()["detail"]
    altra_data = {**corpo, "data_saldo_iniziale": "2025-10-02", "motivo_saldo": "x"}
    assert client.put(url, altra_data, content_type="application/json").status_code == 400
    risposta = client.put(
        url, {**corpo, "motivo_saldo": "Contato due volte"}, content_type="application/json"
    )
    assert risposta.status_code == 200, risposta.content
    contanti.refresh_from_db()
    assert contanti.saldo() == Decimal("-10") and contanti.motivo_saldo_iniziale
    assert risposta.json()["ha_movimenti"]
    servizi.verifica(
        contanti, data=GENNAIO, saldo_contato=Decimal("-10"), motivo="", utente=capo.utente
    )
    risposta = client.put(
        url,
        {**corpo, "saldo_iniziale": "5", "motivo_saldo": "Di nuovo"},
        content_type="application/json",
    )
    assert risposta.status_code == 400 and "verifica" in risposta.json()["detail"]


def test_cancellare_un_movimento_creato_per_errore(contanti, banca, capogruppo, capo, staff):
    """DEC-492: only a reversed one, with its reversal, by the group; the balance stays."""
    sbagliata = _uscita(contanti, "20")
    url = f"/api/v1/movimenti/{sbagliata.pk}/cancella"
    risposta = _post(capogruppo, url, {"motivo": "Cassa sbagliata"})
    assert risposta.status_code == 400 and "stornato" in risposta.json()["detail"]
    storno = servizi.storna(sbagliata, capogruppo.utente, "Errore")
    saldo = contanti.saldo()
    assert _post(staff, url, {"motivo": "x"}).status_code == 403
    assert _post(capogruppo, url, {"motivo": " "}).status_code == 400
    risposta = _post(capogruppo, f"/api/v1/movimenti/{storno.pk}/cancella", {"motivo": "Doppio"})
    assert risposta.status_code == 204
    assert not Movimento.objects.filter(pk__in=[sbagliata.pk, storno.pk]).exists()
    assert contanti.saldo() == saldo


def test_rimborso_cancellato_torna_da_rimborsare(banca, capo, capogruppo):
    spesa = SpesaAnticipata.objects.create(
        capo=capo, data=GENNAIO, importo=Decimal("12"), descrizione="Corde"
    )
    rimborso = servizi.rimborsa(spesa, banca, capogruppo.utente, data=GENNAIO)
    servizi.storna(rimborso, capogruppo.utente, "Cassa sbagliata")
    servizi.cancella(rimborso, "Creato per errore", capogruppo.utente)
    spesa.refresh_from_db()
    assert spesa.rimborso is None


def test_modificare_quello_che_non_tocca_i_conti(contanti, capogruppo, staff, capo):
    """DEC-493: date, description, category, event change with a reason; never amount and
    type; the date stays in its year and never crosses a cash check."""
    from datetime import timedelta

    uscita = _uscita(contanti, "20")
    url = f"/api/v1/movimenti/{uscita.pk}"
    corpo = {
        "motivo": "Data sbagliata",
        "data": str(GENNAIO - timedelta(days=5)),
        "descrizione": "Corde per il campo",
        "voce_id": catalogo().cerca("U", "A.2").id,
        "unita_id": None,
        "evento_id": None,
    }
    assert _client(staff).put(url, corpo, content_type="application/json").status_code == 403
    client = _client(capogruppo)
    risposta = client.put(url, corpo, content_type="application/json")
    assert risposta.status_code == 200, risposta.content
    uscita.refresh_from_db()
    assert (uscita.data, uscita.descrizione, uscita.voce_riga) == (
        GENNAIO - timedelta(days=5),
        "Corde per il campo",
        "A.2",
    )
    assert uscita.importo == Decimal("20") and uscita.unita == contanti.unita
    altro_anno = {**corpo, "data": "2025-09-30"}
    risposta = client.put(url, altro_anno, content_type="application/json")
    assert risposta.status_code == 400 and "anno associativo" in risposta.json()["detail"]
    servizi.verifica(
        contanti, data=GENNAIO, saldo_contato=contanti.saldo(GENNAIO), motivo="", utente=capo.utente
    )
    dopo = {**corpo, "data": str(GENNAIO + timedelta(days=3))}
    risposta = client.put(url, dopo, content_type="application/json")
    assert risposta.status_code == 400 and "verifica" in risposta.json()["detail"]


def test_modificare_anche_la_cassa(contanti, banca, capogruppo, staff):
    """DEC-555: the box with the rest, one reason, the same checks as moving it."""
    from datetime import timedelta

    uscita = _uscita(contanti, "20")
    client = _client(capogruppo)
    url = f"/api/v1/movimenti/{uscita.pk}"
    corpo = {
        "motivo": "Pagata con la carta",
        "data": str(GENNAIO - timedelta(days=2)),
        "descrizione": "Corde",
        "voce_id": catalogo().cerca("U", "A.2").id,
        "unita_id": None,
        "evento_id": None,
        "cassa_id": banca.pk,
    }

    def salva(**altro):
        return client.put(url, {**corpo, **altro}, content_type="application/json")

    prima = (contanti.saldo(), banca.saldo())
    assert _client(staff).put(url, corpo, content_type="application/json").status_code == 403
    risposta = salva()
    assert risposta.status_code == 200, risposta.content
    assert risposta.json()["cassa_id"] == banca.pk
    uscita.refresh_from_db()
    assert (uscita.cassa, uscita.unita, uscita.data) == (banca, None, GENNAIO - timedelta(days=2))
    assert (contanti.saldo(), banca.saldo()) == (prima[0] + 20, prima[1] - 20)
    # Back in the cash box it belongs to the box's unit, whatever the form says.
    assert salva(cassa_id=contanti.pk).status_code == 200
    uscita.refresh_from_db()
    assert (uscita.cassa, uscita.unita) == (contanti, contanti.unita)
    # Without a box, as before.
    assert salva(cassa_id=None).status_code == 200
    uscita.refresh_from_db()
    assert uscita.cassa == contanti
    # A cash check of the arrival box on the new day or later already counts it.
    servizi.verifica(
        banca, data=GENNAIO, saldo_contato=banca.saldo(GENNAIO), motivo="", utente=capogruppo.utente
    )
    risposta = salva()
    assert risposta.status_code == 400 and "verifica" in risposta.json()["detail"]
    assert salva(data=str(GENNAIO + timedelta(days=1))).status_code == 200
    # Now on the bank's side after its check: a day before it, it does not go back.
    risposta = salva(cassa_id=contanti.pk, data=str(GENNAIO - timedelta(days=2)))
    assert risposta.status_code == 200, risposta.content


def test_la_cassa_di_un_giroconto_non_si_cambia(contanti, banca, capogruppo):
    from django.core.exceptions import ValidationError

    giroconto = servizi.registra(
        cassa=banca,
        tipo="GIROCONTO",
        data=GENNAIO,
        importo=Decimal("10"),
        descrizione="Al reparto",
        cassa_destinazione=contanti,
        utente=capogruppo.utente,
    )
    with pytest.raises(ValidationError, match="giroconto"):
        servizi.modifica(
            giroconto,
            motivo="x",
            data=GENNAIO,
            descrizione="Al reparto",
            voce_id="",
            unita=None,
            evento=None,
            cassa=contanti,
        )


# --- Transfers, adjustments and closed boxes --------------------------------------------------


def _movimento(chi, cassa, tipo, importo="10", **altro):
    dati = {
        "cassa_id": cassa.pk,
        "tipo": tipo,
        "data": str(GENNAIO),
        "importo": importo,
        "descrizione": "Prova",
        **altro,
    }
    return _post(chi, "/api/v1/movimenti", dati)


def test_la_rettifica_viene_solo_dalla_verifica(banca, contanti_clan, clan, tesoriere_rs):
    risposta = _movimento(tesoriere_rs, banca, "RETTIFICA", "-500", unita_id=clan.pk)
    assert risposta.status_code == 400 and "verifica" in risposta.json()["detail"]
    assert banca.saldo() == 1000


def test_giroconto_controlla_anche_la_cassa_che_riceve(banca, contanti, capogruppo):
    contanti.data_saldo_iniziale = date(2026, 2, 1)
    contanti.save()
    verso = {"cassa_destinazione_id": contanti.pk}
    prima = _movimento(capogruppo, banca, "GIROCONTO", **verso)
    assert prima.status_code == 400 and "saldo iniziale" in prima.json()["detail"]
    dopo = _movimento(capogruppo, banca, "GIROCONTO", **verso, data="2026-02-01")
    assert dopo.status_code == 201
    contanti.attiva = False
    contanti.save()
    chiusa = _movimento(capogruppo, banca, "GIROCONTO", **verso, data="2026-02-01")
    assert chiusa.status_code == 400 and "non è più attiva" in chiusa.json()["detail"]
    assert banca.saldo() == 990


def test_storno_di_un_giroconto_a_chi_tiene_le_due_casse(capo, capogruppo, contanti, contanti_clan):
    versato = servizi.registra(
        cassa=contanti,
        tipo=TipoMovimento.GIROCONTO,
        data=GENNAIO,
        importo=Decimal("30"),
        descrizione="Al clan",
        cassa_destinazione=contanti_clan,
        utente=capogruppo.utente,
    )
    url = f"/api/v1/movimenti/{versato.pk}/storno"
    assert _post(capo, url, {"motivo": "Ripresi"}).status_code == 403
    assert contanti_clan.saldo() == 30
    assert _post(capogruppo, url, {"motivo": "Errore"}).status_code == 200
    assert contanti_clan.saldo() == 0 and contanti.saldo() == 50


# --- A cash check that no longer matches ------------------------------------------------------

FEBBRAIO = date(2026, 2, 1)


def _superata(chi, cassa):
    return next(
        c["verifica_superata"]
        for c in _client(chi).get("/api/v1/casse").json()
        if c["id"] == cassa.pk
    )


def _verifica(chi, cassa, contato, giorno=FEBBRAIO):
    dati = {"data": str(giorno), "saldo_contato": str(contato), "motivo": "Conta"}
    risposta = _post(chi, f"/api/v1/casse/{cassa.pk}/verifiche", dati)
    assert risposta.status_code == 201, risposta.content


def test_registrato_con_una_data_prima_della_verifica(contanti, capo):
    _verifica(capo, contanti, 50)
    assert _superata(capo, contanti) is None
    risposta = _movimento(capo, contanti, "USCITA", "20", voce_id=SPESA)
    assert risposta.status_code == 201
    assert "verifica del 01/02/2026" in risposta.json()["avviso"]
    assert _superata(capo, contanti) == str(FEBBRAIO)
    # What comes after the check is no news, and does not fix it either.
    dopo = _movimento(capo, contanti, "USCITA", "1", voce_id=SPESA, data="2026-02-03")
    assert dopo.json()["avviso"] is None and _superata(capo, contanti) == str(FEBBRAIO)
    _verifica(capo, contanti, 29, date.today())
    assert _superata(capo, contanti) is None


def test_stornato_un_movimento_prima_della_verifica(contanti, capo):
    uscita = _uscita(contanti, "20")
    _verifica(capo, contanti, 50)  # never spent: the check adjusted it
    risposta = _post(capo, f"/api/v1/movimenti/{uscita.pk}/storno", {"motivo": "Mai fatta"})
    assert risposta.status_code == 200 and "nuova verifica" in risposta.json()["avviso"]
    assert _superata(capo, contanti) == str(FEBBRAIO)


def test_registrato_e_stornato_la_verifica_torna(contanti, capo):
    _verifica(capo, contanti, 50)
    uscita = _movimento(capo, contanti, "USCITA", "20", voce_id=SPESA).json()
    storno = _post(capo, f"/api/v1/movimenti/{uscita['id']}/storno", {"motivo": "Doppia"})
    assert storno.json()["avviso"] is None and _superata(capo, contanti) is None


def test_lo_stesso_giorno_della_verifica(contanti, capo):
    """Spent after counting, that day: the check holds. Reversed what was counted: it does not."""
    prima = _uscita(contanti, "20", data=FEBBRAIO)
    _verifica(capo, contanti, 30)
    dopo = _movimento(capo, contanti, "USCITA", "5", voce_id=SPESA, data=str(FEBBRAIO))
    assert dopo.json()["avviso"] is None and _superata(capo, contanti) is None
    _post(capo, f"/api/v1/movimenti/{prima.pk}/storno", {"motivo": "Errore"})
    assert _superata(capo, contanti) == str(FEBBRAIO)


def test_giroconto_prima_della_verifica_della_cassa_che_riceve(banca, contanti, capogruppo, capo):
    _verifica(capo, contanti, 50)
    risposta = _movimento(capogruppo, banca, "GIROCONTO", cassa_destinazione_id=contanti.pk)
    assert "Contanti reparto" in risposta.json()["avviso"]
    assert _superata(capo, contanti) and _superata(capo, banca) is None


def test_verifica_superata_dove_non_si_vede_il_saldo(banca, contanti_clan, tesoriere_rs):
    servizi.verifica(banca, data=FEBBRAIO, saldo_contato=Decimal(1000), motivo="", utente=None)
    _uscita(banca, "20")
    assert _superata(tesoriere_rs, banca) is None
