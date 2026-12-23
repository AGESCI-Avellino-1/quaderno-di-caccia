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


# --- The Excel file for the Comunità Capi (DEC-536) ----------------------------------------


def _file(chi) -> dict[str, list[tuple]]:
    import io

    from openpyxl import load_workbook

    risposta = _client(chi).get("/api/v1/censimento.xlsx")
    assert risposta.status_code == 200
    assert "attachment" in risposta["Content-Disposition"]
    libro = load_workbook(io.BytesIO(risposta.content))
    return {f.title: list(f.iter_rows(values_only=True)) for f in libro}


def _nel_file(chi, persona) -> dict:
    intestazione, *righe = _file(chi)["Soci"]
    riga = next(r for r in righe if (r[1], r[2]) == (persona.cognome, persona.nome))
    return dict(zip(intestazione, riga, strict=True))


def _quota_censimento(persona):
    from decimal import Decimal

    from apps.quote.models import CategoriaQuota, Quota, TipoQuota

    anno = AnnoAssociativo.corrente()
    tipo = TipoQuota.objects.create(
        nome="Censimento",
        categoria=CategoriaQuota.CENSIMENTO,
        anno=anno.anno_fine,
        importo=Decimal("43.21"),
        scadenza=anno.inizio,
    )
    return Quota.objects.create(
        tipo=tipo,
        persona=persona,
        periodo=anno.inizio,
        scadenza=anno.inizio,
        importo=Decimal("43.21"),
    )


def test_chi_scarica_il_file(capo, capogruppo, delegato, csq, ragazza, genitore, estraneo):
    for chi in (capogruppo, delegato):
        assert _client(chi).get("/api/v1/censimento.xlsx").status_code == 200
    # The staff reads its rows in the app, but the file has the whole group.
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert _client(chi).get("/api/v1/censimento.xlsx").status_code == 403
    assert Client().get("/api/v1/censimento.xlsx").status_code == 401


def test_il_file_ha_tutti_e_il_riepilogo(capogruppo, capo, ragazza, csq):
    righe = _client(capogruppo).get(URL).json()["righe"]
    fogli = _file(capogruppo)
    assert len(fogli["Soci"]) == len(righe) + 1
    assert _nel_file(capogruppo, capo)["Ragazzo/a o capo"] == "capo"
    assert _nel_file(capogruppo, ragazza)["Ragazzo/a o capo"] == "ragazzo/a"
    riepilogo = fogli["Riepilogo"]
    fine = next(i for i, r in enumerate(riepilogo) if r[0] == "Totale")
    totale = riepilogo[fine]
    assert totale[:2] == ("Totale", len(righe))
    assert totale[2] + totale[4] == totale[1] and totale[5] + totale[6] == totale[4]
    # The four states (DEC-541): everyone in one, the completed are who is in order.
    assert sum(totale[7:]) == totale[1] and totale[7] == totale[2]
    unita = riepilogo[2:fine]
    assert [sum(r[i] for r in unita) for i in range(1, 11)] == list(totale[1:])


def test_il_file_non_dice_altro(capogruppo, ragazza, genitore):
    """No code, contact, amount nor medical form: it reaches who does not see them in the app."""
    from apps.sanitaria.models import InformazioniSanitarie

    ragazza.codice_socio = "7654321"
    ragazza.cellulare = "3330000001"
    ragazza.email = "socia@example.invalid"
    ragazza.save()
    InformazioniSanitarie.objects.create(persona=ragazza)
    _quota_censimento(ragazza)
    testo = str(_file(capogruppo)).lower()
    for vietato in ("7654321", "3330000001", "example.invalid", "43", "medic", "sanitar"):
        assert vietato not in testo
    if ragazza.codice_fiscale:
        assert ragazza.codice_fiscale.lower() not in testo


def test_cosa_manca_dalla_famiglia_e_dal_gruppo(capogruppo, capo, ragazza):
    from datetime import date

    from apps.privacy.models import PrivacyFirmata, StatoFirmata
    from apps.quote import segnalazioni
    from apps.quote.models import MetodoPagamento

    famiglia, gruppo = "Manca dalla famiglia", "Manca dal gruppo"
    riga = _nel_file(capogruppo, ragazza)
    assert riga[famiglia] == "fare la privacy (modulo firmato o gestione digitale)"
    assert riga[gruppo] == "emettere la quota di censimento"
    assert riga["Quota di censimento"] == "non emessa"
    assert "gestione digitale" in _nel_file(capogruppo, capo)[famiglia]
    # The fee to pay is the family's, until they report the payment.
    quota = _quota_censimento(ragazza)
    assert "pagare la quota di censimento" in _nel_file(capogruppo, ragazza)[famiglia]
    segnalazioni.segnala(ragazza.utente, MetodoPagamento.BONIFICO, [quota], date.today())
    riga = _nel_file(capogruppo, ragazza)
    assert "quota" not in riga[famiglia]
    assert riga[gruppo] == "verificare il pagamento della quota già segnalato"
    # The form: uploaded, refused, valid and then to enter on BuonaStrada.
    firmata = PrivacyFirmata.objects.create(
        persona=ragazza, tipo=servizi.tipo_richiesto(ragazza), file="x.pdf"
    )
    riga = _nel_file(capogruppo, ragazza)
    assert riga[famiglia] is None and "verificare il modulo della privacy" in riga[gruppo]
    firmata.stato = StatoFirmata.RIFIUTATA
    firmata.save()
    assert "rifiutato" in _nel_file(capogruppo, ragazza)[famiglia]
    firmata.stato = StatoFirmata.VALIDA
    firmata.save()
    riga = _nel_file(capogruppo, ragazza)
    assert riga["Privacy"] == "a posto" and riga[famiglia] is None
    assert "caricare la privacy su BuonaStrada" in riga[gruppo]


def test_prima_chi_e_da_completare_e_mai_formule():
    import io
    from datetime import date

    from openpyxl import load_workbook

    from apps.privacy import esportazione

    def riga(cognome, manca):
        return {
            "unita": "Reparto Prova (N1)",
            "cognome": cognome,
            "nome": "Prova",
            "capo": False,
            "privacy_a_posto": True,
            "quota": "DA_PAGARE" if manca else "PAGATA",
            "da_completare": manca,
            "stato": "INIZIATO" if manca else "COMPLETATO",
            "manca_famiglia": ["pagare la quota di censimento"] if manca else [],
            "manca_gruppo": [],
        }

    dati = {"anno": "2026/27", "righe": [riga("Abete", False), riga("=1+1", True)]}
    libro = load_workbook(io.BytesIO(esportazione.xlsx(dati, date(2026, 12, 21))))
    assert libro["Soci"]["B2"].value == "=1+1" and libro["Soci"]["B2"].data_type == "s"
    assert libro["Soci"]["B3"].value == "Abete"
    # The state right after the name (DEC-541).
    assert [c.value for c in libro["Soci"][1]][1:4] == ["Cognome", "Nome", "Stato"]
    assert libro["Soci"]["D3"].value == "Completato"
    assert libro["Soci"].auto_filter.ref == "A1:I3"
    # Each row in the colour of its state, all along (DEC-541).
    assert {c.fill.fgColor.rgb for c in libro["Soci"][2]} == {"00FFF2A8"}
    assert {c.fill.fgColor.rgb for c in libro["Soci"][3]} == {"00C6E0B4"}
    assert libro["Riepilogo"]["A1"].value == "Censimento 2026/27: situazione al 21/12/2026"
    # With nobody in the group it still opens.
    assert esportazione.xlsx({"anno": "2026/27", "righe": []}, date(2026, 12, 21))


def test_stato_di_ogni_riga(capogruppo, capo, ragazza, genitrice_senza_account):
    """DEC-541: no account, not started, something missing, completed."""
    from datetime import date

    from apps.anagrafica.models import RelazioneTutela
    from apps.privacy.models import PrivacyFirmata, StatoFirmata
    from apps.quote import segnalazioni
    from apps.quote.models import MetodoPagamento
    from tests.conftest import crea_persona

    def stato(persona):
        return _nel_file(capogruppo, persona)["Stato"]

    # A minor's own account is not enough: a parent's is needed.
    assert ragazza.utente and stato(ragazza) == "Senza account"
    genitore = crea_persona("Mario", "Genitore", "genitore@example.invalid")
    tutela = RelazioneTutela.objects.create(
        tutore=genitore, minore=ragazza, tipo="GENITORE", responsabilita_genitoriale=False
    )
    assert stato(ragazza) == "Senza account"
    tutela.responsabilita_genitoriale = True
    tutela.save()
    assert stato(ragazza) == "Non iniziato"
    genitore.utente.is_active = False
    genitore.utente.save()
    assert stato(ragazza) == "Senza account"
    genitore.utente.is_active = True
    genitore.utente.save()
    # A capo needs their own.
    assert stato(capo) == "Non iniziato"
    utente, capo.utente = capo.utente, None
    capo.save()
    assert stato(capo) == "Senza account"
    capo.utente = utente
    capo.save()
    # The fee issued changes nothing; reported as paid, the family has started.
    quota = _quota_censimento(ragazza)
    assert stato(ragazza) == "Non iniziato"
    segnalazione = segnalazioni.segnala(
        genitore.utente, MetodoPagamento.BONIFICO, [quota], date.today()
    )
    assert stato(ragazza) == "Iniziato, manca qualcosa"
    segnalazione.delete()
    # So does a form uploaded, also if refused.
    firmata = PrivacyFirmata.objects.create(
        persona=ragazza,
        tipo=servizi.tipo_richiesto(ragazza),
        file="x.pdf",
        stato=StatoFirmata.RIFIUTATA,
    )
    assert stato(ragazza) == "Iniziato, manca qualcosa"
    # Nothing left to the family: the account is no longer needed.
    firmata.stato = StatoFirmata.VALIDA
    firmata.save()
    quota.annullata_il = "2026-12-01T00:00:00Z"
    quota.save()
    genitore.utente.is_active = False
    genitore.utente.save()
    assert stato(ragazza) == "Iniziato, manca qualcosa"
    quota.annullata_il = None
    quota.sconto = quota.importo
    quota.save()
    # Only the upload to BuonaStrada is left: completed, and the file says it (DEC-542).
    record = CensimentoSocio.objects.create(
        persona=ragazza, anno=AnnoAssociativo.corrente().anno_fine, modo="CARTACEA"
    )
    riga = _nel_file(capogruppo, ragazza)
    assert riga["Stato"] == "Completato"
    assert riga["Manca dal gruppo"] == "caricare la privacy su BuonaStrada"
    fogli = _file(capogruppo)
    totale = next(r for r in fogli["Riepilogo"] if r[0] == "Totale")
    assert (
        dict(zip(fogli["Riepilogo"][1], totale, strict=True))["di cui: da caricare su BuonaStrada"]
        == 1
    )
    record.caricato_su_buonastrada = True
    record.save()
    riga = _nel_file(capogruppo, ragazza)
    assert riga["Stato"] == "Completato" and riga["Manca dal gruppo"] is None
    # The page does not get the state.
    assert "stato" not in _riga(capogruppo, ragazza)


def test_da_caricare_prima_degli_altri_completati():
    import io
    from datetime import date

    from openpyxl import load_workbook

    from apps.privacy import censimento, esportazione

    def riga(cognome, stato, gruppo):
        return {
            "unita": "Reparto Prova (N1)",
            "cognome": cognome,
            "nome": "Prova",
            "capo": False,
            "privacy_a_posto": True,
            "quota": "PAGATA",
            "da_completare": bool(gruppo),
            "stato": stato,
            "manca_famiglia": [],
            "manca_gruppo": gruppo,
        }

    righe = [
        riga("Abete", "COMPLETATO", []),
        riga("Betulla", "COMPLETATO", [censimento.DA_CARICARE]),
        riga("Cedro", "INIZIATO", ["emettere la quota di censimento"]),
    ]
    libro = load_workbook(
        io.BytesIO(esportazione.xlsx({"anno": "2026/27", "righe": righe}, date(2026, 12, 23)))
    )
    assert [c.value for c in libro["Soci"]["B"][1:]] == ["Cedro", "Betulla", "Abete"]
    # Members, in order, to upload, to complete, from the family, only from the group.
    assert [c.value for c in libro["Riepilogo"][4]][1:7] == [3, 2, 1, 1, 0, 1]
