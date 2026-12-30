"""Who sees and handles the money (DEC-585…DEC-587): events, unit treasurers who are R/S,
payments cancelled by who recorded them, expenses advanced by the capi. Invented people."""

import base64
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.test import Client

from apps.anagrafica.models import (
    Appartenenza,
    RelazioneTutela,
    RuoloAppartenenza,
    VisibilitaGenitori,
)
from apps.buonacaccia import servizi as servizi_bc
from apps.buonacaccia.models import EventoBuonaCaccia, tipologia_altro
from apps.cassa import servizi as cassa_servizi
from apps.cassa.catalogo import catalogo
from apps.cassa.models import Cassa, SpesaAnticipata, TipoCassa, TipoMovimento
from apps.eventi import servizi as servizi_eventi
from apps.eventi.models import Evento, Livello, TipoEvento
from apps.organizzazione.models import Composizione, Incarico, RuoloIncarico, TipoUnita, Unita
from apps.permessi import policy
from apps.quote import servizi as quote
from apps.quote.models import (
    Agevolazione,
    CategoriaQuota,
    Destinatari,
    MetodoPagamento,
    Quota,
    TipoQuota,
)
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db

ROMA = ZoneInfo("Europe/Rome")
OGGI = date.today()
GENNAIO = date(2026, 1, 15)
JPEG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 20).decode()
PROVVISORIO = "9000000001"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _json(chi, metodo, url, dati=None):
    return getattr(_client(chi), metodo)(
        f"/api/v1{url}", dati or {}, content_type="application/json"
    )


def _quando(giorni: int) -> datetime:
    return datetime.combine(OGGI + timedelta(days=giorni), time(9), ROMA)


def _incarico(persona, ruolo, **dove):
    return Incarico.objects.create(persona=persona, ruolo=ruolo, data_inizio=INIZIO_ANNO, **dove)


def _finisce(persona) -> None:
    """Out of the group since yesterday; the roles stay open on purpose."""
    Appartenenza.objects.filter(persona=persona).update(data_fine=OGGI - timedelta(days=1))


def _in_attesa(persona) -> None:
    persona.codice_socio = PROVVISORIO
    persona.save(update_fields=["codice_socio"])


@pytest.fixture
def clan(gruppo):
    return Unita.objects.create(
        gruppo=gruppo, nome="Hirpinia", tipo=TipoUnita.CLAN_FUOCO, composizione=Composizione.MISTA
    )


def _in_clan(clan, nome, login=None, anni=19):
    persona = crea_persona(nome, "Rover", login, data_nascita=nato_anni_fa(anni))
    Appartenenza.objects.create(
        persona=persona, unita=clan, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    return persona


@pytest.fixture
def tesoriere_rs(clan):
    persona = _in_clan(clan, "Rita", "rita@example.invalid")
    _incarico(persona, RuoloIncarico.TESORIERE_UNITA, unita=clan)
    return persona


@pytest.fixture
def rover(clan):
    return _in_clan(clan, "Piero", "piero@example.invalid")


@pytest.fixture
def capo_clan(clan, coca):
    persona = crea_capo("Carla", "Clan", "carla@example.invalid")
    _incarico(persona, RuoloIncarico.CAPO_UNITA, unita=clan)
    return persona


@pytest.fixture
def senza_servizio(coca):
    return crea_capo("Nino", "Libero", "nino@example.invalid")


@pytest.fixture
def banca(gruppo):
    return Cassa.objects.create(
        nome="Conto bancario",
        tipo=TipoCassa.BANCA,
        saldo_iniziale=Decimal("1000"),
        data_saldo_iniziale=INIZIO_ANNO,
    )


@pytest.fixture
def contanti_clan(clan):
    return Cassa.objects.create(
        nome="Contanti clan",
        tipo=TipoCassa.CONTANTI,
        unita=clan,
        saldo_iniziale=Decimal("70"),
        data_saldo_iniziale=INIZIO_ANNO,
    )


# --- Money of an event (DEC-585) --------------------------------------------------------------


@pytest.fixture
def di_squadriglia(squadriglia, ragazza, csq):
    evento = Evento(
        titolo="Uscita delle Aquile",
        tipo=TipoEvento.USCITA,
        livello=Livello.SQUADRIGLIA,
        squadriglia=squadriglia,
        inizio=_quando(20),
        fine=_quando(21),
    )
    return servizi_eventi.crea(evento, [], csq.utente) or evento


def _quota(giorni=10) -> dict:
    scadenza = (OGGI + timedelta(days=giorni)).isoformat()
    return {"rate": [{"descrizione": "", "importo": "20.00", "scadenza": scadenza}]}


BUDGET = {"quota": "20.00", "contributo": "0.00", "quota_staff": "0.00"}


def test_il_csq_non_tocca_i_soldi_dell_evento(di_squadriglia, csq, ragazza, capo):
    url = f"/eventi/{di_squadriglia.pk}"
    assert policy.puo_gestire_evento(csq.utente, di_squadriglia)  # the event is still theirs
    vista = _client(csq).get(f"/api/v1{url}").json()
    assert vista["puo_gestire"] and not vista["puo_gestire_soldi"]
    assert _json(csq, "put", f"{url}/quota", _quota()).status_code == 403
    assert _json(csq, "put", f"{url}/budget", BUDGET).status_code == 403

    fatta = _json(capo, "put", f"{url}/quota", _quota())
    assert fatta.status_code == 200, fatta.content
    assert fatta.json()["puo_gestire_soldi"]
    assert _json(capo, "put", f"{url}/budget", BUDGET).status_code == 200
    q = Quota.objects.get(tipo__evento=di_squadriglia, persona=ragazza)
    for chi in (csq, ragazza):
        assert _json(chi, "put", f"{url}/quote/{q.pk}", {"importo": "0"}).status_code == 403
        assert _json(chi, "delete", f"{url}/quota").status_code == 403
        assert _client(chi).get(f"/api/v1{url}/quote").status_code == 403
        assert _client(chi).get(f"/api/v1{url}/rendiconto").status_code == 403
    q.refresh_from_db()
    assert q.importo == Decimal("20.00")


def test_con_una_quota_il_csq_non_annulla_l_evento(di_squadriglia, csq, capo):
    url = f"/eventi/{di_squadriglia.pk}"
    assert _client(csq).get(f"/api/v1{url}").json()["puo_annullare"]
    assert _json(capo, "put", f"{url}/quota", _quota()).status_code == 200
    assert not _client(csq).get(f"/api/v1{url}").json()["puo_annullare"]
    assert _json(csq, "post", f"{url}/annulla", {"motivo": "Piove"}).status_code == 403
    assert _client(capo).get(f"/api/v1{url}").json()["puo_annullare"]
    assert _json(capo, "post", f"{url}/annulla", {"motivo": "Piove"}).status_code == 200


def test_chi_gestisce_i_soldi_di_un_evento(
    di_squadriglia, csq, ragazza, genitore, estraneo, capo, capogruppo, senza_servizio
):
    gestisce, vede = policy.puo_gestire_soldi_evento, policy.puo_vedere_soldi_evento
    for chi in (capo, capogruppo):
        assert gestisce(chi.utente, di_squadriglia) and vede(chi.utente, di_squadriglia)
    # Any capo reads, only who manages the event changes.
    assert vede(senza_servizio.utente, di_squadriglia)
    assert not gestisce(senza_servizio.utente, di_squadriglia)
    for chi in (csq, ragazza, genitore, estraneo):
        assert not gestisce(chi.utente, di_squadriglia) and not vede(chi.utente, di_squadriglia)
    _in_attesa(capo)
    assert not gestisce(capo.utente, di_squadriglia) and not vede(capo.utente, di_squadriglia)
    _finisce(capogruppo)
    assert not gestisce(capogruppo.utente, di_squadriglia)
    assert not vede(capogruppo.utente, di_squadriglia)


def _su_buonacaccia(chi):
    evento = Evento(
        titolo="Route di Pasqua", tipo=TipoEvento.CAMPO, inizio=_quando(30), fine=_quando(32)
    )
    return servizi_bc.salva_evento(
        evento, EventoBuonaCaccia(tipologia=tipologia_altro()), chi.utente
    )


def _dati_bc(evento, **altri) -> dict:
    return {
        "titolo": evento.titolo,
        "tipo": evento.tipo,
        "inizio": evento.inizio.isoformat(),
        "fine": evento.fine.isoformat(),
        "tipologia_id": evento.buonacaccia.tipologia_id,
        **altri,
    }


def test_su_buonacaccia_la_quota_non_si_fissa_sull_evento(capo, ragazza):
    evento = _su_buonacaccia(capo)
    risposta = _json(capo, "put", f"/eventi/{evento.pk}/quota", _quota())
    assert risposta.status_code == 400
    assert "BuonaCaccia" in risposta.json()["detail"]
    assert _json(capo, "delete", f"/eventi/{evento.pk}/quota").status_code == 400
    servizi_bc.iscrivi(
        evento,
        ragazza,
        capo.utente,
        iscritto_il=OGGI,
        stato="AMMESSO",
        importo=Decimal("30"),
        scadenza_quota=OGGI + timedelta(days=5),
    )
    evento = Evento.objects.get(pk=evento.pk)
    # With the fee of a registration it was a crash.
    assert _json(capo, "put", f"/eventi/{evento.pk}/quota", _quota()).status_code == 400
    assert _json(capo, "delete", f"/eventi/{evento.pk}/quota").status_code == 400
    q = Quota.objects.get(tipo__evento=evento)
    url = f"/eventi/{evento.pk}/quote/{q.pk}"
    assert _json(capo, "put", url, {"importo": "0"}).status_code == 400
    q.refresh_from_db()
    assert q.importo == Decimal("30")


def test_chi_crea_un_evento_buonacaccia_e_non_e_capo(rover, capo_clan, ragazza, estraneo):
    evento = _su_buonacaccia(rover)
    servizi_bc.segna_partecipazione(evento, rover, rover.utente)
    url = f"/buonacaccia/eventi/{evento.pk}"
    vista = _client(rover).get(f"/api/v1{url}").json()
    assert vista["puo_modificare"] and not vista["puo_gestire"]
    # Title, dates and page.
    nuovi = _dati_bc(evento, titolo="Route", link="https://buonacaccia.net/event.aspx?e=1")
    fatto = _json(rover, "put", url, nuovi)
    assert fatto.status_code == 200, fatto.content
    assert fatto.json()["titolo"] == "Route"
    # Not who may take part, the form, the money, nor calling the event off for everybody.
    assert _json(rover, "put", url, {**nuovi, "eta_minima": 20}).status_code == 403
    assert _json(rover, "put", url, {**nuovi, "tipo": "USCITA"}).status_code == 403
    assert _json(rover, "put", f"{url}/scheda", {"versione_id": None}).status_code == 403
    del_gruppo = f"/eventi/{evento.pk}"
    assert _json(rover, "put", f"{del_gruppo}/budget", BUDGET).status_code == 403
    assert _json(rover, "put", f"{del_gruppo}/quota", _quota()).status_code == 403
    assert _json(rover, "delete", f"{del_gruppo}/quota").status_code == 403
    assert _client(rover).get(f"/api/v1{del_gruppo}/quote").status_code == 403
    assert _client(rover).get(f"/api/v1{del_gruppo}/rendiconto").status_code == 403
    assert _json(rover, "post", f"{del_gruppo}/annulla", {"motivo": "x"}).status_code == 403
    # The staff of a participant manages all of it.
    assert policy.puo_gestire_evento_buonacaccia(capo_clan.utente, evento)
    assert _json(capo_clan, "put", url, {**nuovi, "eta_minima": 18}).status_code == 200
    for chi in (ragazza, estraneo):
        assert not policy.puo_modificare_evento_buonacaccia(chi.utente, evento)
    _finisce(rover)
    assert not policy.puo_modificare_evento_buonacaccia(rover.utente, evento)


def test_il_capo_che_crea_un_evento_buonacaccia_lo_gestisce_finche_e_capo(senza_servizio):
    evento = _su_buonacaccia(senza_servizio)
    assert policy.puo_gestire_evento_buonacaccia(senza_servizio.utente, evento)
    _in_attesa(senza_servizio)
    assert not policy.puo_gestire_evento_buonacaccia(senza_servizio.utente, evento)
    assert policy.puo_modificare_evento_buonacaccia(senza_servizio.utente, evento)
    _finisce(senza_servizio)
    assert not policy.puo_modificare_evento_buonacaccia(senza_servizio.utente, evento)


def test_iscrizioni_insieme_non_dice_di_chi_e_un_numero(capo, capogruppo, rover, ragazza, clan):
    evento = _su_buonacaccia(rover)
    url = f"/buonacaccia/eventi/{evento.pk}/iscrizioni-insieme"
    for pk in (ragazza.pk, 999999):
        risposta = _json(rover, "post", url, {"persone": [pk], "iscritto_il": OGGI.isoformat()})
        assert risposta.status_code == 403
        assert ragazza.cognome not in risposta.json()["detail"]
    # A capo sees everyone: told who is not of their unit.
    altro = _in_clan(clan, "Lia", anni=17)
    risposta = _json(capo, "post", url, {"persone": [altro.pk], "iscritto_il": OGGI.isoformat()})
    assert risposta.status_code == 403
    assert "Lia Rover" in risposta.json()["detail"]


# --- Unit treasurer who is an R/S (DEC-586) ---------------------------------------------------


def _quota_di(persona, importo="40.00") -> Quota:
    tipo = TipoQuota.objects.create(
        nome="Quota di gruppo",
        categoria=CategoriaQuota.GRUPPO,
        anno=2026,
        importo=Decimal(importo),
        destinatari=Destinatari.TUTTI,
        scadenza=date(2025, 11, 30),
    )
    return Quota.objects.create(
        tipo=tipo,
        persona=persona,
        importo=Decimal(importo),
        periodo=INIZIO_ANNO,
        scadenza=date(2025, 11, 30),
    )


def _agevola(quota, importo="15.00") -> None:
    Agevolazione.objects.create(quota=quota, importo=Decimal(importo), decisa_il=GENNAIO)


def _fratelli(genitore, persona) -> None:
    """A receipt pays the fees of one family."""
    RelazioneTutela.objects.create(tutore=genitore, minore=persona, tipo="GENITORE")


def _paga(righe, chi, metodo=MetodoPagamento.CONTANTI, **altro):
    return quote.registra_pagamento(
        data=GENNAIO,
        metodo=metodo,
        versato_da="Mario Genitore",
        righe=[quote.Riga(q, Decimal(i)) for q, i in righe],
        utente=chi.utente,
        **altro,
    )


def test_il_tesoriere_rs_vede_solo_pagato_e_resta(rover, tesoriere_rs, capo_clan, clan):
    q = _quota_di(rover)
    _agevola(q)
    _paga([(q, "10")], tesoriere_rs)
    url = f"/api/v1/persone/{rover.pk}/quote?anno=2026"
    vista = _client(tesoriere_rs).get(url).json()["quote"][0]
    assert (vista["pagato"], vista["residuo"]) == ("10.00", "15.00")
    nascosti = ("importo", "sconto", "dovuto", "agevolazione")
    assert [vista[c] for c in nascosti] == [None] * 4
    situazione = f"/api/v1/quote/situazione?unita={clan.pk}&anno=2026"
    riga = next(
        r for r in _client(tesoriere_rs).get(situazione).json() if r["persona_id"] == rover.pk
    )
    assert riga["dovuto"] is None
    assert (Decimal(riga["pagato"]), Decimal(riga["residuo"])) == (Decimal("10"), Decimal("15"))
    # The capi and the person see it all, the treasurer their own fees too.
    for chi in (capo_clan, rover):
        intera = _client(chi).get(url).json()["quote"][0]
        assert (intera["importo"], intera["dovuto"]) == ("40.00", "25.00")
        assert intera["agevolazione"]["importo"] == "15.00"
    sua = _quota_di(tesoriere_rs)
    mie = _client(tesoriere_rs).get("/api/v1/mie-quote?anno=2026").json()["quote"]
    assert [(m["id"], m["importo"]) for m in mie] == [(sua.pk, "40.00")]


def test_un_genitore_escluso_dal_figlio_adulto_non_vede_gli_importi(rover, clan):
    genitore = crea_persona("Pia", "Rover", "pia@example.invalid", data_nascita=date(1980, 1, 1))
    RelazioneTutela.objects.create(tutore=genitore, minore=rover, tipo="GENITORE")
    assert policy.vede_importi_quota(genitore.utente, rover)
    VisibilitaGenitori.objects.create(persona=rover, quote=False)
    assert not policy.vede_importi_quota(genitore.utente, rover)


def test_il_tesoriere_rs_non_vede_i_saldi_del_gruppo(
    banca, contanti_clan, tesoriere_rs, capo_clan, senza_servizio, ragazza
):
    cassa_servizi.verifica(
        banca, data=GENNAIO, saldo_contato=Decimal("1000"), motivo="", utente=capo_clan.utente
    )
    casse = {c["nome"]: c for c in _client(tesoriere_rs).get("/api/v1/casse").json()}
    conto = casse["Conto bancario"]
    assert [conto[c] for c in ("saldo", "saldo_iniziale", "crediti")] == [None] * 3
    assert casse["Contanti clan"]["saldo_iniziale"] == "70.00"
    verifiche = "/api/v1/casse/{}/verifiche"
    assert _client(tesoriere_rs).get(verifiche.format(banca.pk)).status_code == 403
    assert _client(tesoriere_rs).get(verifiche.format(contanti_clan.pk)).status_code == 200
    # Any capo sees them.
    assert len(_client(senza_servizio).get(verifiche.format(banca.pk)).json()) == 1
    del_capo = {c["nome"]: c for c in _client(senza_servizio).get("/api/v1/casse").json()}
    assert del_capo["Conto bancario"]["saldo_iniziale"] == "1000.00"
    assert not policy.vede_saldo(ragazza.utente, contanti_clan)
    _finisce(senza_servizio)
    assert not policy.vede_saldo(senza_servizio.utente, banca)


def test_del_rimborso_a_un_capo_il_tesoriere_rs_vede_solo_l_importo(
    banca, contanti_clan, tesoriere_rs, capo_clan, clan
):
    spesa = SpesaAnticipata.objects.create(
        capo=capo_clan,
        data=GENNAIO,
        importo=Decimal("12.50"),
        descrizione="Farmaci per Piero",
        unita=clan,
    )
    spesa.giustificativo.save("scontrino.jpg", cassa_servizi.giustificativo_da_testo(JPEG))
    movimento = cassa_servizi.rimborsa(spesa, banca, capo_clan.utente, GENNAIO)
    cassa_servizi.registra(
        cassa=contanti_clan,
        tipo=TipoMovimento.USCITA,
        data=GENNAIO,
        importo=Decimal("5"),
        descrizione="Cancelleria",
        voce_id=catalogo().cerca("U", "A.1").id,
        utente=tesoriere_rs.utente,
    )

    def visti(chi):
        return {m["id"]: m for m in _client(chi).get("/api/v1/movimenti?anno=2026").json()}

    del_rs = visti(tesoriere_rs)
    coperto = del_rs[movimento.pk]
    assert (coperto["descrizione"], coperto["importo"]) == ("Rimborso di una spesa", "12.50")
    assert coperto["registrato_da"] is None and not coperto["ha_giustificativo"]
    assert "Cancelleria" in {m["descrizione"] for m in del_rs.values()}  # the rest as before
    foto = f"/api/v1/movimenti/{movimento.pk}/giustificativo"
    assert _client(tesoriere_rs).get(foto).status_code == 404
    aggiunta = _json(
        tesoriere_rs, "post", f"/movimenti/{movimento.pk}/giustificativo", {"giustificativo": JPEG}
    )
    assert aggiunta.status_code == 403
    assert "Carla Clan" in visti(capo_clan)[movimento.pk]["descrizione"]
    assert _client(capo_clan).get(foto).status_code == 200
    # Its reversal repeats the description.
    storno = cassa_servizi.storna(movimento, capo_clan.utente, "Rimborso doppio a Carla")
    coperto = visti(tesoriere_rs)[storno.pk]
    assert "Carla" not in str(coperto) and "Farmaci" not in str(coperto)


# --- Payments cancelled, expenses advanced (DEC-587) ------------------------------------------


def test_annulla_solo_chi_puo_ancora_registrare(
    rover, ragazza, genitore, tesoriere_rs, capo_clan, capo
):
    pagamento = _paga([(_quota_di(rover), "10")], tesoriere_rs)
    assert policy.puo_annullare_pagamento(tesoriere_rs.utente, pagamento)
    assert not policy.puo_annullare_pagamento(capo_clan.utente, pagamento)  # not theirs
    Incarico.objects.filter(persona=tesoriere_rs).update(data_fine=OGGI)
    assert not policy.puo_annullare_pagamento(tesoriere_rs.utente, pagamento)
    risposta = _json(tesoriere_rs, "post", f"/pagamenti/{pagamento.pk}/annulla", {"motivo": "x"})
    assert risposta.status_code == 403

    del_capo = _paga([(_quota_di(ragazza), "10")], capo)
    assert policy.puo_annullare_pagamento(capo.utente, del_capo)
    # Every person of the receipt, not only one.
    _fratelli(genitore, rover)
    insieme = _paga([(_quota_di(ragazza), "5"), (_quota_di(rover), "5")], capo)
    assert not policy.puo_annullare_pagamento(capo.utente, insieme)
    _finisce(capo)
    assert not policy.puo_annullare_pagamento(capo.utente, del_capo)


def _spesa(chi, capo_id=None, unita=None):
    return _json(
        chi,
        "post",
        "/spese-anticipate",
        {
            "capo_id": capo_id,
            "data": GENNAIO.isoformat(),
            "importo": "8.00",
            "descrizione": "Nastro",
            "unita_id": unita.pk if unita else None,
        },
    )


def test_chi_registra_una_spesa_anticipata(
    capo, capo_clan, senza_servizio, capogruppo, tesoriere_rs, rover, ragazza, reparto, clan
):
    # One's own, for any unit.
    assert _spesa(senza_servizio, unita=clan).status_code == 201
    # For another capo: who may refund that unit's expenses.
    assert _spesa(capo_clan, senza_servizio.pk, clan).status_code == 201
    assert _spesa(capogruppo, senza_servizio.pk).status_code == 201
    for chi, unita in (
        (capo_clan, reparto),
        (capo_clan, None),
        (senza_servizio, clan),
        (tesoriere_rs, clan),
        (ragazza, reparto),
    ):
        assert _spesa(chi, capo.pk, unita).status_code == 403
    assert _spesa(tesoriere_rs, unita=clan).status_code == 403  # not a capo
    # Only for a capo, and only while one; the answer never says whose the id is.
    risposte = [_spesa(capogruppo, pk) for pk in (rover.pk, ragazza.pk, 999999)]
    _finisce(senza_servizio)
    risposte.append(_spesa(capogruppo, senza_servizio.pk))
    assert {r.status_code for r in risposte} == {403}
    assert len({r.json()["detail"] for r in risposte}) == 1
    _in_attesa(capo)
    assert _spesa(capo, unita=reparto).status_code == 403


def test_l_errore_non_dice_di_chi_e_la_quota(tesoriere_rs, ragazza, di_squadriglia, capo):
    q = _quota_di(ragazza)
    dati = {
        "data": GENNAIO.isoformat(),
        "metodo": "CONTANTI",
        "versato_da": "X",
        "righe": [{"quota_id": q.pk, "importo": "1"}],
    }
    risposta = _json(tesoriere_rs, "post", "/pagamenti", dati)
    assert risposta.status_code == 403
    assert ragazza.nome not in risposta.json()["detail"]
    _json(capo, "put", f"/eventi/{di_squadriglia.pk}/quota", _quota())
    dell_evento = Quota.objects.get(tipo__evento=di_squadriglia, persona=ragazza)
    riga = {
        "quota_id": dell_evento.pk,
        "importo": "1",
        "data": OGGI.isoformat(),
        "metodo": "CONTANTI",
        "versato_da": "X",
    }
    url = f"/eventi/{di_squadriglia.pk}/pagamenti"
    risposta = _json(ragazza, "post", url, {"righe": [riga]})
    assert risposta.status_code == 403
    assert ragazza.nome not in risposta.json()["detail"]


# --- Payments of several people, a unit's request at the ScoutShop ---------------------------


def test_nei_pagamenti_solo_le_quote_che_si_possono_vedere(
    rover, ragazza, genitore, csq, tesoriere_rs, capogruppo
):
    _fratelli(genitore, rover)
    # The adult son keeps his fees from the parents.
    VisibilitaGenitori.objects.create(persona=rover, quote=False)
    pagamento = _paga(
        [(_quota_di(rover), "10"), (_quota_di(ragazza), "7")], capogruppo, note="Anche per Giulia"
    )
    per_rover = f"/api/v1/persone/{rover.pk}/pagamenti?anno=2026"
    (visto,) = _client(tesoriere_rs).get(per_rover).json()
    assert [r["persona"] for r in visto["righe"]] == ["Piero Rover"]
    assert visto["altre_quote"] and visto["importo"] == "10.00"
    assert "Giulia" not in str(visto)
    assert _client(tesoriere_rs).get(f"/api/v1/pagamenti/{pagamento.pk}").status_code == 404
    for chi in (ragazza, genitore):
        (mio,) = _client(chi).get("/api/v1/mie-quote?anno=2026").json()["pagamenti"]
        assert [r["persona"] for r in mio["righe"]] == ["Giulia Esploratrice"]
        assert mio["altre_quote"] and mio["importo"] == "7.00"
    (intero,) = _client(capogruppo).get(per_rover).json()
    assert len(intero["righe"]) == 2 and not intero["altre_quote"]
    assert intero["importo"] == "17.00" and intero["note"] == "Anche per Giulia"
    assert _client(csq).get(per_rover).status_code == 404


def test_la_richiesta_di_un_unita_non_la_tocca_la_famiglia(
    genitore, ragazza, estraneo, capo, reparto
):
    from apps.impostazioni import funzioni
    from apps.scoutshop.models import RichiestaShop, StatoRichiesta

    funzioni.imposta(funzioni.SCOUTSHOP, True)
    richiesta = RichiestaShop.objects.create(
        persona=None,
        unita=reparto,
        nome_articolo="Fazzolettone",
        quantita=2,
        prezzo=Decimal("5"),
        stato=StatoRichiesta.CONFERMATA,
    )
    for chi in (genitore, ragazza, estraneo, capo):
        assert not policy.puo_chiedere_shop(chi.utente, None)
        assert _json(chi, "delete", f"/scoutshop/richieste/{richiesta.pk}").status_code == 404
    richiesta.refresh_from_db()
    assert richiesta.stato == StatoRichiesta.CONFERMATA
