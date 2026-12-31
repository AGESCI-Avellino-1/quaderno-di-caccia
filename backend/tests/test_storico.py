"""What the audit log keeps, and what an erasure leaves behind (DEC-583)."""

import importlib
from datetime import date, timedelta
from decimal import Decimal

import pytest
from auditlog.models import LogEntry
from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models
from django.test import Client
from django.utils import timezone

from apps.accounts.models import AzioneAccount, LinkAttivazione
from apps.anagrafica.models import Appartenenza, Persona, UscitaDalGruppo
from apps.cassa.models import Cassa, Movimento, SpesaAnticipata, TipoCassa, TipoMovimento
from apps.core.storico import RISERVATO
from apps.diritti import servizi as diritti
from apps.eventi.models import Evento, Partecipazione, Presenza
from apps.note.models import Nota, RegoleRapporto
from apps.notifiche.models import PreferenzePush
from apps.permessi.models import AccessoDatoSensibile
from apps.quote.models import (
    Agevolazione,
    Pagamento,
    Quota,
    RipartizionePagamento,
    SegnalazionePagamento,
    TipoQuota,
)
from apps.sanitaria.models import Allergia, Farmaco, InformazioniSanitarie
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona

pytestmark = pytest.mark.django_db


def _client(persona) -> Client:
    client = Client()
    client.force_login(persona.utente)
    return client


def _scheda(chi, di, sostanza):
    risposta = _client(chi).put(
        f"/api/v1/persone/{di.pk}/sanitarie",
        {
            "nessuna_allergia": False,
            "nessun_farmaco": False,
            "esigenze_alimentari": f"Niente {sostanza}",
            "patologie": True,
            "patologie_dettaglio": f"Reazione a {sostanza}",
            "allergie": [{"tipo": "ALIMENTARE", "sostanza": sostanza, "gravita": "GRAVE"}],
            "farmaci": [{"nome": f"Farmaco-{sostanza}", "posologia": "1"}],
        },
        content_type="application/json",
    )
    assert risposta.status_code == 200, risposta.content


def _evento(titolo="Uscita di reparto", giorni=-10) -> Evento:
    inizio = timezone.now() + timedelta(days=giorni)
    return Evento.objects.create(
        titolo=titolo, tipo="USCITA", livello="UNITA", inizio=inizio, fine=inizio
    )


def _in_tutto_il_database(parola: str, tranne=()) -> list[str]:
    """Every table and column where a word is still written."""
    trovata = []
    for modello in apps.get_models(include_auto_created=True):
        if modello._meta.label in tranne or modello._meta.proxy:
            continue
        campi = [
            f.name
            for f in modello._meta.concrete_fields
            if not f.is_relation and not isinstance(f, models.BinaryField)
        ]
        for riga in modello._base_manager.values(*campi):
            trovata += [
                f"{modello._meta.label}.{campo}"
                for campo, valore in riga.items()
                if parola.lower() in str(valore).lower()
            ]
    return trovata


# --- The values never enter -------------------------------------------------------------------


def test_lo_storico_tiene_chi_quando_e_quale_campo(ragazza, genitore, capo):
    _scheda(genitore, ragazza, "Arachidi")
    _scheda(genitore, ragazza, "Lattosio")
    regole = RegoleRapporto.objects.create(persona=ragazza, testo="Affidata alla madre")
    regole.testo = "Affidata al padre"
    regole.save()
    invito = Partecipazione.objects.create(evento=_evento(), persona=ragazza)
    invito.motivo = "Ricovero in ospedale"
    invito.save()

    tutto = str(list(LogEntry.objects.values_list("object_repr", "changes", "changes_text")))
    for parola in ("Arachidi", "Lattosio", "Farmaco-", "Affidata", "Ricovero"):
        assert parola not in tutto
    scheda = LogEntry.objects.get_for_model(InformazioniSanitarie).filter(action=1).latest("pk")
    assert scheda.actor == genitore.utente
    assert scheda.changes["patologie_dettaglio"] == [RISERVATO, RISERVATO]
    # The old rows, deleted at each save: which fields, linked to the form, no values.
    tolta = LogEntry.objects.get_for_model(Allergia).get(action=2)
    assert tolta.changes["sostanza"] == [RISERVATO, RISERVATO]
    assert tolta.changes["informazioni"][0] == str(
        InformazioniSanitarie.objects.get(persona=ragazza).pk
    )
    assert "motivo" in LogEntry.objects.get_for_object(invito).latest("pk").changes


def test_ogni_dato_sanitario_e_mascherato():
    """A field added to these models is masked until someone decides otherwise."""
    from auditlog.registry import auditlog

    in_chiaro = {
        "inserite_da",
        "dati_modificati_il",
        "firmata_il",
        "prescrizione_consegnata_il",
        "creato_il",
        "aggiornato_il",
    }
    for modello in [*apps.get_app_config("sanitaria").get_models(), RegoleRapporto]:
        if modello._meta.model_name == "allegatosanitario":
            continue  # which documents and when, with no name and no file
        mascherati = set(auditlog.get_model_fields(modello)["mask_fields"])
        for f in modello._meta.concrete_fields:
            if not (f.primary_key or f.is_relation or f.name in in_chiaro):
                assert f.name in mascherati, f"{modello._meta.label}.{f.name}"


def test_la_migrazione_pulisce_i_valori_gia_scritti(ragazza):
    info = InformazioniSanitarie.objects.create(persona=ragazza)

    def vecchia(modello, **campi):
        return LogEntry.objects.create(
            content_type=ContentType.objects.get_for_model(modello),
            object_pk="7",
            object_id=7,
            action=2,
            actor_email="chi@example.invalid",
            **campi,
        )

    farmaco = vecchia(
        Farmaco,
        object_repr="Insulina",
        changes={"nome": ["Insulina", "None"], "informazioni": [str(info.pk), "None"]},
        changes_text="Insulina",
    )
    regole = vecchia(
        RegoleRapporto,
        object_repr="Regole",
        changes={"testo": ["Affidata alla madre", "None"], "persona": ["3", "None"]},
    )
    invito = vecchia(
        Partecipazione,
        object_repr="Invito",
        changes={"motivo": ["", "Febbre"], "stato": ["INVITATO", "NON_PARTECIPA"]},
        serialized_data={"fields": {"motivo": "Febbre"}},
    )
    altra = vecchia(Evento, object_repr="Campo", changes={"titolo": ["a", "b"]})

    migrazione = importlib.import_module("apps.core.migrations.0003_storico_senza_valori_riservati")
    migrazione.togli_i_valori(apps, None)
    for voce in (farmaco, regole, invito, altra):
        voce.refresh_from_db()
    assert farmaco.object_repr == "Farmaco" and farmaco.changes_text == ""
    assert farmaco.changes == {
        "nome": [RISERVATO, RISERVATO],
        "informazioni": [str(info.pk), "None"],
    }
    assert farmaco.actor_email == "chi@example.invalid" and farmaco.action == 2
    assert regole.changes == {"testo": [RISERVATO, RISERVATO], "persona": ["3", "None"]}
    assert invito.changes == {
        "motivo": [RISERVATO, RISERVATO],
        "stato": ["INVITATO", "NON_PARTECIPA"],
    }
    assert invito.serialized_data is None
    assert altra.changes == {"titolo": ["a", "b"]}


# --- Erasure ------------------------------------------------------------------------------------


def _ex_socia(ragazza):
    Appartenenza.objects.filter(persona=ragazza).update(data_fine=date.today())
    ragazza.appartenenze_squadriglia.update(data_fine=date.today())


def _riempi(ragazza, genitore, capo) -> None:
    """A life in the app, with a recognisable word in every free text."""
    ragazza.telefono_fisso = "0825000111"
    ragazza.codice_fiscale = "SPLGLI14A41A509X"
    ragazza.save()
    # The history remembers the name of before.
    ragazza.cognome = "Vecchiocognome"
    ragazza.save()
    ragazza.cognome = "Esploratrice"
    ragazza.save()
    _scheda(genitore, ragazza, "Canarino-uno")
    _scheda(genitore, ragazza, "Canarino-due")
    nota = Nota.objects.create(persona=ragazza, tipo="STAFF", testo="Canarino", autore=capo.utente)
    nota.delete()  # taken away by its author: its history has the name
    RegoleRapporto.objects.create(persona=ragazza, testo="Canarino")
    evento = _evento()
    Partecipazione.objects.create(
        evento=evento, persona=ragazza, stato="NON_PARTECIPA", motivo="Canarino in ospedale"
    )
    Presenza.objects.create(evento=evento, persona=ragazza, stato="ASSENTE")
    PreferenzePush.objects.create(persona=ragazza)
    LinkAttivazione.objects.create(persona=ragazza, impronta="x", scadenza=timezone.now())
    UscitaDalGruppo.objects.create(persona=ragazza, data=date.today())
    AzioneAccount.objects.create(
        account_id=ragazza.utente_id,
        email="giulia@example.invalid",
        tipo="SBLOCCA",
        motivo="Lo ha chiesto Giulia Esploratrice",
        fatta_da=capo.utente,
    )
    tipo = TipoQuota.objects.create(nome="Censimento", anno=2026, importo=Decimal("50"))
    quota = Quota.objects.create(
        tipo=tipo,
        persona=ragazza,
        importo=Decimal("50"),
        scadenza=date.today(),
        periodo=date(2025, 10, 1),
    )
    Agevolazione.objects.create(
        quota=quota, importo=Decimal("5"), decisa_il=date.today(), nota="Canarino"
    )


def test_dopo_la_cancellazione_non_resta_niente(ragazza, genitore, capo):
    _riempi(ragazza, genitore, capo)
    cassa = Cassa.objects.create(
        nome="Banca", tipo=TipoCassa.BANCA, data_saldo_iniziale=INIZIO_ANNO
    )
    movimento = Movimento.objects.create(
        cassa=cassa,
        data=date.today(),
        tipo=TipoMovimento.USCITA,
        importo=Decimal("5"),
        effetto=Decimal("-5"),
        descrizione="Rimborso a Giulia Esploratrice: pennarelli",
        voce_id="X",
    )
    _client(ragazza).get("/api/v1/io")
    _ex_socia(ragazza)
    assert _in_tutto_il_database("Canarino") and _in_tutto_il_database("Vecchiocognome")

    assert diritti.cancella(ragazza)["anonimizza"] is True

    for parola in (
        "Canarino",
        "Esploratrice",
        "Vecchiocognome",
        "0825000111",
        "SPLGLI14A41A509X",
        "giulia@example.invalid",
        "3330000000",
    ):
        assert _in_tutto_il_database(parola) == [], parola
    movimento.refresh_from_db()
    assert movimento.descrizione == "Rimborso a (dato cancellato): pennarelli"
    persona = Persona.objects.get(pk=ragazza.pk)
    rimasti = {
        f.name
        for f in Persona._meta.concrete_fields
        if getattr(persona, f.name) not in (None, "", False)
    }
    assert rimasti == {"id", "nome", "cognome", "creato_il", "aggiornato_il"}
    # Who else was there keeps their own history, and the group its accounts.
    assert Presenza.objects.filter(persona=persona).exists()
    assert LogEntry.objects.get_for_object(genitore).exists()
    assert LogEntry.objects.get_for_model(Quota).exists()


def test_un_socio_perde_solo_i_dati_dell_app(ragazza, genitore, capo):
    """Still a member: name and periods stay, with their history; the rest does not."""
    _riempi(ragazza, genitore, capo)
    esito = diritti.cancella(ragazza)
    assert esito["anonimizza"] is False
    assert any("Telefono fisso" in v for v in esito["voci"])
    ragazza.refresh_from_db()
    assert ragazza.nome == "Giulia" and ragazza.telefono_fisso == ""
    # The note on the money belongs to the accounts of who is still a member.
    assert set(_in_tutto_il_database("Canarino")) <= {
        "quote.Agevolazione.nota",
        "auditlog.LogEntry.changes",
    }
    assert "0825000111" not in str(list(LogEntry.objects.values_list("changes", flat=True)))
    assert not LogEntry.objects.get_for_model(InformazioniSanitarie).exists()
    assert not LogEntry.objects.get_for_model(Farmaco).exists()
    assert not LogEntry.objects.get_for_model(Nota).exists()
    assert LogEntry.objects.get_for_object(ragazza).exists()


def test_il_genitore_di_un_socio_tiene_il_telefono_fisso(ragazza, genitore):
    genitore.telefono_fisso = "0825000222"
    genitore.save()
    assert not any("fisso" in v for v in diritti.cancella(genitore)["voci"])
    genitore.refresh_from_db()
    assert genitore.telefono_fisso == "0825000222"


def test_i_dati_degli_altri_non_si_toccano(ragazza, genitore, capo, reparto):
    """Another girl's data, and a surname that begins like hers."""
    altra = crea_persona("Giulia", "Esploratriceverdi", "altra@example.invalid")
    Appartenenza.objects.create(
        persona=altra, unita=reparto, ruolo="RAGAZZO", data_inizio=date(2025, 10, 1)
    )
    _scheda(capo, altra, "Lattosio")
    storia = LogEntry.objects.get_for_object(altra).count()
    _ex_socia(ragazza)
    diritti.cancella(ragazza)
    assert LogEntry.objects.get_for_object(altra).count() == storia
    assert LogEntry.objects.filter(object_repr__contains="Esploratriceverdi Giulia").exists()
    assert LogEntry.objects.get_for_model(Allergia).exists() is False  # created in bulk
    assert LogEntry.objects.get_for_model(InformazioniSanitarie).exists()
    assert Allergia.objects.filter(informazioni__persona=altra).count() == 1


def test_genitore_con_un_pagamento_segnalato(ragazza, genitore):
    """It used to stop with a server error; one still to check stops with a reason."""
    segnalazione = SegnalazionePagamento.objects.create(
        metodo="BONIFICO", importo=Decimal("50"), data=date.today(), segnalata_da=genitore.utente
    )
    with pytest.raises(ValidationError, match="da verificare"):
        diritti.cancella(genitore)
    segnalazione.stato = "CONFERMATA"
    segnalazione.save()
    diritti.cancella(genitore)
    assert not SegnalazionePagamento.objects.exists()


# --- The access log -----------------------------------------------------------------------------


def test_il_registro_tiene_il_nome_di_chi_ha_letto(ragazza, capo, capogruppo, genitore):
    _client(capo).get(f"/api/v1/persone/{ragazza.pk}/sanitarie")
    capo.incarichi.all().delete()
    Appartenenza.objects.filter(persona=capo).update(data_fine=date.today())
    assert diritti.cancella(capo)["anonimizza"] is True

    accesso = AccessoDatoSensibile.objects.get(persona=ragazza)
    assert accesso.utente is None and accesso.nome_utente == "Anna Capo"
    righe = _client(capogruppo).get(f"/api/v1/persone/{ragazza.pk}/accessi-sensibili").json()
    assert righe[0]["chi"] == "Anna Capo"
    dati = _client(capogruppo).get(f"/api/v1/persone/{ragazza.pk}/fascicolo").json()
    assert dati["accessi_ai_dati_delicati"][-1]["Chi"] == "Anna Capo"
    # The log itself stays for the Co.Ca. only.
    assert (
        _client(genitore).get(f"/api/v1/persone/{ragazza.pk}/accessi-sensibili").status_code == 403
    )


def test_il_nome_di_chi_e_stato_sostituito_se_ne_va(ragazza, capo, genitore):
    AccessoDatoSensibile.objects.create(
        persona=capo,
        utente=capo.utente,
        nome_utente="Anna Capo",
        per_conto_di=ragazza.utente,
        nome_per_conto_di="Giulia Esploratrice",
        categoria="SANITARIE",
        azione="LETTURA",
    )
    _ex_socia(ragazza)
    diritti.cancella(ragazza)
    assert AccessoDatoSensibile.objects.get().chi == "Anna Capo al posto di Persona cancellata"


def test_i_nomi_delle_letture_di_prima(ragazza, capo, estraneo):
    from apps.accounts.models import User

    solo_account = User.objects.create_user(email="tecnico@example.invalid")
    for utente in (capo.utente, solo_account, None):
        AccessoDatoSensibile.objects.create(
            persona=ragazza, utente=utente, categoria="SANITARIE", azione="LETTURA"
        )
    migrazione = importlib.import_module("apps.permessi.migrations.0012_nomi_del_registro")
    migrazione.scrivi_i_nomi(apps, None)
    assert set(AccessoDatoSensibile.objects.values_list("nome_utente", flat=True)) == {
        "Anna Capo",
        "tecnico@example.invalid",
        "",
    }


# --- The full export ----------------------------------------------------------------------------


def test_il_fascicolo_ha_presenze_inviti_e_spese(ragazza, genitore, capo, capogruppo):
    _riempi(ragazza, genitore, capo)
    dati = _client(capogruppo).get(f"/api/v1/persone/{ragazza.pk}/fascicolo").json()
    assert dati["inviti_agli_eventi"][0]["Evento"] == "Uscita di reparto"
    assert dati["inviti_agli_eventi"][0]["Motivo"] == "Canarino in ospedale"
    assert dati["presenze"][0]["Presenza"] == "Assente"
    assert dati["agevolazioni"][0]["Nota"] == "Canarino"
    assert dati["uscite_dal_gruppo"] and dati["link_personali"] and dati["notifiche_scelte"]

    SpesaAnticipata.objects.create(
        capo=capo, data=date.today(), importo=Decimal("12.50"), descrizione="Colla"
    )
    dati = _client(capogruppo).get(f"/api/v1/persone/{capo.pk}/fascicolo").json()
    assert dati["spese_anticipate"][0]["Per cosa"] == "Colla"
    for altro in (capo, genitore, ragazza):
        assert _client(altro).get(f"/api/v1/persone/{ragazza.pk}/fascicolo").status_code == 403


def test_ogni_dato_di_una_persona_e_nel_fascicolo_o_escluso(ragazza):
    """A new model with a link to a person must be exported, or said why not."""
    collegati = {
        r.related_model._meta.label
        for r in Persona._meta.related_objects
        if r.many_to_many or r.on_delete is not models.SET_NULL
    }
    collegati = {e for e in collegati if not apps.get_model(e)._meta.auto_created}
    previsti = set(diritti.NEL_FASCICOLO) | set(diritti.FUORI_DAL_FASCICOLO)
    assert collegati <= previsti, collegati - previsti
    assert not set(diritti.NEL_FASCICOLO) & set(diritti.FUORI_DAL_FASCICOLO)
    sezioni = diritti.fascicolo(ragazza)
    assert set(diritti.NEL_FASCICOLO.values()) <= set(sezioni)


def test_una_spesa_di_chi_e_uscito(capogruppo, coca):
    """The refund stays in the accounts without the name; the receipt of a payment too."""
    capo = crea_capo("Piero", "Speso", "piero@example.invalid")
    cassa = Cassa.objects.create(
        nome="Banca", tipo=TipoCassa.BANCA, data_saldo_iniziale=INIZIO_ANNO
    )
    spesa = SpesaAnticipata.objects.create(
        capo=capo, data=date.today(), importo=Decimal("10"), descrizione="Corda per Piero Speso"
    )
    from apps.cassa.servizi import rimborsa

    movimento = rimborsa(spesa, cassa, capogruppo.utente)
    assert "Piero Speso" in movimento.descrizione
    Appartenenza.objects.filter(persona=capo).update(data_fine=date.today())
    diritti.cancella(capo)
    movimento.refresh_from_db()
    assert "Speso" not in movimento.descrizione and movimento.importo == Decimal("10")
    assert SpesaAnticipata.objects.get().capo_id == capo.pk
    assert _in_tutto_il_database("Speso") == []


def test_i_pagamenti_restano_come_documenti(ragazza, genitore):
    """`versato_da` is on the receipt: an accounting document keeps it."""
    tipo = TipoQuota.objects.create(nome="Censimento", anno=2026, importo=Decimal("50"))
    quota = Quota.objects.create(
        tipo=tipo,
        persona=ragazza,
        importo=Decimal("50"),
        scadenza=date.today(),
        periodo=date(2025, 10, 1),
    )
    pagamento = Pagamento.objects.create(
        data=date.today(),
        importo=Decimal("50"),
        metodo="CONTANTI",
        versato_da="Mario Genitore",
        anno_ricevuta=2026,
        numero_ricevuta=1,
    )
    RipartizionePagamento.objects.create(pagamento=pagamento, quota=quota, importo=Decimal("50"))
    _ex_socia(ragazza)
    diritti.cancella(ragazza)
    pagamento.refresh_from_db()
    assert pagamento.versato_da == "Mario Genitore"


TESTI_LIBERI = {
    "quote.Agevolazione": "nota",
    "quote.Pagamento": "note",
    "diritti.RichiestaDiritti": "note",
    "iscrizioni.RichiestaIscrizione": "motivo_rifiuto",
    "anagrafica.EccezioneUnita": "motivo",
    "progressione.Tappa": "motivazione",
    "progressione.Conclusione": "nota",
    "progressione.Impegno": "testo",
    "progressione.PuntoStrada": "sintesi",
}


@pytest.mark.parametrize(("modello", "campo"), TESTI_LIBERI.items())
def test_i_testi_liberi_non_entrano_nello_storico(modello, campo):
    from auditlog.diff import model_instance_diff

    classe = apps.get_model(modello)
    prima, dopo = classe(), classe(**{campo: "Parole riservate"})
    assert model_instance_diff(prima, dopo)[campo] == (RISERVATO, RISERVATO)


def test_la_migrazione_toglie_i_testi_liberi_gia_scritti():
    def vecchia(modello, **campi):
        return LogEntry.objects.create(
            content_type=ContentType.objects.get_for_model(apps.get_model(modello)),
            object_pk="7",
            object_id=7,
            object_repr="Descrizione",
            action=1,
            **campi,
        )

    voci = {
        modello: vecchia(
            modello,
            changes={campo: ["", "Parole riservate"], "aggiornato_il": ["a", "b"]},
            changes_text="Parole riservate",
            serialized_data={"fields": {campo: "Parole riservate", "id": 7}},
        )
        for modello, campo in TESTI_LIBERI.items()
    }
    senza = vecchia("quote.Pagamento", changes={"versato_da": ["a", "b"]})
    altra = vecchia("eventi.Evento", changes={"note": ["a", "b"]})
    migrazione = importlib.import_module("apps.core.migrations.0005_storico_senza_testi_liberi")
    migrazione.togli_i_testi(apps, None)
    for modello, voce in voci.items():
        campo = TESTI_LIBERI[modello]
        voce.refresh_from_db()
        assert voce.changes == {campo: [RISERVATO, RISERVATO], "aggiornato_il": ["a", "b"]}
        assert voce.changes_text == "" and voce.object_repr == "Descrizione"
        assert voce.serialized_data == {"fields": {campo: RISERVATO, "id": 7}}
    for voce in (senza, altra):
        prima = voce.changes
        voce.refresh_from_db()
        assert voce.changes == prima
