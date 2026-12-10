"""The census table and the census delegate (DEC-458)."""

import pytest
from django.core.exceptions import ValidationError
from django.test import Client

from apps.core.anno import AnnoAssociativo
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy
from apps.privacy import servizi
from apps.privacy.models import CensimentoSocio
from tests.conftest import INIZIO_ANNO, crea_capo

pytestmark = pytest.mark.django_db
URL = "/api/v1/censimento"


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


@pytest.fixture
def delegato(coca, gruppo):
    persona = crea_capo("Dario", "Delegato", "delegato@example.invalid")
    Incarico.objects.create(
        persona=persona,
        ruolo=RuoloIncarico.DELEGATO_CENSIMENTI,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    return persona


def _riga(chi, persona):
    righe = _client(chi).get(URL).json()["righe"]
    return next(r for r in righe if r["persona_id"] == persona.pk)


def test_chi_usa_la_tabella(capo, capogruppo, delegato, csq, ragazza, genitore, estraneo):
    for chi in (capogruppo, delegato):
        assert policy.puo_gestire_censimento(chi.utente)
        assert _client(chi).get(URL).status_code == 200
        assert _client(chi).get("/api/v1/io").json()["censimento"]
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert not policy.puo_gestire_censimento(chi.utente)
        assert _client(chi).put(URL, {"righe": []}, "application/json").status_code == 403
    # The staff reads its units' rows (DEC-516); the others nothing.
    assert _client(capo).get(URL).status_code == 200
    for chi in (csq, ragazza, genitore, estraneo):
        assert _client(chi).get(URL).status_code == 403


def test_il_delegato_importa_e_carica_su_buonastrada(capo, capogruppo, delegato):
    assert policy.puo_importare(delegato.utente)
    assert policy.puo_gestire_iscrizioni_buonastrada(delegato.utente)
    assert not policy.puo_importare(capo.utente)
    # Appointed by the capigruppo only; always a capo (DEC-458).
    assert policy.puo_nominare(capogruppo.utente, RuoloIncarico.DELEGATO_CENSIMENTI)
    assert not policy.puo_nominare(delegato.utente, RuoloIncarico.DELEGATO_CENSIMENTI)
    assert _client(delegato).get("/api/v1/io").json()["delegato_censimenti"]


def test_il_delegato_e_sempre_un_capo(ragazza, gruppo):
    incarico = Incarico(
        persona=ragazza,
        ruolo=RuoloIncarico.DELEGATO_CENSIMENTI,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    with pytest.raises(ValidationError, match="spetta a un capo"):
        incarico.full_clean()


def test_righe_della_tabella(capogruppo, capo, ragazza, csq):
    riga = _riga(capogruppo, ragazza)
    assert riga["modo"] == "" and not riga["privacy_a_posto"]
    assert riga["quota"] == "NESSUNA"
    assert riga["scheda"] == {
        "compilata": False,
        "firmata_il": None,
        "documenti_da_verificare": 0,
    }
    assert riga["da_completare"]
    # A capo: the digital way only, already chosen.
    assert _riga(capogruppo, capo)["modo"] == "DIGITALE"
    assert _riga(capogruppo, capo)["capo"]
    # BuonaStrada says digital: completed, from the export.
    ragazza.gestione_digitale = True
    ragazza.save()
    riga = _riga(capogruppo, ragazza)
    assert riga["modo"] == "DIGITALE" and riga["digitale_completata"] and riga["digitale_da_export"]
    assert riga["privacy_a_posto"]


def test_salvataggio_unico(capogruppo, capo, ragazza, csq):
    corpo = {
        "righe": [
            {"persona_id": ragazza.pk, "modo": "DIGITALE", "digitale_completata": True},
            {"persona_id": csq.pk, "modo": "CARTACEA", "caricato_su_buonastrada": True},
        ]
    }
    risposta = _client(capogruppo).put(URL, corpo, "application/json")
    assert risposta.status_code == 200, risposta.content
    anno = AnnoAssociativo.corrente().anno_fine
    assert CensimentoSocio.objects.get(persona=ragazza, anno=anno).digitale_completata
    # Digital completed: the privacy is in order (before the export says so).
    assert servizi.stato(ragazza).stato == "DIGITALE" and servizi.stato(ragazza).a_posto
    # Paper: entered on BuonaStrada, but the form still to verify.
    riga = _riga(capogruppo, csq)
    assert riga["modo"] == "CARTACEA" and riga["caricato_su_buonastrada"]
    assert not riga["privacy_a_posto"]
    # A capo has the digital way only; who is not in the group is refused.
    capo_cartaceo = {"righe": [{"persona_id": capo.pk, "modo": "CARTACEA"}]}
    assert _client(capogruppo).put(URL, capo_cartaceo, "application/json").status_code == 400
    estraneo = crea_capo("Ugo", "Uscito", "ugo@example.invalid")
    estraneo.appartenenze.all().delete()
    fuori = {"righe": [{"persona_id": estraneo.pk, "modo": "DIGITALE"}]}
    assert _client(capogruppo).put(URL, fuori, "application/json").status_code == 400


def test_quota_e_scheda(capogruppo, ragazza):
    from datetime import date
    from decimal import Decimal

    from apps.quote.models import CategoriaQuota, Quota, TipoQuota
    from apps.sanitaria.models import InformazioniSanitarie

    anno = AnnoAssociativo.corrente()
    tipo = TipoQuota.objects.create(
        nome="Censimento",
        categoria=CategoriaQuota.CENSIMENTO,
        anno=anno.anno_fine,
        importo=Decimal("40"),
        scadenza=anno.inizio,
    )
    Quota.objects.create(
        tipo=tipo, persona=ragazza, periodo=anno.inizio, scadenza=anno.inizio, importo=Decimal("40")
    )
    assert _riga(capogruppo, ragazza)["quota"] == "DA_PAGARE"
    InformazioniSanitarie.objects.create(persona=ragazza, firmata_il=date(2026, 10, 15))
    assert _riga(capogruppo, ragazza)["scheda"] == {
        "compilata": True,
        "firmata_il": "2026-10-15",
        "documenti_da_verificare": 0,
    }


def test_ai_capi_mai_il_modulo_cartaceo(capo, capogruppo):
    """DEC-458: a capo does the privacy online; until it is completed the state says so, with
    no notice of the form, no reminder and no upload."""
    from datetime import timedelta

    from django.core import mail

    capo.codice_socio = "1234569"
    capo.save()
    situazione = servizi.stato(capo)
    assert situazione.stato == "DIGITALE_DA_COMPLETARE" and not situazione.a_posto
    assert _client(capo).get("/api/v1/io").json()["privacy_da_compilare"] == []
    # The year's deadline: no reminder to a capo.
    giorno = AnnoAssociativo.corrente().inizio + timedelta(days=60)
    servizi.fissa_scadenza(giorno, None)
    assert servizi.promemoria_scadenza(giorno) == 0
    assert not mail.outbox
    # Who manages it reads the page: no form there.
    pagina = _client(capogruppo).get(f"/api/v1/persone/{capo.pk}/privacy").json()
    assert pagina["cartacea"] is False
    with pytest.raises(ValidationError, match="online"):
        servizi.carica_firmata(capo, [b"%PDF-1.4"], capogruppo.utente)
    # Digital completed in the census table: in order.
    risposta = _client(capogruppo).put(
        URL,
        {"righe": [{"persona_id": capo.pk, "modo": "DIGITALE", "digitale_completata": True}]},
        "application/json",
    )
    assert risposta.status_code == 200
    assert servizi.stato(capo).a_posto
