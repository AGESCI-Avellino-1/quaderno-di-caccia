"""Gunicorn's access log, without the secrets some addresses carry."""

from gunicorn.glogging import Logger

from apps.core.segreti_negli_indirizzi import senza_segreti


class Registro(Logger):
    def atoms(self, resp, req, environ, request_time):
        return {
            nome: senza_segreti(valore) if isinstance(valore, str) else valore
            for nome, valore in super().atoms(resp, req, environ, request_time).items()
        }
