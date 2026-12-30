"""Some addresses carry a secret (calendar, invitations, personal links, registration codes):
who reads a log could use them, so the logs get the address without it. The same list of paths
is in frontend/docker/qdc-log.conf and in the templates under deploy/."""

import logging
import re

PERCORSI = re.compile(
    r"(/(?:invito|attiva|iscrizione|lista-attesa|account/verifica-email"
    r"|account/reimposta-password|api/v1/(?:calendario|attivazione|iscrizione|lista-attesa"
    r"|impostazioni/gmail/ritorno))[/?])[^\s\"]+"
)


def senza_segreti(testo: str) -> str:
    return PERCORSI.sub(r"\1***", testo)


class SenzaSegreti(logging.Filter):
    """For Django's own messages: «Not Found: /invito/…»."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(senza_segreti(a) if isinstance(a, str) else a for a in record.args)
        if isinstance(record.msg, str):
            record.msg = senza_segreti(record.msg)
        return True
