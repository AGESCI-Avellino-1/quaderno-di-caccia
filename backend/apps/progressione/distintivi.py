"""The badges of the Progressione and their images (DEC-557), from the ScoutShop Campania.

The images are AGESCI's, used with permission: they live only in the group's media, never in
the repository. Who updates (from the settings, by hand) reads the site, sees what is new or
changed, completes what the names do not match and applies: only then the images are
downloaded. A key without an image shows its name alone. If the site does not answer, or one
image fails, what is there stays.

The badge's code on the site also finds the item in the stocks (DEC-556).
"""

import html
import io
import logging
import re
import secrets
import threading
import time
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlsplit

import requests
from django.core.files.base import ContentFile
from django.db import close_old_connections, transaction
from django.utils import timezone
from PIL import Image

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.core.immagini import FORMATI, apri
from apps.organizzazione.models import Branca, TipoUnita
from apps.scoutshop.sito import API, INTESTAZIONI, PAUSA

from .catalogo import voci
from .models import DistintivoPP, LetturaDistintivi, TipoCompetenza

log = logging.getLogger(__name__)

CATEGORIA_DISTINTIVI = 343  # "Distintivi AGESCI" (scoutshop.sito.FISSE)
OSPITI = ("www.scoutshopcampania.it", "scoutshopcampania.it")
MASSIMO_SCARICATO = 10 * 1024 * 1024
LATO = 320  # pixels: a badge on a phone's sharp screen
ABBANDONATA_DOPO = timedelta(minutes=30)
# Tests work synchronously, without the network.
SINCRONO = False

NON_RISPONDE = "Il sito dello ScoutShop non ha risposto: riprova più tardi."
INTERROTTA = "La lettura del sito si è interrotta: riprova."


# --- The keys -------------------------------------------------------------------------------

GIUNGLA, BOSCO = "GIUNGLA", "BOSCO"


@dataclass(frozen=True)
class Chiave:
    chiave: str
    gruppo: str
    nome: str
    # The name on the site, normalised.
    sul_sito: str


def normale(testo: str) -> str:
    """Lower case, no accents nor punctuation: two names are compared whole, so that «Guida»
    never becomes «Guida marina»."""
    piatto = unicodedata.normalize("NFKD", html.unescape(testo).lower())
    senza_accenti = piatto.encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", senza_accenti).strip()


# Same badge, another name on the site (checked with the maintainer, 27/12/2026).
ALIAS = {
    "SPECIALITA:EGSP044": "lavoratore in cuoio",
    "SPECIALITA_LC:LCSP034": "metereologo",
    "BREVETTO:EGBR001": "animazione sportiva",
    "BREVETTO:EGBR009": "maestro delle tecnologie competenza",
}
# What the site writes before the name.
PREFISSI = {
    TipoCompetenza.SPECIALITA: ("specialita e g",),
    TipoCompetenza.BREVETTO: (
        "distintivo brevetto di competenza eg",
        "distintivo brevetto di competenza e g",
    ),
    TipoCompetenza.SPECIALITA_LC: ("specialita l c",),
}
_TAPPA = "distintivo di progressione personale"
_BRANCO = "distintivo progressione personale branco"
_CERCHIO = "distintivo progressione personale cerchio"
ALTRE = (
    Chiave("TAPPA:EG:SCOPERTA", "Tappe E/G", "Scoperta", f"{_TAPPA} prima tappa"),
    Chiave("TAPPA:EG:COMPETENZA", "Tappe E/G", "Competenza", f"{_TAPPA} seconda tappa"),
    Chiave("TAPPA:EG:RESPONSABILITA", "Tappe E/G", "Responsabilità", f"{_TAPPA} terza tappa"),
    Chiave(
        "TAPPA:LC:SCOPERTA:GIUNGLA",
        "Momenti L/C",
        "Lupo della legge",
        f"{_BRANCO} lupo della legge",
    ),
    Chiave(
        "TAPPA:LC:COMPETENZA:GIUNGLA",
        "Momenti L/C",
        "Lupo della rupe",
        f"{_BRANCO} lupo della rupe",
    ),
    Chiave(
        "TAPPA:LC:RESPONSABILITA:GIUNGLA",
        "Momenti L/C",
        "Lupo anziano",
        f"{_BRANCO} lupo anziano",
    ),
    Chiave(
        "TAPPA:LC:SCOPERTA:BOSCO",
        "Momenti L/C",
        "Coccinella del prato",
        f"{_CERCHIO} coccinella del prato",
    ),
    Chiave(
        "TAPPA:LC:COMPETENZA:BOSCO",
        "Momenti L/C",
        "Coccinella del bosco",
        f"{_CERCHIO} coccinella del bosco",
    ),
    Chiave(
        "TAPPA:LC:RESPONSABILITA:BOSCO",
        "Momenti L/C",
        "Coccinella della montagna",
        f"{_CERCHIO} coccinella della montagna",
    ),
    Chiave("PROMESSA:SCOUT", "Promessa", "Promessa scout", "promessa scout ricamata"),
    Chiave("PROMESSA:LC:GIUNGLA", "Promessa", "Promessa lupetto", "distintivo promessa lupetto"),
    Chiave(
        "PROMESSA:LC:BOSCO",
        "Promessa",
        "Promessa coccinella",
        "distintivo promessa coccinella ricamata",
    ),
    Chiave("INCARICO:CSQ", "Squadriglia", "Capo squadriglia", "barretta capo squadriglia"),
    Chiave(
        "INCARICO:VCSQ", "Squadriglia", "Vice capo squadriglia", "barretta vice capo squadriglia"
    ),
)
GRUPPI = {
    TipoCompetenza.SPECIALITA: "Specialità E/G",
    TipoCompetenza.BREVETTO: "Brevetti di competenza",
    TipoCompetenza.SPECIALITA_LC: "Specialità L/C",
}


def chiave_competenza(tipo: str, codice: str) -> str:
    """Empty for a specialità di squadriglia: no badge, a green guidone (DEC-557)."""
    return f"{tipo}:{codice}" if tipo in GRUPPI else ""


def chiave_tappa(branca: str, fase: str, ambiente: str | None) -> str:
    """Empty when there is no badge (R/S) or the unit's setting is not known (L/C)."""
    if branca == Branca.EG:
        return f"TAPPA:EG:{fase}"
    if branca == Branca.LC and ambiente:
        return f"TAPPA:LC:{fase}:{ambiente}"
    return ""


def chiave_promessa(branca: str, ambiente: str | None) -> str:
    if branca != Branca.LC:
        return "PROMESSA:SCOUT"
    return f"PROMESSA:LC:{ambiente}" if ambiente else ""


def ambiente_lc(persona: Persona) -> str | None:
    """The setting of the branco or cerchio the person is in, or was in last: who has moved
    up may still have a badge of then to receive."""
    ultima = (
        Appartenenza.objects.filter(
            persona=persona,
            ruolo=RuoloAppartenenza.RAGAZZO,
            unita__tipo__in=[TipoUnita.BRANCO, TipoUnita.CERCHIO, TipoUnita.BRANCO_CERCHIO],
        )
        .select_related("unita")
        .order_by("-data_inizio", "-pk")
        .first()
    )
    if ultima is None:
        return None
    if ultima.unita.ambiente in (GIUNGLA, BOSCO):
        return ultima.unita.ambiente
    return {TipoUnita.BRANCO: GIUNGLA, TipoUnita.CERCHIO: BOSCO}.get(ultima.unita.tipo)


def chiavi() -> list[Chiave]:
    """Every item that has a badge, in the order of the preview."""
    uscita = [*ALTRE]
    for tipo, gruppo in GRUPPI.items():
        for v in voci(tipo):
            if v.ritirata:
                continue
            chiave = f"{tipo}:{v.codice}"
            uscita.append(Chiave(chiave, gruppo, v.nome, ALIAS.get(chiave, normale(v.nome))))
    return uscita


# --- What the pages show ---------------------------------------------------------------------


def percorso(distintivo: DistintivoPP) -> str:
    if not distintivo.immagine:
        return ""
    return f"/api/v1/progressione/immagini/{distintivo.immagine.name.rsplit('/', 1)[-1]}"


def immagini() -> dict[str, str]:
    """The path of every image, by key; read once per answer."""
    return {d.chiave: percorso(d) for d in DistintivoPP.objects.exclude(immagine="")}


def immagini_barrette() -> dict[str, str]:
    """By the symbol of `organizzazione.servizi.simboli_reparto`; only the loaded ones."""
    simboli = {"INCARICO:CSQ": "csq", "INCARICO:VCSQ": "vcsq"}
    return {
        simboli[d.chiave]: percorso(d)
        for d in DistintivoPP.objects.filter(chiave__in=simboli).exclude(immagine="")
    }


# --- Reading the site ------------------------------------------------------------------------


def _get(url: str, **parametri) -> requests.Response:
    risposta = requests.get(url, params=parametri, headers=INTESTAZIONI, timeout=20)
    risposta.raise_for_status()
    time.sleep(PAUSA)
    return risposta


def _del_sito(url: str) -> bool:
    parti = urlsplit(url)
    return parti.scheme == "https" and parti.hostname in OSPITI


def leggi(get=None) -> list[dict]:
    """Every badge of the shop with its images; nothing else is kept."""
    get = get or _get
    letti = []
    pagina, pagine = 1, 1
    while pagina <= pagine:
        risposta = get(API, category=CATEGORIA_DISTINTIVI, per_page=100, page=pagina)
        pagine = int(risposta.headers.get("X-WP-TotalPages", 1))
        for prodotto in risposta.json():
            immagini_sito = [
                {"origine": i["src"][:500], "piccola": (i.get("thumbnail") or i["src"])[:500]}
                for i in prodotto.get("images") or []
                if _del_sito(i.get("src") or "") and _del_sito(i.get("thumbnail") or i["src"])
            ]
            letti.append(
                {
                    "codice_sito": int(prodotto["id"]),
                    "nome": html.unescape(prodotto["name"]).strip()[:200],
                    "immagini": immagini_sito,
                }
            )
        pagina += 1
    return letti


def per_nome(letti: Iterable[dict]) -> dict[str, dict]:
    """By normalised name, for `trovato`."""
    uscita: dict[str, dict] = {}
    for prodotto in letti:
        uscita.setdefault(normale(prodotto["nome"]), prodotto)
    return uscita


def trovato(chiave: Chiave, nomi: dict[str, dict]) -> dict | None:
    """The item of the shop with the key's whole name."""
    tipo = chiave.chiave.split(":", 1)[0]
    if tipo not in PREFISSI:
        return nomi.get(chiave.sul_sito)
    for prefisso in PREFISSI[TipoCompetenza(tipo)]:
        if prodotto := nomi.get(f"{prefisso} {chiave.sul_sito}"):
            return prodotto
    return None


@dataclass
class Abbinamento:
    """A key with the badge and the image it would have after the update."""

    chiave: Chiave
    attuale: DistintivoPP | None
    prodotto: dict | None
    origine: str
    a_mano: bool

    @property
    def stato(self) -> str:
        """`manca`: no image, before nor after; `resta`: no longer on the site, the image kept."""
        presente = bool(self.attuale and self.attuale.immagine)
        if not self.origine:
            return "resta" if presente else "manca"
        if not presente:
            return "nuova"
        return "uguale" if self.attuale.origine == self.origine else "cambiata"


def abbina(letti: list[dict], scelte: dict[str, tuple[int | None, str]]) -> list[Abbinamento]:
    """`scelte`: by key, the badge's code and image chosen now by hand; None goes back to the
    name. Without a choice the one saved holds, as long as the site has that badge."""
    per_codice = {p["codice_sito"]: p for p in letti}
    nomi = per_nome(letti)
    salvati = {d.chiave: d for d in DistintivoPP.objects.all()}
    uscita = []
    for chiave in chiavi():
        attuale = salvati.get(chiave.chiave)
        prodotto, origine, a_mano = None, "", False
        if chiave.chiave in scelte:
            codice, origine = scelte[chiave.chiave]
            prodotto = per_codice.get(codice)
            a_mano = prodotto is not None
        elif attuale is not None and attuale.scelto_a_mano:
            prodotto, origine = per_codice.get(attuale.codice_sito), attuale.origine
            a_mano = prodotto is not None
        if prodotto is None:
            prodotto, origine = trovato(chiave, nomi), ""
        disponibili = [i["origine"] for i in prodotto["immagini"]] if prodotto else []
        if origine not in disponibili:
            origine = disponibili[0] if disponibili else ""
        uscita.append(Abbinamento(chiave, attuale, prodotto, origine, a_mano))
    return uscita


# --- In the background -----------------------------------------------------------------------


def _in_sottofondo(funzione, *argomenti) -> None:
    """In its own thread: its own database connection, closed at the end."""

    def esegui() -> None:
        close_old_connections()
        try:
            funzione(*argomenti)
        finally:
            close_old_connections()

    if SINCRONO:
        funzione(*argomenti)
    else:
        transaction.on_commit(lambda: threading.Thread(target=esegui, daemon=True).start())


def _leggi_e_salva(lettura_id: int) -> None:
    lettura = LetturaDistintivi.objects.get(pk=lettura_id)
    try:
        lettura.letti = leggi()
    except (requests.RequestException, ValueError, KeyError) as errore:
        log.warning("Distintivi dello ScoutShop non letti: %s", type(errore).__name__)
        lettura.errore = NON_RISPONDE
    except Exception:  # never left running: the page would wait for ever
        log.exception("Lettura dei distintivi dello ScoutShop interrotta")
        lettura.errore = INTERROTTA
    lettura.finita_il = timezone.now()
    lettura.save()


def chiudi_abbandonate() -> None:
    """Interrupted by a restart of the server: a reading ends as failed, a download as it is
    (what is already downloaded stays, the rest comes with the next update)."""
    limite = timezone.now() - ABBANDONATA_DOPO
    LetturaDistintivi.objects.filter(finita_il__isnull=True, avviata_il__lt=limite).update(
        finita_il=timezone.now(), errore=INTERROTTA
    )
    LetturaDistintivi.objects.filter(
        applicata_il__isnull=True, applicazione_il__lt=limite, errore=""
    ).update(errore="Lo scaricamento si è interrotto: ripeti l'aggiornamento.")


def in_corso() -> LetturaDistintivi | None:
    chiudi_abbandonate()
    aperte = LetturaDistintivi.objects.filter(errore="", applicata_il__isnull=True)
    return (
        aperte.filter(finita_il__isnull=True).first()
        or aperte.filter(applicazione_il__isnull=False).first()
    )


def avvia(utente) -> LetturaDistintivi:
    """A new reading, unless one is still running or downloading."""
    if aperta := in_corso():
        return aperta
    lettura = LetturaDistintivi.objects.create(avviata_da=utente)
    _in_sottofondo(_leggi_e_salva, lettura.pk)
    lettura.refresh_from_db()
    return lettura


# --- Applying ---------------------------------------------------------------------------------


def _scarica(url: str) -> bytes:
    """Only from the shop's own site, no redirects, up to `MASSIMO_SCARICATO`."""
    if not _del_sito(url):
        raise ValueError("fuori dal sito dello ScoutShop")
    with requests.get(
        url, headers=INTESTAZIONI, timeout=20, stream=True, allow_redirects=False
    ) as risposta:
        risposta.raise_for_status()
        if risposta.status_code != 200:
            raise ValueError("risposta inattesa")
        contenuto = b""
        for pezzo in risposta.iter_content(64 * 1024):
            contenuto += pezzo
            if len(contenuto) > MASSIMO_SCARICATO:
                raise ValueError("immagine troppo grande")
    time.sleep(PAUSA)
    return contenuto


def ricodifica(contenuto: bytes) -> bytes:
    """A small WebP, transparency kept, metadata dropped."""
    immagine = apri(
        io.BytesIO(contenuto), "Immagine non leggibile.", lato=LATO, formati=(*FORMATI, "GIF")
    ).convert("RGBA")
    immagine.thumbnail((LATO, LATO), Image.Resampling.LANCZOS)
    uscita = io.BytesIO()
    immagine.save(uscita, "WEBP", quality=82, method=6)
    return uscita.getvalue()


def _salva_immagine(distintivo: DistintivoPP, contenuto: bytes, origine: str) -> None:
    """Under a new name, so a device never keeps the old image."""
    vecchia, storage = distintivo.immagine.name, distintivo.immagine.storage
    with transaction.atomic():
        distintivo.origine = origine
        distintivo.immagine.save(f"{secrets.token_hex(16)}.webp", ContentFile(contenuto), save=True)
        if vecchia:
            transaction.on_commit(lambda: storage.delete(vecchia))


def applica(
    lettura: LetturaDistintivi, scelte: dict[str, tuple[int | None, str]], *, tutte: bool = False
) -> None:
    """Saves the matches, then downloads what is new or changed (`tutte`: every image, for one
    replaced on the site under the same address)."""
    da_scaricare = []
    with transaction.atomic():
        for a in abbina(lettura.letti, scelte):
            if a.prodotto is None:
                continue
            distintivo = a.attuale or DistintivoPP(chiave=a.chiave.chiave)
            distintivo.codice_sito = a.prodotto["codice_sito"]
            distintivo.nome_sito = a.prodotto["nome"]
            distintivo.scelto_a_mano = a.a_mano
            distintivo.save()
            if a.origine and (tutte or a.stato in ("nuova", "cambiata")):
                da_scaricare.append((a.chiave.chiave, a.origine))
        lettura.applicazione_il = timezone.now()
        lettura.da_scaricare = len(da_scaricare)
        lettura.save()
        _in_sottofondo(_scarica_tutte, lettura.pk, da_scaricare)
    lettura.refresh_from_db()


def _scarica_tutte(lettura_id: int, da_scaricare: list[tuple[str, str]]) -> None:
    lettura = LetturaDistintivi.objects.get(pk=lettura_id)
    nomi = {c.chiave: f"{c.nome} ({c.gruppo})" for c in chiavi()}
    for chiave, origine in da_scaricare:
        try:
            contenuto = ricodifica(_scarica(origine))
            _salva_immagine(DistintivoPP.objects.get(chiave=chiave), contenuto, origine)
            lettura.scaricate += 1
        except Exception as errore:  # one image never stops the others, the old one stays
            log.warning("Distintivo %s non scaricato: %s", chiave, type(errore).__name__)
            lettura.non_scaricate.append(nomi[chiave])
        lettura.save(update_fields=["scaricate", "non_scaricate"])
    lettura.applicata_il = timezone.now()
    lettura.save(update_fields=["applicata_il"])
