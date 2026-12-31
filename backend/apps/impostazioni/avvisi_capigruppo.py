"""Whoever changes where the families pay or where the emails go out from, every capogruppo is
told, by email and with a notification: also the one who made the change. The change holds at
once, nobody has to approve it. Never a whole IBAN, never a password or a key."""

import logging

from django.conf import settings
from django.core.mail import mailers
from django.utils import timezone

from .email import invia_comunque, messaggio
from .posta import INTESTAZIONE_TIPO, connessione, mittente_di

logger = logging.getLogger(__name__)

TIPO = "impostazioni_cambiate"
# The server of before may be the one that no longer answers: who is changing it must not wait.
ATTESA_SECONDI = 5

CAMPI_POSTA = {
    "modo_invio": "come partono le email",
    "smtp_host": "server",
    "smtp_porta": "porta",
    "smtp_sicurezza": "sicurezza",
    "smtp_utente": "utente",
    "smtp_password": "password",
    "mittente": "mittente",
    "gmail_client_id": "ID del client Google",
    "gmail_client_secret": "segreto del client Google",
    "gmail_refresh_token": "collegamento a Gmail",
    "gmail_indirizzo": "casella Gmail",
    "email_di_prova": "modalità di prova",
}
# Told that they changed, never what they are.
SEGRETI = {"smtp_password", "gmail_client_id", "gmail_client_secret", "gmail_refresh_token"}

CAMPI_PAGAMENTO = {
    "bonifico_attivo": "bonifico",
    "iban": "IBAN",
    "intestatario_conto": "intestatario",
    "banca": "banca",
    "bic": "BIC",
    "paypal_attivo": "PayPal",
    "link_pagamento": "link di PayPal",
    "paypal_maggiorazione": "costi di PayPal a carico delle famiglie",
    "paypal_valore": "costi di PayPal a carico delle famiglie",
    "paypal_fasce": "costi di PayPal a carico delle famiglie",
    "paypal_commissione_esatta": "costi di PayPal a carico delle famiglie",
    "paypal_commissione_percentuale": "commissione di PayPal",
    "paypal_commissione_fissa": "commissione di PayPal",
}


def fotografia(oggetto, campi) -> dict:
    return {campo: getattr(oggetto, campo) for campo in campi}


def _detto(campo: str, valore) -> str:
    if isinstance(valore, bool):
        return "sì" if valore else "no"
    if not valore:
        return "nessuno"
    if campo == "iban":
        return f"finisce con {valore[-4:]}"
    return str(valore)


def differenze(prima: dict, oggetto, nomi: dict[str, str]) -> list[str]:
    """What changed, in words; empty when nothing did."""
    righe = []
    for campo, nome in nomi.items():
        ora = getattr(oggetto, campo)
        if (ora or "") == (prima[campo] or ""):
            continue
        if campo in SEGRETI or campo in {"paypal_fasce", "paypal_valore"}:
            riga = f"{nome}: cambiato"
        else:
            riga = f"{nome}: {_detto(campo, ora)} (prima: {_detto(campo, prima[campo])})"
        if riga not in righe:
            righe.append(riga)
    return righe


def _valori(cosa: str, dettagli: list[str], utente) -> dict[str, str]:
    persona = getattr(utente, "persona", None)
    adesso = timezone.localtime()
    return {
        "Chi": f"{persona.nome} {persona.cognome} ({utente.email})" if persona else utente.email,
        "Cosa": cosa,
        "Dettagli": "; ".join(dettagli),
        "Quando": f"{adesso:%d/%m/%Y} alle {adesso:%H:%M}",
        "Link": f"{settings.FRONTEND_URL}/impostazioni",
    }


def _indirizzi() -> list[str]:
    from apps.accounts import gestione
    from apps.accounts.senza_email import e_interno

    return sorted(a for a in gestione.capigruppo() if a and not e_interno(a))


def avvisa(cosa: str, dettagli: list[str], utente) -> None:
    """Once the change is saved."""
    from apps.accounts import gestione
    from apps.notifiche.servizi import notifica

    invia_comunque(TIPO, _valori(cosa, dettagli, utente), _indirizzi())
    try:
        # No names nor amounts on a locked screen.
        notifica(
            "sicurezza",
            gestione.persone_capigruppo(),
            f"È cambiato {cosa}",
            "/impostazioni",
            "Se non te lo aspettavi, controlla nelle Impostazioni.",
        )
    except Exception as errore:  # noqa: BLE001 - the change is made, and the email tells it
        logger.warning("Notifica ai capigruppo non inviata: %s", type(errore).__name__)


def avvisa_dal_canale_di_prima(imp, dettagli: list[str], utente) -> bool:
    """Before the change, through the server in use until now (`imp` as it still is): the new
    one is in the hands of who is changing it. False: it did not answer, and the change goes on."""
    indirizzi = _indirizzi()
    if not indirizzi:
        return True
    try:
        if imp.email_di_prova_attiva():
            canale = mailers["mailpit"]
        else:
            canale = connessione(imp, ATTESA_SECONDI)
        mittente = mittente_di(imp)
        messaggi = []
        for indirizzo in indirizzi:
            email = messaggio(TIPO, _valori("il server di posta", dettagli, utente), indirizzo)
            email.extra_headers.pop(INTESTAZIONE_TIPO, None)
            email.from_email = mittente or email.from_email
            messaggi.append(email)
        canale.send_messages(messaggi)
    except Exception as errore:  # noqa: BLE001 - whatever the old server answers
        logger.warning("Avviso dal server di posta di prima: %s", type(errore).__name__)
        return False
    return True
