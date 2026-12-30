"""What the parents of an adult member see, and the alerts at 18 (DEC-26).

DEC-119: the R/S chooses by category,
for all parents alike; until then the parents keep seeing everything for six months, then
the fees only (DEC-581); alerts one month before and on the day, to the member and the parents; members without an account are
shown to the capi on the unit page.
"""

from datetime import date, timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.anagrafica.models import VisibilitaGenitori
from apps.core.anno import compie_anni, fra_mesi
from apps.permessi import policy
from tests.conftest import INIZIO_ANNO, nato_anni_fa

pytestmark = pytest.mark.django_db


def _client(persona) -> Client:
    client = Client()
    client.force_login(persona.utente)
    return client


@pytest.fixture
def maggiorenne(ragazza):
    ragazza.data_nascita = nato_anni_fa(19)
    ragazza.save()
    return ragazza


def test_compie_anni_il_29_febbraio():
    assert compie_anni(date(2008, 2, 29), 18) == date(2026, 3, 1)
    assert compie_anni(date(2008, 5, 4), 18) == date(2026, 5, 4)


CATEGORIE = ("contatti", "sanitarie", "scheda", "quote")


def _nata_perche_il_termine_sia(giorno: date) -> date:
    """Born so that the six months after the 18th birthday end on `giorno`."""
    nascita = fra_mesi(giorno, -6)
    return nascita.replace(year=nascita.year - 18, day=min(nascita.day, 28))


@pytest.fixture
def appena_maggiorenne(ragazza):
    ragazza.data_nascita = nato_anni_fa(18)
    ragazza.save()
    return ragazza


def _vedono(persona) -> set[str]:
    return {c for c in CATEGORIE if policy.genitori_vedono(persona, c)}


def test_per_sei_mesi_i_genitori_vedono_tutto(appena_maggiorenne, genitore):
    assert not appena_maggiorenne.e_minorenne()
    assert _vedono(appena_maggiorenne) == set(CATEGORIE)
    assert policy.puo_vedere_dati_sensibili(genitore.utente, appena_maggiorenne)
    assert policy.puo_vedere_sanitarie(genitore.utente, appena_maggiorenne)
    assert policy.puo_vedere_scheda(genitore.utente, appena_maggiorenne)


def test_dopo_sei_mesi_solo_le_quote(ragazza, genitore, capo):
    ragazza.data_nascita = _nata_perche_il_termine_sia(date.today() + timedelta(days=5))
    ragazza.save()
    assert _vedono(ragazza) == set(CATEGORIE)
    ragazza.data_nascita = _nata_perche_il_termine_sia(date.today())
    ragazza.save()
    assert _vedono(ragazza) == {"quote"}
    # The row left by the alerts is not a choice.
    VisibilitaGenitori.objects.create(persona=ragazza, avviso_compleanno=date.today())
    assert _vedono(ragazza) == {"quote"}
    dettaglio = _client(genitore).get(f"/api/v1/persone/{ragazza.pk}").json()
    assert dettaglio["cellulare"] is None and dettaglio["unita"] == []
    assert policy.puo_vedere_quote(genitore.utente, ragazza)
    assert policy.puo_vedere_scheda(capo.utente, ragazza)  # the capi as before


def test_partenza_e_ingresso_in_coca_chiudono_prima(appena_maggiorenne, coca):
    from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
    from apps.progressione.models import Conclusione, PeriodoBranca, TipoConclusione

    oggi = date.today()
    periodo = PeriodoBranca.objects.create(
        persona=appena_maggiorenne, branca="RS", data_inizio=INIZIO_ANNO
    )
    conclusione = Conclusione.objects.create(
        periodo=periodo, tipo=TipoConclusione.SALUTO_FRATERNO, data=oggi
    )
    assert _vedono(appena_maggiorenne) == set(CATEGORIE)
    conclusione.tipo = TipoConclusione.PARTENZA
    conclusione.save()
    assert _vedono(appena_maggiorenne) == {"quote"}
    conclusione.delete()
    assert _vedono(appena_maggiorenne) == set(CATEGORIE)
    Appartenenza.objects.create(
        persona=appena_maggiorenne, unita=coca, ruolo=RuoloAppartenenza.CAPO, data_inizio=oggi
    )
    assert _vedono(appena_maggiorenne) == {"quote"}


def test_la_scelta_vince_sempre_e_si_cambia(maggiorenne, genitore):
    url = f"/api/v1/persone/{maggiorenne.pk}/visibilita-genitori"
    lei = _client(maggiorenne)
    prima = lei.get(url).json()  # never chose, the time is over
    assert {c for c in CATEGORIE if prima[c]} == {"quote"}
    assert prima["decisa_il"] is None and prima["fino_al"] is None

    tutto = dict.fromkeys(CATEGORIE, True)
    assert lei.put(url, tutto, "application/json").json()["scheda"] is True
    assert _vedono(maggiorenne) == set(CATEGORIE)
    lei.put(url, dict.fromkeys(CATEGORIE, False), "application/json")
    assert _vedono(maggiorenne) == set()


def test_la_pagina_dice_fino_a_quando(appena_maggiorenne):
    url = f"/api/v1/persone/{appena_maggiorenne.pk}/visibilita-genitori"
    dati = _client(appena_maggiorenne).get(url).json()
    atteso = fra_mesi(compie_anni(appena_maggiorenne.data_nascita, 18), 6)
    assert dati["fino_al"] == atteso.isoformat()


def test_figli_visibili_segue_la_categoria(maggiorenne, genitore, estraneo):
    assert list(policy.tutelati(genitore.utente)) == [maggiorenne]
    assert not policy.figli_visibili(genitore.utente, "scheda").exists()
    assert list(policy.figli_visibili(genitore.utente, "quote")) == [maggiorenne]
    assert not policy.figli_visibili(estraneo.utente, "quote").exists()


def test_eventi_e_contatti_dell_unita_non_dicono_cosa_fa_un_maggiorenne(
    maggiorenne, genitore, reparto, capo
):
    """Each list of the children asks the category, not only the family tie."""
    from apps.eventi.api import _mie
    from apps.eventi.models import Evento, Livello, Partecipazione, TipoEvento
    from apps.organizzazione import tutela

    quando = timezone.now() + timedelta(days=3)
    evento = Evento.objects.create(
        titolo="Uscita", tipo=TipoEvento.USCITA, livello=Livello.UNITA, inizio=quando, fine=quando
    )
    Partecipazione.objects.create(evento=evento, persona=maggiorenne)
    assert _mie(genitore.utente, evento) == []
    assert tutela._unita_mie(genitore.utente) == set()
    assert not policy.vede_note_genitori(genitore.utente, evento)
    assert not policy.puo_vedere_iscrizione_buonacaccia(genitore.utente, maggiorenne)
    maggiorenne.data_nascita = nato_anni_fa(15)
    maggiorenne.save()
    assert [r["persona_id"] for r in _mie(genitore.utente, evento)] == [maggiorenne.pk]
    assert tutela._unita_mie(genitore.utente) == {reparto.pk}
    assert policy.vede_note_genitori(genitore.utente, evento)
    assert policy.puo_vedere_iscrizione_buonacaccia(genitore.utente, maggiorenne)


def test_un_genitore_non_risponde_per_un_maggiorenne(ragazza, genitore):
    assert policy.puo_rispondere_scheda(genitore.utente, ragazza)
    ragazza.data_nascita = nato_anni_fa(18)
    ragazza.save()
    assert not policy.puo_rispondere_scheda(genitore.utente, ragazza)
    assert policy.puo_rispondere_scheda(ragazza.utente, ragazza)


def test_genitore_di_chi_e_uscito_non_legge_i_documenti_del_gruppo(ragazza, genitore):
    from apps.documenti.models import Documento

    documento = Documento.objects.create(titolo="Circolare", per_genitori=True, dimensione=1)
    assert documento in policy.documenti_visibili(genitore.utente)
    assert policy.puo_vedere_storico_peg(genitore.utente)
    ragazza.appartenenze.update(data_fine=date.today())
    assert documento not in policy.documenti_visibili(genitore.utente)
    assert not policy.puo_vedere_storico_peg(genitore.utente)


def test_la_scelta_vale_per_categoria(maggiorenne, genitore, capo):
    url = f"/api/v1/persone/{maggiorenne.pk}/visibilita-genitori"
    risposta = _client(maggiorenne).put(
        url, {"contatti": False, "sanitarie": True, "scheda": False}, "application/json"
    )
    assert risposta.status_code == 200
    assert risposta.json()["genitori"] == ["Mario Genitore"]
    assert risposta.json()["decisa_il"] is not None

    assert not policy.puo_vedere_dati_sensibili(genitore.utente, maggiorenne)
    assert policy.puo_vedere_sanitarie(genitore.utente, maggiorenne)
    dettaglio = _client(genitore).get(f"/api/v1/persone/{maggiorenne.pk}").json()
    assert dettaglio["nome"] == "Giulia"
    assert dettaglio["cellulare"] is None and dettaglio["data_nascita"] is None
    assert dettaglio["unita"] == []
    # The capi still see everything; so does she.
    assert policy.puo_vedere_dati_sensibili(capo.utente, maggiorenne)
    assert policy.puo_vedere_dati_sensibili(maggiorenne.utente, maggiorenne)


def test_per_un_minore_la_scelta_non_conta(ragazza, genitore):
    VisibilitaGenitori.objects.create(persona=ragazza, contatti=False, sanitarie=False)
    assert policy.puo_vedere_dati_sensibili(genitore.utente, ragazza)
    assert policy.puo_vedere_sanitarie(genitore.utente, ragazza)


def test_sceglie_solo_l_interessato_maggiorenne(maggiorenne, ragazza, genitore, capo, estraneo):
    url = f"/api/v1/persone/{maggiorenne.pk}/visibilita-genitori"
    for chi in (genitore, capo, estraneo):
        assert _client(chi).get(url).status_code == 404
    assert _client(maggiorenne).get(url).status_code == 200


def test_minorenne_non_sceglie(ragazza):
    url = f"/api/v1/persone/{ragazza.pk}/visibilita-genitori"
    assert _client(ragazza).get(url).status_code == 404


def test_avvisi_un_mese_prima_e_il_giorno(ragazza, genitore, genitrice_senza_account):
    compleanno = compie_anni(ragazza.data_nascita, 18)

    call_command("avvisa_maggiore_eta", oggi=compleanno - timedelta(days=31))
    assert mail.outbox == []

    call_command("avvisa_maggiore_eta", oggi=compleanno - timedelta(days=30))
    destinatari = sorted(m.to[0] for m in mail.outbox)
    # Her, and each parent apart (the second parent has no account but an email).
    assert destinatari == [
        "genitore@example.invalid",
        "giulia@example.invalid",
        "lucia@example.invalid",
    ]
    assert all(len(m.to) == 1 for m in mail.outbox)
    # The choice is on the Privacy page (DEC-251).
    assert "/email\n" in next(m for m in mail.outbox if "giulia" in m.to[0]).body

    call_command("avvisa_maggiore_eta", oggi=compleanno - timedelta(days=10))
    assert len(mail.outbox) == 3  # once

    call_command("avvisa_maggiore_eta", oggi=compleanno)
    assert len(mail.outbox) == 6
    a_lei = next(m for m in mail.outbox[3:] if m.to == ["giulia@example.invalid"])
    assert "oggi compi 18 anni" in a_lei.body
    termine = fra_mesi(compleanno, 6).strftime("%d/%m/%Y")
    assert all(f"fino al {termine}" in m.body for m in mail.outbox)
    call_command("avvisa_maggiore_eta", oggi=compleanno + timedelta(days=1))
    assert len(mail.outbox) == 6


def test_gia_maggiorenni_non_ricevono_avvisi(maggiorenne, genitore):
    call_command("avvisa_maggiore_eta")
    assert mail.outbox == []


def test_avviso_ai_capi_se_manca_l_account(ragazza, genitore, capo, reparto):
    ragazza.data_nascita = date.today() - timedelta(days=round(18 * 365.25) - 10)
    ragazza.save()
    client = Client()
    client.force_login(capo.utente)
    avvisi = client.get(f"/api/v1/unita/{reparto.pk}").json()["avvisi"]
    assert not any("18 anni" in a for a in avvisi)  # she has an account

    utente = ragazza.utente
    ragazza.utente = None
    ragazza.save()
    utente.delete()
    avvisi = client.get(f"/api/v1/unita/{reparto.pk}").json()["avvisi"]
    assert any("compie 18 anni" in a and "invitalo" in a for a in avvisi)
