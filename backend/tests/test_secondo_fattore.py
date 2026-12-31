"""The second factor's secrets in the database (apps.accounts.mfa)."""

import importlib

import pytest
from allauth.mfa.models import Authenticator
from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
from allauth.mfa.totp.internal.auth import (
    TOTP,
    format_hotp_value,
    hotp_value,
    yield_hotp_counters_from_time,
)
from django.apps import apps
from django.core.cache import cache

pytestmark = pytest.mark.django_db
SEGRETO = "JBSWY3DPEHPK3PXP"
migrazione = importlib.import_module("apps.accounts.migrations.0008_cifra_secondo_fattore")


@pytest.fixture(autouse=True)
def _nessun_codice_gia_usato():
    cache.clear()  # allauth refuses a code already used


def _codice(segreto):
    return format_hotp_value(hotp_value(segreto, next(iter(yield_hotp_counters_from_time()))))


def test_il_segreto_e_cifrato_e_il_codice_vale(capo):
    totp = TOTP.activate(capo.utente, SEGRETO)
    assert SEGRETO not in str(Authenticator.objects.get(user=capo.utente).data)
    assert totp.validate_code(_codice(SEGRETO))


def test_quelli_di_prima_si_cifrano_con_la_migrazione(capo, settings):
    chiave = settings.QDC_CHIAVE_SEGRETI
    settings.QDC_CHIAVE_SEGRETI = ""
    TOTP.activate(capo.utente, SEGRETO)
    codici = RecoveryCodes.activate(capo.utente).generate_codes()
    settings.QDC_CHIAVE_SEGRETI = chiave

    migrazione.cifra(apps, None)
    migrazione.cifra(apps, None)  # twice is the same as once

    righe = {a.type: a for a in Authenticator.objects.filter(user=capo.utente)}
    assert SEGRETO not in str(righe["totp"].data)
    assert TOTP(righe["totp"]).validate_code(_codice(SEGRETO))
    assert RecoveryCodes(righe["recovery_codes"]).generate_codes() == codici

    migrazione.decifra(apps, None)
    assert Authenticator.objects.get(pk=righe["totp"].pk).data["secret"] == SEGRETO


def test_con_la_chiave_cambiata_nessun_codice_vale(capo, settings):
    TOTP.activate(capo.utente, SEGRETO)
    settings.QDC_CHIAVE_SEGRETI = "un'altra"
    totp = TOTP(Authenticator.objects.get(user=capo.utente))
    assert not totp.validate_code(_codice(SEGRETO))
    assert not totp.validate_code(_codice(""))
