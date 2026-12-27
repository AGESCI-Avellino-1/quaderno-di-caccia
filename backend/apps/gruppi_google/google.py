"""Google's side of the mailing lists: plain HTTPS calls to the Directory API (groups, members)
and to the Groups Settings API (who may write, who sees the members).

The same service account as the Drive (`QDC_DRIVE_CREDENZIALI`), or its own one
(`QDC_GRUPPI_CREDENZIALI`), with the «Groups Admin» role in the Workspace; no domain-wide
delegation. Tried on 27/12/2026: the list of groups wants `domain`, not `my_customer`."""

import time
from dataclasses import dataclass
from urllib.parse import quote

import requests
from django.conf import settings

from apps.archivio import drive

AMBITI = (
    "https://www.googleapis.com/auth/admin.directory.group "
    "https://www.googleapis.com/auth/apps.groups.settings"
)
GRUPPI = "https://admin.googleapis.com/admin/directory/v1/groups"
IMPOSTAZIONI = "https://www.googleapis.com/groups/v1/groups"
ATTESE = (1, 2, 4, 8)  # seconds, between one try and the next


class ErroreGoogle(Exception):
    """A message for the capogruppo, in Italian."""


class IndirizzoRifiutato(ErroreGoogle):
    """Google does not accept this one address: the others go on."""


@dataclass(frozen=True)
class Membro:
    id: str
    email: str
    ruolo: str
    # GROUP: another group inside this one.
    tipo: str = "USER"


def credenziali() -> str:
    return settings.QDC_GRUPPI_CREDENZIALI or settings.QDC_DRIVE_CREDENZIALI


def configurato() -> bool:
    return bool(credenziali())


class Google:
    """One session: the token lasts an hour, an update a few minutes."""

    def __init__(self) -> None:
        if not configurato():
            raise ErroreGoogle(
                "L'app non è ancora collegata a Google: avvisa chi ha installato l'app."
            )
        try:
            self._token = drive.token_di(drive.leggi_credenziali(credenziali()), AMBITI)
        except drive.ErroreDrive as errore:
            raise ErroreGoogle(
                "Le credenziali di Google non funzionano: avvisa chi ha installato l'app."
            ) from errore
        except requests.RequestException as errore:
            raise ErroreGoogle("Google non risponde: riprova più tardi.") from errore

    def _chiama(
        self, metodo: str, url: str, *, attesi=(), ripeti_404=False, **kw
    ) -> requests.Response:
        """`attesi`: refusals the caller handles. A group just created may not be there yet for
        Google's other servers: `ripeti_404`."""
        for attesa in (*ATTESE, None):
            try:
                r = requests.request(
                    metodo,
                    url,
                    headers={"Authorization": f"Bearer {self._token}"},
                    timeout=30,
                    **kw,
                )
            except requests.RequestException as errore:
                if attesa is None:
                    raise ErroreGoogle("Google non risponde: riprova più tardi.") from errore
                time.sleep(attesa)
                continue
            if r.ok:
                return r
            troppe = r.status_code == 429 or (
                r.status_code == 403 and "quota" in r.text.lower() + _motivo(r).lower()
            )
            riprova = troppe or r.status_code >= 500 or (ripeti_404 and r.status_code == 404)
            if riprova and attesa is not None:
                time.sleep(attesa)
                continue
            if r.status_code in attesi:
                return r
            raise ErroreGoogle(_spiega(r))
        raise ErroreGoogle("Google non risponde: riprova più tardi.")  # pragma: no cover

    # --- Groups -------------------------------------------------------------------------------

    def gruppo(self, indirizzo: str) -> dict | None:
        r = self._chiama("GET", f"{GRUPPI}/{quote(indirizzo)}", attesi=(403, 404))
        if r.ok:
            return r.json()
        if r.status_code == 403 and not self.accede(indirizzo.rpartition("@")[2]):
            raise ErroreGoogle(_spiega(r))
        # A user's address, or none at all, is refused rather than not found.
        return None

    def accede(self, dominio: str) -> bool:
        """Whether the account may manage this domain's groups."""
        r = self._chiama(
            "GET", GRUPPI, params={"domain": dominio, "maxResults": 1}, attesi=(400, 403, 404)
        )
        return r.ok

    def crea(self, indirizzo: str, nome: str) -> None:
        r = self._chiama("POST", GRUPPI, json={"email": indirizzo, "name": nome}, attesi=(409,))
        if r.status_code == 409:
            raise ErroreGoogle(
                f"L'indirizzo {indirizzo} è già usato da una persona o da un altro gruppo: "
                "scegli un altro prefisso."
            )

    def imposta(self, indirizzo: str, valori: dict[str, str]) -> None:
        self._chiama(
            "PATCH",
            f"{IMPOSTAZIONI}/{quote(indirizzo)}",
            params={"alt": "json"},
            json=valori,
            ripeti_404=True,
        )

    # --- Members ------------------------------------------------------------------------------

    def membri(self, indirizzo: str) -> list[Membro]:
        trovati: list[Membro] = []
        pagina = ""
        while True:
            parametri = {"maxResults": 200} | ({"pageToken": pagina} if pagina else {})
            dati = self._chiama(
                "GET", f"{GRUPPI}/{quote(indirizzo)}/members", params=parametri, ripeti_404=True
            ).json()
            trovati += [
                Membro(
                    m["id"], m.get("email", "").lower(), m.get("role", ""), m.get("type", "USER")
                )
                for m in dati.get("members", [])
            ]
            pagina = dati.get("nextPageToken", "")
            if not pagina:
                return trovati

    def aggiungi(self, gruppo: str, email: str, ruolo: str, riceve: bool = True) -> str:
        """The member's id; who is already there takes this role and these emails."""
        corpo = _corpo(email, ruolo, riceve)
        r = self._chiama(
            "POST", f"{GRUPPI}/{quote(gruppo)}/members", json=corpo, attesi=(400, 404, 409, 412)
        )
        if r.status_code == 409:
            return self.cambia(gruppo, email, email, ruolo, riceve)
        if not r.ok:
            raise IndirizzoRifiutato("Google non accetta questo indirizzo.")
        return r.json().get("id", "")

    def cambia(self, gruppo: str, membro: str, email: str, ruolo: str, riceve: bool) -> str:
        r = self._chiama(
            "PUT",
            f"{GRUPPI}/{quote(gruppo)}/members/{quote(membro)}",
            json=_corpo(email, ruolo, riceve),
            attesi=(400, 404, 409, 412),
        )
        if not r.ok:
            raise IndirizzoRifiutato("Google non accetta questo indirizzo.")
        return r.json().get("id", "")

    def togli(self, gruppo: str, membro: str) -> None:
        # Already gone: what was asked for.
        self._chiama("DELETE", f"{GRUPPI}/{quote(gruppo)}/members/{quote(membro)}", attesi=(404,))


def _corpo(email: str, ruolo: str, riceve: bool) -> dict:
    return {
        "email": email,
        "role": ruolo,
        "delivery_settings": "ALL_MAIL" if riceve else "NONE",
    }


def _motivo(r: requests.Response) -> str:
    try:
        errore = r.json()["error"]
        return " ".join([errore.get("message", ""), str(errore.get("errors", ""))])
    except ValueError, KeyError, TypeError, AttributeError:
        return ""


def _spiega(r: requests.Response) -> str:
    motivo = _motivo(r)
    if "has not been used" in motivo or "is disabled" in motivo:
        quale = "Groups Settings API" if "Groups Settings" in motivo else "Admin SDK API"
        return f"Nel progetto di Google Cloud va attivata «{quale}»."
    if r.status_code in (401, 403):
        return (
            "Google non permette all'app di gestire i gruppi: controlla il ruolo «Groups Admin» "
            "dell'account di servizio e il dominio."
        )
    if r.status_code == 404:
        return "Il gruppo su Google non c'è più: collegalo di nuovo."
    return "Google non ha accettato la richiesta: riprova più tardi."
