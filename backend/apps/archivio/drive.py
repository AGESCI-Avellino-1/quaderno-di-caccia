"""Upload to the group's shared Drive with a Google service account (DEC-196, DEC-212).

The installer creates a service account in Google Cloud, adds it to the shared drive
as content manager and gives the app its JSON key (`QDC_DRIVE_CREDENZIALI`, a path) and
the id of the folder (`QDC_DRIVE_CARTELLA`). No browser authorisation is needed. Plain
HTTPS calls to the Drive API v3: a signed JWT for the token, a multipart upload."""

import hashlib
import json
import time
import uuid
from pathlib import Path

import jwt
import requests
from django.conf import settings

URL_TOKEN = "https://oauth2.googleapis.com/token"  # noqa: S105 - a URL, not a secret
CARICA = "https://www.googleapis.com/upload/drive/v3/files"
AMBITO = "https://www.googleapis.com/auth/drive"


# The folders made by the app inside the group's one, the first time they are needed.
CARTELLA_SANITARI = "Documenti sanitari"
CARTELLA_ARCHIVIO = "Archivio"


class ErroreDrive(Exception):
    """A message for the capogruppo, in Italian."""


def configurato() -> bool:
    return bool(settings.QDC_DRIVE_CREDENZIALI and settings.QDC_DRIVE_CARTELLA)


def _credenziali() -> dict:
    return leggi_credenziali(settings.QDC_DRIVE_CREDENZIALI)


def leggi_credenziali(percorso: str) -> dict:
    try:
        return json.loads(Path(percorso).read_text())
    except (OSError, ValueError) as errore:
        raise ErroreDrive(
            "Le credenziali del Drive non si leggono: avvisa chi ha installato l'app."
        ) from errore


def _token() -> str:
    return token_di(_credenziali(), AMBITO)


def token_di(chiave: dict, ambito: str) -> str:
    """A token of the service account for these permissions: the Drive's, or the mailing
    lists' (DEC-558)."""
    adesso = int(time.time())
    asserzione = jwt.encode(
        {
            "iss": chiave["client_email"],
            "scope": ambito,
            "aud": URL_TOKEN,
            "iat": adesso,
            "exp": adesso + 600,
        },
        chiave["private_key"],
        algorithm="RS256",
    )
    risposta = requests.post(
        URL_TOKEN,
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": asserzione},
        timeout=30,
    )
    if risposta.status_code != 200:
        raise ErroreDrive("Google non ha accettato le credenziali del Drive.")
    return risposta.json()["access_token"]


def carica(
    nome: str, contenuto: bytes, tipo: str = "application/zip", *, sottocartella: str
) -> dict:
    """Upload a file (an archive ZIP, a scan of the medical form, DEC-290) into its own
    folder inside the configured one, so that who may see each is chosen apart; the checksum
    Google computes must match ours, or it does not count as saved."""
    if not configurato():
        raise ErroreDrive(
            "Il Drive del gruppo non è ancora collegato: avvisa chi ha installato l'app."
        )
    genitore = cartella(sottocartella, settings.QDC_DRIVE_CARTELLA)
    confine = uuid.uuid4().hex
    metadati = json.dumps({"name": nome, "parents": [genitore]})
    corpo = (
        (
            f"--{confine}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{metadati}\r\n"
            f"--{confine}\r\nContent-Type: {tipo}\r\n\r\n"
        ).encode()
        + contenuto
        + f"\r\n--{confine}--".encode()
    )
    risposta = requests.post(
        CARICA,
        params={
            "uploadType": "multipart",
            "supportsAllDrives": "true",
            "fields": "id,md5Checksum,size",
        },
        headers={
            "Authorization": f"Bearer {_token()}",
            "Content-Type": f"multipart/related; boundary={confine}",
        },
        data=corpo,
        timeout=120,
    )
    if risposta.status_code not in (200, 201):
        raise ErroreDrive("Il caricamento sul Drive non è riuscito: riprova più tardi.")
    dati = risposta.json()
    md5 = hashlib.md5(contenuto, usedforsecurity=False).hexdigest()
    if dati.get("md5Checksum") != md5 or int(dati.get("size", -1)) != len(contenuto):
        raise ErroreDrive(
            "Il file sul Drive non corrisponde a quello preparato: niente è stato cancellato."
        )
    return {"id": dati["id"], "md5": md5, "dimensione": len(contenuto)}


FILE = "https://www.googleapis.com/drive/v3/files"
CARTELLA = "application/vnd.google-apps.folder"


def _autorizzazione() -> dict[str, str]:
    return {"Authorization": f"Bearer {_token()}"}


def cartella(nome: str, genitore: str) -> str:
    """The id of a folder inside `genitore`, created the first time (DEC-330)."""
    risposta = requests.get(
        FILE,
        params={
            "q": (
                f"name = '{nome}' and '{genitore}' in parents and "
                f"mimeType = '{CARTELLA}' and trashed = false"
            ),
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
            "fields": "files(id)",
        },
        headers=_autorizzazione(),
        timeout=30,
    )
    if risposta.status_code != 200:
        raise ErroreDrive("Il Drive del gruppo non risponde: riprova più tardi.")
    trovate = risposta.json().get("files", [])
    if trovate:
        return trovate[0]["id"]
    creata = requests.post(
        FILE,
        params={"supportsAllDrives": "true", "fields": "id"},
        headers=_autorizzazione(),
        json={"name": nome, "mimeType": CARTELLA, "parents": [genitore]},
        timeout=30,
    )
    if creata.status_code not in (200, 201):
        raise ErroreDrive("Non riesco a creare la cartella sul Drive: riprova più tardi.")
    return creata.json()["id"]


def trova(nome: str, genitore: str) -> list[str]:
    """The ids of the files with exactly this name inside `genitore`, the newest first
    (DEC-595: scans saved before the app kept their id)."""
    cercato = nome.replace("\\", "\\\\").replace("'", "\\'")
    risposta = requests.get(
        FILE,
        params={
            "q": f"name = '{cercato}' and '{genitore}' in parents and trashed = false",
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
            "orderBy": "createdTime desc",
            "fields": "files(id,name)",
        },
        headers=_autorizzazione(),
        timeout=30,
    )
    if risposta.status_code != 200:
        raise ErroreDrive("Il Drive del gruppo non risponde: riprova più tardi.")
    return [f["id"] for f in risposta.json().get("files", []) if f.get("name") == nome]


def apri_caricamento(nome: str, tipo: str, dimensione: int, genitore: str) -> str:
    """A resumable upload: big files go piece by piece through the app (DEC-330). The
    address returned is a secret: it stays on the server."""
    risposta = requests.post(
        CARICA,
        params={"uploadType": "resumable", "supportsAllDrives": "true", "fields": "id,size"},
        headers={
            **_autorizzazione(),
            "X-Upload-Content-Type": tipo,
            "X-Upload-Content-Length": str(dimensione),
        },
        json={"name": nome, "parents": [genitore]},
        timeout=30,
    )
    if risposta.status_code != 200 or "Location" not in risposta.headers:
        raise ErroreDrive("Il caricamento sul Drive non è partito: riprova più tardi.")
    return risposta.headers["Location"]


def carica_pezzo(sessione: str, dati: bytes, inizio: int, totale: int) -> dict | None:
    """One piece. The file's data (id, size) when it was the last one, None otherwise."""
    fine = inizio + len(dati) - 1
    risposta = requests.put(
        sessione,
        data=dati,
        headers={"Content-Range": f"bytes {inizio}-{fine}/{totale}"},
        timeout=120,
    )
    if risposta.status_code == 308:
        return None
    if risposta.status_code in (200, 201):
        return risposta.json()
    raise ErroreDrive("Il caricamento sul Drive si è interrotto: riprova.")


def leggi(file_id: str):
    """The file's bytes as they arrive: a big one never stays in memory."""
    risposta = requests.get(
        f"{FILE}/{file_id}",
        params={"alt": "media", "supportsAllDrives": "true"},
        headers=_autorizzazione(),
        stream=True,
        timeout=60,
    )
    if risposta.status_code != 200:
        raise ErroreDrive("Il file non si legge dal Drive: riprova più tardi.")
    return risposta.iter_content(1024 * 1024)


def cancella(file_id: str) -> None:
    risposta = requests.delete(
        f"{FILE}/{file_id}",
        params={"supportsAllDrives": "true"},
        headers=_autorizzazione(),
        timeout=30,
    )
    # Already gone from the Drive: what was asked for.
    if risposta.status_code not in (200, 204, 404):
        raise ErroreDrive("Il file non si toglie dal Drive: riprova più tardi.")


def controlla() -> list[tuple[bool, str]]:
    """Check the setup step by step, as (ok, message) pairs; it stops at the first step
    that fails, whose message says what to correct. Nothing is written on the Drive."""
    esiti: list[tuple[bool, str]] = []
    if not settings.QDC_DRIVE_CREDENZIALI or not settings.QDC_DRIVE_CARTELLA:
        mancano = [
            n for n in ("QDC_DRIVE_CREDENZIALI", "QDC_DRIVE_CARTELLA") if not getattr(settings, n)
        ]
        return [(False, f"Manca in .env: {', '.join(mancano)}.")]
    esiti.append((True, "QDC_DRIVE_CREDENZIALI e QDC_DRIVE_CARTELLA sono impostate."))
    try:
        chiave = _credenziali()
    except ErroreDrive:
        return [
            *esiti,
            (
                False,
                f"Il file {settings.QDC_DRIVE_CREDENZIALI} non si legge o non è JSON: "
                "controlla il percorso (dentro il container) e i permessi.",
            ),
        ]
    if chiave.get("type") != "service_account" or not chiave.get("private_key"):
        return [
            *esiti,
            (False, "Il file JSON non è la chiave di un account di servizio di Google Cloud."),
        ]
    esiti.append((True, f"Chiave dell'account di servizio {chiave.get('client_email')}."))
    try:
        token = _token()
    except (ErroreDrive, requests.RequestException, ValueError) as errore:
        return [
            *esiti,
            (
                False,
                "Google non accetta la chiave (revocata, progetto senza Google Drive API "
                f"attiva, orologio del server sbagliato?): {errore}",
            ),
        ]
    esiti.append((True, "Google accetta la chiave."))
    risposta = requests.get(
        f"{FILE}/{settings.QDC_DRIVE_CARTELLA}",
        params={
            "supportsAllDrives": "true",
            "fields": "id,name,mimeType,driveId,capabilities(canAddChildren)",
        },
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    if risposta.status_code == 404:
        return [
            *esiti,
            (
                False,
                "La cartella non si trova: controlla l'id in QDC_DRIVE_CARTELLA e che "
                f"{chiave.get('client_email')} sia membro del Drive condiviso.",
            ),
        ]
    if risposta.status_code == 403:
        return [
            *esiti,
            (False, "Google rifiuta l'accesso: la Google Drive API è attiva nel progetto?"),
        ]
    if risposta.status_code != 200:
        return [*esiti, (False, f"Risposta inattesa del Drive ({risposta.status_code}).")]
    dati = risposta.json()
    if dati.get("mimeType") != CARTELLA:
        return [*esiti, (False, f"«{dati.get('name')}» non è una cartella.")]
    esiti.append((True, f"Cartella «{dati.get('name')}» trovata."))
    if not dati.get("driveId"):
        esiti.append(
            (
                False,
                "La cartella non è in un Drive condiviso: spostala in uno, perché i file "
                "di un account di servizio non occupino il suo spazio e restino del gruppo.",
            )
        )
        return esiti
    if not dati.get("capabilities", {}).get("canAddChildren"):
        esiti.append(
            (
                False,
                f"{chiave.get('client_email')} non può scrivere nella cartella: aggiungilo "
                "al Drive condiviso come Gestore dei contenuti.",
            )
        )
        return esiti
    esiti.append((True, "L'account di servizio può scrivere nella cartella."))
    return esiti
