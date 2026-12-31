"""Email templates the group personalises (DEC-250)."""

import pytest
from django.core import mail
from django.test import Client

from apps.accounts.adapters import EMAIL_ALLAUTH, AccountAdapter
from apps.accounts.models import User
from apps.impostazioni import email, funzioni
from apps.impostazioni.catalogo_email import TIPI
from apps.impostazioni.html import in_testo, pulisci
from apps.impostazioni.models import ModelloEmail

URL = "/api/v1/impostazioni/email"


def _client(utente) -> Client:
    client = Client()
    client.force_login(utente)
    return client


def _put(utente, chiave, oggetto, corpo):
    return _client(utente).put(
        f"{URL}/{chiave}", {"oggetto": oggetto, "corpo": corpo}, content_type="application/json"
    )


@pytest.fixture
def amministratore(db) -> User:
    return User.objects.create_user(email="admin@example.invalid", amministratore_tecnico=True)


INVITO = (
    "<p>Benvenuti in [Gruppo]!</p><p>L'account per [Persona] si crea qui: [Link]</p>"
    "<p>Entro il [Scadenza].</p>"
)
VALORI_INVITO = {
    "Persona": "Giulia Rossi",
    "Link": "https://qdc.example/invito/abc",
    "Scadenza": "15/11/2026",
}


def test_i_testi_di_base_sono_tutti_validi(db):
    for t in TIPI.values():
        assert email.problemi(t, t.oggetto, t.corpo) == [], t.chiave
        assert pulisci(t.corpo) == t.corpo, t.chiave


def test_ogni_email_di_allauth_ha_il_suo_modello():
    for modello, campi in EMAIL_ALLAUTH.values():
        nomi = {s.nome for s in email.segnaposto_di(TIPI[modello])}
        assert set(campi) <= nomi


def test_html_ripulito_e_testo_ricavato():
    html = pulisci(
        '<p>Ciao <b>Giulia</b></p><script>x()</script><a href="javascript:x()">no</a>'
        '<ul><li>uno</li><li><a href="https://a.it">due</a></li></ul><img src="x">'
    )
    assert "script" not in html and "javascript" not in html and "img" not in html
    assert in_testo(html) == "Ciao Giulia\n\nno\n\n- uno\n- due (https://a.it)\n"


def test_allineamento_e_dimensione_delle_immagini():
    """Of the styles only the alignment survives; the image keeps its width, not its
    height, so it never comes out stretched."""
    sporco = (
        '<p style="text-align: center; color: red">Al centro '
        '<img src="/api/v1/immagini/0123456789abcdef0123456789abcdef.png" width="120" height="80" style="float:left"></p>'
        '<h2 style="TEXT-ALIGN:Right">Destra</h2><p style="color: red">Rosso</p>'
        '<td style="text-align: justify">x</td><div style="text-align:center">via</div>'
    )
    pulito = pulisci(sporco)
    assert '<p style="text-align: center">' in pulito
    assert '<img src="/api/v1/immagini/0123456789abcdef0123456789abcdef.png" width="120">' in pulito
    assert '<h2 style="text-align: right">' in pulito
    assert "<p>Rosso</p>" in pulito
    assert "color" not in pulito and "justify" not in pulito and "<div" not in pulito
    assert pulisci(pulito) == pulito


def test_stili_dell_editor_in_email_testo_e_pdf():
    """DEC-441: Titolo 1–3, risalto, nota, citazione, linea and strikethrough survive the
    cleaning; an email gets inline styles, its plain text quotes and dashes, a PDF draws
    them."""
    from apps.core.testo_pdf import flowable_del_testo
    from apps.impostazioni.html import per_email

    html = pulisci(
        '<h2>Uno</h2><h4 style="text-align: center">Tre</h4>'
        '<p class="qdc-risalto" style="text-align: right">Risalto</p><p class="altro">x</p>'
        '<p class="qdc-nota">Nota</p><blockquote><p>Prima</p><p>Seconda</p></blockquote>'
        "<hr><p><s>Via</s></p>"
    )
    assert '<h4 style="text-align: center">' in html
    assert '<p class="qdc-risalto" style="text-align: right">' in html
    assert "<p>x</p>" in html and "altro" not in html
    assert "<blockquote><p>Prima</p>" in html and "<hr>" in html and "<s>Via</s>" in html
    assert pulisci(html) == html

    email = per_email(html)
    assert 'style="text-align: right;background-color:#f1edf7;border-left:4px solid' in email
    assert '<p class="qdc-nota" style="font-size:85%' in email
    assert '<blockquote style="' in email and '<hr style="' in email

    assert in_testo(html) == (
        "Uno\n\nTre\n\nRisalto\n\nx\n\nNota\n\n«Prima\nSeconda»\n\n" + "-" * 20 + "\n\nVia\n"
    )
    nomi = [type(f).__name__ for f in flowable_del_testo(html)]
    # Titles, the box of the highlight, the note, one box for the whole quotation, the line.
    assert nomi == [
        "Paragraph",
        "Paragraph",
        "Table",
        "Paragraph",
        "Paragraph",
        "Table",
        "HRFlowable",
        "Paragraph",
    ]


def test_valori_sicuri_e_link_cliccabili(db):
    composta = email.componi(
        "iscrizione_rifiutata",
        {"Nome": "Giulia", "Unità": "Reparto", "Motivo": "<b>posti</b>\nfiniti"},
    )
    assert "&lt;b&gt;posti&lt;/b&gt;<br>finiti" in composta.html
    assert "<b>posti</b>\nfiniti" in composta.testo
    invito = email.componi("invito", VALORI_INVITO)
    assert '<a href="https://qdc.example/invito/abc">' in invito.html
    assert "https://qdc.example/invito/abc" in invito.testo


def test_chi_cambia_i_modelli(
    gruppo, capo, capogruppo, ragazza, genitore, estraneo, amministratore
):
    for chi in (capo, ragazza, genitore, estraneo):
        assert _client(chi.utente).get(URL).status_code == 403
        assert _put(chi.utente, "invito", "Invito", INVITO).status_code == 403
    elenco = _client(capogruppo.utente).get(URL).json()
    # The emails of a feature switched off are hidden (DEC-421).
    assert {m["chiave"] for m in elenco} == set(TIPI) - funzioni.email_nascoste()
    assert _put(amministratore, "invito", "Invito a [Nome sito]", INVITO).status_code == 200
    assert _client(capogruppo.utente).get(f"{URL}/inesistente").status_code == 404


def test_segnaposto_indispensabili_e_sconosciuti(gruppo, capogruppo):
    senza_link = "<p>Ciao [Persona], entro il [Scadenza].</p>"
    risposta = _put(capogruppo.utente, "invito", "Invito", senza_link)
    assert risposta.status_code == 400 and "[Link]" in risposta.json()["detail"]
    ignoto = INVITO + "<p>[Firma]</p>"
    assert "[Firma]" in _put(capogruppo.utente, "invito", "Invito", ignoto).json()["detail"]
    # A placeholder is text, never the address of a link.
    nel_link = INVITO.replace("[Link]", '<a href="https://x.it/[Link]">qui</a> [Link]')
    assert _put(capogruppo.utente, "invito", "Invito", nel_link).status_code == 400
    assert not ModelloEmail.objects.exists()


def test_il_modello_salvato_si_usa_e_si_ripristina(gruppo, capogruppo):
    risposta = _put(capogruppo.utente, "invito", "Invito a [Gruppo]", INVITO + "<script>x</script>")
    assert risposta.status_code == 200
    assert "script" not in ModelloEmail.objects.get().corpo
    email.invia("invito", VALORI_INVITO, ["giulia@example.invalid"])
    [inviata] = mail.outbox
    assert inviata.subject == "Invito a AGESCI Prova 1"
    assert "Benvenuti in AGESCI Prova 1!" in inviata.body
    assert inviata.alternatives[0].mimetype == "text/html"
    # Back to the default.
    tornato = _client(capogruppo.utente).delete(f"{URL}/invito").json()
    assert tornato["personalizzato"] is False and not ModelloEmail.objects.exists()
    email.invia("invito", VALORI_INVITO, ["giulia@example.invalid"])
    assert mail.outbox[1].subject == "Invito al Quaderno di Caccia"


def test_un_modello_da_correggere_usa_la_base_e_avvisa_una_volta(gruppo, capogruppo):
    # Saved before [Link] became indispensable (as after an update of the app).
    ModelloEmail.objects.create(chiave="invito", oggetto="Invito", corpo="<p>Ciao</p>")
    email.invia("invito", VALORI_INVITO, ["giulia@example.invalid"])
    email.invia("invito", VALORI_INVITO, ["giulia@example.invalid"])
    avvisi = [m for m in mail.outbox if m.subject == "Un modello di email da correggere"]
    inviti = [m for m in mail.outbox if m.to == ["giulia@example.invalid"]]
    assert [m.to for m in avvisi] == [[capogruppo.utente.email]]
    assert all("https://qdc.example/invito/abc" in m.body for m in inviti) and len(inviti) == 2
    elenco = _client(capogruppo.utente).get(URL).json()
    assert next(m for m in elenco if m["chiave"] == "invito")["da_correggere"] is True


def test_le_email_facoltative_dicono_come_smettere(db):
    [facoltativa] = [
        email.messaggio("promemoria_quote", {"Elenco": "- x", "Link": "https://q"}, "a@x.it")
    ]
    assert "Per scegliere quali email ricevere" in facoltativa.body
    obbligatoria = email.messaggio("invito", VALORI_INVITO, "a@x.it")
    assert "Per scegliere quali email ricevere" not in obbligatoria.body


def test_anteprima_con_dati_di_esempio(gruppo, capogruppo):
    risposta = _client(capogruppo.utente).post(
        f"{URL}/invito/anteprima",
        {"oggetto": "Per [Persona]", "corpo": INVITO},
        content_type="application/json",
    )
    dati = risposta.json()
    assert dati["oggetto"] == "Per Giulia Rossi" and "Giulia Rossi" in dati["testo"]
    assert not ModelloEmail.objects.exists()


def test_le_email_di_allauth_dal_modello(gruppo, capogruppo):
    corpo = "<p>Il codice: [Codice]</p>"
    assert _put(capogruppo.utente, "codice_accesso", "Entra", corpo).status_code == 200
    AccountAdapter().send_mail("account/email/login_code", "a@x.it", {"code": "ABCD-EFGH"})
    [inviata] = mail.outbox
    assert inviata.subject == "Entra" and "Il codice: ABCD-EFGH" in inviata.body


# --- Common footer, tables and images (DEC-250) ---------------------------------------------


def _png() -> bytes:
    from io import BytesIO

    from PIL import Image

    buffer = BytesIO()
    Image.new("RGBA", (40, 20), (200, 0, 0, 255)).save(buffer, "PNG")
    return buffer.getvalue()


def test_immagini_caricate_e_incorporate(gruppo, capogruppo, genitore):
    from django.core.files.uploadedfile import SimpleUploadedFile

    url = "/api/v1/impostazioni/immagini"
    logo = SimpleUploadedFile("logo.png", _png(), content_type="image/png")
    assert _client(genitore.utente).post(url, {"file": logo}).status_code == 403
    falso = SimpleUploadedFile("logo.png", b"not an image", content_type="image/png")
    assert _client(capogruppo.utente).post(url, {"file": falso}).status_code == 400
    logo = SimpleUploadedFile("logo.png", _png(), content_type="image/png")
    indirizzo = _client(capogruppo.utente).post(url, {"file": logo}).json()["url"]
    assert Client().get(indirizzo).status_code == 200  # public, for pages and previews
    # The footer with the logo and a placeholder; an outside image is dropped.
    piede = {
        "html": f'<p>[Gruppo]</p><img src="{indirizzo}" alt="Logo"><img src="https://x.it/a.png">',
        "testo": "",
    }
    salvato = (
        _client(capogruppo.utente)
        .put("/api/v1/impostazioni/email-piede", piede, content_type="application/json")
        .json()
    )
    assert "x.it" not in salvato["html"] and "AGESCI Prova 1" in salvato["anteprima_html"]
    email.invia("invito", VALORI_INVITO, ["giulia@example.invalid"])
    [inviata] = mail.outbox
    assert "-- \nAGESCI Prova 1" in inviata.body and "[Logo]" in inviata.body
    messaggio = inviata.message()
    immagini = [p for p in messaggio.walk() if p.get_content_maintype() == "image"]
    assert len(immagini) == 1 and immagini[0]["Content-ID"]
    html = next(p for p in messaggio.walk() if p.get_content_type() == "text/html")
    assert "cid:" in html.get_content()
    # Never wider than the message, whatever its width.
    assert 'style="max-width:100%;height:auto"' in html.get_content()


def test_piede_tolto_da_un_modello_e_testo_a_mano(gruppo, capogruppo):
    _client(capogruppo.utente).put(
        "/api/v1/impostazioni/email-piede",
        {"html": "<p>Buona strada!</p>", "testo": "Buona strada da [Gruppo]"},
        content_type="application/json",
    )
    toggle = "/api/v1/impostazioni/email/codice_accesso/piede"
    risposta = _client(capogruppo.utente).put(
        toggle, {"attivo": False}, content_type="application/json"
    )
    assert risposta.json()["con_piede"] is False
    email.invia("codice_accesso", {"Codice": "AB"}, ["a@example.invalid"])
    email.invia("invito", VALORI_INVITO, ["b@example.invalid"])
    senza, con = mail.outbox
    assert "Buona strada" not in senza.body
    assert "Buona strada da AGESCI Prova 1" in con.body


def test_tabelle_nel_testo():
    html = pulisci(
        "<table><tbody><tr><th><p>Nome</p></th><th><p>Quota</p></th></tr>"
        "<tr><td><p>Giulia</p></td><td><p>35</p></td></tr></tbody></table>"
    )
    assert in_testo(html) == "Nome | Quota\nGiulia | 35\n"


def test_ogni_modello_ha_il_suo_gruppo():
    # DEC-423: one group each, the page lists them in this order.
    from apps.impostazioni.catalogo_email import GRUPPI

    chiavi = [c for _, gruppo in GRUPPI for c in gruppo]
    assert sorted(chiavi) == sorted(TIPI)


def test_elenco_nell_ordine_dei_gruppi(capogruppo):
    from apps.impostazioni.catalogo_email import GRUPPI

    elenco = _client(capogruppo.utente).get(URL).json()
    gruppi = list(dict.fromkeys(m["gruppo"] for m in elenco))
    # Babbo Natale segreto and the ScoutShop orders are off: their groups are not there
    # (DEC-421).
    spente = {"Babbo Natale segreto", "Ordini ScoutShop"}
    assert gruppi == [nome for nome, _ in GRUPPI if nome not in spente]


@pytest.mark.parametrize(
    "nome",
    [
        "../../io",
        "..%2f..%2fio",
        "..\\io",
        "%2e%2e/io",
        "0123456789abcdef0123456789abcdef.png/../../../io",
        "0123456789abcdef0123456789abcdef.png?x=1",
        "0123456789abcdef0123456789abcdef.png#x",
        "0123456789abcdef0123456789abcdef.svg",
        "logo.png",
        "",
    ],
)
def test_indirizzo_di_immagine_solo_con_un_nome_dell_app(nome):
    assert "<img" not in pulisci(f'<p><img src="/api/v1/immagini/{nome}"></p>')
