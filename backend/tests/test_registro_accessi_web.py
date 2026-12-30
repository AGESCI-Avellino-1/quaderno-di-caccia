"""No secret of an address in the web server's log."""

from config.registro import senza_segreti


def test_i_segreti_degli_indirizzi_non_si_scrivono():
    for prima, dopo in (
        ("GET /api/v1/calendario/abc123.ics HTTP/1.1", "GET /api/v1/calendario/*** HTTP/1.1"),
        ("https://x.example.org/invito/abc-123", "https://x.example.org/invito/***"),
        ("GET /api/v1/attivazione/900/seg HTTP/1.1", "GET /api/v1/attivazione/*** HTTP/1.1"),
        (
            "GET /api/v1/impostazioni/gmail/ritorno?code=a&state=b HTTP/1.1",
            "GET /api/v1/impostazioni/gmail/ritorno?*** HTTP/1.1",
        ),
    ):
        assert senza_segreti(prima) == dopo
    for uguale in ("GET /api/v1/persone/12 HTTP/1.1", "POST /api/v1/lista-attesa HTTP/1.1"):
        assert senza_segreti(uguale) == uguale
