"""The page «Chi vede cosa» (DEC-596): who opens it, and answers that come from the matrix."""

import pytest
from django.test import Client

from apps.permessi import chi_vede
from tests.mondo_permessi import crea_mondo


@pytest.mark.django_db
def test_la_pagina_e_per_i_capigruppo_e_l_amministratore_capo():
    url = "/api/v1/chi-vede-cosa"
    aprono = set()
    for nome, utente in crea_mondo().profili.items():
        client = Client()
        client.force_login(utente)
        risposta = client.get(url)
        assert risposta.status_code in (200, 403), nome
        assert client.get("/api/v1/io").json()["vede_chi_vede_cosa"] is (
            risposta.status_code == 200
        ), nome
        if risposta.status_code == 200:
            aprono.add(nome)
    assert aprono == {"capogruppo", "ae_gruppo", "amministratore_capo"}
    assert Client().get(url).status_code == 401


def test_ogni_profilo_della_matrice_ha_un_nome():
    for casi in chi_vede._matrice().values():
        for profili in casi.values():
            if profili != "nessuno":
                assert set(profili.split()) <= chi_vede.PROFILI.keys()


def test_nessun_profilo_si_perde_nei_nomi():
    """Naming some together never hides one, and never names one who is not there."""
    capi = set(chi_vede.TUTTI_I_CAPI.split())
    assert chi_vede.nomi(capi, {}) == ["tutti i capi del gruppo"]
    assert "tutti i capi del gruppo" not in chi_vede.nomi(capi - {"tesoriere_gruppo"}, {})
    for profilo, nome in chi_vede.PROFILI.items():
        assert chi_vede.nomi({profilo}, {}) == [nome]


def _voce(titolo, nome):
    sezione = next(s for s in chi_vede.pagina() if s["titolo"] == titolo)
    return next(v for v in sezione["voci"] if v["nome"] == nome)


def test_la_risposta_segue_la_matrice(monkeypatch):
    dove = ("Un ragazzo o una ragazza minorenne", "Scheda medica")
    assert _voce(*dove)["legge"] == ["tutti i capi del gruppo", "i suoi genitori"]
    matrice = chi_vede._matrice()
    cambiata = {
        **matrice,
        "puo_vedere_sanitarie": {**matrice["puo_vedere_sanitarie"], "ragazzo": "csq genitore"},
    }
    monkeypatch.setattr(chi_vede, "_matrice", lambda: cambiata)
    assert _voce(*dove)["legge"] == ["il capo squadriglia", "i suoi genitori"]


def test_chi_cambia_solo_in_parte_lo_dice():
    voce = _voce("Un ragazzo o una ragazza minorenne", "Data di nascita")
    assert "i capi non ancora registrati su BuonaStrada" not in voce["legge"]
    assert "lo staff dell'unità (solo in parte)" in voce["cambia"]


def test_ogni_voce_ha_chi_la_legge():
    for sezione in chi_vede.pagina():
        for voce in sezione["voci"]:
            assert voce["legge"], voce["nome"]


def test_le_note_scritte_a_mano_dicono_ancora_il_vero():
    """What the page adds in words, checked on the same matrix: a rule that changes stops here."""

    def chi(regola, caso):
        return chi_vede._profili(regola, caso)

    capigruppo, staff = {"capogruppo", "ae_gruppo"}, {"capo_unita", "staff"}
    assert chi("puo_modificare_nota", "di ex_capo") == capigruppo | staff
    assert staff < chi("sanitarie_leggibili", "staff_altra_unita")  # an outing in these days
    assert not staff & chi("sanitarie_leggibili", "capo_senza_servizio")
    assert "genitore" not in chi("puo_leggere_verbale", "riunione_genitori in bozza")
    assert not chi("puo_scrivere_verbale", "riunione_coca definitivo")
    assert chi("puo_modificare_avviso", "ai capi") == capigruppo | {"capo_senza_servizio"}  # author
    assert "capo_unita" in chi("puo_registrare_movimenti", "reparto")
    assert "tesoriere_rs" in chi("puo_registrare_movimenti", "clan")
    assert chi("puo_nominare", "CSQ") == chi("puo_nominare", "VCSQ") == staff
    assert "genitore_di_maggiorenne" not in chi("puo_vedere_sanitarie", "rs_maggiorenne")
    assert not {"genitore", "ragazzo"} & chi("puo_vedere_partecipanti", "uscita_reparto")
