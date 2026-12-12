"""Events with the people chosen one by one (DEC-531): who creates, sees and manages them, the
cash chosen when created, the fees, the staff and the medical forms."""

# The fixtures come from the staff meetings.
# ruff: noqa: F401, F811

from datetime import datetime, time, timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.utils import timezone

from apps.cassa.models import Cassa, Movimento, TipoCassa
from apps.eventi import servizi
from apps.eventi.models import Evento
from apps.permessi import policy
from apps.quote.models import Quota
from tests.test_riunioni_staff import _client, _post, _put, akela, altro_capo, branco, email_accese

pytestmark = pytest.mark.django_db
URL = "/api/v1/eventi"
INIZIO = timezone.localdate() - timedelta(days=60)


def _giorno(giorni: int = 10) -> datetime:
    return datetime.combine(
        timezone.localdate() + timedelta(days=giorni), time(9), timezone.get_current_timezone()
    )


def _corpo(persone, unita_cassa=None, **altro) -> dict:
    return {
        "titolo": "Uscita di specialità",
        "tipo": "USCITA",
        "livello": "UNITA",
        "cerchia": "SCELTI",
        "inizio": _giorno().isoformat(),
        "fine": (_giorno() + timedelta(hours=30)).isoformat(),
        "persone": [p.pk for p in persone],
        "unita_cassa_id": unita_cassa.pk if unita_cassa else None,
        **altro,
    }


def _crea(chi, persone, unita_cassa=None, **altro) -> Evento:
    risposta = _post(chi, URL, _corpo(persone, unita_cassa, **altro))
    assert risposta.status_code == 201, risposta.content
    return Evento.objects.get(pk=risposta.json()["id"])


def _invitati(evento) -> set[int]:
    return set(evento.partecipazioni.values_list("persona_id", flat=True))


def test_crea_con_le_persone_scelte(capo, akela, ragazza, reparto):
    evento = _crea(capo, [akela, ragazza], reparto)
    assert _invitati(evento) == {akela.pk, ragazza.pk}
    assert evento.unita_cassa == reparto and not evento.unita.exists()
    dettaglio = _client(capo).get(f"{URL}/{evento.pk}").json()
    assert dettaglio["puo_scegliere"] and dettaglio["cassa_modificabile"]
    assert dettaglio["cassa"] == str(reparto)
    # Every type of event but the patrol's mission; never without anyone.
    for tipo in ("CAMPO", "AUTOFINANZIAMENTO", "ALTRO"):
        assert _post(capo, URL, _corpo([ragazza], tipo=tipo)).status_code == 201
    assert _post(capo, URL, _corpo([ragazza], tipo="MISSIONE")).status_code == 400
    assert _post(capo, URL, _corpo([])).status_code == 400


def test_chi_crea_e_tra_chi(capo, akela, altro_capo, capogruppo, csq, ragazza, genitore, estraneo):
    for chi in (altro_capo, csq, ragazza, genitore, estraneo):
        assert _post(chi, URL, _corpo([ragazza])).status_code == 403, chi
    # The staff of the reparto chooses the ragazzi of its units and every capo.
    assert _post(akela, URL, _corpo([ragazza])).status_code == 400
    assert _post(capogruppo, URL, _corpo([ragazza, akela])).status_code == 201
    assert _post(capogruppo, URL, _corpo([genitore])).status_code == 400


def test_chi_vede_e_chi_gestisce(
    capo, akela, altro_capo, capogruppo, csq, ragazza, genitore, estraneo
):
    evento = _crea(capo, [akela, ragazza])
    url = f"{URL}/{evento.pk}"
    for chi in (capo, akela, capogruppo, ragazza, genitore):
        assert _client(chi).get(url).status_code == 200, chi
    for chi in (altro_capo, csq, estraneo):
        assert _client(chi).get(url).status_code == 404, chi
        assert evento.pk not in [e["id"] for e in _client(chi).get(URL).json()]
    for chi in (capo, capogruppo):
        assert policy.puo_gestire_evento(chi.utente, evento)
        assert policy.puo_segnare_presenze(chi.utente, evento)
    for chi in (akela, ragazza, genitore):
        assert not policy.puo_gestire_evento(chi.utente, evento)
    assert _put(akela, url, _corpo([akela, ragazza])).status_code == 403


def test_la_cassa_scelta(capo, akela, capogruppo, ragazza, reparto, branco):
    # The staff: its units or the group's; the capigruppo every unit's.
    ids = {c["id"] for c in _client(capo).get(f"{URL}/casse").json()}
    assert reparto.pk in ids and branco.pk not in ids
    assert _post(capo, URL, _corpo([ragazza], branco)).status_code == 403
    assert _crea(capo, [ragazza]).unita_cassa is None  # the group's
    evento = _crea(capogruppo, [ragazza], branco)
    assert evento.unita_cassa == branco
    # Who manages it changes it while no money was recorded.
    url = f"{URL}/{evento.pk}"
    assert _put(capogruppo, url, _corpo([ragazza], reparto)).status_code == 200
    evento.refresh_from_db()
    assert evento.unita_cassa == reparto
    from apps.cassa.servizi import registra, voce_quota

    banca = Cassa.objects.create(nome="Banca", tipo=TipoCassa.BANCA, data_saldo_iniziale=INIZIO)
    registra(
        cassa=banca,
        tipo="ENTRATA",
        data=timezone.localdate(),
        importo=Decimal("10"),
        descrizione="Offerta",
        voce_id=voce_quota("EVENTO", timezone.localdate()).id,
        unita=reparto,
        evento=evento,
        utente=capogruppo.utente,
    )
    risposta = _put(capogruppo, url, _corpo([ragazza]))
    assert risposta.status_code == 400 and "cassa" in risposta.json()["detail"]
    assert _client(capogruppo).get(url).json()["cassa_modificabile"] is False
    # The same cash is no change.
    assert _put(capogruppo, url, _corpo([ragazza], reparto)).status_code == 200


def _quota(chi, evento, importo_capi=None):
    risposta = _put(
        chi,
        f"{URL}/{evento.pk}/quota",
        {
            "nome": "Uscita",
            "rate": [{"descrizione": "Quota", "importo": "30.00", "scadenza": "2027-01-01"}],
            "importo_capi": importo_capi,
        },
    )
    assert risposta.status_code == 200, risposta.content


def test_quote_agli_invitati_e_nella_cassa_scelta(capo, akela, ragazza, csq, reparto, branco):
    evento = _crea(capo, [ragazza], reparto)
    _quota(capo, evento)
    assert list(Quota.objects.valide().values_list("persona_id", flat=True)) == [ragazza.pk]
    # Added later: the fee too; taken away: the unpaid fee withdrawn.
    url = f"/api/v1/riunioni/{evento.pk}/partecipanti"
    assert _put(capo, url, {"persone": [ragazza.pk, csq.pk]}).status_code == 200
    assert set(Quota.objects.valide().values_list("persona_id", flat=True)) == {
        ragazza.pk,
        csq.pk,
    }
    assert _put(capo, url, {"persone": [ragazza.pk]}).status_code == 200
    assert set(Quota.objects.valide().values_list("persona_id", flat=True)) == {ragazza.pk}
    # Paid in cash: in the chosen unit's cash box, recorded for that unit.
    contanti = Cassa.objects.create(
        nome="Cassa reparto", tipo=TipoCassa.CONTANTI, unita=reparto, data_saldo_iniziale=INIZIO
    )
    quota = Quota.objects.valide().get(persona=ragazza)
    riga = {
        "quota_id": quota.pk,
        "importo": "30.00",
        "data": timezone.localdate().isoformat(),
        "metodo": "CONTANTI",
        "versato_da": "Mario Genitore",
    }
    risposta = _post(capo, f"{URL}/{evento.pk}/pagamenti", {"righe": [riga]})
    assert risposta.status_code == 201, risposta.content
    movimento = Movimento.objects.get(evento=evento)
    assert movimento.cassa == contanti and movimento.unita == reparto
    # Who paid is not taken away.
    risposta = _put(capo, url, {"persone": [csq.pk]})
    assert risposta.status_code == 400 and "pagato" in risposta.json()["detail"]


def test_quote_del_gruppo(capogruppo, ragazza, reparto):
    evento = _crea(capogruppo, [ragazza])
    _quota(capogruppo, evento)
    gruppo = Cassa.objects.create(
        nome="Cassa del gruppo", tipo=TipoCassa.CONTANTI, data_saldo_iniziale=INIZIO
    )
    Cassa.objects.create(
        nome="Cassa reparto", tipo=TipoCassa.CONTANTI, unita=reparto, data_saldo_iniziale=INIZIO
    )
    quota = Quota.objects.valide().get(persona=ragazza)
    riga = {
        "quota_id": quota.pk,
        "importo": "30.00",
        "data": timezone.localdate().isoformat(),
        "metodo": "CONTANTI",
        "versato_da": "Mario Genitore",
    }
    assert _post(capogruppo, f"{URL}/{evento.pk}/pagamenti", {"righe": [riga]}).status_code == 201
    movimento = Movimento.objects.get(evento=evento)
    assert movimento.cassa == gruppo and movimento.unita is None


def test_lo_staff_sono_i_capi_scelti(capo, akela, ragazza, csq, reparto):
    evento = _crea(capo, [ragazza, csq], reparto)
    assert servizi.staff_al_campo(evento) == 0
    assert servizi.staff_proposto(evento) == set()
    servizi.fissa_budget(evento, quota=Decimal("20"), contributo=Decimal("0"))
    assert servizi.budget(evento)["partecipanti"] == 2
    assert servizi.budget(evento)["staff"] == 0
    evento = _crea(capo, [ragazza, akela, capo], reparto)
    servizi.fissa_budget(
        evento, quota=Decimal("20"), contributo=Decimal("0"), quota_staff=Decimal("5")
    )
    conti = servizi.budget(evento)
    assert (conti["partecipanti"], conti["staff"], conti["totale"]) == (1, 2, Decimal("30"))
    dettaglio = _client(capo).get(f"{URL}/{evento.pk}").json()
    assert dettaglio["staff"] == [] and dettaglio["altri_capi"] == []


def test_schede_sanitarie(capo, akela, capogruppo, ragazza, reparto):
    evento = _crea(capo, [ragazza, akela], reparto)
    url = f"/api/v1/eventi/{evento.pk}/schede-sanitarie.pdf"
    assert policy.schede_stampabili(capo.utente, evento, [ragazza, akela]) == [ragazza]
    assert policy.schede_stampabili(capogruppo.utente, evento, [ragazza, akela]) == [
        ragazza,
        akela,
    ]
    assert policy.schede_stampabili(akela.utente, evento, [ragazza, akela]) == []
    assert _client(capo).get(f"{URL}/{evento.pk}").json()["puo_stampare_schede"]
    assert _client(capo).get(url).status_code == 200
    solo_capi = _crea(capo, [akela], reparto)
    risposta = _client(capo).get(f"/api/v1/eventi/{solo_capi.pk}/schede-sanitarie.pdf")
    assert risposta.status_code == 400 and "capigruppo" in risposta.json()["detail"]
    # A meeting of people chosen still opens no medical form (DEC-430).
    riunione = Evento.objects.create(
        titolo="Riunione",
        tipo="RIUNIONE",
        livello="UNITA",
        cerchia="SCELTI",
        inizio=_giorno(),
        fine=_giorno() + timedelta(hours=2),
    )
    assert not policy.puo_stampare_schede_evento(capogruppo.utente, riunione)


def test_avvisi_agli_invitati(
    capo, akela, ragazza, genitore, csq, reparto, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        evento = _crea(capo, [ragazza, akela], reparto)
    destinatari = {a for m in mail.outbox for a in m.to}
    assert genitore.utente.email in destinatari and akela.utente.email in destinatari
    mail.outbox.clear()
    url = f"/api/v1/riunioni/{evento.pk}/partecipanti"
    with django_capture_on_commit_callbacks(execute=True):
        risposta = _put(capo, url, {"persone": [ragazza.pk, akela.pk, csq.pk], "avvisa": True})
    assert risposta.status_code == 200
    destinatari = {a for m in mail.outbox for a in m.to}
    assert genitore.utente.email not in destinatari and akela.utente.email not in destinatari
    assert destinatari


def test_una_modifica_senza_la_cassa_la_lascia(capo, ragazza, reparto):
    evento = _crea(capo, [ragazza], reparto)
    corpo = _corpo([ragazza], titolo="Uscita nuova")
    del corpo["unita_cassa_id"]
    assert _put(capo, f"{URL}/{evento.pk}", corpo).status_code == 200
    evento.refresh_from_db()
    assert evento.titolo == "Uscita nuova" and evento.unita_cassa == reparto
