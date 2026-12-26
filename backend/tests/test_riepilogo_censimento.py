"""The summary of the census in PDF (DEC-551)."""

import io
from datetime import date, timedelta
from decimal import Decimal

import pikepdf
import pytest
from django.test import Client
from django.utils import timezone

from apps.anagrafica.models import Appartenenza, RelazioneTutela, RuoloAppartenenza
from apps.core.anno import AnnoAssociativo
from apps.organizzazione.models import Incarico, RuoloIncarico, TipoUnita, Unita
from apps.permessi import policy
from apps.privacy import riepilogo, servizi
from apps.privacy.models import PrivacyFirmata, StatoFirmata
from apps.quote import segnalazioni
from apps.quote import servizi as quote
from apps.quote.models import CategoriaQuota, MetodoPagamento, Quota, TipoQuota
from apps.sanitaria.models import InformazioniSanitarie
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona

pytestmark = pytest.mark.django_db
URL = "/api/v1/censimento.pdf"
OGGI = date.today()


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


@pytest.fixture
def altro_reparto(gruppo, reparto) -> Unita:
    altro = Unita.objects.create(gruppo=gruppo, tipo=TipoUnita.REPARTO, nome="Orione")
    persona = crea_persona("Olga", "Orioni", data_nascita=date(OGGI.year - 13, 1, 1))
    Appartenenza.objects.create(
        persona=persona, unita=altro, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    return altro


def _collega(una, altra):
    una.collegata_a, altra.collegata_a = altra, una
    una.save()
    altra.save()


def _quota(persona, categoria) -> Quota:
    anno = AnnoAssociativo.corrente()
    tipo, _ = TipoQuota.objects.get_or_create(
        nome=str(categoria),
        categoria=categoria,
        anno=anno.anno_fine,
        defaults={"importo": Decimal("40"), "scadenza": anno.inizio},
    )
    return Quota.objects.create(
        tipo=tipo, persona=persona, periodo=anno.inizio, scadenza=anno.inizio, importo=Decimal("40")
    )


def _riga(persona) -> riepilogo.Riga:
    nome = f"{persona.cognome} {persona.nome}"
    return next(r for s in riepilogo.sezioni(None) for r in s.righe if r.nome == nome)


def _nomi(sezioni) -> dict[str, list[str]]:
    return {s.titolo: [r.nome for r in s.righe] for s in sezioni}


def _nome(persona) -> str:
    return f"{persona.cognome} {persona.nome}"


def test_chi_lo_scarica(
    capo, capogruppo, delegato, csq, ragazza, genitore, estraneo, reparto, altro_reparto
):
    for chi in (capogruppo, delegato):
        assert _client(chi).get(URL).status_code == 200
        assert _client(chi).get(f"{URL}?unita={altro_reparto.pk}").status_code == 200
    # The staff: its unit only, never the group nor another unit.
    assert _client(capo).get(f"{URL}?unita={reparto.pk}").status_code == 200
    assert _client(capo).get(URL).status_code == 403
    assert _client(capo).get(f"{URL}?unita={altro_reparto.pk}").status_code == 403
    for chi in (csq, ragazza, genitore, estraneo):
        assert not policy.puo_scaricare_riepilogo_censimento(chi.utente, None)
        assert not policy.puo_scaricare_riepilogo_censimento(chi.utente, [reparto])
        assert _client(chi).get(f"{URL}?unita={reparto.pk}").status_code == 403
    assert Client().get(URL).status_code == 401
    assert _client(capogruppo).get(f"{URL}?unita=999999").status_code == 404


def test_lo_staff_di_unita_collegate(capo, capogruppo, reparto, altro_reparto):
    scelte = _client(capo).get("/api/v1/censimento").json()["riepiloghi"]
    assert [s["nome"] for s in scelte] == [str(reparto)]
    _collega(reparto, altro_reparto)
    scelte = _client(capo).get("/api/v1/censimento").json()["riepiloghi"]
    assert {s["nome"] for s in scelte} == {
        str(reparto),
        str(altro_reparto),
        " e ".join(sorted([str(reparto), str(altro_reparto)])),
    }
    assert [s["collegata"] for s in scelte] == [False, False, True]
    assert _client(capo).get(f"{URL}?unita={reparto.pk}&collegata=true").status_code == 200
    # The group's PDF only for who manages the census; the Co.Ca. is not a unit to choose.
    scelte = _client(capogruppo).get("/api/v1/censimento").json()["riepiloghi"]
    gruppo = {"nome": "Tutto il gruppo", "unita": None, "collegata": False, "capi": False}
    assert scelte[:2] == [gruppo, gruppo | {"nome": "Comunità Capi", "capi": True}]
    assert len(scelte) == 5


def test_i_capi_solo_nel_gruppo(capo, capogruppo, ragazza, csq, reparto, altro_reparto):
    _collega(reparto, altro_reparto)
    suoi = sorted([_nome(ragazza), _nome(csq)])
    assert _nomi(riepilogo.sezioni([reparto])) == {str(reparto): suoi}
    insieme = riepilogo.con_collegata(reparto)
    assert _nomi(riepilogo.sezioni(insieme)) == {
        str(reparto): suoi,
        str(altro_reparto): ["Orioni Olga"],
    }
    tutti = _nomi(riepilogo.sezioni(None))
    assert list(tutti)[-1] == "Comunità Capi"
    assert tutti["Comunità Capi"] == sorted([_nome(capo), _nome(capogruppo)])
    assert tutti[str(reparto)] == suoi


@pytest.mark.parametrize(
    ("categoria", "campo"),
    [(CategoriaQuota.CENSIMENTO, "censimento"), (CategoriaQuota.GRUPPO, "gruppo")],
)
def test_quote(capo, capogruppo, ragazza, genitore, categoria, campo):
    def stato():
        return getattr(_riga(ragazza), campo)

    assert stato() == "–"
    quota = _quota(ragazza, categoria)
    assert stato() == "Non pagato"

    def paga(importo):
        return quote.registra_pagamento(
            data=OGGI,
            metodo=MetodoPagamento.CONTANTI,
            versato_da="Chi paga",
            righe=[quote.Riga(quota, Decimal(importo))],
            utente=capogruppo.utente,
        )

    primo = paga("10")
    assert stato() == "Pagato in parte"
    segnalazione = segnalazioni.segnala(genitore.utente, MetodoPagamento.BONIFICO, [quota], OGGI)
    assert stato() == "Pagato in parte, il resto da verificare"
    quote.annulla_pagamento(primo, capogruppo.utente, "Errore")
    assert stato() == "Pagato, da verificare"
    segnalazione.delete()
    paga("40")
    assert stato() == "Pagato"
    # The other fee is not touched; one brought to zero is not due.
    altra = {"censimento": "gruppo", "gruppo": "censimento"}[campo]
    assert getattr(_riga(ragazza), altra) == "–"
    da_zero = _quota(capo, categoria)
    da_zero.sconto = da_zero.importo
    da_zero.save()
    assert getattr(_riga(capo), campo) == "Non dovuta"


def test_privacy(ragazza, capo):
    assert _riga(ragazza).privacy == "Non compilata"
    assert _riga(capo).privacy == "Non compilata"
    firmata = PrivacyFirmata.objects.create(
        persona=ragazza, tipo=servizi.tipo_richiesto(ragazza), file="x.pdf"
    )
    assert _riga(ragazza).privacy == "Compilata"
    firmata.stato = StatoFirmata.RIFIUTATA
    firmata.save()
    assert _riga(ragazza).privacy == "Non compilata"
    firmata.stato = StatoFirmata.VALIDA
    firmata.save()
    assert _riga(ragazza).privacy == "Confermata"
    capo.gestione_digitale = True
    capo.save()
    assert _riga(capo).privacy == "Confermata"


def test_scheda_medica(ragazza):
    assert _riga(ragazza).medica == "Non compilata"
    info = InformazioniSanitarie.objects.create(persona=ragazza, dati_modificati_il=timezone.now())
    assert _riga(ragazza).medica == "Compilata"
    info.firmata_il = OGGI
    info.save()
    assert _riga(ragazza).medica == "Confermata"
    info.firmata_il = OGGI - timedelta(days=3)
    info.save()
    assert _riga(ragazza).medica == "Da rifirmare"


def test_account(ragazza, capo, genitrice_senza_account):
    # A minor's own account is not enough.
    assert ragazza.utente and not _riga(ragazza).account
    genitore = crea_persona("Mario", "Genitore", "genitore2@example.invalid")
    RelazioneTutela.objects.create(
        tutore=genitore, minore=ragazza, tipo="GENITORE", responsabilita_genitoriale=True
    )
    assert _riga(ragazza).account
    assert _riga(capo).account
    capo.utente = None
    capo.save()
    assert not _riga(capo).account


def test_totali():
    def riga(censimento, medica, account=True):
        return riepilogo.Riga("X", censimento, "–", "Confermata", medica, account)

    assert riepilogo.conteggi(
        [
            riga("Pagato", "Confermata"),
            riga("Pagato, da verificare", "Da rifirmare"),
            riga("Pagato in parte, il resto da verificare", "Compilata"),
            riga("Pagato in parte", "Non compilata", False),
            riga("Non pagato", "Non compilata"),
        ]
    ) == [
        "Soci: 5.",
        "Quota censimento: pagate 1, da verificare 2, da pagare 2.",
        "Quota di gruppo: pagate 0, da pagare 0, non emesse 5.",
        "Scheda privacy: confermate 5, compilate 0, non compilate 0.",
        "Scheda medica: confermate 1, da rifirmare 1, compilate 1, non compilate 2.",
        "Account: sì 4, no 1.",
    ]


def test_il_pdf_si_apre(capogruppo, ragazza, reparto, altro_reparto):
    for indirizzo in (URL, f"{URL}?unita={reparto.pk}"):
        risposta = _client(capogruppo).get(indirizzo)
        assert risposta["Content-Type"] == "application/pdf"
        assert "attachment" in risposta["Content-Disposition"]
        with pikepdf.open(io.BytesIO(risposta.content)) as documento:
            assert len(documento.pages) == 1
    # A unit with nobody in it still opens.
    Appartenenza.objects.filter(unita=altro_reparto).delete()
    assert riepilogo.pdf([altro_reparto])


def test_solo_la_comunita_capi(
    capo, capogruppo, delegato, csq, ragazza, genitore, estraneo, reparto
):
    """DEC-552: the capi alone, for who downloads the whole group's."""
    suoi = sorted([_nome(capo), _nome(capogruppo), _nome(delegato)])
    assert _nomi(riepilogo.sezioni(None, solo_capi=True)) == {"Comunità Capi": suoi}
    for chi in (capogruppo, delegato):
        risposta = _client(chi).get(f"{URL}?capi=true")
        assert risposta.status_code == 200
        assert "censimento-comunita-capi-" in risposta["Content-Disposition"]
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert _client(chi).get(f"{URL}?capi=true").status_code == 403
    # A staff may not reach the capi through its unit.
    assert _client(capo).get(f"{URL}?unita={reparto.pk}&capi=true").status_code == 400
