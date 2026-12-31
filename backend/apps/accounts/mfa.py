"""allauth's MFA adapter: the secrets of the authenticator apps and the seed of the recovery codes
are encrypted in the database with QDC_CHIAVE_SEGRETI, so a backup alone does not reveal them."""

import base64
import secrets

from allauth.mfa.adapter import DefaultMFAAdapter

from apps.impostazioni import segreti

# Tells an encrypted value from one saved before, or on a server without the key.
PREFISSO = "cifrato:"


class MFAAdapter(DefaultMFAAdapter):
    def encrypt(self, text: str) -> str:
        return PREFISSO + segreti.cifra(text) if segreti.disponibile() else text

    def decrypt(self, encrypted_text: str) -> str:
        if not encrypted_text.startswith(PREFISSO):
            return encrypted_text
        testo = segreti.decifra(encrypted_text.removeprefix(PREFISSO))
        # The key lost or changed: a random secret, so no code is right. Never an empty one,
        # whose codes anybody could compute. The person asks for a new second factor.
        return testo or base64.b32encode(secrets.token_bytes(20)).decode()
