"""Every endpoint asks `policy.py` something (DEC-596).

Read from the source: from the endpoint, through the functions it names, to a rule of the matrix
(`test_matrice_permessi.py`). It says a
rule is reached, not that it is the right one: that is for the tests of each endpoint. An
endpoint with no rule fails, unless it is in `SENZA_REGOLA` with the reason.
"""

import ast
import importlib.util
import inspect
import json
from functools import cache
from pathlib import Path

from apps.permessi.chi_vede import FILE_MATRICE
from config.api import api

POLICY = "apps.permessi.policy"
# Whether what is read is of one's own family, for the access log: not a permission.
NON_SONO_REGOLE = {"lettura_di_famiglia"}
# Where emails and notifications are made: what they ask is about who receives them.
AVVISI = ("avvisi", "email", "posta", "coda")

PUBBLICO = "public by design, for who has no account"
SEGRETO = "opened by a secret code or link, not by an account"
PROPRIO = "one's own account or choices: filtered by the account asking"
SENZA_DATI = "images or catalogs, no personal data"

SENZA_REGOLA = {
    "POST /csp": "a browser's report, before the login too: written in the log, nothing comes back",
    "GET /salute": PUBBLICO,
    "GET /comuni": PUBBLICO,
    "POST /codice-fiscale": PUBBLICO,
    "GET /criteri-ammissione/pubblici": PUBBLICO,
    "GET /criteri-ammissione/pubblici/{versione_id}.pdf": PUBBLICO,
    "GET /peg/pubblico.pdf": PUBBLICO,
    "GET /pagine/{chiave}": PUBBLICO,
    "GET /immagini/{nome}": PUBBLICO,
    "POST /lista-attesa": PUBBLICO,
    "POST /lista-attesa/link": PUBBLICO,
    # Logging in: every code gets an address, allauth decides (DEC-530).
    "POST /accesso/codice": PUBBLICO,
    "GET /lista-attesa/{token}": SEGRETO,
    "PUT /lista-attesa/{token}": SEGRETO,
    "DELETE /lista-attesa/{token}": SEGRETO,
    "POST /lista-attesa/{token}/conferma": SEGRETO,
    "GET /iscrizione/{codice}": SEGRETO,
    "POST /iscrizione/{codice}": SEGRETO,
    "POST /inviti/accetta": SEGRETO,
    "POST /gruppi-google/indirizzo/conferma": SEGRETO,
    # A random id, asked at start-up before logging in: only «revoked» or not (DEC-97).
    "GET /dispositivi/{dispositivo_id}/stato": SEGRETO,
    # PayPal's own notice: PayPal checks its signature (DEC-533).
    "POST /paypal/avvisi": SEGRETO,
    "PUT /io/telefono": PROPRIO,
    "GET /io/passkey": PROPRIO,
    "GET /io/email": PROPRIO,
    "PUT /io/email": PROPRIO,
    "POST /io/email-propria": PROPRIO,
    # Each message says whom it is for, with a rule of the policy (DEC-610).
    "GET /io/messaggi": PROPRIO,
    "POST /io/messaggi/{codice}/letto": PROPRIO,
    "PUT /push/preferenze": PROPRIO,
    "POST /push/iscrizioni": PROPRIO,
    "POST /push/iscrizioni/togli": PROPRIO,
    "POST /dispositivi": PROPRIO,
    "POST /impersonazione/fine": PROPRIO,
    "GET /impersonazioni/mie": PROPRIO,
    "GET /mie-iscrizioni": PROPRIO,
    # Payments this account started; starting one asks whose fees it sees.
    "GET /pagamenti-paypal/{uuid:riferimento}": PROPRIO,
    "POST /pagamenti-paypal/{uuid:riferimento}/cattura": PROPRIO,
    "POST /pagamenti-paypal/{uuid:riferimento}/annulla": PROPRIO,
    "GET /animali/in-uso": SENZA_DATI,
    "GET /animali/immagini/{nome}": SENZA_DATI,
    "GET /progressione/cataloghi": SENZA_DATI,
    "GET /progressione/immagini/{nome}": SENZA_DATI,
    # The group's blank forms, for any account.
    "GET /modulistica/{modulo_id}/file": SENZA_DATI,
}


def _endpoint() -> dict[str, tuple[str, str]]:
    """«METHOD /path» → the module and the name of its function."""
    trovati = {}
    for prefisso, router in api._routers:
        for percorso, vista in router.path_operations.items():
            for operazione in vista.operations:
                f = inspect.unwrap(operazione.view_func)
                for metodo in operazione.methods:
                    indirizzo = f"{prefisso}{percorso}".replace("//", "/").replace(
                        "uuidstr:", "uuid:"
                    )
                    trovati[f"{metodo} {indirizzo}"] = (f.__module__, f.__name__)
    return trovati


@cache
def _modulo(nome: str) -> tuple[dict, dict]:
    """The functions (methods as «Class.method») and the imported names of one of our modules."""
    albero = ast.parse(inspect.getsource(importlib.import_module(nome)))
    funzioni, importati = {}, {}
    for nodo in ast.walk(albero):
        if isinstance(nodo, ast.ImportFrom):
            pacchetto = nome.split(".")[: -nodo.level] if nodo.level else []
            base = ".".join([*pacchetto, *filter(None, [nodo.module])])
            for a in nodo.names:
                importati[a.asname or a.name] = (base, a.name)
    for nodo in albero.body:
        if isinstance(nodo, ast.FunctionDef):
            funzioni[nodo.name] = nodo
        elif isinstance(nodo, ast.ClassDef):
            funzioni[nodo.name] = nodo
            for m in nodo.body:
                if isinstance(m, ast.FunctionDef):
                    funzioni[f"{nodo.name}.{m.name}"] = m
    return funzioni, importati


def _nostro(modulo: str) -> bool:
    if not modulo.startswith("apps."):
        return False
    try:
        return importlib.util.find_spec(modulo) is not None
    except ModuleNotFoundError:
        return False


@cache
def _chiama(modulo: str, funzione: str) -> set[tuple[str, str]]:
    """The functions of ours a function names."""
    funzioni, importati = _modulo(modulo)
    trovate = set()
    for nodo in ast.walk(funzioni[funzione]):
        if isinstance(nodo, ast.Name):
            nomi = [(modulo, nodo.id), importati.get(nodo.id)]
        elif isinstance(nodo, ast.Attribute) and isinstance(nodo.value, ast.Name):
            # `modulo.funzione` or `Classe.metodo`.
            base, nome = importati.get(nodo.value.id, (modulo, nodo.value.id))
            nomi = [(f"{base}.{nome}", nodo.attr), (base, f"{nome}.{nodo.attr}")]
        else:
            continue
        trovate |= {x for x in nomi if x and _nostro(x[0]) and x[1] in _modulo(x[0])[0]}
    return trovate


@cache
def _nella_matrice() -> set[str]:
    return set(json.loads(Path(FILE_MATRICE).read_text(encoding="utf-8")))


def _regole(modulo: str, funzione: str) -> set[str]:
    """The rules of the matrix an endpoint reaches."""
    viste, da_leggere, regole = set(), [(modulo, funzione)], set()
    while da_leggere:
        for x in _chiama(*da_leggere.pop()) - viste:
            viste.add(x)
            if x[0] == POLICY:
                regole.add(x[1])
            elif x[0].rpartition(".")[2] not in AVVISI and not x[0].startswith("apps.notifiche."):
                da_leggere.append(x)
    return regole & _nella_matrice() - NON_SONO_REGOLE


def test_ogni_endpoint_chiede_una_regola():
    endpoint = _endpoint()
    assert len(endpoint) > 700  # the list is really read
    senza = {k for k, v in endpoint.items() if not _regole(*v)}
    nuovi = sorted(senza - SENZA_REGOLA.keys())
    assert not nuovi, (
        "Senza nessuna regola di policy.py:\n  "
        + "\n  ".join(nuovi)
        + "\nChiedi una regola, oppure scrivi il motivo in SENZA_REGOLA."
    )
    superati = sorted(SENZA_REGOLA.keys() - senza)
    assert (
        not superati
    ), f"Da togliere da SENZA_REGOLA: hanno una regola o non ci sono più: {superati}"
