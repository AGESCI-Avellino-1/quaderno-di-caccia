"""A closed year (DEC-45): nothing changes about its events and meetings until a capogruppo
reopens it; the fees already issued can still be paid."""

from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.core.anno import AnnoAssociativo
from apps.core.chiusura import anno_chiuso as e_chiuso
from apps.eventi import servizi
from apps.eventi.allineamento import riallinea
from apps.eventi.models import Evento, Partecipazione, RiunioneRicorrente
from apps.organizzazione.models import AnnoChiuso
from apps.quote import servizi as quote
from apps.quote.models import CategoriaQuota, Destinatari, Quota, TipoQuota

pytestmark = pytest.mark.django_db
J = "application/json"


@pytest.fixture
def passato():
    return AnnoAssociativo.da_data(timezone.localdate()).precedente()


@pytest.fixture
def chiuso(passato, capogruppo):
    return AnnoChiuso.objects.create(
        anno=passato.anno_fine, chiuso_il=timezone.now(), chiuso_da=capogruppo.utente
    )


def _alle(giorno, ora=10):
    return timezone.make_aware(datetime(giorno.year, giorno.month, giorno.day, ora))


@pytest.fixture
def evento(passato, reparto, ragazza):
    inizio = _alle(passato.inizio + timedelta(days=100))
    e = Evento.objects.create(
        titolo="Uscita vecchia",
        tipo="USCITA",
        livello="UNITA",
        inizio=inizio,
        fine=inizio + timedelta(hours=5),
    )
    e.unita.add(reparto)
    Partecipazione.objects.create(evento=e, persona=ragazza)
    return e


def _quota(evento, passato):
    return TipoQuota.objects.create(
        nome="Quota uscita",
        categoria=CategoriaQuota.EVENTO,
        anno=passato.anno_fine,
        importo=Decimal("10.00"),
        destinatari=Destinatari.TUTTI,
        evento=evento,
        rate=[{"descrizione": "Saldo", "importo": "10.00", "scadenza": passato.fine.isoformat()}],
    )


def _corpo(evento, **altro):
    return {
        "titolo": evento.titolo,
        "tipo": evento.tipo,
        "livello": evento.livello,
        "unita": list(evento.unita.values_list("pk", flat=True)),
        "inizio": evento.inizio.isoformat(),
        "fine": evento.fine.isoformat(),
    } | altro


def _client(chi):
    client = Client()
    client.force_login(chi.utente)
    return client


def test_niente_cambia_finche_non_si_riapre(chiuso, evento, ragazza, capogruppo):
    client, url = _client(capogruppo), f"/api/v1/eventi/{evento.pk}"
    persona = f"{url}/partecipanti/{ragazza.pk}"
    ora = timezone.now()
    rate = [{"descrizione": "Saldo", "importo": "5.00", "scadenza": "2030-01-01"}]
    prove = [
        ("put", url, _corpo(evento, titolo="Altro")),
        (
            "put",
            url,
            _corpo(
                evento,
                inizio=(ora - timedelta(hours=5)).isoformat(),
                fine=(ora - timedelta(hours=1)).isoformat(),
            ),
        ),
        ("post", f"{url}/annulla", {"motivo": "x"}),
        ("post", f"{persona}/partecipa", {"partecipa": False}),
        ("post", f"{persona}/non-invitare", {"motivo": "x"}),
        ("post", f"{persona}/reinvita", {}),
        ("put", f"{url}/quota", {"nome": "Quota", "rate": rate}),
        ("put", f"{url}/budget", {"quota": "1", "contributo": "1"}),
        ("post", "/api/v1/eventi", _corpo(evento)),
        (
            "put",
            f"{url}/presenze",
            {"segni": [{"persona_id": ragazza.pk, "stato": "PRESENTE"}]},
        ),
    ]
    for metodo, indirizzo, corpo in prove:
        risposta = getattr(client, metodo)(indirizzo, corpo, content_type=J)
        assert risposta.status_code == 400, (indirizzo, risposta.content)
        assert "è chiuso" in risposta.json()["detail"], indirizzo
    assert client.get(url).status_code == 200  # still read

    chiuso.riaperto_fino_al = timezone.now() + timedelta(days=3)
    chiuso.save()
    assert client.put(url, _corpo(evento, titolo="Altro"), content_type=J).status_code == 200


def test_un_evento_non_entra_in_un_anno_chiuso(chiuso, evento, capogruppo):
    vecchio = evento.inizio
    evento.inizio = timezone.now()
    evento.fine = evento.inizio + timedelta(hours=1)
    evento.save()
    corpo = _corpo(
        evento, inizio=vecchio.isoformat(), fine=(vecchio + timedelta(hours=1)).isoformat()
    )
    risposta = _client(capogruppo).put(f"/api/v1/eventi/{evento.pk}", corpo, content_type=J)
    assert risposta.status_code == 400


def test_nessuna_quota_nuova_ma_quelle_emesse_si_pagano(
    passato, evento, ragazza, capogruppo, chiuso
):
    chiuso.delete()
    tipo = _quota(evento, passato)
    quote.emetti_evento(tipo)
    quota = Quota.objects.get(tipo=tipo, persona=ragazza)
    annuale = TipoQuota.objects.create(
        nome="Quota di gruppo",
        categoria=CategoriaQuota.GRUPPO,
        anno=passato.anno_fine,
        importo=Decimal("30.00"),
        destinatari=Destinatari.TUTTI,
        scadenza=passato.fine,
    )
    AnnoChiuso.objects.create(anno=passato.anno_fine, chiuso_il=timezone.now())
    client = _client(capogruppo)
    risposta = client.post(f"/api/v1/quote/tipi/{annuale.pk}/emetti")
    assert risposta.status_code == 400
    assert quote.emetti(annuale) == []
    pagamento = quote.registra_pagamento(
        righe=[quote.Riga(quota, Decimal("10.00"))],
        data=timezone.localdate(),
        metodo="CONTANTI",
        versato_da="Un genitore",
        utente=capogruppo.utente,
    )
    assert pagamento.importo == Decimal("10.00")


def test_i_lavori_automatici_saltano_l_anno_chiuso(chiuso, passato, evento, reparto):
    tipo = _quota(evento, passato)
    # Still running for the app: an event across the end of the year.
    evento.fine = timezone.now() + timedelta(days=1)
    evento.save()
    prima = evento.partecipazioni.count()
    riallinea({reparto.pk})
    servizi.allinea_partecipanti(evento)
    call_command("emetti_quote")
    assert evento.partecipazioni.count() == prima
    assert not Quota.objects.filter(tipo=tipo).exists()


def test_una_serie_salta_le_date_dell_anno_chiuso(chiuso, passato, reparto, capo):
    def serie(dal, al):
        return RiunioneRicorrente.objects.create(
            unita=reparto,
            giorno_settimana=dal.weekday(),
            ora_inizio="17:00",
            ora_fine="19:00",
            dal=dal,
            al=al,
            uniforme=False,
        )

    a_cavallo = serie(passato.fine - timedelta(days=13), passato.fine + timedelta(days=14))
    a_cavallo.refresh_from_db()
    riunioni = servizi.genera_riunioni(a_cavallo, capo.utente)
    assert riunioni
    assert all(r.inizio.date() > passato.fine for r in riunioni)
    tutta_dentro = serie(passato.fine - timedelta(days=20), passato.fine - timedelta(days=5))
    tutta_dentro.refresh_from_db()
    with pytest.raises(ValidationError):
        servizi.genera_riunioni(tutta_dentro, capo.utente)


def test_un_orario_senza_fuso_e_del_gruppo(chiuso, passato):
    fine = passato.fine
    assert e_chiuso(datetime(fine.year, fine.month, fine.day, 23, 30))
    assert not e_chiuso(datetime(fine.year, fine.month, fine.day, 23, 30) + timedelta(hours=1))
