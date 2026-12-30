"""The privacy of the members (DEC-447): GESTIONE DIGITALE from BuonaStrada, the mark by hand,
the state of every member, the signed forms."""

from datetime import date

import pytest
from django.core.files.base import ContentFile
from django.test import Client

from apps.anagrafica.models import Persona
from apps.importazione.buonastrada import leggi_ricerca_soci
from apps.importazione.servizi import applica
from apps.permessi import policy
from apps.privacy import servizi
from apps.privacy.models import PrivacyFirmata, StatoFirmata, TipoModulo
from tests.conftest import nato_anni_fa
from tests.export_sintetico import costruisci_csv, righe_standard

pytestmark = pytest.mark.django_db
OGGI = date(2026, 10, 21)


def _client(chi) -> Client:
    client = Client()
    client.force_login(chi.utente)
    return client


def _importa(righe):
    return applica(leggi_ricerca_soci(costruisci_csv(righe), oggi=OGGI))


def test_gestione_digitale_da_buonastrada():
    righe = righe_standard()
    righe[0]["GESTIONE DIGITALE"] = "True"
    righe[1]["GESTIONE DIGITALE"] = "False"
    righe[2]["GESTIONE DIGITALE"] = ""  # the export does not say
    _importa(righe)
    giulia, luca, terzo = (Persona.objects.get(codice_socio=r["CODICE SOCIO"]) for r in righe[:3])
    assert giulia.gestione_digitale is True and servizi.stato(giulia).a_posto
    assert luca.gestione_digitale is False and servizi.stato(luca).stato == "MANCANTE"
    assert terzo.gestione_digitale is None


def test_il_segno_a_mano_cede_a_buonastrada():
    righe = righe_standard()
    righe[0]["GESTIONE DIGITALE"] = ""
    _importa(righe)
    giulia = Persona.objects.get(codice_socio=righe[0]["CODICE SOCIO"])
    servizi.segna_su_buonastrada(giulia, None)
    assert servizi.stato(giulia).stato == "SEGNATA"
    righe[0]["GESTIONE DIGITALE"] = "False"
    riepilogo = _importa(righe)
    giulia.refresh_from_db()
    assert giulia.privacy_su_buonastrada_il is None
    assert servizi.stato(giulia).stato == "MANCANTE"
    assert any("torna a servire il modulo privacy" in a["messaggio"] for a in riepilogo.avvisi)


def test_stato_con_il_modulo_firmato_e_i_18_anni(ragazza):
    ragazza.codice_socio = "1234567"
    ragazza.save()
    assert servizi.stato(ragazza).tipo == TipoModulo.MINORI
    firmata = PrivacyFirmata.objects.create(persona=ragazza, tipo=TipoModulo.MINORI)
    firmata.file.save("x.pdf", ContentFile(b"%PDF-1.4"), save=True)
    assert servizi.stato(ragazza).stato == "DA_VERIFICARE"
    firmata.stato = StatoFirmata.VALIDA
    firmata.save()
    assert servizi.stato(ragazza).a_posto
    # At 18 the parents' consent decays: the member's own is needed.
    ragazza.data_nascita = nato_anni_fa(18)
    ragazza.save()
    nuovo = servizi.stato(ragazza)
    assert nuovo.tipo == TipoModulo.MAGGIORENNI and nuovo.stato == "MANCANTE"


def test_chi_segna_la_privacy(capo, capogruppo, csq, ragazza, genitore, estraneo, coca):
    ragazza.codice_socio = "1234567"
    ragazza.save()
    url = f"/api/v1/persone/{ragazza.pk}/privacy-buonastrada"
    for chi in (csq, ragazza, genitore, estraneo):
        assert not policy.puo_gestire_privacy(chi.utente, ragazza)
        assert _client(chi).post(url).status_code in (403, 404)
    assert policy.puo_gestire_privacy(capo.utente, ragazza)  # the unit's staff
    assert _client(capo).post(url).status_code == 204
    ragazza.refresh_from_db()
    assert ragazza.privacy_su_buonastrada_da == capo
    dettaglio = _client(capo).get(f"/api/v1/persone/{ragazza.pk}").json()
    assert dettaglio["privacy"]["stato"] == "SEGNATA" and dettaglio["puo_gestire_privacy"]
    assert _client(capogruppo).delete(url).status_code == 204
    # A capo's privacy: the capigruppo only.
    assert not policy.puo_gestire_privacy(capo.utente, capogruppo)
    assert policy.puo_gestire_privacy(capogruppo.utente, capo)
    # When BuonaStrada says, that counts.
    ragazza.gestione_digitale = False
    ragazza.save()
    assert _client(capo).post(url).status_code == 400


def _testo_del_pdf(contenuto: bytes) -> bytes:
    """Every stream decoded, to find what was drawn."""
    import contextlib
    import io

    import pikepdf

    testo = b""
    with pikepdf.open(io.BytesIO(contenuto)) as pdf:
        for oggetto in pdf.objects:
            if isinstance(oggetto, pikepdf.Stream):
                # Images in formats pikepdf does not decode are skipped.
                with contextlib.suppress(pikepdf.PdfError):
                    testo += oggetto.read_bytes()
    return testo


def test_modulistica_privacy(capo, capogruppo, ragazza, settings, tmp_path):
    """DEC-447: the app's two forms, replaceable by the group's, and back."""
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": str(tmp_path)},
        },
    }
    assert _client(ragazza).get("/api/v1/privacy/moduli").status_code == 403
    elenco = _client(capo).get("/api/v1/privacy/moduli").json()
    assert [(m["tipo"], m["del_gruppo"]) for m in elenco] == [
        ("MAGGIORENNI", False),
        ("MINORI", False),
    ]
    vuoto = _client(capo).get("/api/v1/privacy/moduli/MINORI/vuoto")
    assert vuoto.content.startswith(b"%PDF") and len(vuoto.content) > 50_000
    url = "/api/v1/privacy/moduli/MINORI"
    from django.core.files.uploadedfile import SimpleUploadedFile

    def carica(chi, contenuto):
        return _client(chi).post(url, {"file": SimpleUploadedFile("m.pdf", contenuto)})

    assert carica(capo, b"%PDF-1.4 nostro").status_code == 403
    assert carica(capogruppo, b"non un pdf").status_code == 400
    assert carica(capogruppo, b"%PDF-1.4 nostro").json()["del_gruppo"] is True
    assert _client(capo).get(f"{url}/vuoto").content == b"%PDF-1.4 nostro"
    assert _client(capogruppo).delete(url).json()["del_gruppo"] is False


def test_modulo_precompilato_e_chi_lo_scarica(capo, csq, ragazza, genitore, estraneo):
    """The parents of a minor, the adult member, the staff; filled in with the app's data."""
    ragazza.codice_socio = "1234567"
    ragazza.save()
    url = f"/api/v1/persone/{ragazza.pk}/privacy/modulo"
    for chi in (csq, ragazza, estraneo):
        assert _client(chi).get(url).status_code == 404
    for chi in (genitore, capo):
        risposta = _client(chi).get(url)
        assert risposta.status_code == 200
        testo = _testo_del_pdf(risposta.content)
        assert b"Giulia Esploratrice" in testo and b"Mario Genitore" in testo
    # The adult fills in their own.
    genitore.codice_socio = "7654321"
    genitore.save()
    modulo = _client(genitore).get(f"/api/v1/persone/{genitore.pk}/privacy/modulo")
    assert modulo.status_code == 200 and b"Mario Genitore" in _testo_del_pdf(modulo.content)


def _png(colore=(200, 0, 0)) -> bytes:
    import io

    from PIL import Image

    uscita = io.BytesIO()
    Image.new("RGB", (60, 80), colore).save(uscita, "PNG")
    return uscita.getvalue()


def test_modulo_firmato_caricato_in_pdf_o_foto(capo, csq, ragazza, genitore):
    """DEC-447: a PDF, or the photos of the pages joined into one PDF."""
    import io

    import pikepdf
    from django.core.files.uploadedfile import SimpleUploadedFile

    ragazza.codice_socio = "1234567"
    ragazza.save()
    url = f"/api/v1/persone/{ragazza.pk}/privacy/firmata"

    def carica(chi, *file):
        return _client(chi).post(url, {"file": [SimpleUploadedFile(n, c) for n, c in file]})

    assert carica(csq, ("m.pdf", b"%PDF-1.4")).status_code == 404
    assert carica(genitore, ("m.txt", b"ciao")).status_code == 400
    stato = carica(genitore, ("p1.png", _png()), ("p2.png", _png((0, 0, 200)))).json()
    assert stato["stato"] == "DA_VERIFICARE" and stato["firmate"][0]["tipo"] == "MINORI"
    firmata = PrivacyFirmata.objects.get()
    with firmata.file.open("rb") as file, pikepdf.open(io.BytesIO(file.read())) as pdf:
        assert len(pdf.pages) == 2  # one page per photo
    assert firmata.caricata_da == genitore.utente
    # The parent sees the state, never the file again; the staff opens it, logged.
    assert not _client(genitore).get(url.replace("/firmata", "")).json()["puo_verificare"]
    assert _client(genitore).get(f"/api/v1/privacy/firmate/{firmata.pk}/file").status_code == 404
    from apps.permessi.models import AccessoDatoSensibile

    aperto = _client(capo).get(f"/api/v1/privacy/firmate/{firmata.pk}/file")
    assert aperto.status_code == 200 and aperto["Cache-Control"] == "no-store"
    assert AccessoDatoSensibile.objects.filter(persona=ragazza, utente=capo.utente).exists()


def test_verifica_con_i_consensi_o_rifiuto(capo, ragazza, genitore):
    """Valid with the consents, which become a correction; refused with a reason emailed."""
    from django.core import mail
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.anagrafica.models import CorrezioneAnagrafica

    ragazza.codice_socio = "1234567"
    ragazza.consenso_foto = False
    ragazza.consenso_commerciale = False
    ragazza.save()
    base = f"/api/v1/persone/{ragazza.pk}/privacy"
    _client(genitore).post(f"{base}/firmata", {"file": [SimpleUploadedFile("m.pdf", b"%PDF-1")]})
    prima = PrivacyFirmata.objects.get()
    url = f"/api/v1/privacy/firmate/{prima.pk}/verifica"
    assert _client(capo).post(url, {"valida": False}, "application/json").status_code == 400
    rifiuto = {"valida": False, "motivo": "Manca la firma del secondo genitore."}
    assert _client(capo).post(url, rifiuto, "application/json").json()["stato"] == "MANCANTE"
    assert mail.outbox[0].to == ["genitore@example.invalid"]
    assert "Manca la firma" in mail.outbox[0].body
    assert _client(capo).post(url, rifiuto, "application/json").status_code == 400  # done

    _client(genitore).post(f"{base}/firmata", {"file": [SimpleUploadedFile("m.pdf", b"%PDF-2")]})
    seconda = PrivacyFirmata.objects.exclude(pk=prima.pk).get()
    url = f"/api/v1/privacy/firmate/{seconda.pk}/verifica"
    assert _client(capo).post(url, {"valida": True}, "application/json").status_code == 400
    valida = {"valida": True, "consenso_foto": True, "consenso_commerciale": False}
    stato = _client(capo).post(url, valida, "application/json").json()
    assert stato["a_posto"] and stato["stato"] == "VALIDA"
    ragazza.refresh_from_db()
    assert ragazza.consenso_foto is True
    correzione = CorrezioneAnagrafica.objects.get(persona=ragazza, campo="consenso_foto")
    assert correzione.richiesta_da == capo.utente


def test_privacy_nei_diritti_dell_interessato(ragazza, genitore):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.diritti.servizi import fascicolo

    ragazza.codice_socio = "1234567"
    ragazza.save()
    _client(genitore).post(
        f"/api/v1/persone/{ragazza.pk}/privacy/firmata",
        {"file": [SimpleUploadedFile("m.pdf", b"%PDF-1")]},
    )
    assert fascicolo(ragazza)["privacy"][0]["Stato"] == "Da verificare"


def test_avviso_nel_profilo_elenco_e_promemoria(capo, capogruppo, ragazza, genitore, csq):
    """DEC-447: the parent finds the form to fill in; the staff lists who is missing and
    sends a reminder to whom they choose."""
    from django.core import mail

    ragazza.codice_socio = "1234567"
    ragazza.save()
    csq.codice_socio = "1234568"
    csq.gestione_digitale = True  # in order on BuonaStrada
    csq.save()
    profilo = _client(genitore).get("/api/v1/io").json()
    assert [p["id"] for p in profilo["privacy_da_compilare"]] == [ragazza.pk]
    assert _client(capo).get("/api/v1/io").json()["privacy_da_compilare"] == []

    elenco = _client(capo).get("/api/v1/privacy/elenco").json()
    assert [r["persona_id"] for r in elenco] == [ragazza.pk]  # not the CSQ, in order
    assert _client(csq).get("/api/v1/privacy/elenco").json() == []

    url = "/api/v1/privacy/promemoria"
    assert _client(csq).post(url, {"persone": [ragazza.pk]}, "application/json").status_code == 403
    esito = _client(capo).post(url, {"persone": [ragazza.pk]}, "application/json").json()
    assert esito == {"inviate": 1, "senza_indirizzo": []}
    assert mail.outbox[0].to == ["genitore@example.invalid"]
    assert f"/persone/{ragazza.pk}/privacy" in mail.outbox[0].body


# --- Censito in the year and the year's deadline (DEC-455) ------------------------------------


def _anno():
    from apps.core.anno import AnnoAssociativo

    return AnnoAssociativo.corrente()


def test_censito_nell_anno_ha_la_privacy_a_posto(ragazza):
    ragazza.codice_socio = "1234567"
    ragazza.censito_nel = _anno().anno_fine - 1  # last year's census only
    ragazza.save()
    assert servizi.stato(ragazza).stato == "MANCANTE"
    ragazza.censito_nel = _anno().anno_fine
    ragazza.save()
    situazione = servizi.stato(ragazza)
    assert situazione.a_posto and situazione.stato == "CENSITO"
    assert _anno().etichetta in situazione.testo


def test_l_importazione_scrive_l_anno_del_censimento():
    righe = righe_standard()
    righe[0]["GESTIONE DIGITALE"] = "False"
    _importa(righe)
    giulia = Persona.objects.get(codice_socio=righe[0]["CODICE SOCIO"])
    assert giulia.censito_nel == int(righe[0]["ANNO SCOUT"])
    # A later import of an older year never takes it back.
    vecchie = righe_standard()
    for riga in vecchie:
        riga["ANNO SCOUT"] = str(int(riga["ANNO SCOUT"]) - 1)
    _importa(vecchie)
    giulia.refresh_from_db()
    assert giulia.censito_nel == int(righe[0]["ANNO SCOUT"])


def test_chi_fissa_la_scadenza(capo, capogruppo, csq, ragazza, genitore, estraneo):
    url = "/api/v1/privacy/scadenza"
    anno = _anno()
    giorno = anno.inizio.replace(month=11, day=30)
    assert _client(capo).get(url).json() == {
        "anno": anno.etichetta,
        "data": None,
        "puo_fissare": False,
    }
    for chi in (csq, ragazza, genitore, estraneo):
        assert _client(chi).get(url).status_code == 403
    for chi in (capo, csq, ragazza, genitore, estraneo):
        corpo = {"data": giorno.isoformat()}
        assert _client(chi).put(url, corpo, "application/json").status_code == 403
    fissata = _client(capogruppo).put(url, {"data": giorno.isoformat()}, "application/json")
    assert fissata.json() == {
        "anno": anno.etichetta,
        "data": giorno.isoformat(),
        "puo_fissare": True,
    }
    fuori = anno.fine.replace(year=anno.fine.year + 1)
    assert (
        _client(capogruppo).put(url, {"data": fuori.isoformat()}, "application/json").status_code
        == 400
    )
    assert _client(capogruppo).put(url, {"data": None}, "application/json").json()["data"] is None


def test_scaduta_nell_elenco_e_data_nel_profilo(capo, capogruppo, ragazza, genitore, csq):
    from datetime import timedelta

    from django.utils import timezone

    ragazza.codice_socio = "1234567"
    ragazza.save()
    ieri = timezone.localdate() - timedelta(days=1)
    if ieri < _anno().inizio:  # the first day of the year: no yesterday in it
        ieri = _anno().inizio
    servizi.fissa_scadenza(ieri, None)
    elenco = _client(capo).get("/api/v1/privacy/elenco").json()
    assert [(r["persona_id"], r["scaduta"]) for r in elenco] == [
        (ragazza.pk, ieri < timezone.localdate())
    ]
    assert _client(genitore).get("/api/v1/io").json()["scadenza_privacy"] == ieri.isoformat()
    # Censito: in order, out of the list and of the reminders.
    ragazza.censito_nel = _anno().anno_fine
    ragazza.save()
    assert _client(capo).get("/api/v1/privacy/elenco").json() == []
    assert _client(genitore).get("/api/v1/io").json()["scadenza_privacy"] is None


def test_promemoria_una_settimana_prima_e_il_giorno(ragazza, genitore, csq):
    from datetime import timedelta

    from django.core import mail

    ragazza.codice_socio = "1234567"
    ragazza.save()
    csq.codice_socio = "1234568"
    csq.censito_nel = _anno().anno_fine  # in order: no reminder
    csq.save()
    giorno = _anno().inizio + timedelta(days=60)
    servizi.fissa_scadenza(giorno, None)
    assert servizi.promemoria_scadenza(giorno - timedelta(days=8)) == 0
    assert servizi.promemoria_scadenza(giorno - timedelta(days=7)) == 1
    assert mail.outbox[-1].to == ["genitore@example.invalid"]
    assert f"{giorno:%d/%m/%Y}" in mail.outbox[-1].subject
    assert servizi.promemoria_scadenza(giorno) == 1
    assert servizi.promemoria_scadenza(giorno + timedelta(days=1)) == 0


def test_migrazione_rilegge_l_anno_dai_file(settings, tmp_path):
    """0024: the year of the census again from the imports' files; the import records the
    export's latest year, not its first row's."""
    import importlib

    from django.apps import apps
    from django.core.files.base import ContentFile

    from apps.importazione.models import ImportazioneBuonaStrada

    settings.MEDIA_ROOT = tmp_path
    righe = righe_standard()
    vecchie = righe_standard()
    for riga in vecchie:
        riga["ANNO SCOUT"] = str(int(riga["ANNO SCOUT"]) - 1)
    contenuto = costruisci_csv(vecchie + righe)  # the oldest year first, as BuonaStrada
    _importa(righe)
    giulia = Persona.objects.get(codice_socio=righe[0]["CODICE SOCIO"])
    giulia.censito_nel = 1995  # what 0023 wrote on the first installation
    giulia.save()
    importazione = ImportazioneBuonaStrada.objects.create(
        nome_file="RicercaSoci.csv", sha256="x", anno_scout=1995, stato="APPLICATA"
    )
    importazione.file.save("RicercaSoci.csv", ContentFile(contenuto))
    migrazione = importlib.import_module("apps.anagrafica.migrations.0024_censito_nel_dai_file")
    migrazione.dai_file(apps, None)
    giulia.refresh_from_db()
    importazione.refresh_from_db()
    assert giulia.censito_nel == int(righe[0]["ANNO SCOUT"])
    assert importazione.anno_scout == int(righe[0]["ANNO SCOUT"])


def test_chi_ha_chiesto_l_iscrizione_solo_finche_e_da_completare(ragazza, genitore, estraneo):
    """Who asked to join for someone and is not their parent (DEC-573): the privacy form only
    while the registration is to complete; the parents always."""
    from apps.iscrizioni.models import RichiestaIscrizione

    richiesta = RichiestaIscrizione.objects.create(
        unita=ragazza.appartenenze.get().unita,
        nome="Giulia",
        cognome="Esploratrice",
        data_nascita=ragazza.data_nascita,
        codice_fiscale="",
        persona=ragazza,
        utente=estraneo.utente,
    )
    for stato, puo in (
        ("APPROVATA", True),
        ("SOSPESA", True),
        ("COMPLETATA", False),
        ("INSERITA", False),
        ("RECEPITA", False),
    ):
        richiesta.stato = stato
        richiesta.save()
        assert policy.compila_privacy(estraneo.utente, ragazza) is puo, stato
        assert policy.compila_privacy(genitore.utente, ragazza), stato
