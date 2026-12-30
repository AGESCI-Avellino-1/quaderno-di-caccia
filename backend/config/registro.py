"""Gunicorn's access log without the secrets some addresses carry (calendar, invitations,
personal links, registration codes): who reads a log could use them. The same list of paths is
in frontend/docker/qdc-log.conf and deploy/apache-*/."""

import re

from gunicorn.glogging import Logger

PERCORSI = re.compile(
    r"(/(?:invito|attiva|iscrizione|lista-attesa|account/verifica-email"
    r"|account/reimposta-password|api/v1/(?:calendario|attivazione|iscrizione|lista-attesa"
    r"|impostazioni/gmail/ritorno))[/?])[^\s\"]+"
)


def senza_segreti(testo: str) -> str:
    return PERCORSI.sub(r"\1***", testo)


class Registro(Logger):
    def atoms(self, resp, req, environ, request_time):
        return {
            nome: senza_segreti(valore) if isinstance(valore, str) else valore
            for nome, valore in super().atoms(resp, req, environ, request_time).items()
        }
