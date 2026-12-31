"""config.settings.prod: what stops the start."""

import os
import subprocess
import sys

import pytest
from django.conf import settings


@pytest.mark.parametrize(("chiave", "parte"), [("change-me", False), ("x" * 50, True)])
def test_la_chiave_di_esempio_ferma_l_avvio(chiave, parte):
    ambiente = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.prod",
        "DJANGO_SECRET_KEY": chiave,
        "DJANGO_ALLOWED_HOSTS": "qdc.example.invalid",
        "DJANGO_CSRF_TRUSTED_ORIGINS": "https://qdc.example.invalid",
        "DATABASE_URL": "sqlite://:memory:",
    }
    esito = subprocess.run(  # noqa: S603  # our own interpreter
        [sys.executable, "-c", "import django; django.setup()"],
        env=ambiente,
        cwd=settings.BASE_DIR,
        capture_output=True,
        text=True,
    )
    assert (esito.returncode == 0) is parte
    if not parte:
        assert "configure-prod.sh" in esito.stderr
