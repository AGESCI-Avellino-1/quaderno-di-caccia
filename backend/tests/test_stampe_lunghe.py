"""Long texts in a printed table go on in the next page."""

import io

import pikepdf
import pytest
from django.test import Client

from apps.core.testo_pdf import flowable_del_testo
from apps.fascicolo import stampa as fascicolo
from apps.sanitaria import stampa
from apps.sanitaria.models import Allergia, Farmaco, InformazioniSanitarie

LUNGO = "parola " * 3000


def _pagine(pdf: bytes) -> int:
    with pikepdf.open(io.BytesIO(pdf)) as documento:
        return len(documento.pages)


@pytest.mark.django_db
def test_scheda_sanitaria_con_testi_gia_lunghi(ragazza):
    """Written before the limit of the form: they still print."""
    info = InformazioniSanitarie.objects.create(
        persona=ragazza, inserite_da="CAPO", note_sanitarie=LUNGO
    )
    # As long as the database accepts.
    reazione = LUNGO[: Allergia._meta.get_field("reazione").max_length]
    info.allergie.create(tipo="FARMACI", sostanza="x", gravita="LIEVE", reazione=reazione)
    note = LUNGO[: Farmaco._meta.get_field("note").max_length]
    info.farmaci.create(nome="x", posologia="y", note=note)
    assert _pagine(stampa.pdf([ragazza])) > 2


@pytest.mark.django_db
def test_fascicolo_con_un_testo_lungo():
    dati = {
        "persona": "Ada Prova",
        "etichetta": "2025/26",
        "sezioni": [{"titolo": "Note", "vuota": "", "voci": [{"etichetta": "A", "valore": LUNGO}]}],
    }
    assert _pagine(fascicolo.pdf(dati)) > 1


@pytest.mark.parametrize(
    "html",
    [
        f"<table><tr><td>{LUNGO}</td><td>b</td></tr></table>",
        f"<blockquote><p>{LUNGO}</p></blockquote>",
        f'<p class="risalto">{LUNGO}</p>',
    ],
)
def test_testo_formattato_in_una_cornice(html):
    from reportlab.platypus import SimpleDocTemplate

    uscita = io.BytesIO()
    SimpleDocTemplate(uscita).build(flowable_del_testo(html))
    assert _pagine(uscita.getvalue()) > 1


def _scrivi(persona, ragazza, dati):
    client = Client()
    client.force_login(persona.utente)
    return client.put(
        f"/api/v1/persone/{ragazza.pk}/sanitarie", dati, content_type="application/json"
    )


@pytest.mark.django_db
def test_limiti_della_scheda(genitore, ragazza):
    assert _scrivi(genitore, ragazza, {"note_sanitarie": "x" * 4000}).status_code == 200
    risposta = _scrivi(genitore, ragazza, {"note_sanitarie": "x" * 4001})
    assert risposta.status_code == 400
    assert "4.000 caratteri" in risposta.json()["detail"]
    allergia = {"tipo": "FARMACI", "sostanza": "x", "gravita": "LIEVE", "cosa_fare": "x" * 301}
    risposta = _scrivi(genitore, ragazza, {"allergie": [allergia]})
    assert risposta.status_code == 400
    assert "al massimo 300" in risposta.json()["detail"]
    farmaco = {"nome": "x" * 121, "posologia": "y"}
    assert _scrivi(genitore, ragazza, {"farmaci": [farmaco]}).status_code == 400
    assert InformazioniSanitarie.objects.get().note_sanitarie == "x" * 4000
