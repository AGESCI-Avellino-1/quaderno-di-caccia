"""No secret of an address in the web server's log."""

import logging

from apps.core.segreti_negli_indirizzi import SenzaSegreti, senza_segreti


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


def test_nemmeno_nei_messaggi_di_django():
    from config.settings import base

    assert base.LOGGING["handlers"]["console"]["filters"] == ["senza_segreti"]
    voce = logging.LogRecord(
        "django.request", logging.WARNING, "", 0, "%s: %s", ("Not Found", "/invito/abc"), None
    )
    assert SenzaSegreti().filter(voce) and voce.getMessage() == "Not Found: /invito/***"
