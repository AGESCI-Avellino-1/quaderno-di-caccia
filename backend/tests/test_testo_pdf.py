"""PDFs made from text people wrote: it stays text, and no text stops the print."""

import pytest
from reportlab.platypus import Paragraph

from apps.cerimonie.stampa import pdf_voce
from apps.core.testo_pdf import flowable_del_testo


def _paragrafi(html: str) -> list[Paragraph]:
    return [e for e in flowable_del_testo(html) if isinstance(e, Paragraph)]


def _immagini(paragrafo: Paragraph) -> list:
    return [f for f in paragrafo.frags if getattr(f, "cbDefn", None) and f.cbDefn.kind == "img"]


def test_titolo_con_segni_del_markup():
    assert pdf_voce('<img src="/etc/hostname"/> & <b>', "<p>x</p>").startswith(b"%PDF")


def test_indirizzo_di_un_link_resta_un_attributo():
    html = """<p><a href='https://example.invalid/"/><img src="/etc/hostname'>qui</a></p>"""
    (paragrafo,) = _paragrafi(html)
    assert not _immagini(paragrafo)
    assert paragrafo.getPlainText() == "qui"


@pytest.mark.parametrize("indirizzo", ["#altrove", "/pagina", "", "javascript:alert(1)"])
def test_link_che_non_e_un_indirizzo_resta_testo(indirizzo):
    html = f'<p><a href="{indirizzo}">qui</a></p>'
    (paragrafo,) = _paragrafi(html)
    assert not any(getattr(f, "link", None) for f in paragrafo.frags)
    assert pdf_voce("Prova", html).startswith(b"%PDF")


@pytest.mark.parametrize(
    "html",
    [
        "<strong><p>testo &amp; altro</p></strong>",
        "<strong><ul><li>testo &amp; altro</li></ul></strong>",
        "<p><strong>testo &amp; <em>altro</strong></em></p>",
        "<table><tr><td><strong><p>testo &amp; altro</td></tr></table>",
        "<blockquote><u><p>testo &amp; altro</p></u></blockquote>",
    ],
)
def test_markup_rifiutato_si_stampa_il_testo(html):
    assert pdf_voce("Prova", html).startswith(b"%PDF")


def test_il_testo_rifiutato_non_si_perde():
    testi = [p.getPlainText() for p in _paragrafi("<strong><p>testo &amp; altro</p></strong>")]
    assert testi == ["testo & altro"]


def test_elenco_vuoto():
    assert pdf_voce("Prova", "<ul></ul><ol><li></li></ol>").startswith(b"%PDF")
