"""Two requests at the same moment, for the tests that need PostgreSQL."""

import threading
from contextlib import suppress

import pytest
from django.db import connection

# SQLite runs one write at a time: nothing to see there.
SOLO_POSTGRESQL = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(connection.vendor != "postgresql", reason="needs PostgreSQL"),
]


def incontro(monkeypatch, dove, nome) -> None:
    """The two requests wait for each other just before `dove.nome`. When the second one is
    kept out by a lock, the first goes on after a moment."""
    vera, barriera = getattr(dove, nome), threading.Barrier(2)

    def con_incontro(*args, **kwargs):
        with suppress(threading.BrokenBarrierError):
            barriera.wait(1.5)
        return vera(*args, **kwargs)

    monkeypatch.setattr(dove, nome, con_incontro)


def insieme(*chiamate):
    """Each call in its own thread and connection, started together; their results in order."""
    esiti = [None] * len(chiamate)
    via = threading.Barrier(len(chiamate))

    def esegui(indice, chiamata):
        try:
            via.wait(10)
            esiti[indice] = chiamata()
        except Exception as errore:
            esiti[indice] = errore
        finally:
            connection.close()

    fili = [threading.Thread(target=esegui, args=voce) for voce in enumerate(chiamate)]
    for filo in fili:
        filo.start()
    for filo in fili:
        filo.join(60)
    return esiti
