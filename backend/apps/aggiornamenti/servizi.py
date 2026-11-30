"""Updating the server from the administration (DEC-446), as Plancia does.

Django only writes `richiesta.json` in `settings.QDC_AGGIORNAMENTI_DIR`, a folder shared with
the host; there an unit of systemd (`qdc-aggiorna.path`) sees it and starts
`scripts/esegui-aggiornamento.sh`, which moves it to `in-corso.json`, runs
`scripts/aggiorna.sh` and writes the progress in `stato.json`. The container never gets
access to Docker. The contract of the files is in `docs/analisi/aggiornamenti.md`.
"""

import contextlib
import json
import logging
import os
import re
import tempfile
import time
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.impostazioni.versione import versione_server

from .models import APERTE, RichiestaAggiornamento, StatoRichiesta, UltimaRelease

logger = logging.getLogger(__name__)

TIMEOUT_GITHUB = 10  # seconds
RICHIESTA = "richiesta.json"
IN_CORSO = "in-corso.json"
STATO = "stato.json"
RIGHE_LOG = 200
TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
# The outcome the script writes at the end.
ESITI = {"riuscito": StatoRichiesta.RIUSCITO, "non_riuscito": StatoRichiesta.NON_RIUSCITO}


class RichiestaGiaAperta(Exception):
    """An update is already waiting or running (409)."""


class CartellaNonScrivibile(Exception):
    """The shared folder is missing or not writable (503)."""


# --- Versions --------------------------------------------------------------------------------


def numeri(versione: str) -> tuple[int, int, int] | None:
    """`v1.56.0` or `1.56.0` → (1, 56, 0); None when it is not X.Y.Z."""
    trovato = TAG.match(versione if versione.startswith("v") else f"v{versione}")
    return (int(trovato[1]), int(trovato[2]), int(trovato[3])) if trovato else None


def e_successiva(versione: str, installata: str) -> bool:
    nuova, attuale = numeri(versione or ""), numeri(installata or "")
    return bool(nuova and (attuale is None or nuova > attuale))


def disponibile(release: UltimaRelease | None = None) -> bool:
    release = release or UltimaRelease.carica()
    return bool(TAG.match(release.versione)) and e_successiva(release.versione, versione_server())


# --- The latest release (only with «Controlla ora») ------------------------------------------


def controlla_ultima_release() -> UltimaRelease:
    """GitHub's latest release. Never raises: what goes wrong is kept in `errore`."""
    import requests

    release = UltimaRelease.carica()
    url = f"https://api.github.com/repos/{settings.QDC_REPOSITORY}/releases/latest"
    intestazioni = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": f"quaderno-di-caccia/{versione_server() or 'sviluppo'}",
    }
    try:
        risposta = requests.get(url, headers=intestazioni, timeout=TIMEOUT_GITHUB)
        if risposta.status_code != 200:
            raise RuntimeError(f"GitHub ha risposto {risposta.status_code}.")
        dati = risposta.json()
        release.versione = str(dati.get("tag_name") or "")[:40]
        release.nome = str(dati.get("name") or "")[:200]
        release.note = str(dati.get("body") or "")
        release.pubblicata_il = parse_datetime(str(dati.get("published_at") or ""))
        release.url = str(dati.get("html_url") or "")[:500]
        release.errore = ""
    except Exception as errore:  # network, JSON, GitHub: shown on the page, never raised
        logger.warning("Controllo dell'ultima release non riuscito: %s", errore)
        release.errore = (str(errore) or errore.__class__.__name__)[:500]
    release.controllata_il = timezone.now()
    release.save()
    return release


# --- Files shared with the host --------------------------------------------------------------


def cartella() -> Path:
    return Path(settings.QDC_AGGIORNAMENTI_DIR)


def scrivi_json(percorso: Path, dati: dict[str, Any]) -> None:
    """Through a temporary file and a rename: who reads never sees half a file. Readable and
    movable by the host's user, who is not the container's (the folder is shared)."""
    fd, temporaneo = tempfile.mkstemp(dir=percorso.parent, prefix=f".{percorso.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(dati, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.chmod(temporaneo, 0o666)  # noqa: S103 - the host user moves it, not the container's
        os.replace(temporaneo, percorso)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temporaneo)
        raise


def leggi_json(percorso: Path) -> dict[str, Any] | None:
    try:
        with open(percorso, encoding="utf-8") as file:
            dati = json.load(file)
    except OSError, ValueError:
        return None
    return dati if isinstance(dati, dict) else None


# --- Recent authentication -------------------------------------------------------------------


def autenticazione_recente(request) -> bool:
    """A login or a reauthentication of allauth (password, passkey, authenticator app code)
    within its 5 minutes. Unlike allauth's own check, a login counts too: who enters only with
    the emailed code has no other way to confirm (DEC-446)."""
    from allauth.account import app_settings
    from allauth.account.authentication import get_authentication_records

    limite = app_settings.REAUTHENTICATION_TIMEOUT
    adesso = time.time()
    return any(
        isinstance(r, dict) and adesso - float(r.get("at") or 0) < limite
        for r in get_authentication_records(request)
    )


def modi_di_conferma(user) -> list[dict[str, Any]]:
    """The ways allauth offers to confirm one's identity, as in its own 401 answers."""
    from allauth.account.internal.flows.reauthentication import get_reauthentication_flows

    try:
        return [
            {k: (list(v) if isinstance(v, list | tuple) else v) for k, v in f.items()}
            for f in get_reauthentication_flows(user)
        ]
    except Exception:  # an internal API of allauth: it never blocks the answer
        logger.exception("Non riesco a elencare i modi di conferma dell'identità")
        return []


# --- Requests --------------------------------------------------------------------------------


def aperta() -> RichiestaAggiornamento | None:
    return RichiestaAggiornamento.objects.filter(stato__in=APERTE).first()


def richiedi(user, versione: str) -> RichiestaAggiornamento:
    """Only to the latest release known, later than the installed one, one at a time."""
    versione = (versione or "").strip()
    installata = versione_server()
    with transaction.atomic():
        # Locked: two administrators asking together make one request.
        release = UltimaRelease.objects.select_for_update().filter(pk=1).first()
        if not TAG.match(versione) or release is None or release.versione != versione:
            raise ValidationError("Si aggiorna solo all'ultima versione pubblicata.")
        if not e_successiva(versione, installata):
            raise ValidationError(
                f"La versione {versione} non è più nuova di quella installata ({installata})."
            )
        if aperta() or (cartella() / IN_CORSO).exists() or (cartella() / RICHIESTA).exists():
            raise RichiestaGiaAperta("C'è già un aggiornamento in attesa o in corso.")
        richiesta = RichiestaAggiornamento.objects.create(
            versione=versione,
            versione_partenza=installata,
            richiesta_da=user,
            messaggio="In attesa che il server lo prenda in carico.",
        )
        try:
            cartella().mkdir(parents=True, exist_ok=True)
            scrivi_json(
                cartella() / RICHIESTA,
                {
                    "id": richiesta.pk,
                    "versione": versione,
                    "richiesta_il": richiesta.creato_il.isoformat(),
                },
            )
        except OSError as errore:
            logger.error("Non riesco a scrivere la richiesta di aggiornamento: %s", errore)
            transaction.set_rollback(True)
            raise CartellaNonScrivibile(
                "Il server non è pronto per l'aggiornamento dall'app: segui la guida di "
                "installazione, in «Aggiornare dall'app»."
            ) from errore
    return richiesta


def annulla(user) -> RichiestaAggiornamento:
    """Before the server takes it (no `in-corso.json`): the request file goes."""
    richiesta = aperta()
    if richiesta is None:
        raise ValidationError("Non c'è nessun aggiornamento in attesa.")
    if (cartella() / IN_CORSO).exists():
        raise RichiestaGiaAperta("Il server ha già cominciato l'aggiornamento: non si annulla.")
    with contextlib.suppress(OSError):
        (cartella() / RICHIESTA).unlink()
    richiesta.stato = StatoRichiesta.ANNULLATO
    richiesta.messaggio = "Annullato prima che il server lo cominciasse."
    richiesta.concluso_il = timezone.now()
    richiesta.save()
    return richiesta


def sincronizza() -> RichiestaAggiornamento | None:
    """What `stato.json` says goes into the history; at the end, the email with the outcome.
    Returns the request it refers to, or the open one."""
    stato = leggi_json(cartella() / STATO)
    richiesta = None
    if stato and stato.get("id") is not None:
        with contextlib.suppress(TypeError, ValueError):
            richiesta = RichiestaAggiornamento.objects.filter(pk=int(stato["id"])).first()
    if stato is None or richiesta is None or not richiesta.aperta:
        richiesta_aperta = aperta()
        if richiesta_aperta is None:
            return richiesta
        nessun_file = not any((cartella() / f).exists() for f in (RICHIESTA, IN_CORSO))
        if (
            stato
            and stato.get("id") is None
            and stato.get("esito") in ESITI
            and richiesta_aperta.stato == StatoRichiesta.IN_CORSO
            and nessun_file
        ):
            # The server refused a request it could not read: the one taken ends with it.
            richiesta_aperta.stato = ESITI[stato["esito"]]
            richiesta_aperta.messaggio = str(stato.get("messaggio") or "")[:500]
            richiesta_aperta.concluso_il = timezone.now()
            richiesta_aperta.save()
            avvisa_esito(richiesta_aperta)
            return richiesta_aperta
        if richiesta_aperta.stato == StatoRichiesta.IN_ATTESA and (cartella() / IN_CORSO).exists():
            richiesta_aperta.stato = StatoRichiesta.IN_CORSO
            richiesta_aperta.messaggio = "Il server ha preso in carico l'aggiornamento."
            richiesta_aperta.save()
        return richiesta_aperta
    if isinstance(stato.get("fase"), str):
        richiesta.fase = stato["fase"][:40]
    if isinstance(stato.get("messaggio"), str):
        richiesta.messaggio = stato["messaggio"][:500]
    percentuale = stato.get("percentuale")
    if isinstance(percentuale, int | float) and not isinstance(percentuale, bool):
        richiesta.percentuale = max(0, min(100, int(percentuale)))
    if isinstance(stato.get("log"), list):
        richiesta.log = "\n".join(str(r) for r in stato["log"][-RIGHE_LOG:])
    esito = ESITI.get(stato.get("esito"))
    if esito is not None:
        richiesta.stato = esito
        richiesta.concluso_il = timezone.now()
    elif richiesta.stato == StatoRichiesta.IN_ATTESA:
        richiesta.stato = StatoRichiesta.IN_CORSO
    richiesta.save()
    if not richiesta.aperta:
        avvisa_esito(richiesta)
    return richiesta


# --- The email with the outcome --------------------------------------------------------------


def indirizzi_amministratori() -> set[str]:
    from apps.accounts.models import User
    from apps.organizzazione.models import Incarico, RuoloIncarico

    nominati = Incarico.objects.attivi().filter(
        ruolo=RuoloIncarico.AMMINISTRATORE, persona__utente__is_active=True
    )
    indirizzi = {i.persona.utente.email for i in nominati.select_related("persona__utente")}
    indirizzi |= set(
        User.objects.filter(amministratore_tecnico=True, is_active=True).values_list(
            "email", flat=True
        )
    )
    return {i for i in indirizzi if i}


def avvisa_esito(richiesta: RichiestaAggiornamento) -> None:
    """Once per request, when it ended (riuscito or non riuscito)."""
    from apps.impostazioni.email import invia

    if richiesta.stato not in ESITI.values() or richiesta.email_inviata_il is not None:
        return
    with transaction.atomic():
        bloccata = RichiestaAggiornamento.objects.select_for_update().get(pk=richiesta.pk)
        if bloccata.email_inviata_il is not None:
            return
        bloccata.email_inviata_il = timezone.now()
        bloccata.save(update_fields=["email_inviata_il", "aggiornato_il"])
    riuscito = richiesta.stato == StatoRichiesta.RIUSCITO
    invia(
        "aggiornamento_server",
        {
            "Versione": richiesta.versione,
            "Esito": "riuscito" if riuscito else "non riuscito",
            "Messaggio": richiesta.messaggio,
            "Link": f"{settings.FRONTEND_URL}/aggiornamenti",
        },
        indirizzi_amministratori(),
    )
