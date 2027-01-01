"""Settings of the installation (DEC-245…DEC-248, DEC-266)."""

import re
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import FileResponse
from django.utils import timezone
from ninja import File, Router, Schema, Status, UploadedFile
from ninja.errors import HttpError

from apps.core.anno import AnnoAssociativo
from apps.organizzazione.models import Gruppo
from apps.permessi import policy

from . import avvisi_capigruppo, blocchi, gmail, messaggi, segreti
from .catalogo_email import GRUPPO_DI
from .models import (
    MESSAGGIO_MANUTENZIONE,
    Impostazioni,
    ModelloEmail,
    ModoInvio,
    SicurezzaSmtp,
)
from .versione import VERSIONE_MINIMA, inferiore, versione_app, versione_server

router = Router(tags=["impostazioni"])


class SitoOut(Schema):
    """What every page needs to write its title and footer, also before the login."""

    nome_sito: str
    sigla_sito: str
    gruppo: str
    sigla_gruppo: str
    anno: str
    titolo_completo: str
    titolo_breve: str
    riga_piede: str
    # Emails go to Mailpit: every page says so, the login page too (DEC-249).
    email_di_prova: bool
    # When the privacy policy changed: the cookie banner shows again (DEC-266).
    privacy_aggiornata_il: str = ""
    # Maintenance (DEC-268): the PWA shows the message, the login page too.
    manutenzione: bool = False
    messaggio_manutenzione: str = ""
    # The app asking is older than the minimum version (DEC-611). Only yes or no: the version
    # is not told to who has no account.
    da_aggiornare: bool = False
    # Days before a closed banner suggesting to install the app shows again (DEC-283).
    banner_installazione_giorni: int = 14
    # The version on this server: [Release server], the Aggiorna button (DEC-380).
    versione: str = ""
    # The Informazioni page: where to report, by email and by link (DEC-387).
    email_gruppo: str = ""
    link_segnalazioni: str = ""


def _sito() -> dict:
    imp = Impostazioni.carica()
    return {
        "email_gruppo": getattr(Gruppo.objects.first(), "email", ""),
        "link_segnalazioni": imp.link_segnalazioni,
        "nome_sito": imp.nome_sito,
        "sigla_sito": imp.sigla_sito,
        "gruppo": imp.nome_del_gruppo(),
        "sigla_gruppo": imp.sigla_gruppo,
        "anno": AnnoAssociativo.corrente().etichetta,
        "titolo_completo": imp.titolo_completo,
        "titolo_breve": imp.titolo_breve,
        "riga_piede": imp.riga_piede,
        "email_di_prova": imp.email_di_prova_attiva(),
        "privacy_aggiornata_il": (
            imp.privacy_aggiornata_il.isoformat() if imp.privacy_aggiornata_il else ""
        ),
        "manutenzione": imp.manutenzione,
        "messaggio_manutenzione": imp.avviso_manutenzione() if imp.manutenzione else "",
        "banner_installazione_giorni": settings.QDC_BANNER_INSTALLAZIONE_GIORNI,
    }


# For the apps that do not say their version (DEC-611).
MESSAGGIO_APP_VECCHIA = (
    "È uscita una versione nuova dell'app. Premi «Aggiorna» in fondo a questa pagina. "
    "Se non vedi il pulsante, chiudi del tutto l'app e riaprila."
)


@router.get("/sito", response=SitoOut, auth=None)
def sito(request):
    # Which release runs is for who has an account.
    risposta = {**_sito(), "versione": versione_server() if request.user.is_authenticated else ""}
    versione = versione_app(request)
    risposta["da_aggiornare"] = inferiore(versione, VERSIONE_MINIMA)
    # The apps installed before they said their version know only the maintenance page, with
    # its «Aggiorna» button: that is how they are told to update (DEC-611). Only here: no
    # other endpoint refuses them, so the writes waiting offline can still leave. The real
    # maintenance keeps its own message.
    if not versione and not risposta["manutenzione"]:
        risposta["manutenzione"] = True
        risposta["messaggio_manutenzione"] = MESSAGGIO_APP_VECCHIA
    return risposta


class MessaggioOut(Schema):
    codice: str
    titolo: str
    testo: str
    link: str
    testo_link: str


def _altrui(request) -> bool:
    """Acting as someone else, or only looking: their messages are theirs."""
    return request.impersonatore is not None or request.visione is not None


@router.get("/io/messaggi", response=list[MessaggioOut])
def miei_messaggi(request):
    """The important messages still to read (DEC-610)."""
    if _altrui(request):
        return []
    return messaggi.da_leggere(request.auth)


@router.post("/io/messaggi/{codice}/letto", response={204: None})
def messaggio_letto(request, codice: str):
    """«Ho capito»: for the person, on all their devices (DEC-610)."""
    if not messaggi.segna_letto(request.auth, codice):
        raise HttpError(404, "Messaggio non trovato.")
    return Status(204, None)


class ImpostazioniSitoIO(Schema):
    nome_sito: str
    sigla_sito: str = ""
    nome_gruppo: str = ""
    sigla_gruppo: str = ""
    titolo_completo: str
    titolo_breve: str
    riga_piede: str = ""
    link_segnalazioni: str = ""


class FunzioneOut(Schema):
    chiave: str
    nome: str
    descrizione: str
    attiva: bool


class ImpostazioniOut(ImpostazioniSitoIO):
    # The group's name when `nome_gruppo` is empty.
    gruppo_predefinito: str
    puo_modificare: bool
    puo_modificare_intestazione: bool
    puo_modificare_pagamenti: bool
    puo_collegare_paypal: bool = False
    # Email test mode (DEC-249): on, possible on this server, who may switch it.
    email_di_prova: bool
    email_di_prova_consentita: bool
    puo_email_di_prova: bool
    # Maintenance (DEC-268) and login locks (DEC-269): the technical administrator.
    manutenzione: bool
    messaggio_manutenzione: str
    messaggio_manutenzione_predefinito: str
    puo_manutenzione: bool
    puo_sbloccare_accessi: bool
    # Who receives the emails (DEC-276), and how many a group switched off did not get.
    email_capi: bool = False
    email_genitori: bool = False
    email_ragazzi: bool = False
    email_scartate: dict[str, int] = {}
    puo_destinatari_email: bool = False
    # The SMTP server (DEC-277): for the technical administrator only, never the password.
    puo_smtp: bool = False
    smtp_disponibile: bool = False
    smtp_host: str = ""
    smtp_porta: int = 587
    smtp_sicurezza: str = "STARTTLS"
    smtp_utente: str = ""
    smtp_password_salvata: bool = False
    mittente: str = ""
    # Used when the settings name no SMTP server.
    mittente_predefinito: str = ""
    # Gmail linked with a Google login (DEC-278); never the secret nor the token.
    modo_invio: str = "SMTP"
    gmail_client_id: str = ""
    gmail_secret_salvato: bool = False
    gmail_indirizzo: str = ""
    gmail_redirect_uri: str = ""
    # Only in the answer to a change of the mail server: whether the notice to the capigruppo
    # went out through the server of before too.
    avviso_dal_server_di_prima: bool | None = None
    # Emails a few at a time (DEC-311): the three values and the queue now.
    coda_attiva: bool = False
    coda_blocco: int = 20
    coda_pausa_minuti: int = 2
    coda_massimo_giorno: int = 400
    coda_in_attesa: int = 0
    coda_inviate_oggi: int = 0
    coda_abbandonate: int = 0
    # The texts of the medical form (DEC-289): the group's, and the base ones.
    scheda_dichiarazione: str = ""
    scheda_consenso: str = ""
    scheda_dichiarazione_base: str = ""
    scheda_consenso_base: str = ""
    puo_modificare_scheda: bool = False
    # The waiting list flyer (DEC-304): the group's text and the base one.
    volantino_attesa: str = ""
    volantino_attesa_base: str = ""
    puo_modificare_volantino: bool = False
    # «La mia tribù» (DEC-416): the description and the base one, only for who may change them.
    descrizione_tribu: str = ""
    descrizione_tribu_base: str = ""
    # What the ragazzi read next to a totem (DEC-454): NIENTE, NOME, NOME_COGNOME.
    nome_in_tribu: str = ""
    puo_modificare_tribu: bool = False
    # «A chi rivolgersi» (DEC-457): the group's text, the base one, the policy in Download.
    testo_tutela: str = ""
    testo_tutela_base: str = ""
    documento_tutela: int | None = None
    puo_modificare_tutela: bool = False
    # The birthday wishes (DEC-435): the group's text and the base one.
    testo_auguri: str = ""
    testo_auguri_base: str = ""
    puo_modificare_auguri: bool = False
    # The ages of the branches for the table of the next years (DEC-532).
    eta_massime: dict[str, int] = {}
    puo_modificare_eta_branche: bool = False
    # The images of the badges of the Progressione (DEC-557).
    puo_aggiornare_immagini: bool = False
    # The features the group may switch off (DEC-421): for who may switch them.
    funzioni: list[FunzioneOut] = []


CAMPI_SITO = list(ImpostazioniSitoIO.model_fields)


def _impostazioni(request) -> dict:
    imp = Impostazioni.carica()
    predefinito = Impostazioni(nome_gruppo="").nome_del_gruppo()
    return {
        **{c: getattr(imp, c) for c in CAMPI_SITO},
        "gruppo_predefinito": predefinito,
        "puo_modificare": policy.puo_modificare_impostazioni(request.auth),
        "puo_modificare_intestazione": policy.e_capogruppo(request.auth),
        "puo_modificare_pagamenti": policy.puo_gestire_quote(request.auth),
        "puo_collegare_paypal": policy.puo_collegare_paypal(request.auth),
        "email_di_prova": imp.email_di_prova_attiva(),
        "email_di_prova_consentita": settings.QDC_MAILPIT_CONSENTITO,
        "puo_email_di_prova": policy.puo_gestire_email_di_prova(request.auth),
        "manutenzione": imp.manutenzione,
        "messaggio_manutenzione": imp.messaggio_manutenzione,
        "messaggio_manutenzione_predefinito": MESSAGGIO_MANUTENZIONE,
        "puo_manutenzione": policy.puo_gestire_manutenzione(request.auth),
        "puo_sbloccare_accessi": policy.puo_sbloccare_accessi(request.auth),
        "email_capi": imp.email_capi,
        "email_genitori": imp.email_genitori,
        "email_ragazzi": imp.email_ragazzi,
        "email_scartate": imp.email_scartate,
        "puo_destinatari_email": policy.puo_scegliere_destinatari_email(request.auth),
        **_smtp(request, imp),
        **_testi_scheda(request, imp),
        **_volantino(request, imp),
        **_tribu(request, imp),
        **_tutela(request, imp),
        **_auguri(request, imp),
        **_eta_branche(request, imp),
        "puo_aggiornare_immagini": policy.puo_aggiornare_immagini_progressione(request.auth),
        "funzioni": _funzioni(request),
    }


def _funzioni(request) -> list[dict]:
    from . import funzioni

    if not policy.puo_attivare_funzioni(request.auth):
        return []
    accese = funzioni.attive()
    return [
        {"chiave": f.chiave, "nome": f.nome, "descrizione": f.descrizione, "attiva": c in accese}
        for c, f in funzioni.FUNZIONI.items()
    ]


class FunzioneIn(Schema):
    attiva: bool


@router.put("/impostazioni/funzioni/{chiave}", response=ImpostazioniOut)
def attiva_funzione(request, chiave: str, dati: FunzioneIn):
    """Switch a feature on or off (DEC-421): its data stay, hidden, while it is off."""
    from . import funzioni

    if not policy.puo_attivare_funzioni(request.auth):
        raise HttpError(403, "Le funzioni le accendono e le spengono i capigruppo.")
    if chiave not in funzioni.FUNZIONI:
        raise HttpError(404, "Funzione non trovata.")
    funzioni.imposta(chiave, dati.attiva)
    return _impostazioni(request)


def _testi_scheda(request, imp: Impostazioni) -> dict:
    from apps.sanitaria.testi import CONSENSO, DICHIARAZIONE

    return {
        "scheda_dichiarazione": imp.scheda_dichiarazione or DICHIARAZIONE,
        "scheda_consenso": imp.scheda_consenso or CONSENSO,
        "scheda_dichiarazione_base": DICHIARAZIONE,
        "scheda_consenso_base": CONSENSO,
        "puo_modificare_scheda": policy.e_capogruppo(request.auth),
    }


class TestiSchedaIn(Schema):
    # Empty: back to the base text.
    dichiarazione: str = ""
    consenso: str = ""


@router.put("/impostazioni/scheda-sanitaria", response=ImpostazioniOut)
def salva_testi_scheda(request, dati: TestiSchedaIn):
    """The declaration and consent printed on the medical form (DEC-289): capigruppo."""
    from apps.sanitaria.testi import CONSENSO, DICHIARAZIONE

    if not policy.e_capogruppo(request.auth):
        raise HttpError(403, "I testi della scheda sanitaria li cambiano i capigruppo.")
    imp = Impostazioni.carica()
    dichiarazione = " ".join(dati.dichiarazione.split())
    consenso = " ".join(dati.consenso.split())
    if len(dichiarazione) > 2000 or len(consenso) > 2000:
        raise HttpError(400, "I testi vanno scritti in breve: al massimo 2000 caratteri ciascuno.")
    # The base text saved as it is stays "the base": it follows future versions.
    imp.scheda_dichiarazione = "" if dichiarazione == DICHIARAZIONE else dichiarazione
    imp.scheda_consenso = "" if consenso == CONSENSO else consenso
    imp.save(update_fields=["scheda_dichiarazione", "scheda_consenso"])
    return _impostazioni(request)


def _volantino(request, imp: Impostazioni) -> dict:
    from apps.attesa import volantino

    return {
        "volantino_attesa": volantino.testo(imp),
        "volantino_attesa_base": volantino.TESTO_BASE,
        "puo_modificare_volantino": policy.puo_modificare_volantino_attesa(request.auth),
    }


class VolantinoIn(Schema):
    # Empty: back to the base text.
    testo: str = ""


@router.put("/impostazioni/volantino-attesa", response=ImpostazioniOut)
def salva_volantino(request, dati: VolantinoIn):
    """The text of the waiting list flyer (DEC-304): capigruppo."""
    from apps.attesa import volantino

    from . import segnaposto as sp

    if not policy.puo_modificare_volantino_attesa(request.auth):
        raise HttpError(403, "Il testo del volantino lo cambiano i capigruppo.")
    testo = "\n\n".join(
        " ".join(c.split()) for c in dati.testo.replace("\r\n", "\n").split("\n\n") if c.strip()
    )
    if len(testo) > volantino.LUNGHEZZA_MASSIMA:
        raise HttpError(400, "Il testo va scritto in breve: al massimo 1000 caratteri.")
    ignoti = sp.sconosciuti(testo, volantino.SEGNAPOSTO)
    if ignoti:
        elenco = ", ".join(f"[{n}]" for n in ignoti)
        raise HttpError(
            400, f"Segnaposto sconosciuto: {elenco}. Puoi usare [Gruppo] e [Sigla gruppo]."
        )
    imp = Impostazioni.carica()
    # The base text saved as it is stays "the base": it follows future versions.
    imp.volantino_attesa = "" if testo == volantino.TESTO_BASE else testo
    imp.save(update_fields=["volantino_attesa"])
    return _impostazioni(request)


def _tribu(request, imp: Impostazioni) -> dict:
    from apps.tribu import testi

    if not policy.puo_modificare_tribu(request.auth):
        return {}
    return {
        "descrizione_tribu": testi.descrizione(imp),
        "descrizione_tribu_base": testi.DESCRIZIONE_BASE,
        "nome_in_tribu": imp.nome_in_tribu,
        "puo_modificare_tribu": True,
    }


class TribuIn(Schema):
    # Empty: back to the base text.
    descrizione: str = ""
    # None: unchanged (a page of before that does not send it).
    nome_in_tribu: str | None = None


@router.put("/impostazioni/tribu", response=ImpostazioniOut)
def salva_tribu(request, dati: TribuIn):
    """The description of «La mia tribù» (DEC-416): capigruppo. The totem ceremony is an entry
    of the book of ceremonies (DEC-437)."""
    from apps.tribu import testi

    if not policy.puo_modificare_tribu(request.auth):
        raise HttpError(403, "La descrizione della tribù la cambiano i capigruppo.")
    descrizione = testi.in_paragrafi(dati.descrizione)
    if len(descrizione) > testi.LUNGHEZZA_DESCRIZIONE:
        raise HttpError(400, "La descrizione va scritta in breve: al massimo 2000 caratteri.")
    if dati.nome_in_tribu is not None and dati.nome_in_tribu not in testi.NOMI_IN_TRIBU:
        raise HttpError(400, "Scegli niente, solo il nome oppure nome e cognome.")
    imp = Impostazioni.carica()
    # The base text saved as it is stays "the base": it follows future versions.
    imp.descrizione_tribu = "" if descrizione == testi.DESCRIZIONE_BASE else descrizione
    if dati.nome_in_tribu is not None:
        imp.nome_in_tribu = dati.nome_in_tribu
    imp.save(update_fields=["descrizione_tribu", "nome_in_tribu"])
    return _impostazioni(request)


def _tutela(request, imp: Impostazioni) -> dict:
    from apps.organizzazione import tutela

    if not policy.puo_modificare_tutela(request.auth):
        return {}
    return {
        "testo_tutela": tutela.testo(imp),
        "testo_tutela_base": tutela.TESTO_BASE,
        "documento_tutela": imp.documento_tutela_id,
        "puo_modificare_tutela": True,
    }


class TutelaIn(Schema):
    # Empty: back to the base text.
    testo: str = ""
    # The policy among the documents in Download; None: no link.
    documento: int | None = None


@router.put("/impostazioni/tutela", response=ImpostazioniOut)
def salva_tutela(request, dati: TutelaIn):
    """«A chi rivolgersi» (DEC-457): the capigruppo."""
    from apps.documenti.models import Documento
    from apps.organizzazione import tutela

    if not policy.puo_modificare_tutela(request.auth):
        raise HttpError(403, "La pagina «A chi rivolgersi» la cambiano i capigruppo.")
    testo = dati.testo.strip()
    if len(testo) > tutela.MASSIMO_TESTO:
        raise HttpError(400, "Il testo va scritto in breve: al massimo 2000 caratteri.")
    if dati.documento is not None and not Documento.objects.filter(pk=dati.documento).exists():
        raise HttpError(400, "Il documento scelto non c'è più in Download.")
    imp = Impostazioni.carica()
    imp.testo_tutela = "" if testo == tutela.TESTO_BASE else testo
    imp.documento_tutela_id = dati.documento
    imp.save(update_fields=["testo_tutela", "documento_tutela"])
    return _impostazioni(request)


def _auguri(request, imp: Impostazioni) -> dict:
    from apps.anagrafica import compleanni

    if not policy.puo_modificare_auguri(request.auth):
        return {}
    return {
        "testo_auguri": compleanni.auguri_del_gruppo(imp),
        "testo_auguri_base": compleanni.AUGURI_BASE,
        "puo_modificare_auguri": True,
    }


class AuguriIn(Schema):
    # Empty: back to the base text.
    testo: str = ""


@router.put("/impostazioni/auguri", response=ImpostazioniOut)
def salva_auguri(request, dati: AuguriIn):
    """The birthday wishes sent to whoever has the birthday (DEC-435)."""
    from apps.anagrafica import compleanni

    from . import segnaposto as sp

    if not policy.puo_modificare_auguri(request.auth):
        raise HttpError(
            403, "Il testo degli auguri lo cambiano i capigruppo e l'amministratore tecnico."
        )
    testo = " ".join(dati.testo.split()) or compleanni.AUGURI_BASE
    if len(testo) > compleanni.LUNGHEZZA_AUGURI:
        raise HttpError(400, "Il testo va scritto in breve: al massimo 200 caratteri.")
    ignoti = sp.sconosciuti(testo, (compleanni.NOME,))
    if ignoti:
        elenco = ", ".join(f"[{n}]" for n in ignoti)
        raise HttpError(400, f"Segnaposto sconosciuto: {elenco}. Puoi usare solo [Nome].")
    if not any(n.casefold() == compleanni.NOME.casefold() for n in sp.usati(testo)):
        raise HttpError(400, "Nel testo serve [Nome], il nome di battesimo di chi compie gli anni.")
    imp = Impostazioni.carica()
    # The base text saved as it is stays "the base": it follows future versions.
    imp.testo_auguri = "" if testo == compleanni.AUGURI_BASE else testo
    imp.save(update_fields=["testo_auguri"])
    return _impostazioni(request)


def _eta_branche(request, imp: Impostazioni) -> dict:
    from apps.anagrafica.eta_future import eta_massime

    if not policy.puo_modificare_eta_branche(request.auth):
        return {}
    return {"eta_massime": eta_massime(imp), "puo_modificare_eta_branche": True}


class EtaBrancheIn(Schema):
    lc: int
    eg: int
    rs: int


@router.put("/impostazioni/eta-branche", response=ImpostazioniOut)
def salva_eta_branche(request, dati: EtaBrancheIn):
    """The ages up to which one is in each branch, for the table of the next years (DEC-532):
    the capigruppo and the technical administrator."""
    if not policy.puo_modificare_eta_branche(request.auth):
        raise HttpError(403, "Le età delle branche le cambiano i capigruppo.")
    if not (5 <= dati.lc < dati.eg < dati.rs <= 30):
        raise HttpError(
            400, "Le età devono crescere da una branca all'altra (L/C, E/G, R/S, tra 5 e 30 anni)."
        )
    imp = Impostazioni.carica()
    imp.eta_massima_lc, imp.eta_massima_eg, imp.eta_massima_rs = dati.lc, dati.eg, dati.rs
    imp.save(update_fields=["eta_massima_lc", "eta_massima_eg", "eta_massima_rs"])
    return _impostazioni(request)


def _smtp(request, imp: Impostazioni) -> dict:
    if not policy.puo_configurare_smtp(request.auth):
        return {}
    return {
        "puo_smtp": True,
        "smtp_disponibile": segreti.disponibile(),
        "smtp_host": imp.smtp_host,
        "smtp_porta": imp.smtp_porta,
        "smtp_sicurezza": imp.smtp_sicurezza,
        "smtp_utente": imp.smtp_utente,
        "smtp_password_salvata": bool(imp.smtp_password),
        "mittente": imp.mittente,
        "mittente_predefinito": settings.DEFAULT_FROM_EMAIL,
        "modo_invio": imp.modo_invio,
        "gmail_client_id": imp.gmail_client_id,
        "gmail_secret_salvato": bool(imp.gmail_client_secret),
        "gmail_indirizzo": imp.gmail_indirizzo if imp.gmail_refresh_token else "",
        "gmail_redirect_uri": gmail.indirizzo_di_ritorno(),
        **_coda(imp),
    }


def _coda(imp: Impostazioni) -> dict:
    from . import coda

    stato = coda.stato()
    return {
        "coda_attiva": settings.QDC_EMAIL_IN_CODA,
        "coda_blocco": imp.coda_blocco,
        "coda_pausa_minuti": imp.coda_pausa_minuti,
        "coda_massimo_giorno": imp.coda_massimo_giorno,
        "coda_in_attesa": stato["in_attesa"],
        "coda_inviate_oggi": stato["inviate_oggi"],
        "coda_abbandonate": stato["abbandonate"],
    }


@router.get("/impostazioni", response=ImpostazioniOut)
def impostazioni(request):
    if not policy.vede_impostazioni(request.auth):
        raise HttpError(403, "Le impostazioni le cambiano i capigruppo.")
    return _impostazioni(request)


@router.put("/impostazioni/sito", response=ImpostazioniOut)
def salva_sito(request, dati: ImpostazioniSitoIO):
    if not policy.puo_modificare_impostazioni(request.auth):
        raise HttpError(403, "Le impostazioni le cambiano i capigruppo.")
    imp = Impostazioni.carica()
    for campo in CAMPI_SITO:
        setattr(imp, campo, " ".join(getattr(dati, campo).split()))
    try:
        imp.full_clean()
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    imp.save()
    return _impostazioni(request)


class EmailDiProvaIn(Schema):
    attiva: bool


@router.put("/impostazioni/email-di-prova", response=ImpostazioniOut)
def email_di_prova(request, dati: EmailDiProvaIn):
    if not policy.puo_gestire_email_di_prova(request.auth):
        raise HttpError(403, "La modalità di prova delle email la usa l'amministratore tecnico.")
    if dati.attiva and not settings.QDC_MAILPIT_CONSENTITO:
        raise HttpError(
            400,
            "Su questo server la modalità di prova delle email non è permessa: la attiva "
            "chi lo installa.",
        )
    imp = Impostazioni.carica()
    imp.email_di_prova = dati.attiva
    avvisato = _cambia_posta(
        request, imp, lambda: imp.save(update_fields=["email_di_prova", "aggiornato_il"])
    )
    return {**_impostazioni(request), "avviso_dal_server_di_prima": avvisato}


def _cambia_posta(request, imp: Impostazioni, salva) -> bool | None:
    """`salva` keeps `imp`, changed and not saved yet, between two notices to the capigruppo:
    one from the server in use until now, one from the new. Whether the first went; None when
    nothing changed."""
    ora = Impostazioni.objects.get(pk=imp.pk)
    prima = avvisi_capigruppo.fotografia(ora, avvisi_capigruppo.CAMPI_POSTA)
    cambiate = avvisi_capigruppo.differenze(prima, imp, avvisi_capigruppo.CAMPI_POSTA)
    if not cambiate:
        salva()
        return None
    avvisato = avvisi_capigruppo.avvisa_dal_canale_di_prima(ora, cambiate, request.auth)
    salva()
    if not avvisato:
        cambiate.append("il server di prima non ha risposto: da lì questo avviso non è partito")
    avvisi_capigruppo.avvisa("il server di posta", cambiate, request.auth)
    return avvisato


class DestinatariEmailIn(Schema):
    capi: bool
    genitori: bool
    ragazzi: bool


@router.put("/impostazioni/destinatari-email", response=ImpostazioniOut)
def destinatari_email(request, dati: DestinatariEmailIn):
    """DEC-276: to a group switched off the emails are dropped, only counted."""
    if not policy.puo_scegliere_destinatari_email(request.auth):
        raise HttpError(403, "Chi riceve le email lo scelgono i capigruppo.")
    imp = Impostazioni.carica()
    imp.email_capi, imp.email_genitori, imp.email_ragazzi = dati.capi, dati.genitori, dati.ragazzi
    imp.save(update_fields=["email_capi", "email_genitori", "email_ragazzi", "aggiornato_il"])
    return _impostazioni(request)


class SmtpIn(Schema):
    host: str = ""
    porta: int = 587
    sicurezza: str = SicurezzaSmtp.STARTTLS
    utente: str = ""
    # Empty: the saved one stays.
    password: str = ""
    mittente: str = ""
    modo: str = ModoInvio.SMTP
    gmail_client_id: str = ""
    # Empty: the saved one stays.
    gmail_client_secret: str = ""


def _controlla_smtp(dati: SmtpIn) -> None:
    from email.utils import parseaddr

    from django.core.validators import validate_email

    if dati.host and (" " in dati.host.strip() or "/" in dati.host):
        raise HttpError(400, "Scrivi solo il nome del server, per esempio smtp.gmail.com.")
    if not 1 <= dati.porta <= 65535:
        raise HttpError(400, "La porta è un numero tra 1 e 65535.")
    if dati.modo not in ModoInvio.values:
        raise HttpError(400, "Scegli come partono le email.")
    if dati.sicurezza not in SicurezzaSmtp.values:
        raise HttpError(400, "Scegli la sicurezza della connessione.")
    if dati.mittente.strip():
        try:
            validate_email(parseaddr(dati.mittente)[1])
        except ValidationError as errore:
            raise HttpError(
                400, "Il mittente va scritto come «Nome <indirizzo@dominio.it>»."
            ) from errore


@router.put("/impostazioni/smtp", response=ImpostazioniOut)
def salva_smtp(request, dati: SmtpIn):
    """DEC-277: no server = the one in the server's configuration; the password is
    encrypted and never sent back."""
    if not policy.puo_configurare_smtp(request.auth):
        raise HttpError(403, "Il server di posta lo imposta l'amministratore tecnico.")
    _controlla_smtp(dati)
    imp = Impostazioni.carica()
    if dati.host.strip().casefold() != imp.smtp_host.casefold():
        imp.smtp_password = ""  # another server: never the old one's password
    imp.smtp_host = dati.host.strip()
    imp.smtp_porta = dati.porta
    imp.smtp_sicurezza = dati.sicurezza
    imp.smtp_utente = dati.utente.strip()
    imp.mittente = " ".join(dati.mittente.split())
    if not imp.smtp_host:
        imp.smtp_password = ""
    elif dati.password:
        imp.smtp_password = _cifra(dati.password)
    imp.modo_invio = dati.modo
    da_scollegare = None
    client_id = dati.gmail_client_id.strip()
    if client_id != imp.gmail_client_id:
        # The link belongs to the client: another client, link again (DEC-278).
        da_scollegare = Impostazioni.objects.get(pk=imp.pk)
        imp.gmail_refresh_token, imp.gmail_indirizzo = "", ""
        if not dati.gmail_client_secret:
            imp.gmail_client_secret = ""
        imp.gmail_client_id = client_id
    if dati.gmail_client_secret:
        imp.gmail_client_secret = _cifra(dati.gmail_client_secret.strip())

    def salva():
        # Only now: the notice to the capigruppo may have needed the old link.
        if da_scollegare is not None:
            gmail.revoca(da_scollegare)
        imp.save()

    avvisato = _cambia_posta(request, imp, salva)
    return {**_impostazioni(request), "avviso_dal_server_di_prima": avvisato}


def _cifra(testo: str) -> str:
    if not segreti.disponibile():
        raise HttpError(
            400,
            "Manca la chiave per conservare password e segreti: la imposta chi ha installato "
            "l'app (QDC_CHIAVE_SEGRETI).",
        )
    return segreti.cifra(testo)


CHIAVE_STATO_GMAIL = "qdc_gmail_stato"


class CollegaGmailOut(Schema):
    url: str


@router.post("/impostazioni/gmail/collega", response=CollegaGmailOut)
def collega_gmail(request):
    """Where to send the browser: Google's login, asking only to send mail (DEC-278)."""
    import secrets

    if not policy.puo_configurare_smtp(request.auth):
        raise HttpError(403, "Il server di posta lo imposta l'amministratore tecnico.")
    imp = Impostazioni.carica()
    if not imp.gmail_client_id or not imp.gmail_client_secret:
        raise HttpError(400, "Prima salva ID e segreto del client OAuth.")
    stato = secrets.token_urlsafe(24)
    request.session[CHIAVE_STATO_GMAIL] = stato
    return {"url": gmail.url_autorizzazione(imp, stato)}


@router.get("/impostazioni/gmail/ritorno")
def ritorno_gmail(request, state: str = "", code: str = "", error: str = ""):
    """Google sends the browser back here; then back to the settings page."""
    from urllib.parse import urlencode

    from django.http import HttpResponseRedirect

    def torna(**esito) -> HttpResponseRedirect:
        return HttpResponseRedirect(f"{settings.FRONTEND_URL}/impostazioni?{urlencode(esito)}")

    if not policy.puo_configurare_smtp(request.auth):
        raise HttpError(403, "Il server di posta lo imposta l'amministratore tecnico.")
    atteso = request.session.pop(CHIAVE_STATO_GMAIL, None)
    if not atteso or state != atteso:
        return torna(gmail="errore", motivo="Il collegamento è scaduto: riprova.")
    if error or not code:
        return torna(gmail="errore", motivo="Su Google il permesso non è stato dato.")
    imp = Impostazioni.carica()
    try:
        token, indirizzo = gmail.scambia_codice(imp, code)
    except gmail.ErroreGmail as errore:
        return torna(gmail="errore", motivo=str(errore))
    imp.gmail_refresh_token = _cifra(token)
    imp.gmail_indirizzo = indirizzo
    imp.modo_invio = ModoInvio.GMAIL
    if _cambia_posta(request, imp, imp.save) is False:
        return torna(gmail="collegato", avviso="no")
    return torna(gmail="collegato")


@router.post("/impostazioni/gmail/scollega", response=ImpostazioniOut)
def scollega_gmail(request):
    if not policy.puo_configurare_smtp(request.auth):
        raise HttpError(403, "Il server di posta lo imposta l'amministratore tecnico.")
    imp = Impostazioni.carica()
    collegata = Impostazioni.objects.get(pk=imp.pk)
    imp.gmail_refresh_token, imp.gmail_indirizzo = "", ""
    imp.modo_invio = ModoInvio.SMTP

    def salva():
        gmail.revoca(collegata)
        imp.save()

    avvisato = _cambia_posta(request, imp, salva)
    return {**_impostazioni(request), "avviso_dal_server_di_prima": avvisato}


class ProvaSmtpOut(Schema):
    inviata_a: str


@router.post("/impostazioni/smtp/prova", response=ProvaSmtpOut)
def prova_smtp(request):
    """An email to the technical administrator themself, straight through the server
    in use: what goes wrong comes back in plain words (DEC-277)."""
    import smtplib

    from django.core.mail import EmailMessage

    from .posta import connessione

    if not policy.puo_configurare_smtp(request.auth):
        raise HttpError(403, "Il server di posta lo imposta l'amministratore tecnico.")
    imp = Impostazioni.carica()
    indirizzo = request.auth.email
    from .posta import mittente_di

    email = EmailMessage(
        subject="Prova del server di posta",
        body=(
            f"Ciao,\n\nquesta è l'email di prova di {imp.nome_sito}: se la leggi, il server "
            "di posta funziona.\n"
        ),
        from_email=mittente_di(imp) or None,
        to=[indirizzo],
    )
    try:
        connessione(imp).send_messages([email])
    except gmail.ErroreGmail as errore:
        raise HttpError(400, str(errore)) from errore
    except smtplib.SMTPAuthenticationError as errore:
        raise HttpError(
            400,
            "Il server ha rifiutato utente o password. Con Gmail serve una password per le "
            "app; con Microsoft 365 l'accesso con password può essere disattivato.",
        ) from errore
    except smtplib.SMTPSenderRefused as errore:
        raise HttpError(400, "Il server non accetta questo mittente: controllalo.") from errore
    except (smtplib.SMTPException, OSError) as errore:
        raise HttpError(
            400,
            "Non riesco a mandare l'email: controlla server, porta e sicurezza della connessione.",
        ) from errore
    return {"inviata_a": indirizzo}


class ManutenzioneIn(Schema):
    attiva: bool
    messaggio: str = ""


@router.put("/impostazioni/manutenzione", response=ImpostazioniOut)
def manutenzione(request, dati: ManutenzioneIn):
    """DEC-268: only the technical administrators get in while it is on."""
    if not policy.puo_gestire_manutenzione(request.auth):
        raise HttpError(403, "La manutenzione la decide l'amministratore tecnico.")
    imp = Impostazioni.carica()
    imp.manutenzione = dati.attiva
    imp.messaggio_manutenzione = dati.messaggio.strip()
    imp.save(update_fields=["manutenzione", "messaggio_manutenzione", "aggiornato_il"])
    return _impostazioni(request)


class BloccoOut(Schema):
    tipo: str
    valore: str
    tentativi: int
    fino_al: str


class SbloccaIn(Schema):
    tipo: str
    valore: str


def _sblocchi(request) -> None:
    if not policy.puo_sbloccare_accessi(request.auth):
        raise HttpError(403, "Gli accessi bloccati li sblocca l'amministratore tecnico.")


@router.get("/impostazioni/blocchi-accesso", response=list[BloccoOut])
def blocchi_accesso(request):
    """DEC-269: who cannot log in now after too many wrong attempts."""
    _sblocchi(request)
    return [
        {**b, "fino_al": timezone.localtime(b["fino_al"]).isoformat()} for b in blocchi.in_corso()
    ]


@router.post("/impostazioni/blocchi-accesso/sblocca", response=list[BloccoOut])
def sblocca_accesso(request, dati: SbloccaIn):
    _sblocchi(request)
    if dati.tipo not in blocchi.TIPI or not dati.valore.strip():
        raise HttpError(400, "Indica l'account o l'indirizzo da sbloccare.")
    blocchi.sblocca(dati.tipo, dati.valore.strip())
    return blocchi_accesso(request)


# --- Email templates (DEC-250) --------------------------------------------------------------


class SegnapostoOut(Schema):
    nome: str
    descrizione: str
    indispensabile: bool


class ModelloEmailBreve(Schema):
    chiave: str
    nome: str
    descrizione: str
    personalizzato: bool
    # A personalised template that lacks something indispensable: the default is used.
    da_correggere: bool
    # The group of the templates page (DEC-423).
    gruppo: str = ""


class ModelloEmailOut(ModelloEmailBreve):
    # The common footer is added to this email (DEC-250).
    con_piede: bool = True
    oggetto: str
    corpo: str
    oggetto_predefinito: str
    corpo_predefinito: str
    segnaposto: list[SegnapostoOut]
    facoltativa: bool


class ModelloEmailIn(Schema):
    oggetto: str
    corpo: str


class AnteprimaOut(Schema):
    oggetto: str
    html: str
    testo: str


def _gestore_modelli(request) -> None:
    if not policy.puo_modificare_impostazioni(request.auth):
        raise HttpError(403, "I modelli delle email li cambiano i capigruppo.")


def _tipo(chiave: str):
    from . import email, funzioni

    # The emails of a feature switched off do not exist (DEC-421).
    if chiave in funzioni.email_nascoste():
        raise HttpError(404, "Email non trovata.")
    try:
        return email.tipo(chiave)
    except KeyError as errore:
        raise HttpError(404, "Email non trovata.") from errore


def _breve(t, salvato) -> dict:
    from . import email

    return {
        "chiave": t.chiave,
        "nome": t.nome,
        "descrizione": t.descrizione,
        "personalizzato": salvato is not None,
        "da_correggere": bool(salvato and email.mancanti(t, salvato.oggetto, salvato.corpo)),
        "gruppo": GRUPPO_DI.get(t.chiave, "Altre"),
    }


def _modello_out(t) -> dict:
    from . import email

    salvato = ModelloEmail.objects.filter(chiave=t.chiave).first()
    return {
        **_breve(t, salvato),
        "oggetto": salvato.oggetto if salvato else t.oggetto,
        "corpo": salvato.corpo if salvato else t.corpo,
        "oggetto_predefinito": t.oggetto,
        "corpo_predefinito": t.corpo,
        "segnaposto": [
            {"nome": s.nome, "descrizione": s.descrizione, "indispensabile": s.indispensabile}
            for s in email.segnaposto_di(t)
        ],
        "facoltativa": t.facoltativa,
        "con_piede": t.chiave not in Impostazioni.carica().email_senza_piede,
    }


@router.get("/impostazioni/email", response=list[ModelloEmailBreve])
def modelli_email(request):
    from . import email, funzioni

    _gestore_modelli(request)
    salvati = {m.chiave: m for m in ModelloEmail.objects.all()}
    nascoste = funzioni.email_nascoste()
    # In the order of the groups (DEC-423), then of the catalog.
    ordine = {c: i for i, c in enumerate(GRUPPO_DI)}
    tipi = sorted(email.tutti(), key=lambda t: ordine.get(t.chiave, len(ordine)))
    return [_breve(t, salvati.get(t.chiave)) for t in tipi if t.chiave not in nascoste]


@router.get("/impostazioni/email/{chiave}", response=ModelloEmailOut)
def modello_email(request, chiave: str):
    _gestore_modelli(request)
    return _modello_out(_tipo(chiave))


@router.put("/impostazioni/email/{chiave}", response=ModelloEmailOut)
def salva_modello_email(request, chiave: str, dati: ModelloEmailIn):
    from . import email
    from .html import pulisci

    _gestore_modelli(request)
    t = _tipo(chiave)
    oggetto = " ".join(dati.oggetto.split())
    corpo = pulisci(dati.corpo)
    errori = email.problemi(t, oggetto, corpo)
    if errori:
        raise HttpError(400, " ".join(errori))
    ModelloEmail.objects.update_or_create(
        chiave=t.chiave,
        defaults={
            "oggetto": oggetto,
            "corpo": corpo,
            "modificato_da": request.auth,
            "avvisato_il": None,
        },
    )
    return _modello_out(t)


@router.delete("/impostazioni/email/{chiave}", response=ModelloEmailOut)
def ripristina_modello_email(request, chiave: str):
    _gestore_modelli(request)
    t = _tipo(chiave)
    ModelloEmail.objects.filter(chiave=t.chiave).delete()
    return _modello_out(t)


@router.post("/impostazioni/email/{chiave}/anteprima", response=AnteprimaOut)
def anteprima_modello_email(request, chiave: str, dati: ModelloEmailIn):
    """The email as it would arrive, with example values; nothing is saved."""
    from . import email

    _gestore_modelli(request)
    t = _tipo(chiave)
    esempi = {s.nome: s.esempio for s in t.segnaposto}
    composta = email.componi_da(t, dati.oggetto, dati.corpo, esempi)
    html, testo = composta.html, composta.testo
    piede_html, piede_testo = email.piede(t.chiave)
    if piede_html:
        html += f"<hr>{piede_html}"
        testo += f"\n-- \n{piede_testo}\n"
    return {"oggetto": composta.oggetto, "html": html, "testo": testo}


class AttivoIn(Schema):
    attivo: bool


@router.put("/impostazioni/email/{chiave}/piede", response=ModelloEmailOut)
def piede_del_modello(request, chiave: str, dati: AttivoIn):
    """Whether this email gets the common footer (DEC-250)."""
    _gestore_modelli(request)
    t = _tipo(chiave)
    imp = Impostazioni.carica()
    senza = [c for c in imp.email_senza_piede if c != t.chiave]
    imp.email_senza_piede = senza if dati.attivo else [*senza, t.chiave]
    imp.save(update_fields=["email_senza_piede", "aggiornato_il"])
    return _modello_out(t)


class PiedeEmail(Schema):
    html: str
    # Empty: derived from the HTML.
    testo: str = ""


class PiedeEmailOut(PiedeEmail):
    segnaposto: list[str]
    anteprima_html: str
    anteprima_testo: str


def _piede_out() -> dict:
    from . import email
    from .html import in_testo

    imp = Impostazioni.carica()
    comuni = email._comuni()
    html = email._riempi_html(imp.piede_email, comuni, set()) if imp.piede_email else ""
    testo = email.piede("")[1] if imp.piede_email else ""
    return {
        "html": imp.piede_email,
        "testo": imp.piede_email_testo,
        "segnaposto": [s.nome for s in email.COMUNI],
        "anteprima_html": html,
        "anteprima_testo": testo or (in_testo(html) if html else ""),
    }


@router.get("/impostazioni/email-piede", response=PiedeEmailOut)
def piede_email(request):
    _gestore_modelli(request)
    return _piede_out()


@router.put("/impostazioni/email-piede", response=PiedeEmailOut)
def salva_piede_email(request, dati: PiedeEmail):
    from . import email
    from . import segnaposto as sp
    from .html import pulisci

    _gestore_modelli(request)
    html = pulisci(dati.html)
    ammessi = tuple(s.nome for s in email.COMUNI)
    ignoti = sp.sconosciuti(re.sub(r"<[^>]*>", " ", html) + " " + dati.testo, ammessi)
    if ignoti:
        raise HttpError(400, "Segnaposto sconosciuto: " + ", ".join(f"[{n}]" for n in ignoti) + ".")
    imp = Impostazioni.carica()
    vuoto = not re.sub(r"<[^>]*>", "", html).strip() and "<img" not in html
    imp.piede_email = "" if vuoto else html
    imp.piede_email_testo = dati.testo.strip()
    imp.save(update_fields=["piede_email", "piede_email_testo", "aggiornato_il"])
    return _piede_out()


# --- Images for the emails and the pages (DEC-250) ------------------------------------------


class ImmagineOut(Schema):
    url: str


@router.post("/impostazioni/immagini", response=ImmagineOut)
def carica_immagine(request, file: File[UploadedFile]):
    """PNG or JPEG, re-encoded without metadata, at most 1200 px wide and 1 MB."""
    import secrets

    from django.core.files.base import ContentFile

    from .immagini import riduci
    from .models import ImmagineEmail

    _gestore_modelli(request)
    try:
        contenuto, tipo, estensione = riduci(file)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    nuova = ImmagineEmail(tipo=tipo, caricata_da=request.auth)
    nuova.file.save(f"{secrets.token_hex(16)}.{estensione}", ContentFile(contenuto), save=True)
    return {"url": f"/api/v1/immagini/{nuova.nome}"}


@router.get("/immagini/{nome}", auth=None)
def immagine(request, nome: str):
    """Logos and the like for the emails and the public pages: public by design."""
    from .models import ImmagineEmail

    trovata = ImmagineEmail.objects.filter(file__endswith=f"/{nome}").first()
    if trovata is None or "/" in nome:
        raise HttpError(404, "Immagine non trovata.")
    risposta = FileResponse(trovata.file.open("rb"), content_type=trovata.tipo)
    # Never changes under the same name; a week, so one taken away does not stay for long.
    risposta["Cache-Control"] = "public, max-age=604800"
    return risposta


# --- Privacy policy and terms (DEC-266) -----------------------------------------------------


class PaginaOut(Schema):
    titolo: str
    html: str
    aggiornata_il: date | None


def _pagina(chiave: str):
    from .pagine import PAGINE

    pagina = PAGINE.get(chiave)
    if pagina is None:
        raise HttpError(404, "Pagina non trovata.")
    return pagina


@router.get("/pagine/{chiave}", response=PaginaOut, auth=None)
def pagina_pubblica(request, chiave: str):
    from .pagine import riempi, valori

    pagina = _pagina(chiave)
    imp = Impostazioni.carica()
    testo = getattr(imp, pagina.campo) or pagina.base
    return {
        "titolo": pagina.titolo,
        "html": riempi(testo, valori()),
        "aggiornata_il": getattr(imp, pagina.campo_data),
    }


class PaginaModificaOut(Schema):
    titolo: str
    testo: str
    base: str
    personalizzata: bool
    segnaposto: list[str]


class PaginaIn(Schema):
    testo: str


def _pagina_modifica(pagina) -> dict:
    from .pagine import SEGNAPOSTO_PAGINE

    imp = Impostazioni.carica()
    salvato = getattr(imp, pagina.campo)
    return {
        "titolo": pagina.titolo,
        "testo": salvato or pagina.base,
        "base": pagina.base,
        "personalizzata": bool(salvato),
        "segnaposto": list(SEGNAPOSTO_PAGINE),
    }


@router.get("/impostazioni/pagine/{chiave}", response=PaginaModificaOut)
def pagina_da_modificare(request, chiave: str):
    if not policy.puo_modificare_impostazioni(request.auth):
        raise HttpError(403, "Privacy policy e termini li cambiano i capigruppo.")
    return _pagina_modifica(_pagina(chiave))


def _salva_pagina(pagina, testo: str) -> None:
    imp = Impostazioni.carica()
    setattr(imp, pagina.campo, testo)
    setattr(imp, pagina.campo_data, timezone.localdate())
    imp.save(update_fields=[pagina.campo, pagina.campo_data, "aggiornato_il"])


@router.put("/impostazioni/pagine/{chiave}", response=PaginaModificaOut)
def salva_pagina(request, chiave: str, dati: PaginaIn):
    from . import segnaposto as sp
    from .html import pulisci
    from .pagine import SEGNAPOSTO_PAGINE

    if not policy.puo_modificare_impostazioni(request.auth):
        raise HttpError(403, "Privacy policy e termini li cambiano i capigruppo.")
    pagina = _pagina(chiave)
    testo = pulisci(dati.testo)
    if not sp.SEGNAPOSTO.sub("", re.sub(r"<[^>]*>", "", testo)).strip():
        raise HttpError(400, "Il testo è vuoto.")
    ignoti = sp.sconosciuti(re.sub(r"<[^>]*>", " ", testo), SEGNAPOSTO_PAGINE)
    if ignoti:
        raise HttpError(400, "Segnaposto sconosciuto: " + ", ".join(f"[{n}]" for n in ignoti) + ".")
    _salva_pagina(pagina, testo)
    return _pagina_modifica(pagina)


@router.delete("/impostazioni/pagine/{chiave}", response=PaginaModificaOut)
def pagina_di_base(request, chiave: str):
    if not policy.puo_modificare_impostazioni(request.auth):
        raise HttpError(403, "Privacy policy e termini li cambiano i capigruppo.")
    pagina = _pagina(chiave)
    _salva_pagina(pagina, "")
    return _pagina_modifica(pagina)


class CodaIn(Schema):
    blocco: int
    pausa_minuti: int
    massimo_giorno: int


@router.put("/impostazioni/coda-email", response=ImpostazioniOut)
def salva_coda(request, dati: CodaIn):
    """How the emails to many go out (DEC-311): for the technical administrator."""
    if not policy.puo_configurare_smtp(request.auth):
        raise HttpError(403, "L'invio delle email lo imposta l'amministratore tecnico.")
    if not (1 <= dati.blocco <= 500 and 0 <= dati.pausa_minuti <= 120):
        raise HttpError(400, "Il blocco va da 1 a 500 email, la pausa da 0 a 120 minuti.")
    if dati.blocco > dati.massimo_giorno:
        raise HttpError(400, "Un blocco non può essere più grande del massimo al giorno.")
    imp = Impostazioni.carica()
    imp.coda_blocco = dati.blocco
    imp.coda_pausa_minuti = dati.pausa_minuti
    imp.coda_massimo_giorno = dati.massimo_giorno
    imp.save(update_fields=["coda_blocco", "coda_pausa_minuti", "coda_massimo_giorno"])
    return _impostazioni(request)


@router.post("/impostazioni/coda-email/riprova", response=ImpostazioniOut)
def riprova_coda(request):
    """The emails given up after too many failures go back in the queue."""
    from . import coda

    if not policy.puo_configurare_smtp(request.auth):
        raise HttpError(403, "L'invio delle email lo imposta l'amministratore tecnico.")
    coda.riprova_abbandonate()
    return _impostazioni(request)


# --- The optional AI of the bank statement (DEC-503) -------------------------------------------


class IaOut(Schema):
    servizio: str  # "", "anthropic", "openai"
    indirizzo: str
    modello: str
    chiave_salvata: bool
    modello_predefinito: str
    # The key can be stored only with QDC_CHIAVE_SEGRETI.
    segreti_disponibili: bool


class IaIn(Schema):
    servizio: str = ""
    indirizzo: str = ""
    modello: str = ""
    # Empty: the one saved stays.
    chiave: str = ""


def _ia_out() -> dict:
    from apps.banca.ia import MODELLO_CLAUDE

    imp = Impostazioni.carica()
    return {
        "servizio": imp.ia_servizio,
        "indirizzo": imp.ia_indirizzo,
        "modello": imp.ia_modello,
        "chiave_salvata": bool(imp.ia_chiave),
        "modello_predefinito": MODELLO_CLAUDE,
        "segreti_disponibili": segreti.disponibile(),
    }


@router.get("/impostazioni/ia", response=IaOut)
def ia(request):
    if not policy.puo_modificare_impostazioni(request.auth):
        raise HttpError(403, "Il servizio di IA lo impostano i capigruppo.")
    return _ia_out()


def _indirizzo_ia_ammesso(indirizzo: str) -> bool:
    """The key and the text travel there: encrypted, except on this same machine."""
    from urllib.parse import urlsplit

    try:
        parti = urlsplit(indirizzo)
        nome = parti.hostname
    except ValueError:
        return False
    if not nome:
        return False
    return parti.scheme == "https" or (
        parti.scheme == "http" and nome in {"localhost", "127.0.0.1", "::1"}
    )


@router.put("/impostazioni/ia", response=IaOut)
def salva_ia(request, dati: IaIn):
    """Claude or a service with OpenAI's interface; the key encrypted, never sent back."""
    if not policy.puo_modificare_impostazioni(request.auth):
        raise HttpError(403, "Il servizio di IA lo impostano i capigruppo.")
    if dati.servizio not in ("", "anthropic", "openai"):
        raise HttpError(400, "Scegli il servizio di IA.")
    indirizzo = dati.indirizzo.strip()
    if indirizzo and not _indirizzo_ia_ammesso(indirizzo):
        raise HttpError(400, "L'indirizzo del servizio comincia con https://.")
    if dati.servizio == "openai" and not dati.modello.strip():
        raise HttpError(400, "Indica il modello del servizio.")
    imp = Impostazioni.carica()
    nuovo_indirizzo = indirizzo[:300] if dati.servizio == "openai" else ""
    if (dati.servizio, nuovo_indirizzo) != (imp.ia_servizio, imp.ia_indirizzo):
        imp.ia_chiave = ""  # another service or address: its own key, written again
    imp.ia_servizio = dati.servizio
    imp.ia_indirizzo = nuovo_indirizzo
    imp.ia_modello = dati.modello.strip()[:100]
    if not dati.servizio:
        imp.ia_chiave = ""
    elif dati.chiave:
        imp.ia_chiave = _cifra(dati.chiave.strip())
    imp.save()
    return _ia_out()
