"""The link of an item read from the shop: only https on the shop's own host."""

import pytest

from apps.scoutshop import sito

BUONO = "https://www.scoutshopcampania.it/prodotto/calze/?taglia=40"


def test_indirizzo_del_negozio():
    assert sito.link_del_negozio(BUONO) == BUONO


@pytest.mark.parametrize(
    "valore",
    [
        "http://www.scoutshopcampania.it/prodotto/calze/",
        "https://example.invalid/prodotto/",
        "https://www.scoutshopcampania.it.example.invalid/",
        "https://www.scoutshopcampania.it@example.invalid/",
        "https://example.invalid\\@www.scoutshopcampania.it/",
        "https://www.scoutshopcampania.it:8443/",
        "javascript:alert(1)",
        "//www.scoutshopcampania.it/prodotto/",
        "/prodotto/calze/",
        "https://[",
        "https://[www.scoutshopcampania.it]/",
        "https://www.scoutshopcampania.it/a b",
        "https://www.scoutshopcampania.it/" + "a" * 500,
        "",
        None,
        42,
    ],
)
def test_altri_indirizzi_vuoti(valore):
    assert sito.link_del_negozio(valore) == ""


class _Risposta:
    headers: dict = {}

    def __init__(self, dati):
        self.dati = dati

    def json(self):
        return self.dati


def test_la_lettura_tiene_solo_i_link_del_negozio():
    def get(url, **parametri):
        prezzo = {"price": "150", "currency_minor_unit": 2}
        return _Risposta(
            [
                {"id": n, "name": "Articolo", "permalink": link, "prices": prezzo}
                for n, link in enumerate([BUONO, "https://[", None])
            ]
        )

    letti = sito.leggi(get, categorie=[(340, "UNIFORME")])
    assert [a["link"] for a in letti] == [BUONO, "", ""]
