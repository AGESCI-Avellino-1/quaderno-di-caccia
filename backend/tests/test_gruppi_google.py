"""The mailing lists as Google Groups (DEC-558): who should be in each, the preview, the update,
who leaves, everyone's address, and who may do what. Google is a dummy in memory."""

import json
import re
from datetime import date

import pytest
from auditlog.models import LogEntry
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.anagrafica.models import (
    Appartenenza,
    CorrezioneAnagrafica,
    RelazioneTutela,
    RuoloAppartenenza,
    VisibilitaGenitori,
)
from apps.diritti.servizi import cancella, fascicolo
from apps.gruppi_google import api, google, servizi
from apps.gruppi_google.models import (
    Ambito,
    Configurazione,
    Lista,
    MembroLista,
    SceltaPersona,
    TipoLista,
    Uscita,
)
from apps.impostazioni import funzioni
from apps.organizzazione.models import Incarico, RuoloIncarico, TipoUnita, Unita
from apps.permessi import policy
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa

pytestmark = pytest.mark.django_db
DIREZIONE = "direzione@gruppo.invalid"


class Finto:
    """Google in memory."""

    def __init__(self):
        self.gruppi: dict[str, dict[str, google.Membro]] = {}
        self.valori: dict[str, dict] = {}
        self.riceve: dict[tuple[str, str], bool] = {}
        self.rifiutati: set[str] = set()
        self.diario: list[tuple] = []
        self.guasto = ""
        self._n = 0

    def _controlla(self):
        if self.guasto:
            raise google.ErroreGoogle(self.guasto)

    def accede(self, dominio):
        return dominio == "gruppo.invalid"

    def gruppo(self, indirizzo):
        self._controlla()
        return {"email": indirizzo} if indirizzo in self.gruppi else None

    def crea(self, indirizzo, nome):
        self.diario.append(("crea", indirizzo))
        self.gruppi[indirizzo] = {}

    def imposta(self, indirizzo, valori):
        self.diario.append(("imposta", indirizzo))
        self.valori[indirizzo] = valori

    def membri(self, indirizzo):
        return list(self.gruppi[indirizzo].values())

    def aggiungi(self, gruppo, email, ruolo, riceve=True):
        if email in self.rifiutati:
            raise google.IndirizzoRifiutato("no")
        self.diario.append(("aggiungi", gruppo, email, ruolo))
        self._n += 1
        membro = google.Membro(f"id{self._n}", email, ruolo)
        self.gruppi[gruppo][membro.id] = membro
        self.riceve[gruppo, email] = riceve
        return membro.id

    def cambia(self, gruppo, membro, email, ruolo, riceve):
        self.diario.append(("cambia", gruppo, email, ruolo, riceve))
        self.gruppi[gruppo][membro] = google.Membro(membro, email, ruolo)
        self.riceve[gruppo, email] = riceve
        return membro

    def togli(self, gruppo, membro):
        email = self.gruppi[gruppo][membro].email
        self.diario.append(("togli", gruppo, email))
        del self.gruppi[gruppo][membro]

    # For the tests.
    def dentro(self, gruppo) -> dict[str, str]:
        return {m.email: m.ruolo for m in self.gruppi[gruppo].values()}

    def esce(self, gruppo, email):
        self.gruppi[gruppo] = {k: m for k, m in self.gruppi[gruppo].items() if m.email != email}


@pytest.fixture
def finto(monkeypatch, settings):
    settings.QDC_GRUPPI_CREDENZIALI = "/finta.json"
    f = Finto()
    monkeypatch.setattr(servizi, "Google", lambda: f)
    monkeypatch.setattr(api, "Google", lambda: f)
    monkeypatch.setattr(servizi, "SINCRONO", True)
    funzioni.imposta(funzioni.GRUPPI_GOOGLE, True)
    servizi.configura("gruppo.invalid", DIREZIONE)
    return f


@pytest.fixture
def clan(gruppo) -> Unita:
    return Unita.objects.create(gruppo=gruppo, nome="Clan Prova", tipo=TipoUnita.CLAN_FUOCO)


def _chiama(chi, metodo, url, dati=None):
    client = Client()
    client.force_login(chi.utente)
    return getattr(client, metodo)(
        f"/api/v1{url}", {} if dati is None else dati, content_type="application/json"
    )


def _ok(risposta):
    assert risposta.status_code == 200, risposta.content
    return risposta.json()


def _lista(ambito, unita, prefisso, tipo) -> Lista:
    voce = servizi.imposta(ambito, unita, prefisso, [tipo])
    return voce.liste.get(tipo=tipo)


def _collega(lista) -> Lista:
    c = servizi.confronta(lista, servizi.Google())
    servizi.collega(lista, [m.email for m in c.escono])
    lista.refresh_from_db()
    return lista


def _genitori(lista_reparto) -> Lista:
    return _collega(_lista(Ambito.UNITA, lista_reparto, "reparto", TipoLista.GENITORI))


GR = "reparto-genitori@gruppo.invalid"


# --- Who is in ----------------------------------------------------------------------------------


def test_genitori_di_unita_nuovo_gruppo(
    finto, reparto, capo, capogruppo, ragazza, genitore, genitrice_senza_account, estraneo
):
    lista = _genitori(reparto)
    assert lista.problema == "" and lista.aggiornata_il
    assert finto.dentro(GR) == {
        DIREZIONE: "OWNER",
        "genitore@example.invalid": "MEMBER",
        "lucia@example.invalid": "MEMBER",
        "capo@example.invalid": "MANAGER",
        "cg@example.invalid": "MANAGER",
    }
    # The capigruppo write there without receiving every email.
    assert finto.riceve[GR, "cg@example.invalid"] is False
    assert finto.riceve[GR, "capo@example.invalid"] is True
    # Closed before anybody enters.
    assert finto.diario[:2] == [("crea", GR), ("imposta", GR)]
    assert finto.valori[GR]["whoCanPostMessage"] == "ALL_MANAGERS_CAN_POST"
    assert finto.valori[GR]["whoCanViewMembership"] == "ALL_MANAGERS_CAN_VIEW"


def test_staff_esistente_non_cambia_impostazioni_e_toglie_i_gruppi_annidati(
    finto, reparto, capo, capogruppo
):
    indirizzo = "coca@gruppo.invalid"
    finto.gruppi[indirizzo] = {
        "a": google.Membro("a", "clan@gruppo.invalid", "MEMBER", "GROUP"),
        "b": google.Membro("b", DIREZIONE, "OWNER"),
        "c": google.Membro("c", "capo@example.invalid", "MANAGER"),
    }
    _collega(_lista(Ambito.COCA, None, "coca", TipoLista.COCA))
    assert finto.dentro(indirizzo) == {
        DIREZIONE: "OWNER",
        "capo@example.invalid": "MEMBER",
        "cg@example.invalid": "MANAGER",
    }
    assert indirizzo not in finto.valori


def test_staff_unito_di_due_unita_collegate(finto, gruppo, reparto, capo, coca):
    altro = Unita.objects.create(gruppo=gruppo, nome="Reparto Due", tipo=TipoUnita.REPARTO)
    altro.collegata_a, reparto.collegata_a = reparto, altro
    altro.save()
    reparto.save()
    luca = crea_capo("Luca", "Due", "luca@example.invalid")
    Incarico.objects.create(
        persona=luca, ruolo=RuoloIncarico.STAFF, unita=altro, data_inizio=INIZIO_ANNO
    )
    insieme = _collega(_lista(Ambito.COPPIA, altro, "reparto", TipoLista.STAFF))
    assert {"capo@example.invalid", "luca@example.invalid"} <= set(finto.dentro(insieme.indirizzo))
    una = _collega(_lista(Ambito.UNITA, altro, "due", TipoLista.STAFF))
    assert set(finto.dentro(una.indirizzo)) == {DIREZIONE, "luca@example.invalid"}
    # No longer linked: the app leaves the common group as it is and says so.
    Unita.objects.filter(pk__in=[altro.pk, reparto.pk]).update(collegata_a=None)
    servizi.aggiorna_tutte(completo=True)
    insieme.refresh_from_db()
    assert insieme.problema == servizi.NON_PIU_COLLEGATE


def test_soci_solo_rs(finto, reparto, clan, coca, capogruppo):
    with pytest.raises(Exception, match="non c'è per l'unità"):
        servizi.imposta(Ambito.UNITA, reparto, "reparto", [TipoLista.SOCI])
    rover = crea_persona("Rino", "Rover", "rino@example.invalid", data_nascita=nato_anni_fa(17))
    Appartenenza.objects.create(
        persona=rover, unita=clan, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    lista = _collega(_lista(Ambito.UNITA, clan, "clan", TipoLista.SOCI))
    assert lista.indirizzo == "clan-soci@gruppo.invalid"
    assert finto.dentro(lista.indirizzo)["rino@example.invalid"] == "MEMBER"


def test_genitori_di_un_maggiorenne_secondo_la_sua_scelta(finto, clan, coca):
    # Just 18: until they choose, or for six months, their parents are in (DEC-581).
    rover = crea_persona("Rino", "Rover", data_nascita=nato_anni_fa(18))
    Appartenenza.objects.create(
        persona=rover, unita=clan, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    madre = crea_persona("Ada", "Rover", email="ada@example.invalid")
    RelazioneTutela.objects.create(tutore=madre, minore=rover, tipo="GENITORE")
    lista = _collega(_lista(Ambito.UNITA, clan, "clan", TipoLista.GENITORI))
    assert "ada@example.invalid" in finto.dentro(lista.indirizzo)
    VisibilitaGenitori.objects.create(persona=rover, scheda=False)
    servizi.aggiorna_tutte()
    assert "ada@example.invalid" not in finto.dentro(lista.indirizzo)


def test_un_capo_usa_la_casella_del_dominio(finto, reparto, capo):
    capo.email = "anna@gruppo.invalid"
    capo.save()
    lista = _collega(_lista(Ambito.UNITA, reparto, "reparto", TipoLista.STAFF))
    assert "anna@gruppo.invalid" in finto.dentro(lista.indirizzo)


# --- The update ---------------------------------------------------------------------------------


def test_segue_i_cambi_di_unita(finto, reparto, capo, ragazza, genitore):
    _genitori(reparto)
    finto.diario.clear()
    assert servizi.aggiorna_tutte() == (0, 0)  # nothing changed: Google is not even asked
    Appartenenza.objects.filter(persona=ragazza).update(data_fine=date(2025, 10, 2))
    call_command("aggiorna_gruppi_google")
    assert ("togli", GR, "genitore@example.invalid") in finto.diario
    assert not MembroLista.objects.filter(indirizzo="genitore@example.invalid").exists()


def test_niente_senza_conferma_o_a_funzione_spenta(finto, reparto, capo, ragazza, genitore):
    _lista(Ambito.UNITA, reparto, "reparto", TipoLista.GENITORI)
    servizi.aggiorna_tutte(completo=True)
    assert finto.gruppi == {}
    lista = _genitori(reparto)
    funzioni.imposta(funzioni.GRUPPI_GOOGLE, False)
    finto.esce(GR, "capo@example.invalid")
    assert servizi.aggiorna_tutte(completo=True) == (0, 0)
    assert "capo@example.invalid" not in finto.dentro(lista.indirizzo)


def test_chi_esce_da_google_non_rientra_da_solo(
    finto, reparto, capo, capogruppo, ragazza, genitore, genitrice_senza_account
):
    lista = _genitori(reparto)
    finto.esce(GR, "genitore@example.invalid")
    finto.esce(GR, "capo@example.invalid")  # the app decides for who manages it
    servizi.aggiorna_tutte(completo=True)
    assert "genitore@example.invalid" not in finto.dentro(GR)
    assert finto.dentro(GR)["capo@example.invalid"] == "MANAGER"
    uscita = Uscita.objects.get()
    assert (uscita.persona, uscita.da_google) == (genitore, True)
    servizi.aggiorna_tutte(completo=True)
    assert "genitore@example.invalid" not in finto.dentro(GR)
    # Back only when asked, by who manages the lists.
    url = f"/gruppi-google/persone/{genitore.pk}/liste/{lista.pk}/rimetti"
    assert _chiama(capogruppo, "post", url, {"richiesto": False}).status_code == 422
    assert _chiama(capo, "post", url, {"richiesto": True}).status_code == 403
    _ok(_chiama(capogruppo, "post", url, {"richiesto": True}))
    assert "genitore@example.invalid" in finto.dentro(GR)


def test_si_ferma_se_uscirebbero_in_troppi(finto, reparto, capo, ragazza):
    for n in range(8):
        madre = crea_persona(f"M{n}", "Prova", email=f"m{n}@example.invalid")
        RelazioneTutela.objects.create(tutore=madre, minore=ragazza, tipo="GENITORE")
    lista = _genitori(reparto)
    Appartenenza.objects.filter(persona=ragazza).update(data_fine=date(2025, 10, 2))
    servizi.aggiorna_tutte()
    lista.refresh_from_db()
    assert lista.da_riconfermare and "m0@example.invalid" in finto.dentro(GR)
    finto.diario.clear()
    assert servizi.aggiorna_tutte(completo=True) == (0, 0)
    _collega(lista)
    assert "m0@example.invalid" not in finto.dentro(GR) and not lista.da_riconfermare


def test_una_lista_piccola_non_si_svuota_da_sola(finto, reparto, capo, ragazza):
    for n in range(3):
        madre = crea_persona(f"M{n}", "Prova", email=f"m{n}@example.invalid")
        RelazioneTutela.objects.create(tutore=madre, minore=ragazza, tipo="GENITORE")
    lista = _genitori(reparto)
    # One of three: an ordinary change.
    RelazioneTutela.objects.filter(tutore__nome="M0").delete()
    servizi.aggiorna_tutte()
    assert "m0@example.invalid" not in finto.dentro(GR)
    Appartenenza.objects.filter(persona=ragazza).update(data_fine=date(2025, 10, 2))
    servizi.aggiorna_tutte()
    lista.refresh_from_db()
    assert lista.da_riconfermare and lista.problema == servizi.TUTTI_FUORI.format(n=2)
    assert {"m1@example.invalid", "m2@example.invalid"} <= set(finto.dentro(GR))
    _collega(lista)
    assert set(finto.dentro(GR)) == {DIREZIONE, "capo@example.invalid"}


class Spento(BaseException):
    """The server stops there: nothing catches it."""


@pytest.mark.parametrize("tipo", [TipoLista.GENITORI, TipoLista.STAFF])
def test_interrotto_prima_delle_impostazioni(finto, monkeypatch, reparto, capo, ragazza, tipo):
    lista = _lista(Ambito.UNITA, reparto, "reparto", tipo)

    def spegne(*_):
        raise Spento

    with monkeypatch.context() as m:
        m.setattr(finto, "imposta", spegne)
        with pytest.raises(Spento):
            _collega(lista)
    assert finto.gruppi[lista.indirizzo] == {}  # there, open, and nobody in it
    # Unticked and ticked again, it still has to be closed.
    servizi.imposta(Ambito.UNITA, reparto, "reparto", [])
    _collega(_lista(Ambito.UNITA, reparto, "reparto", tipo))
    lista.refresh_from_db()
    assert not lista.da_impostare and lista.indirizzo in finto.valori
    # The same when the cron goes on by itself.
    del finto.valori[lista.indirizzo]
    Lista.objects.update(da_impostare=True, aggiornata_il=None)
    finto.gruppi[lista.indirizzo] = {}
    finto.diario.clear()
    lista.membri.all().delete()
    servizi.aggiorna_tutte()
    assert finto.diario[0] == ("imposta", lista.indirizzo)
    assert "capo@example.invalid" in finto.dentro(lista.indirizzo)


def test_gmail_senza_contare_i_punti(finto, reparto, capo, ragazza, genitore):
    finto.gruppi[GR] = {
        "a": google.Membro("a", "mario.genitore@gmail.com", "MEMBER"),
        "b": google.Membro("b", "altro.nome@example.invalid", "MEMBER"),
    }
    madre = crea_persona("Ada", "Prova", email="M.ario.Genitore@googlemail.com")
    RelazioneTutela.objects.create(tutore=madre, minore=ragazza, tipo="GENITORE")
    scelta = SceltaPersona.objects.create(persona=genitore, indirizzo="mariogenitore@gmail.com")
    lista = _lista(Ambito.UNITA, reparto, "reparto", TipoLista.GENITORI)
    c = servizi.confronta(lista, finto)
    # One mailbox, of two people, already there; elsewhere the dots count.
    assert [len(a.posti) for a in c.previsti.attesi.values() if "gmail" in a.indirizzo] == [2]
    assert [m.id for m in c.escono] == ["b"]
    _collega(lista)
    assert "a" in finto.gruppi[GR]
    madre.delete()
    scelta.indirizzo = "mario.geni.tore@gmail.com"
    scelta.save()
    servizi.aggiorna_tutte()
    servizi.aggiorna_tutte(completo=True)
    assert "a" in finto.gruppi[GR] and not Uscita.objects.exists()


def test_non_toglie_chi_google_dice_gia_dentro(
    finto, monkeypatch, reparto, capo, ragazza, genitore
):
    """An alias the app cannot know: Google answers with the member who is there already."""
    finto.gruppi[GR] = {"a": google.Membro("a", "alias@example.invalid", "MEMBER")}
    vera = finto.aggiungi

    def aggiungi(gruppo, email, ruolo, riceve=True):
        if email == "genitore@example.invalid":
            return "a"
        return vera(gruppo, email, ruolo, riceve)

    monkeypatch.setattr(finto, "aggiungi", aggiungi)
    _genitori(reparto)
    servizi.aggiorna_tutte(completo=True)
    assert "a" in finto.gruppi[GR] and not Uscita.objects.exists()


def test_la_conferma_vale_per_chi_si_e_visto(finto, reparto, capo, capogruppo):
    finto.gruppi["reparto@gruppo.invalid"] = {
        "a": google.Membro("a", "vecchio@example.invalid", "MEMBER")
    }
    lista = _lista(Ambito.UNITA, reparto, "reparto", TipoLista.STAFF)
    vista = _ok(_chiama(capogruppo, "get", f"/gruppi-google/liste/{lista.pk}/anteprima"))
    assert vista["esiste"] is True
    assert [e["indirizzo"] for e in vista["escono"]] == ["vecchio@example.invalid"]
    assert [e["nomi"] for e in vista["entrano"]] == [["Anna Capo"]]
    url = f"/gruppi-google/liste/{lista.pk}/conferma"
    assert _chiama(capogruppo, "post", url, {"escono": []}).status_code == 422
    assert "vecchio@example.invalid" in finto.dentro(lista.indirizzo)
    _ok(_chiama(capogruppo, "post", url, {"escono": ["vecchio@example.invalid"]}))
    assert "vecchio@example.invalid" not in finto.dentro(lista.indirizzo)


def test_cambia_proprietario_prima_entra_il_nuovo(finto, reparto, capo):
    lista = _collega(_lista(Ambito.UNITA, reparto, "reparto", TipoLista.STAFF))
    finto.diario.clear()
    servizi.configura("gruppo.invalid", "nuova@gruppo.invalid")
    servizi.aggiorna_tutte()
    assert finto.diario == [
        ("aggiungi", lista.indirizzo, "nuova@gruppo.invalid", "OWNER"),
        ("togli", lista.indirizzo, DIREZIONE),
    ]


def test_indirizzo_rifiutato_e_google_fermo(finto, reparto, capo, ragazza, genitore):
    finto.rifiutati.add("genitore@example.invalid")
    lista = _genitori(reparto)
    assert lista.membri.get(rifiutato=True).persona == genitore
    assert not Uscita.objects.exists()
    finto.guasto = "Google non risponde: riprova più tardi."
    servizi.aggiorna_tutte(completo=True)
    lista.refresh_from_db()
    assert lista.problema == finto.guasto and not lista.da_riconfermare
    finto.guasto = ""
    finto.rifiutati.clear()
    servizi.aggiorna_tutte(completo=True)
    lista.refresh_from_db()
    assert lista.problema == "" and "genitore@example.invalid" in finto.dentro(GR)
    assert Configurazione.carica().in_corso_dal is None


def test_gruppo_sparito_da_google_non_si_rifa_da_solo(finto, reparto, capo):
    lista = _collega(_lista(Ambito.UNITA, reparto, "reparto", TipoLista.STAFF))
    del finto.gruppi[lista.indirizzo]
    servizi.aggiorna_tutte(completo=True)
    lista.refresh_from_db()
    assert lista.da_riconfermare and lista.indirizzo not in finto.gruppi


def test_togliere_dalla_scelta_lascia_il_gruppo(finto, reparto, capo, ragazza, genitore):
    lista = _genitori(reparto)
    prima = finto.dentro(GR)
    servizi.imposta(Ambito.UNITA, reparto, "reparto", [TipoLista.STAFF])
    servizi.aggiorna_tutte(completo=True)
    lista.refresh_from_db()
    assert finto.dentro(GR) == prima and not lista.scelta and lista.collegata_il is None


# --- Addresses and choices ------------------------------------------------------------------------


def _segreto(mailoutbox) -> str:
    return re.search(r"/mailing-list/conferma/([\w-]+)", mailoutbox[-1].body)[1]


def _conferma(segreto: str):
    dati = json.dumps({"segreto": segreto})
    return Client().post(
        "/api/v1/gruppi-google/indirizzo/conferma", dati, content_type="application/json"
    )


def test_un_indirizzo_nuovo_vale_dopo_la_conferma(
    finto, reparto, capo, ragazza, genitore, mailoutbox
):
    _genitori(reparto)
    url = "/io/gruppi-google"
    mie = _ok(_chiama(genitore, "put", url, {"indirizzo": "a@example.invalid", "riceve": True}))
    assert (mie["in_attesa"], mie["origine"]) == ("a@example.invalid", "APP")
    assert mailoutbox[-1].to == ["a@example.invalid"]
    primo = _segreto(mailoutbox)
    assert primo not in str(list(LogEntry.objects.values_list("changes", flat=True)))
    # A second one takes its place; the choice about the emails leaves it there.
    _ok(_chiama(genitore, "put", url, {"indirizzo": "b@example.invalid", "riceve": True}))
    mie = _ok(_chiama(genitore, "put", url, {"indirizzo": "", "riceve": False}))
    assert mie["in_attesa"] == "b@example.invalid" and len(mailoutbox) == 2
    assert _conferma(primo).status_code == 422 == _conferma("").status_code
    assert "genitore@example.invalid" in finto.dentro(GR)
    secondo = _segreto(mailoutbox)
    # Opening the page does nothing: only its button confirms, and once.
    assert Client().get("/api/v1/gruppi-google/indirizzo/conferma").status_code == 405
    assert _conferma(secondo).status_code == 204
    assert _conferma(secondo).status_code == 422
    assert "b@example.invalid" in finto.dentro(GR)
    assert "genitore@example.invalid" not in finto.dentro(GR)
    # Back to the app's: already known, at once.
    mie = _ok(_chiama(genitore, "put", url, {"indirizzo": "", "riceve": True}))
    assert (mie["origine"], mie["in_attesa"]) == ("APP", "")
    assert len(mailoutbox) == 2


def test_la_conferma_scade_e_si_annulla(finto, reparto, capo, ragazza, genitore, mailoutbox):
    _genitori(reparto)
    dati = {"indirizzo": "a@example.invalid", "riceve": True}
    _ok(_chiama(genitore, "put", "/io/gruppi-google", dati))
    assert _ok(_chiama(genitore, "delete", "/io/gruppi-google/in-attesa"))["in_attesa"] == ""
    assert _conferma(_segreto(mailoutbox)).status_code == 422
    _ok(_chiama(genitore, "put", "/io/gruppi-google", dati))
    SceltaPersona.objects.update(in_attesa_fino_al=timezone.now())
    assert _ok(_chiama(genitore, "get", "/io/gruppi-google"))["in_attesa"] == ""
    assert _conferma(_segreto(mailoutbox)).status_code == 422
    call_command("aggiorna_gruppi_google")
    assert SceltaPersona.objects.get().in_attesa == ""
    assert "a@example.invalid" not in finto.dentro(GR)


def test_gli_indirizzi_gia_scelti_restano(finto, reparto, capo, ragazza, genitore, mailoutbox):
    SceltaPersona.objects.create(persona=genitore, indirizzo="scelto@example.invalid")
    _genitori(reparto)
    dati = {"indirizzo": "scelto@example.invalid", "riceve": False}
    assert _ok(_chiama(genitore, "put", "/io/gruppi-google", dati))["origine"] == "PERSONA"
    assert "scelto@example.invalid" in finto.dentro(GR) and mailoutbox == []


def test_le_mie_scelte(finto, reparto, capo, ragazza, genitore, mailoutbox):
    _lista(Ambito.UNITA, reparto, "reparto", TipoLista.GENITORI)
    assert _ok(_chiama(genitore, "get", "/io/gruppi-google"))["liste"] == []  # not confirmed
    lista = _genitori(reparto)
    mie = _ok(_chiama(genitore, "get", "/io/gruppi-google"))
    assert mie["origine"] == "APP" and mie["liste"][0]["stato"] == "DENTRO"
    assert mie["liste"][0]["puo_uscire"] is True
    nuovo = {"indirizzo": "Foto@Example.invalid", "riceve": False}
    _ok(_chiama(genitore, "put", "/io/gruppi-google", nuovo))
    assert _conferma(_segreto(mailoutbox)).status_code == 204
    mie = _ok(_chiama(genitore, "get", "/io/gruppi-google"))
    assert mie["origine"] == "PERSONA" and mie["puo_buonastrada"] is True
    assert "foto@example.invalid" in finto.dentro(GR)
    assert "genitore@example.invalid" not in finto.dentro(GR)
    assert finto.riceve[GR, "foto@example.invalid"] is False
    genitore.refresh_from_db()
    assert genitore.email == "" and not CorrezioneAnagrafica.objects.exists()
    mie = _ok(_chiama(genitore, "post", "/io/gruppi-google/buonastrada"))
    assert mie["puo_buonastrada"] is False
    assert CorrezioneAnagrafica.objects.get().valore_corretto == "foto@example.invalid"
    _ok(_chiama(genitore, "post", f"/io/gruppi-google/{lista.pk}/esci"))
    assert "foto@example.invalid" not in finto.dentro(GR)
    _ok(_chiama(genitore, "post", f"/io/gruppi-google/{lista.pk}/rientra"))
    assert "foto@example.invalid" in finto.dentro(GR)
    # Not a parent there: nothing to leave.
    assert _chiama(capo, "post", f"/io/gruppi-google/{lista.pk}/esci").status_code == 404


def test_due_genitori_con_lo_stesso_indirizzo(
    finto, reparto, capo, ragazza, genitore, genitrice_senza_account
):
    lista = _genitori(reparto)
    SceltaPersona.objects.create(persona=genitore, indirizzo="lucia@example.invalid")
    servizi.aggiorna_tutte()
    assert "genitore@example.invalid" not in finto.dentro(GR)
    Uscita.objects.create(lista=lista, persona=genitore)
    servizi.aggiorna_tutte()
    assert "lucia@example.invalid" in finto.dentro(GR)


@pytest.mark.parametrize("indirizzo", ["non valido", DIREZIONE, GR])
def test_indirizzi_non_ammessi(finto, reparto, capo, ragazza, genitore, indirizzo):
    _genitori(reparto)
    dati = {"indirizzo": indirizzo, "riceve": True}
    assert _chiama(genitore, "put", "/io/gruppi-google", dati).status_code == 422


def test_assistenza_nel_registro_e_con_la_conferma(
    finto, reparto, capo, capogruppo, ragazza, genitore, mailoutbox
):
    _genitori(reparto)
    url = f"/gruppi-google/persone/{genitore.pk}"
    riga = _ok(_chiama(capogruppo, "put", url, {"indirizzo": "nuova@example.invalid"}))
    assert (riga["origine"], riga["in_attesa"]) == ("APP", "nuova@example.invalid")
    voce = LogEntry.objects.get_for_model(SceltaPersona).latest("pk")
    assert voce.actor == capogruppo.utente and "nuova@example.invalid" in str(voce.changes)
    # Only the new address is written to.
    assert [m.to for m in mailoutbox] == [["nuova@example.invalid"]]
    assert _chiama(capo, "delete", f"{url}/in-attesa").status_code == 403
    assert _conferma(_segreto(mailoutbox)).status_code == 204
    riga = _ok(_chiama(capogruppo, "get", "/gruppi-google/persone"))
    riga = next(r for r in riga if r["persona_id"] == genitore.pk)
    assert riga["origine"] == "ASSISTENZA" and riga["modificata_da"] == "Bruno Gruppo"
    assert "nuova@example.invalid" in finto.dentro(GR)
    # Their own choice about the emails does not make it theirs.
    dati = {"indirizzo": "nuova@example.invalid", "riceve": False}
    assert _ok(_chiama(genitore, "put", "/io/gruppi-google", dati))["origine"] == "ASSISTENZA"
    riga = _ok(_chiama(capogruppo, "put", url, {"indirizzo": ""}))
    assert riga["origine"] == "APP" and riga["indirizzo"] == "genitore@example.invalid"


def test_elenco_persone(finto, reparto, capo, capogruppo, ragazza, genitore, estraneo):
    _genitori(reparto)
    righe = {r["nome"]: r for r in _ok(_chiama(capogruppo, "get", "/gruppi-google/persone"))}
    assert set(righe) == {"Anna Capo", "Bruno Gruppo", "Mario Genitore"}  # no E/G
    assert righe["Mario Genitore"]["chi"] == ["genitore"]
    url = f"/gruppi-google/persone/{ragazza.pk}"
    assert _chiama(capogruppo, "put", url, {"indirizzo": "a@b.it"}).status_code == 404


# --- Who may --------------------------------------------------------------------------------------


def test_chi_gestisce(finto, reparto, capo, capogruppo, ragazza, genitore, csq, estraneo):
    amministratore = crea_capo("Tea", "Tecnica", "tea@example.invalid")
    amministratore.utente.amministratore_tecnico = True
    amministratore.utente.save()
    for chi, puo in (
        (capogruppo, True),
        (amministratore, True),
        (capo, False),
        (csq, False),
        (ragazza, False),
        (genitore, False),
        (estraneo, False),
    ):
        assert policy.puo_gestire_gruppi_google(chi.utente) is puo
        atteso = 200 if puo else 403
        assert _chiama(chi, "get", "/gruppi-google").status_code == atteso
        assert _chiama(chi, "get", "/gruppi-google/persone").status_code == atteso
        assert _ok(_chiama(chi, "get", "/io"))["gruppi_google"] is puo
        vede = puo or chi == capo
        assert policy.puo_vedere_gruppi_google(chi.utente, reparto) is vede
        risposta = _chiama(chi, "get", f"/unita/{reparto.pk}/gruppi-google")
        assert risposta.status_code == (200 if vede else 403)
    for metodo, url, dati in (
        ("put", "/gruppi-google/configurazione", {"dominio": "a.it", "proprietario": "x@a.it"}),
        ("post", "/gruppi-google/controlla", {}),
        ("put", "/gruppi-google/prefissi", {"ambito": "COCA", "prefisso": "x", "liste": []}),
        ("delete", "/gruppi-google/prefissi/1", {}),
        ("get", "/gruppi-google/liste/1/anteprima", {}),
        ("post", "/gruppi-google/liste/1/conferma", {"escono": []}),
        ("put", f"/gruppi-google/persone/{genitore.pk}", {"indirizzo": "a@b.it"}),
    ):
        assert _chiama(capo, metodo, url, dati).status_code == 403, url


def test_pagina_dei_gruppi_e_senza_email(finto, reparto, capo, capogruppo, ragazza):
    padre = crea_persona("Piero", "Senza")
    RelazioneTutela.objects.create(tutore=padre, minore=ragazza, tipo="GENITORE")
    dati = {
        "ambito": "UNITA",
        "unita_id": reparto.pk,
        "prefisso": "Reparto",
        "liste": ["GENITORI"],
    }
    pagina = _ok(_chiama(capogruppo, "put", "/gruppi-google/prefissi", dati))
    voce = next(p for p in pagina["prefissi"] if p["ambito"] == "UNITA")
    assert voce["prefisso"] == "reparto"
    assert [(x["tipo"], x["scelta"]) for x in voce["liste"]] == [
        ("STAFF", False),
        ("GENITORI", True),
    ]
    assert voce["liste"][1]["senza_indirizzo"] == 1
    unita = _ok(_chiama(capo, "get", f"/unita/{reparto.pk}/gruppi-google"))
    assert unita[0]["senza_indirizzo"] == ["Piero Senza"] and unita[0]["attiva"] is False
    # The same address twice, the owner's, a prefix that cannot be one.
    for prefisso in ("reparto", "con spazi", "direzione"):
        coca = {"ambito": "COCA", "prefisso": prefisso, "liste": ["COCA"]}
        atteso = 200 if prefisso == "reparto" else 422  # reparto@ itself is still free
        assert _chiama(capogruppo, "put", "/gruppi-google/prefissi", coca).status_code == atteso
    staff = dati | {"liste": ["STAFF", "GENITORI"]}
    assert _chiama(capogruppo, "put", "/gruppi-google/prefissi", staff).status_code == 422
    assert _ok(_chiama(capogruppo, "post", "/gruppi-google/controlla"))["ok"] is True


def test_spenta_risponde_404(finto, reparto, capogruppo):
    funzioni.imposta(funzioni.GRUPPI_GOOGLE, False)
    for url in (
        "/gruppi-google",
        "/gruppi-google/persone",
        "/io/gruppi-google",
        f"/unita/{reparto.pk}/gruppi-google",
    ):
        assert _chiama(capogruppo, "get", url).status_code == 404


def test_copia_e_cancellazione_dei_dati(finto, reparto, capo, capogruppo, ragazza, genitore):
    lista = _genitori(reparto)
    SceltaPersona.objects.create(persona=genitore, indirizzo="foto@example.invalid")
    servizi.aggiorna_tutte()
    dati = fascicolo(genitore)["mailing_list"]
    assert dati["Indirizzo scelto"] == "foto@example.invalid" and GR in dati["Mailing list"]
    RelazioneTutela.objects.filter(tutore=genitore).delete()
    cancella(genitore)
    assert not SceltaPersona.objects.exists()
    servizi.aggiorna_tutte()
    assert "foto@example.invalid" not in finto.dentro(GR)
    assert not lista.membri.filter(indirizzo="foto@example.invalid").exists()


# --- The calls to Google ----------------------------------------------------------------------------


class Risposta:
    def __init__(self, stato, dati=None):
        self.status_code, self._dati = stato, dati or {}
        self.ok = stato < 400
        self.text = str(self._dati)

    def json(self):
        return self._dati


@pytest.fixture
def rete(monkeypatch, settings):
    settings.QDC_GRUPPI_CREDENZIALI = "/finta.json"
    monkeypatch.setattr(google.drive, "leggi_credenziali", lambda p: {})
    monkeypatch.setattr(google.drive, "token_di", lambda chiave, ambito: "t")
    monkeypatch.setattr(google, "ATTESE", (0, 0))
    chiamate, risposte = [], []

    def request(metodo, url, **kw):
        chiamate.append((metodo, url, kw))
        return risposte.pop(0)

    monkeypatch.setattr(google.requests, "request", request)
    return chiamate, risposte


def test_google_pagine_e_nuovi_tentativi(rete):
    chiamate, risposte = rete
    risposte += [
        Risposta(503),
        Risposta(200, {"members": [{"id": "1", "email": "A@b.it"}], "nextPageToken": "p"}),
        Risposta(200, {"members": [{"id": "2", "type": "CUSTOMER"}]}),
    ]
    trovati = google.Google().membri("x@y.it")
    assert [(m.id, m.email) for m in trovati] == [("1", "a@b.it"), ("2", "")]
    assert chiamate[-1][2]["params"]["pageToken"] == "p"


def test_google_gia_membro_e_indirizzo_rifiutato(rete):
    chiamate, risposte = rete
    risposte += [Risposta(409), Risposta(200, {"id": "9"}), Risposta(404)]
    g = google.Google()
    assert g.aggiungi("x@y.it", "a@b.it", "MANAGER", False) == "9"
    assert chiamate[-1][0] == "PUT"
    assert chiamate[-1][2]["json"]["delivery_settings"] == "NONE"
    with pytest.raises(google.IndirizzoRifiutato):
        g.aggiungi("x@y.it", "non-c-e@b.it", "MEMBER")


def test_google_spiega_i_rifiuti(rete):
    _, risposte = rete
    risposte += [
        Risposta(403, {"error": {"message": "Not Authorized to access this resource/api"}})
    ] * 2
    with pytest.raises(google.ErroreGoogle, match="Groups Admin"):
        google.Google().gruppo("x@y.it")
    risposte.append(Risposta(409))
    with pytest.raises(google.ErroreGoogle, match="già usato"):
        google.Google().crea("x@y.it", "X")
