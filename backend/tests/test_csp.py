"""The Content-Security-Policy, only reported for now."""

import json
import logging

import pytest

pytestmark = pytest.mark.django_db


def test_il_pannello_ha_la_sua(client):
    risposta = client.get("/admin/login/")
    assert "object-src 'none'" in risposta.headers["Content-Security-Policy-Report-Only"]


def test_nel_registro_solo_la_regola_e_l_origine(client, caplog):
    rapporto = {
        "csp-report": {
            "document-uri": "https://qdc.example.invalid/invito/segreto",
            "effective-directive": "img-src",
            "blocked-uri": "https://altro.example.invalid/foto/nome.jpg?chiave=segreto",
        }
    }
    with caplog.at_level(logging.WARNING, logger="apps.core.csp"):
        risposta = client.post(
            "/api/v1/csp", json.dumps(rapporto), content_type="application/csp-report"
        )
    assert risposta.status_code == 204
    assert caplog.messages == ["CSP: img-src da https://altro.example.invalid"]


@pytest.mark.parametrize("corpo", ["", "[]", "{", '{"csp-report": 3}'])
def test_un_rapporto_senza_senso_non_scrive_niente(client, caplog, corpo):
    assert (
        client.post("/api/v1/csp", corpo, content_type="application/csp-report").status_code == 204
    )
    assert not caplog.messages
