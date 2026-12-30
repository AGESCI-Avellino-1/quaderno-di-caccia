"""Who still reads what once they changed unit or left the group: the authors of notes and
minutes (DEC-589), the events and the minutes (DEC-590); the log of the readings (DEC-592)
and what a capo in attesa or a CSQ does not read."""

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.anagrafica.models import (
    Appartenenza,
    DerogaSquadriglia,
    RelazioneTutela,
    RuoloAppartenenza,
    VisibilitaGenitori,
)
from apps.buonacaccia.models import IscrizioneBuonaCaccia
from apps.eventi.calendario import eventi_del_calendario
from apps.eventi.models import (
    Cerchia,
    Evento,
    Livello,
    Partecipazione,
    StatoPartecipazione,
    TipoEvento,
)
from apps.note.models import Nota
from apps.organizzazione.models import (
    Composizione,
    Incarico,
    TipoUnita,
    Unita,
)
from apps.permessi import policy
from apps.permessi.models import AccessoDatoSensibile, Categoria
from apps.progressione.models import PeriodoBranca, PuntoStrada
from apps.quote.models import CategoriaQuota, Destinatari, Quota, TipoQuota
from apps.verbali.models import StatoVerbale, Verbale
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db

OGGI = timezone.localdate()


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _get(chi, url):
    return _client(chi).get(f"/api/v1{url}")


def _post(chi, url, dati=None):
    return _client(chi).post(f"/api/v1{url}", dati or {}, content_type="application/json")


def _put(chi, url, dati=None):
    return _client(chi).put(f"/api/v1{url}", dati or {}, content_type="application/json")


def _ok(risposta):
    assert risposta.status_code in (200, 201), risposta.content
    return risposta.json()


def _esce(persona):
    """Out of every unit since today; the account stays."""
    Appartenenza.objects.filter(persona=persona).update(data_fine=OGGI)


def _entra(persona, unita, ruolo=RuoloAppartenenza.RAGAZZO):
    return Appartenenza.objects.create(
        persona=persona, unita=unita, ruolo=ruolo, data_inizio=INIZIO_ANNO
    )


def _evento(titolo, unita=(), invitati=(), tipo=TipoEvento.USCITA, **campi) -> Evento:
    inizio = timezone.now() - timedelta(days=3)
    evento = Evento.objects.create(
        titolo=titolo,
        tipo=tipo,
        inizio=inizio,
        fine=inizio + timedelta(hours=2),
        **{"livello": Livello.UNITA, **campi},
    )
    evento.unita.set(unita)
    for persona in invitati:
        Partecipazione.objects.create(evento=evento, persona=persona)
    return evento


def _riunione(titolo, unita=(), invitati=(), **campi) -> Evento:
    return _evento(titolo, unita, invitati, tipo=TipoEvento.RIUNIONE, **campi)


def _verbale(evento, definitivo=True, **campi) -> Verbale:
    return Verbale.objects.create(
        evento=evento,
        testo="<p>Si è deciso</p>",
        stato=StatoVerbale.DEFINITIVO if definitivo else StatoVerbale.BOZZA,
        definitivo_il=timezone.now() if definitivo else None,
        **campi,
    )


def _letture(categoria):
    return list(
        AccessoDatoSensibile.objects.filter(categoria=categoria)
        .order_by("pk")
        .values_list("utente__email", flat=True)
    )


@pytest.fixture
def altro_capo(coca):
    return crea_capo("Carlo", "Altro", "altro@example.invalid")


@pytest.fixture
def in_attesa(coca):
    """A capo with a provisional codice socio (DEC-123)."""
    persona = crea_capo("Piero", "Attesa", "attesa@example.invalid")
    persona.codice_socio = "9000000001"
    persona.save()
    return persona


@pytest.fixture
def clan(gruppo):
    return Unita.objects.create(
        gruppo=gruppo, nome="Hirpinia", tipo=TipoUnita.CLAN_FUOCO, composizione=Composizione.MISTA
    )


@pytest.fixture
def rover(clan):
    persona = crea_persona("Piero", "Rover", "piero@example.invalid", data_nascita=nato_anni_fa(19))
    _entra(persona, clan)
    return persona


# --- Authors (DEC-589) --------------------------------------------------------------------------


def test_nota_di_staff_finche_l_autore_e_capo(capo, capogruppo, altro_capo, genitore, ragazza):
    url = f"/persone/{ragazza.pk}/note"
    nota = _ok(_post(capo, url, {"testo": "Prima"}))["note"][0]["id"]
    # In another unit, still a capo: it is theirs, nobody else changes it.
    Incarico.objects.filter(persona=capo).update(data_fine=OGGI)
    assert _ok(_put(capo, f"/note/{nota}", {"testo": "Seconda"}))["note"][0]["puo_modificare"]
    assert _put(capogruppo, f"/note/{nota}", {"testo": "x"}).status_code == 403
    # No longer a capo: they neither read nor change it, the unit's staff and the
    # capigruppo go on, under the author's name.
    _esce(capo)
    assert _get(capo, url).status_code == 404
    assert _put(capo, f"/note/{nota}", {"testo": "x"}).status_code == 404
    assert _client(capo).delete(f"/api/v1/note/{nota}").status_code == 404
    assert _put(altro_capo, f"/note/{nota}", {"testo": "x"}).status_code == 403
    assert _put(genitore, f"/note/{nota}", {"testo": "x"}).status_code == 404
    (vista,) = _ok(_put(capogruppo, f"/note/{nota}", {"testo": "Terza"}))["note"]
    assert (vista["testo"], vista["autore"]) == ("Terza", "Anna Capo")
    assert _client(capogruppo).delete(f"/api/v1/note/{nota}").status_code == 200
    assert not Nota.objects.exists()


def test_nota_di_un_capo_uscito_anche_se_e_genitore(capo, ragazza):
    """A former capo who is a parent reads what the parents read, not their own old notes."""
    _ok(_post(capo, f"/persone/{ragazza.pk}/note", {"testo": "Solo per la Co.Ca."}))
    RelazioneTutela.objects.create(tutore=capo, minore=ragazza, tipo="GENITORE")
    _esce(capo)
    assert _ok(_get(capo, f"/persone/{ragazza.pk}/note"))["note"] == []


def test_nota_del_csq_finche_e_in_quel_reparto(capo, csq, ragazza, clan):
    url = f"/persone/{ragazza.pk}/note"
    nota = _ok(_post(csq, url, {"testo": "Brava al bivacco"}))["note"][0]["id"]
    # No longer CSQ, still in the reparto: their own note.
    Incarico.objects.filter(persona=csq).update(data_fine=OGGI)
    assert _ok(_put(csq, f"/note/{nota}", {"testo": "Bravissima"}))
    assert not policy.puo_modificare_nota(capo.utente, Nota.objects.get())
    # Passed to the clan: a member of the group, but not of that reparto.
    _esce(csq)
    _entra(csq, clan)
    assert _get(csq, url).status_code == 404
    assert _put(csq, f"/note/{nota}", {"testo": "x"}).status_code == 404
    (vista,) = _ok(_put(capo, f"/note/{nota}", {"testo": "Brava"}))["note"]
    assert (vista["testo"], vista["autore"]) == ("Brava", "Sara Csq")


def test_redattore_del_verbale_finche_e_capo(capo, altro_capo, reparto, coca):
    staff = _riunione("Staff", [reparto], [altro_capo], cerchia=Cerchia.STAFF)
    di_coca = _riunione("Co.Ca.", [coca], [altro_capo])
    for evento in (staff, di_coca):
        verbale = _verbale(evento, definitivo=False, redattore=altro_capo)
        url = f"/eventi/{evento.pk}/verbale"
        assert policy.puo_scrivere_verbale(altro_capo.utente, verbale)
        assert _ok(_put(altro_capo, url, {"testo": "<p>Bozza</p>"}))["puo_scrivere"]
    _esce(altro_capo)
    for evento in (staff, di_coca):
        url = f"/eventi/{evento.pk}/verbale"
        assert _get(altro_capo, url).status_code == 404
        assert _put(altro_capo, url, {"testo": "x"}).status_code == 403
    # The staff goes on with it.
    assert _ok(_put(capo, f"/eventi/{staff.pk}/verbale", {"testo": "<p>Noi</p>"}))["puo_scrivere"]


def test_redattore_ragazza_finche_e_nel_gruppo(ragazza, reparto):
    evento = _riunione("Consiglio", [reparto], [ragazza], cerchia=Cerchia.CONSIGLIO_CAPI)
    verbale = _verbale(evento, definitivo=False, redattore=ragazza)
    assert policy.puo_scrivere_verbale(ragazza.utente, verbale)
    _esce(ragazza)
    assert not policy.puo_scrivere_verbale(ragazza.utente, verbale)
    assert not policy.puo_leggere_verbale(ragazza.utente, verbale)


# --- Who left the group (DEC-590) ------------------------------------------------------------


def _titoli(chi) -> set[str]:
    trovati = {e["titolo"] for e in _ok(_get(chi, "/eventi"))}
    trovati |= {e["titolo"] for e in _ok(_get(chi, "/eventi?riunioni=true"))}
    assert trovati == set(policy.eventi_visibili(chi.utente).values_list("titolo", flat=True))
    return trovati


def test_chi_esce_non_vede_piu_gli_eventi(capo, ragazza, genitore, reparto, estraneo):
    evento = _evento("Uscita", [reparto], [ragazza])
    for chi in (ragazza, genitore):
        assert _titoli(chi) == {"Uscita"}
        assert eventi_del_calendario(chi.utente).count() == 1
    assert _titoli(estraneo) == set()
    _esce(ragazza)
    for chi in (ragazza, genitore):
        assert _titoli(chi) == set()
        assert _get(chi, f"/eventi/{evento.pk}").status_code == 404
        assert not eventi_del_calendario(chi.utente).exists()
    assert _titoli(capo) == {"Uscita"}
    # Their own data stay: the file and the fees.
    for chi in (ragazza, genitore):
        assert _get(chi, f"/persone/{ragazza.pk}").status_code == 200
        assert _get(chi, f"/persone/{ragazza.pk}/fascicolo-anno").status_code == 200


def test_chi_esce_vede_ancora_le_sue_quote(ragazza, genitore):
    anno = OGGI.year + (OGGI.month >= 10)
    tipo = TipoQuota.objects.create(
        nome="Censimento",
        categoria=CategoriaQuota.values[0],
        anno=anno,
        importo="50.00",
        destinatari=Destinatari.values[0],
    )
    Quota.objects.create(tipo=tipo, persona=ragazza, periodo=OGGI, scadenza=OGGI, importo="50.00")
    _esce(ragazza)
    for chi in (ragazza, genitore):
        assert len(_ok(_get(chi, f"/mie-quote?anno={anno}"))["quote"]) == 1


def test_il_genitore_di_un_attivo_tiene_i_suoi_eventi(ragazza, genitore, reparto, gruppo):
    fratello = crea_persona("Luca", "Genitore", data_nascita=nato_anni_fa(13))
    _entra(fratello, reparto)
    RelazioneTutela.objects.create(tutore=genitore, minore=fratello, tipo="GENITORE")
    _evento("Della figlia", [reparto], [ragazza])
    _evento("Del figlio", [reparto], [fratello])
    genitori = _riunione("Genitori", [reparto], [genitore], cerchia=Cerchia.GENITORI)
    verbale = _verbale(genitori)
    _esce(ragazza)
    assert _titoli(genitore) == {"Del figlio", "Genitori"}
    assert policy.puo_leggere_verbale(genitore.utente, verbale)
    _esce(fratello)
    assert _titoli(genitore) == set()
    assert not policy.puo_leggere_verbale(genitore.utente, verbale)
    assert not policy.puo_leggere_convocazione(genitore.utente, genitori)
    assert not policy.vede_verbali(genitore.utente)


def test_un_ex_capo_genitore_non_vede_le_riunioni_dei_capi(altro_capo, ragazza, reparto, coca):
    staff = _riunione("Staff", [reparto], [altro_capo], cerchia=Cerchia.STAFF)
    di_coca = _riunione("Co.Ca.", [coca], [altro_capo])
    _evento("Uscita di allora", [reparto], [altro_capo])
    _evento("Uscita", [reparto], [ragazza])
    verbali = [_verbale(staff), _verbale(di_coca)]
    assert all(policy.puo_leggere_verbale(altro_capo.utente, v) for v in verbali)
    assert {"Staff", "Co.Ca."} <= _titoli(altro_capo)
    RelazioneTutela.objects.create(tutore=altro_capo, minore=ragazza, tipo="GENITORE")
    _esce(altro_capo)
    assert _titoli(altro_capo) == {"Uscita"}
    assert not any(policy.puo_leggere_verbale(altro_capo.utente, v) for v in verbali)


def test_verbali_dei_consigli_e_dei_selezionati(ragazza, genitore, reparto, in_attesa, capo):
    consiglio = _verbale(
        _riunione("Consiglio", [reparto], [ragazza], cerchia=Cerchia.CONSIGLIO_CAPI)
    )
    scelti = _verbale(
        _riunione("Scelti", [], [ragazza], cerchia=Cerchia.SCELTI, creato_da=capo.utente)
    )
    assert policy.puo_leggere_verbale(ragazza.utente, consiglio)
    for chi in (ragazza, genitore, capo):
        assert policy.puo_leggere_verbale(chi.utente, scelti)
    assert not policy.puo_leggere_verbale(in_attesa.utente, scelti)
    _esce(ragazza)
    _esce(capo)
    for chi in (ragazza, genitore, capo):
        assert not policy.puo_leggere_verbale(chi.utente, consiglio)
        assert not policy.puo_leggere_verbale(chi.utente, scelti)


def test_buonacaccia_di_un_adulto(rover, ragazza, genitore):
    campo = _evento("Campo", [], [rover], livello=Livello.ESTERNO, creato_da=rover.utente)
    _evento("Piccole Orme", [], [ragazza], livello=Livello.ESTERNO)
    assert _titoli(rover) == {"Campo"} and _titoli(genitore) == {"Piccole Orme"}
    assert policy.puo_modificare_evento_buonacaccia(rover.utente, campo)
    _esce(rover)
    assert _titoli(rover) == set()
    assert not policy.puo_modificare_evento_buonacaccia(rover.utente, campo)


# --- The log of the readings (DEC-592) ---------------------------------------------------------


def _come(chi, persona) -> Client:
    client = _client(chi)
    risposta = client.post(
        "/api/v1/impersonazione",
        {"persona_id": persona.pk, "motivo": "Mi ha chiesto aiuto"},
        content_type="application/json",
    )
    assert risposta.status_code == 201, risposta.content
    return client


def test_registro_delle_note_di_staff(capo, altro_capo, csq, ragazza, genitore):
    url = f"/persone/{ragazza.pk}/note"
    _ok(_get(altro_capo, url))
    assert _letture(Categoria.NOTE) == []  # nothing to read
    Nota.objects.create(
        persona=ragazza,
        tipo="STAFF",
        testo="Per tutti",
        autore=capo.utente,
        visibile_ragazzo=True,
        visibile_genitori=True,
        visibile_csq=True,
    )
    for chi in (altro_capo, csq, ragazza, genitore):
        assert _ok(_get(chi, url))["note"]
    assert _letture(Categoria.NOTE) == ["altro@example.invalid", "csq@example.invalid"]
    _ok(_get(altro_capo, f"/persone/{ragazza.pk}/fascicolo-anno"))
    assert len(_letture(Categoria.NOTE)) == 3
    # Used as a parent: written, with the real reader.
    assert _come(capo, genitore).get(f"/api/v1{url}").status_code == 200
    riga = AccessoDatoSensibile.objects.filter(categoria=Categoria.NOTE).order_by("pk").last()
    assert riga.utente == capo.utente and riga.per_conto_di == genitore.utente
    # The parents do not see the log.
    assert _get(genitore, f"/persone/{ragazza.pk}/accessi-sensibili").status_code == 403


def test_registro_dei_verbali(capo, capogruppo, ragazza, genitore, reparto):
    staff = _riunione("Staff", [reparto], [capo], cerchia=Cerchia.STAFF)
    scelti = _riunione("Scelti", [], [ragazza], cerchia=Cerchia.SCELTI, creato_da=capo.utente)
    for evento in (staff, scelti):
        verbale = _verbale(evento)
        url = f"/eventi/{evento.pk}/verbale"
        _ok(_get(capo, url))  # without the text it is not a reading
        assert not verbale.accessi.exists()
        _ok(_get(capo, f"{url}?testo=true"))
        (riga,) = _ok(_get(capogruppo, url))["accessi"]
        assert riga["chi"] == "Anna Capo"  # the name, not the email
        assert _ok(_get(capo, url))["accessi"] is None
    # The invited ragazza and her parents are not written, unless someone acts as them.
    url = f"/api/v1/eventi/{scelti.pk}/verbale?testo=true"
    for chi in (ragazza, genitore):
        assert _client(chi).get(url).status_code == 200
    assert scelti.verbale.accessi.count() == 1
    assert _come(capo, genitore).get(url).status_code == 200
    vista = _ok(_get(capogruppo, f"/eventi/{scelti.pk}/verbale"))["accessi"]
    assert vista[0]["chi"] == "Anna Capo al posto di Mario Genitore"


def test_registro_di_foto_presentazione_e_liberatoria(
    capo, altro_capo, ragazza, genitore, settings, tmp_path
):
    from django.core.files.base import ContentFile

    settings.MEDIA_ROOT = tmp_path
    evento = _evento("Piccole Orme", [], [ragazza], livello=Livello.ESTERNO)
    iscrizione = IscrizioneBuonaCaccia.objects.create(
        partecipazione=evento.partecipazioni.get(),
        iscritto_il=OGGI,
        stato="AMMESSO",
        presentazione="Curiosa e attenta",
    )
    iscrizione.foto.save("f.jpg", ContentFile(b"\xff\xd8\xff"), save=False)
    iscrizione.liberatoria_da_firmare.save("l.pdf", ContentFile(b"%PDF-1.4"), save=False)
    iscrizione.save()
    base = f"/buonacaccia/iscrizioni/{iscrizione.pk}"

    # The list of the registrations to follow does not carry the presentation.
    (riga,) = _ok(_get(capo, "/buonacaccia/iscrizioni?tutte=true"))
    assert riga["presentazione"] is None
    assert _letture(Categoria.BUONACACCIA) == []
    for chi in (altro_capo, ragazza, genitore):
        assert _get(chi, f"{base}/foto").status_code == 200
    assert _letture(Categoria.BUONACACCIA) == ["altro@example.invalid"]
    dettaglio = _ok(_get(altro_capo, f"/buonacaccia/eventi/{evento.pk}"))
    assert dettaglio["iscrizioni"][0]["presentazione"] == "Curiosa e attenta"
    assert _ok(_get(capo, f"{base}/riepilogo"))["presentazione"]
    assert _letture(Categoria.BUONACACCIA) == [
        "altro@example.invalid",
        "altro@example.invalid",
        "capo@example.invalid",
    ]
    for chi in (genitore, capo):
        assert _get(chi, f"{base}/liberatoria").status_code == 200
    assert _letture(Categoria.MODULI) == ["capo@example.invalid"]
    # Acting as the parent, the photo and the release form are written too.
    client = _come(capo, genitore)
    for cosa in ("foto", "liberatoria"):
        assert client.get(f"/api/v1{base}/{cosa}").status_code == 200
    assert len(_letture(Categoria.BUONACACCIA)) == 4
    assert len(_letture(Categoria.MODULI)) == 2


def test_registro_della_parte_riservata_del_punto_della_strada(rover, altro_capo, capogruppo):
    madre = crea_persona("Rita", "Madre", "rita@example.invalid")
    RelazioneTutela.objects.create(tutore=madre, minore=rover, tipo="GENITORE")
    VisibilitaGenitori.objects.create(persona=rover, decisa_il=timezone.now())
    periodo = PeriodoBranca.objects.create(
        persona=rover, branca="RS", data_inizio=OGGI - timedelta(days=200)
    )
    punto = PuntoStrada.objects.create(periodo=periodo, data=OGGI, sintesi="A buon punto")
    url = f"/persone/{rover.pk}/progressione"
    _ok(_get(altro_capo, url))
    assert _letture(Categoria.PUNTO_STRADA) == []  # nothing reserved
    punto.riservato = "Dubbi confidati"
    punto.save()
    for chi in (altro_capo, rover, madre):
        _ok(_get(chi, url))
    assert _letture(Categoria.PUNTO_STRADA) == ["altro@example.invalid"]
    assert _come(capogruppo, rover).get(f"/api/v1{url}").status_code == 200
    assert _letture(Categoria.PUNTO_STRADA)[-1] == "cg@example.invalid"


# --- What a CSQ or a capo in attesa does not read -------------------------------------------------


def test_il_motivo_solo_alla_famiglia_e_ai_capi(
    capo, altro_capo, capogruppo, in_attesa, csq, ragazza, genitore, squadriglia
):
    evento = _evento("Uscita", [], [csq], livello=Livello.SQUADRIGLIA, squadriglia=squadriglia)
    Partecipazione.objects.create(
        evento=evento,
        persona=ragazza,
        stato=StatoPartecipazione.NON_INVITATO,
        motivo="Una cosa delicata",
    )
    url = f"/eventi/{evento.pk}"

    def motivo(chi):
        riga = next(p for p in _ok(_get(chi, url))["partecipanti"] if p["persona_id"] == ragazza.pk)
        assert riga["stato"] == "NON_INVITATO"
        return riga["motivo"]

    for chi in (capo, altro_capo, capogruppo):
        assert motivo(chi) == "Una cosa delicata"
    for chi in (csq, in_attesa):
        assert motivo(chi) is None
        assert "delicata" not in _get(chi, url).content.decode()
    for chi in (ragazza, genitore):
        assert _ok(_get(chi, url))["mie"][0]["motivo"] == "Una cosa delicata"


def test_avvisi_della_pagina_dell_unita(capo, altro_capo, in_attesa, ragazza, reparto):
    def avvisi(chi):
        return " ".join(_ok(_get(chi, f"/unita/{reparto.pk}"))["avvisi"])

    # `ragazza` has no sex in BuonaStrada: the warning says so.
    for chi in (capo, altro_capo):
        assert "il sesso non è indicato" in avvisi(chi)
    assert "Giulia" not in avvisi(in_attesa)


def test_elenco_dei_presbiteri(capo, capogruppo, altro_capo, in_attesa):
    for chi in (capogruppo, capo):
        assert _get(chi, "/capi?presbiteri=true").status_code == 200
    for chi in (altro_capo, in_attesa):
        assert _get(chi, "/capi?presbiteri=true").status_code == 403
        assert _get(chi, "/capi").status_code == 200


def test_chi_ha_registrato_l_eccezione_col_nome(capo, capogruppo, ragazza, reparto):
    DerogaSquadriglia.objects.create(
        persona=ragazza,
        reparto=reparto,
        sesso_squadriglia="M",
        data_decisione=OGGI,
        motivazione="Prova",
        registrata_da=capogruppo.utente,
    )
    risposta = _get(capo, f"/persone/{ragazza.pk}/deroghe-squadriglia")
    assert _ok(risposta)["deroghe"][0]["registrata_da"] == "Bruno Gruppo"
    assert "@" not in risposta.content.decode()


def test_schede_sanitarie_di_un_evento_che_non_si_vede(
    altro_capo, capogruppo, estraneo, ragazza, reparto, capo
):
    staff = _riunione("Staff", [reparto], [capo], cerchia=Cerchia.STAFF)
    uscita = _evento("Uscita", [reparto], [ragazza])
    for chi, evento, atteso in (
        (altro_capo, staff, 404),
        (estraneo, uscita, 404),
        (altro_capo, uscita, 403),
        (ragazza, uscita, 403),
        (capo, uscita, 200),
    ):
        risposta = _get(chi, f"/eventi/{evento.pk}/schede-sanitarie.pdf")
        assert risposta.status_code == atteso, (chi, evento)


def test_quota_di_formazione_non_a_un_capo_in_attesa(capo, altro_capo, in_attesa):
    from apps.buonacaccia.models import QuotaFormazione

    evento = _evento("Campo", [], [altro_capo], livello=Livello.ESTERNO)
    QuotaFormazione.objects.create(partecipazione=evento.partecipazioni.get(), importo="80.00")
    url = f"/buonacaccia/eventi/{evento.pk}"
    for chi, vede in ((capo, True), (altro_capo, True), (in_attesa, False)):
        (adulto,) = _ok(_get(chi, url))["adulti"]
        assert (adulto["quota_versata"] is not None) is vede
