"""A family's credit (DEC-553): who paid an event's fee and no longer takes part."""

# ruff: noqa: F811  (the fixtures of the PayPal tests)

from datetime import datetime, time, timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.anagrafica.models import (
    Appartenenza,
    RelazioneTutela,
    RuoloAppartenenza,
    VisibilitaGenitori,
)
from apps.cassa import servizi as cassa
from apps.cassa.models import Cassa, Movimento, TipoCassa
from apps.core.anno import AnnoAssociativo
from apps.eventi.models import Evento, Partecipazione, StatoPartecipazione
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.quote import crediti, ricevute, servizi
from apps.quote.models import (
    CategoriaQuota,
    Credito,
    Destinatari,
    MetodoPagamento,
    Pagamento,
    Quota,
    TipoQuota,
)
from tests import test_paypal_app as paypal_app
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa
from tests.test_paypal_app import collegato, conto, finto, tesoriere  # noqa: F401

pytestmark = pytest.mark.django_db

D = Decimal


def oggi():
    return timezone.localdate()


@pytest.fixture(autouse=True)
def dopo_il_commit(django_capture_on_commit_callbacks):
    """Runs what waits for the commit, as in real life."""
    return lambda: django_capture_on_commit_callbacks(execute=True)


@pytest.fixture
def banca(gruppo):
    return Cassa.objects.create(
        nome="Conto", tipo=TipoCassa.BANCA, saldo_iniziale=0, data_saldo_iniziale=INIZIO_ANNO
    )


@pytest.fixture
def contanti(reparto):
    return Cassa.objects.create(
        nome="Contanti reparto",
        tipo=TipoCassa.CONTANTI,
        unita=reparto,
        saldo_iniziale=0,
        data_saldo_iniziale=INIZIO_ANNO,
    )


def _evento(reparto, *persone, titolo="Campo invernale", livello="UNITA"):
    inizio = timezone.make_aware(datetime.combine(oggi() + timedelta(days=20), time(9)))
    evento = Evento.objects.create(
        titolo=titolo, inizio=inizio, fine=inizio + timedelta(days=2), livello=livello
    )
    if livello == "UNITA":
        evento.unita.add(reparto)
    for p in persone:
        Partecipazione.objects.create(evento=evento, persona=p)
    return evento


def _quota_evento(evento, *importi):
    tipo = TipoQuota.objects.create(
        nome=f"Quota {evento.titolo}",
        categoria=CategoriaQuota.EVENTO,
        anno=AnnoAssociativo.da_data(oggi()).anno_fine,
        importo=sum(D(i) for i in importi),
        destinatari=Destinatari.TUTTI,
        evento=evento,
        rate=[
            {
                "descrizione": f"Rata {n}",
                "importo": i,
                "scadenza": (oggi() + timedelta(days=n)).isoformat(),
            }
            for n, i in enumerate(importi, 1)
        ],
    )
    servizi.emetti_evento(tipo)
    return tipo


def _quota(persona, importo, giorni=30, nome="Quota di gruppo"):
    tipo = TipoQuota.objects.create(
        nome=nome,
        categoria=CategoriaQuota.GRUPPO,
        anno=AnnoAssociativo.da_data(oggi()).anno_fine,
        importo=D(importo),
        destinatari=Destinatari.TUTTI,
        scadenza=oggi() + timedelta(days=giorni),
    )
    return Quota.objects.create(
        tipo=tipo,
        persona=persona,
        periodo=tipo.anno_associativo.inizio,
        scadenza=tipo.scadenza,
        importo=D(importo),
    )


def _paga(*quote, metodo=MetodoPagamento.BONIFICO, importo=None):
    return servizi.registra_pagamento(
        data=oggi(),
        metodo=metodo,
        versato_da="Mario Genitore",
        righe=[servizi.Riga(q, importo or q.residuo) for q in quote],
        utente=None,
    )


@pytest.fixture
def campo(reparto, ragazza, genitore, banca, contanti):
    """An event of 100 €, paid in two instalments by bank transfer."""
    evento = _evento(reparto, ragazza)
    _quota_evento(evento, "40", "60")
    for quota in Quota.objects.filter(tipo__evento=evento):
        _paga(quota)
    return evento


@pytest.fixture
def fratello(reparto, genitore):
    persona = crea_persona("Paolo", "Rossi", data_nascita=nato_anni_fa(13), sesso="M")
    Appartenenza.objects.create(
        persona=persona,
        unita=reparto,
        ruolo=RuoloAppartenenza.RAGAZZO,
        data_inizio=INIZIO_ANNO,
    )
    RelazioneTutela.objects.create(tutore=genitore, minore=persona)
    return persona


def _rinuncia(evento, persona, **campi):
    dati = {"rimborso": D(0), "credito": D(0), "motivo": "Avviso per tempo", "data": oggi()}
    return crediti.rinuncia(evento, persona, utente=None, **{**dati, **campi})


def _client(persona):
    client = Client()
    client.force_login(persona.utente)
    return client


def _post(persona, percorso, **dati):
    return _client(persona).post(f"/api/v1{percorso}", dati, content_type="application/json")


def _lascia_il_gruppo(persona):
    Appartenenza.objects.filter(persona=persona).update(data_fine=oggi())


# --- Born -------------------------------------------------------------------------------------


def test_trattenuto_rimborsato_e_a_credito(campo, ragazza, banca, contanti, dopo_il_commit):
    from apps.eventi.servizi import rendiconto

    with dopo_il_commit():
        _rinuncia(campo, ragazza, rimborso=D(30), credito=D(50), cassa=contanti)
    # 20 kept: nothing is due any more.
    quote = Quota.objects.valide().filter(tipo__evento=campo)
    assert [(q.dovuto, q.pagato, q.residuo) for q in quote] == [(D(20), D(20), D(0))]
    assert campo.partecipazioni.get().stato == StatoPartecipazione.NON_PARTECIPA
    assert sum(c.residuo for c in Credito.objects.all()) == D(50)
    # The credit moves no money, the refund does.
    assert (banca.saldo(), contanti.saldo()) == (D(100), D(-30))
    conti = rendiconto(campo)
    assert (conti["entrate"], conti["quote_dovute"], conti["quote_incassate"]) == (20, 20, 20)
    assert cassa.crediti_per_cassa() == {banca.pk: D(50)}
    oggetti = sorted(m.subject for m in mail.outbox)
    assert any("credito" in o for o in oggetti) and any("restituita" in o for o in oggetti)


def test_tutto_a_credito_la_quota_si_annulla_e_torna_se_ci_ripensa(campo, ragazza, dopo_il_commit):
    from apps.eventi.servizi import non_partecipa

    _rinuncia(campo, ragazza, credito=D(100))
    assert not Quota.objects.valide().filter(tipo__evento=campo).exists()
    assert crediti.eventi_pagati(ragazza) == []
    # The one who comes after all owes the fee again, and the credit pays it.
    with dopo_il_commit():
        non_partecipa(campo.partecipazioni.get(), None, False)
    quote = Quota.objects.valide().filter(tipo__evento=campo)
    assert sorted(q.pagato for q in quote) == [40, 60]
    assert not Credito.objects.aperti().exists()


def test_acconto_pagato_il_saldo_non_e_piu_dovuto(reparto, ragazza, genitore, banca):
    evento = _evento(reparto, ragazza)
    _quota_evento(evento, "40", "60")
    _paga(Quota.objects.get(tipo__evento=evento, importo=40))
    _rinuncia(evento, ragazza, credito=D(25))
    assert [q.dovuto for q in Quota.objects.valide().filter(tipo__evento=evento)] == [D(15)]


@pytest.mark.parametrize(
    "campi",
    [
        {"credito": D(101)},
        {"credito": D(60), "rimborso": D(50)},
        {},
        {"credito": D(-1), "rimborso": D(5)},
        {"credito": D(10), "motivo": " "},
        {"rimborso": D(10), "su_paypal": True},
        {"rimborso": D(10), "data": timezone.localdate() + timedelta(days=2)},
    ],
)
def test_rinunce_rifiutate(campo, ragazza, campi):
    with pytest.raises(ValidationError):
        _rinuncia(campo, ragazza, **campi)
    assert not Credito.objects.exists()
    assert campo.partecipazioni.get().stato == StatoPartecipazione.INVITATO


def test_pagamento_fuori_dalla_prima_nota(reparto, ragazza, genitore):
    """No box: a credit has no money behind it yet."""
    evento = _evento(reparto, ragazza)
    _quota_evento(evento, "40")
    _paga(Quota.objects.get())
    with pytest.raises(ValidationError, match="prima nota"):
        _rinuncia(evento, ragazza, credito=D(40))


# --- Used -------------------------------------------------------------------------------------


def test_si_usa_da_solo_fino_a_esaurimento(campo, ragazza, banca, dopo_il_commit):
    dopo, prima = _quota(ragazza, "80", 40), _quota(ragazza, "35", 10, "Uniforme")
    with dopo_il_commit():
        _rinuncia(campo, ragazza, credito=D(60))
    # The one due first, then a part of the other.
    assert (prima.residuo, dopo.residuo) == (D(0), D(55))
    pagamento = Pagamento.objects.get(metodo=MetodoPagamento.CREDITO)
    assert (pagamento.importo, pagamento.versato_da) == (D(60), "Mario Genitore")
    assert banca.saldo() == D(100) and not cassa.crediti_per_cassa()
    # Each fee's income is where a payment would have put it.
    entrate = Movimento.objects.filter(pagamento=pagamento, credito__isnull=True)
    assert sum(m.importo for m in entrate) == D(60) and not entrate.filter(evento=campo).exists()
    email = next(m for m in mail.outbox if "ha pagato una quota" in m.subject)
    assert "60,00" in email.body and email.attachments


def test_le_quote_emesse_dopo(campo, ragazza, dopo_il_commit):
    with dopo_il_commit():
        _rinuncia(campo, ragazza, credito=D(60))
    with dopo_il_commit():
        quota = _quota(ragazza, "35")
    assert quota.residuo == 0
    assert [c.residuo for c in Credito.objects.aperti()] == [D(25)]


def test_anche_per_i_fratelli(campo, ragazza, fratello, dopo_il_commit):
    with dopo_il_commit():
        _rinuncia(campo, ragazza, credito=D(60))
    with dopo_il_commit():
        quota = _quota(fratello, "35")
    assert quota.residuo == 0


def test_non_per_chi_tiene_le_sue_quote_per_se(campo, ragazza, fratello, dopo_il_commit):
    """An adult whose parents no longer see their fees (DEC-26)."""
    fratello.data_nascita = nato_anni_fa(19)
    fratello.save()
    VisibilitaGenitori.objects.create(persona=fratello, quote=False)
    with dopo_il_commit():
        _rinuncia(campo, ragazza, credito=D(60))
        quota = _quota(fratello, "35")
    assert quota.residuo == 35


def test_non_su_una_quota_gia_segnalata_ne_di_un_evento_a_cui_non_va(
    campo, reparto, ragazza, genitore, dopo_il_commit
):
    from apps.quote import segnalazioni

    segnalata = _quota(ragazza, "35")
    segnalazioni.segnala(genitore.utente, "BONIFICO", [segnalata], oggi())
    altro = _evento(reparto, ragazza, titolo="Uscita")
    _quota_evento(altro, "30")
    quota = Quota.objects.get(tipo__evento=altro)
    _paga(quota, importo=D(10))
    altro.partecipazioni.update(stato=StatoPartecipazione.NON_PARTECIPA)
    with dopo_il_commit():
        _rinuncia(campo, ragazza, credito=D(60))
    assert (segnalata.residuo, quota.residuo) == (D(35), D(20))


def test_pagamento_annullato_il_credito_torna(campo, ragazza, banca, capogruppo, dopo_il_commit):
    with dopo_il_commit():
        _rinuncia(campo, ragazza, credito=D(60))
    with dopo_il_commit():
        quota = _quota(ragazza, "35")
    pagamento = Pagamento.objects.get(metodo=MetodoPagamento.CREDITO)
    servizi.annulla_pagamento(pagamento, capogruppo.utente, "Quota sbagliata")
    assert quota.residuo == 35 and sum(c.residuo for c in Credito.objects.aperti()) == 60
    assert banca.saldo() == 100
    # What became due in another way is paid the next night.
    call_command("emetti_quote")
    assert quota.residuo == 0


def test_mai_scelto_a_mano(campo, ragazza, capogruppo, banca):
    quota = _quota(ragazza, "35")
    risposta = _post(
        capogruppo,
        "/pagamenti",
        data=oggi().isoformat(),
        metodo="CREDITO",
        versato_da="Mario",
        righe=[{"quota_id": quota.pk, "importo": "35"}],
    )
    assert risposta.status_code == 400 and "da solo" in risposta.json()["detail"]


def test_la_ricevuta_dice_da_dove_viene(campo, ragazza, dopo_il_commit, monkeypatch):
    with dopo_il_commit():
        _rinuncia(campo, ragazza, credito=D(60))
        _quota(ragazza, "60")
    pagamento = Pagamento.objects.get(metodo=MetodoPagamento.CREDITO)
    testi = []
    vero = ricevute.Paragraph
    monkeypatch.setattr(ricevute, "Paragraph", lambda t, *a: testi.append(t) or vero(t, *a))
    assert ricevute.pdf(pagamento).startswith(b"%PDF")
    testo = " ".join(testi)
    origine = pagamento.uso_credito.credito.restituzione.riga.pagamento.numero
    assert "dal credito di" in testo and "Ricevuti da" not in testo
    assert f"ricevuta n. {origine}" in testo and "non è un nuovo versamento" in testo


def test_contanti_di_due_unita_unite(reparto, ragazza, genitore, contanti, dopo_il_commit):
    """The credit's box closed when two units united their cash: its money is in the other."""
    from apps.organizzazione.models import TipoUnita, Unita

    altra = Unita.objects.create(
        gruppo=reparto.gruppo,
        nome="Altro",
        tipo=TipoUnita.REPARTO,
        progressivo=9,
        collegata_a=reparto,
    )
    reparto.collegata_a = altra
    reparto.save()
    tenuta = Cassa.objects.create(
        nome="Contanti altro",
        tipo=TipoCassa.CONTANTI,
        unita=altra,
        saldo_iniziale=0,
        data_saldo_iniziale=INIZIO_ANNO,
    )
    evento = _evento(reparto, ragazza)
    _quota_evento(evento, "40")
    _paga(Quota.objects.get(), metodo=MetodoPagamento.CONTANTI)
    _rinuncia(evento, ragazza, credito=D(40))
    altra.refresh_from_db()
    cassa.unisci_casse(altra, None)
    assert cassa.crediti_per_cassa() == {tenuta.pk: D(40)}
    with dopo_il_commit():
        quota = _quota(ragazza, "35")
    assert quota.residuo == 0 and tenuta.saldo() == 40


# --- The cash book -----------------------------------------------------------------------------


def test_le_righe_del_credito_non_si_toccano(campo, ragazza, capogruppo, contanti, dopo_il_commit):
    with dopo_il_commit():
        _rinuncia(campo, ragazza, credito=D(100))
        _quota(ragazza, "35")
    del_credito = [m for m in Movimento.objects.all() if cassa._di_un_credito(m)]
    # Born (two lines per instalment), used (the fee's income and its opposite).
    assert len(del_credito) == 6 and sum(m.importo for m in del_credito) == 0
    for m in del_credito:
        assert not cassa.spostabile(m) and not cassa.modificabile(m)
        if m.pagamento_id is None:
            with pytest.raises(ValidationError):
                cassa.storna(m, capogruppo.utente, "Prova")


def test_il_pagamento_da_cui_nasce_un_credito_resta_nella_sua_cassa(campo, ragazza, contanti):
    _rinuncia(campo, ragazza, credito=D(60))
    pagamento = Credito.objects.get().restituzione.riga.pagamento
    with pytest.raises(ValidationError, match="credito della famiglia"):
        cassa.sposta([pagamento.movimenti.get()], contanti, "Errore")


def test_l_estratto_conto_non_propone_i_crediti(campo, ragazza, banca, dopo_il_commit):
    from apps.banca.models import EstrattoConto, RigaBanca
    from apps.banca.servizi import movimenti_registrati

    _rinuncia(campo, ragazza, credito=D(60))

    estratto = EstrattoConto.objects.create(cassa=banca, saldo_iniziale=0, saldo_finale=0)

    def riga(importo):
        return RigaBanca(estratto=estratto, cassa=banca, data=oggi(), importo=D(importo))

    for importo in ("60", "-60"):
        prova = riga(importo)
        prova.save()
        proposte = movimenti_registrati(prova)
        # The instalment of 60 paid by transfer is a real one.
        assert len(proposte) == (1 if importo == "60" else 0)
        prova.delete()
    # Handed back from the bank, it is a line of the bank.
    crediti.rimborsa(
        Credito.objects.get(), importo=D(60), data=oggi(), motivo="Preferisce", utente=None
    )
    prova = riga("-60")
    prova.save()
    assert len(movimenti_registrati(prova)) == 1


# --- Handed back --------------------------------------------------------------------------------


def test_rimborso_di_un_credito(campo, ragazza, banca, contanti, dopo_il_commit):
    _rinuncia(campo, ragazza, credito=D(60))
    credito = Credito.objects.get()
    with dopo_il_commit():
        crediti.rimborsa(
            credito, importo=D(20), data=oggi(), motivo="Serve ora", utente=None, cassa=contanti
        )
    assert credito.residuo == 40 and contanti.saldo() == -20 and banca.saldo() == 100
    assert any("rimborsato" in m.subject for m in mail.outbox)
    with pytest.raises(ValidationError, match="40,00"):
        crediti.rimborsa(credito, importo=D(41), data=oggi(), motivo="x", utente=None)


def test_chi_lascia_il_gruppo(campo, ragazza, fratello, capogruppo, dopo_il_commit):
    _rinuncia(campo, ragazza, credito=D(60))
    _lascia_il_gruppo(ragazza)
    # A brother stays: the credit is still the family's.
    assert crediti.avvisa_da_rimborsare() == 0
    _lascia_il_gruppo(fratello)
    mail.outbox.clear()
    assert crediti.avvisa_da_rimborsare() == 1
    assert "60,00" in mail.outbox[0].body and capogruppo.utente.email in mail.outbox[0].to
    assert crediti.avvisa_da_rimborsare() == 0  # once
    dati = _client(capogruppo).get("/api/v1/crediti").json()
    assert [(c["residuo"], c["da_rimborsare"]) for c in dati] == [("60.00", True)]


def test_non_si_archivia_ne_si_cancella_con_un_credito(campo, ragazza, capogruppo):
    from apps.archivio.servizi import da_archiviare
    from apps.diritti.servizi import cancella

    _rinuncia(campo, ragazza, credito=D(60))
    Appartenenza.objects.filter(persona=ragazza).update(
        data_inizio=oggi() - timedelta(days=2000), data_fine=oggi() - timedelta(days=1000)
    )
    assert ragazza not in da_archiviare()
    risposta = _post(capogruppo, f"/persone/{ragazza.pk}/cancellazione", cognome=ragazza.cognome)
    assert risposta.status_code == 400 and "credito" in risposta.json()["detail"]
    crediti.rimborsa(
        Credito.objects.get(), importo=D(60), data=oggi(), motivo="Uscita", utente=None
    )
    assert ragazza in da_archiviare()
    prima = Cassa.objects.get(tipo=TipoCassa.BANCA).saldo()
    cancella(ragazza, conserva_nome=True)
    assert not Credito.objects.exists()
    assert Cassa.objects.get(tipo=TipoCassa.BANCA).saldo() == prima


def test_archiviata_la_quota_del_fratello_il_credito_resta_usato(
    campo, ragazza, fratello, dopo_il_commit
):
    from apps.diritti.servizi import cancella

    with dopo_il_commit():
        _rinuncia(campo, ragazza, credito=D(60))
        _quota(fratello, "35")
    cancella(fratello, conserva_nome=True)
    assert Credito.objects.get().residuo == 25


def test_nell_esportazione_dei_dati(campo, ragazza):
    from apps.diritti.servizi import fascicolo

    _rinuncia(campo, ragazza, credito=D(60))
    assert '"Resta": "60' in __import__("json").dumps(fascicolo(ragazza), default=str)


# --- Who ------------------------------------------------------------------------------------------


@pytest.fixture
def tesoriera(coca, gruppo):
    persona = crea_capo("Teresa", "Tesoriera", "tg@example.invalid")
    Incarico.objects.create(
        persona=persona,
        ruolo=RuoloIncarico.TESORIERE_GRUPPO,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    return persona


def test_chi_puo(
    campo, reparto, ragazza, capo, capogruppo, tesoriera, csq, genitore, estraneo, coca
):
    altro_capo = crea_capo("Altro", "Capo", "altro@example.invalid")

    def prova(chi, evento, persona=ragazza, **campi):
        return _post(
            chi,
            "/quote/rinunce",
            persona_id=persona.pk,
            evento_id=evento.pk,
            motivo="Per tempo",
            **campi,
        ).status_code

    # The unit's staff leaves a credit, never gives money back.
    assert prova(capo, campo, rimborso="10") == 403
    assert prova(capo, campo, rimborso="10", credito="10") == 403
    assert prova(altro_capo, campo, credito="10") == 403
    for chi in (csq, genitore, estraneo):
        assert prova(chi, campo, credito="10") in (403, 404)
    assert not Credito.objects.exists()
    assert prova(capo, campo, credito="10") == 201
    # A group event is not the unit staff's.
    di_gruppo = _evento(reparto, ragazza, titolo="Festa", livello="GRUPPO")
    _quota_evento(di_gruppo, "30")
    _paga(Quota.objects.valide().get(tipo__evento=di_gruppo))
    assert prova(capo, di_gruppo, credito="10") == 403
    assert prova(tesoriera, di_gruppo, credito="10", rimborso="5") == 201

    credito = Credito.objects.first()
    corpo = {"importo": "5", "data": oggi().isoformat(), "motivo": "x"}
    for chi in (capo, altro_capo, csq, genitore, estraneo):
        assert _post(chi, f"/crediti/{credito.pk}/rimborsi", **corpo).status_code == 403
        assert _client(chi).get("/api/v1/crediti").status_code == 403
    assert _post(capogruppo, f"/crediti/{credito.pk}/rimborsi", **corpo).status_code == 201


def test_cosa_vede_chi(campo, ragazza, fratello, capo, capogruppo, genitore, csq):
    def scheda(chi):
        return _client(chi).get(f"/api/v1/persone/{ragazza.pk}/quote").json()

    (possibile,) = scheda(capo)["rinunce"]
    assert (possibile["pagato"], possibile["puo_rimborsare"]) == ("100.00", False)
    assert scheda(capogruppo)["rinunce"][0]["puo_rimborsare"] is True
    assert scheda(genitore)["rinunce"] == []
    _rinuncia(campo, ragazza, credito=D(60))
    # The family sees it, a brother's card shows it to the capi too.
    (mio,) = _client(genitore).get("/api/v1/mie-quote").json()["crediti"]
    assert (mio["residuo"], mio["cassa"], mio["puo_rimborsare"]) == ("60.00", "", False)
    del_fratello = _client(capo).get(f"/api/v1/persone/{fratello.pk}/quote").json()
    assert del_fratello["crediti"][0]["persona_id"] == ragazza.pk
    casse = {c["nome"]: c["crediti"] for c in _client(capogruppo).get("/api/v1/casse").json()}
    assert D(casse["Conto"]) == 60 and D(casse["Contanti reparto"]) == 0
    assert _client(csq).get("/api/v1/mie-quote").json()["crediti"] == []


def test_senza_numero_di_query_per_chi_non_ha_crediti(ragazza, dopo_il_commit):
    """Fees issued with no credit in the group: nothing to run after the commit."""
    from django.db import connection

    _quota(ragazza, "35")
    assert not [f for _, f, *_ in connection.run_on_commit if "_quota_salvata" in str(f)]


# --- Paid with PayPal inside the app -------------------------------------------------------------


@pytest.fixture
def con_paypal(finto, collegato, conto, reparto, ragazza, genitore):
    evento = _evento(reparto, ragazza)
    _quota_evento(evento, "50")
    return evento, paypal_app._pagato(finto, genitore, Quota.objects.get(tipo__evento=evento))


def test_parte_su_paypal_e_parte_a_credito(finto, con_paypal, conto, ragazza, tesoriere):
    evento, _ = con_paypal
    risposta = _post(
        tesoriere,
        "/quote/rinunce",
        persona_id=ragazza.pk,
        evento_id=evento.pk,
        rimborso="20",
        credito="25",
        su_paypal=True,
        motivo="Per tempo",
    )
    assert risposta.status_code == 201 and finto.quante("/refund") == 1
    assert [q.dovuto for q in Quota.objects.valide()] == [D(5)]
    assert Credito.objects.get().residuo == 25 and Credito.objects.get().cassa == conto


def test_paypal_rifiuta_e_non_cambia_niente(finto, con_paypal, ragazza):
    evento, _ = con_paypal
    finto.prossima["/refund"] = paypal_app.rifiuto("REFUND_TIME_LIMIT_EXCEEDED")
    with pytest.raises(ValidationError):
        _rinuncia(evento, ragazza, rimborso=D(20), credito=D(30), su_paypal=True)
    assert not Credito.objects.exists() and Quota.objects.valide().get().pagato == 50


def test_i_controlli_prima_di_chiedere_a_paypal(finto, con_paypal, conto, ragazza):
    """Once PayPal gave the money back there is no undoing it."""
    evento, _ = con_paypal
    conto.attiva = False
    conto.save()
    with pytest.raises(ValidationError, match="prima nota"):
        _rinuncia(evento, ragazza, rimborso=D(20), credito=D(30), su_paypal=True)
    assert not finto.quante("/refund")


def test_paypal_risponde_dopo(finto, con_paypal, ragazza):
    evento, _ = con_paypal
    finto.prossima["/refund"] = paypal_app.requests.Timeout()
    _rinuncia(evento, ragazza, rimborso=D(20), credito=D(30), su_paypal=True)
    quota = Quota.objects.valide().get()
    assert quota.dovuto == 0 and quota.pagato == 20  # on its way back
    call_command("ricontrolla_paypal")
    assert quota.pagato == 0 and Credito.objects.get().residuo == 30


def test_i_soldi_del_credito_tolti_da_paypal(finto, con_paypal, ragazza, tesoriere, dopo_il_commit):
    evento, ordine = con_paypal
    _rinuncia(evento, ragazza, credito=D(50))
    mail.outbox.clear()
    with dopo_il_commit():
        paypal_app._restituito_dal_sito(finto, ordine, ordine.totale)
    avviso = next(m for m in mail.outbox if tesoriere.utente.email in m.to)
    assert "credito" in avviso.body and "50,00" in avviso.body


def test_una_restituzione_arrivata_prima(finto, con_paypal, ragazza, monkeypatch):
    """Two requests that read the same amounts: only the first one asks PayPal."""
    evento, _ = con_paypal
    lette = crediti._righe_pagate(evento, ragazza)
    _rinuncia(evento, ragazza, rimborso=D(20), su_paypal=True)
    monkeypatch.setattr(crediti, "_righe_pagate", lambda *_: lette)
    with pytest.raises(ValidationError, match="Nel frattempo"):
        _rinuncia(evento, ragazza, rimborso=D(20), su_paypal=True)
    assert finto.quante("/refund") == 1
