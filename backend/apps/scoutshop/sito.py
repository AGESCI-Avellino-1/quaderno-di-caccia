"""Reading the ScoutShop Campania catalog (DEC-484), with the shop's agreement.

Only the public WooCommerce Store API, only the categories the group switched on (DEC-509),
a pause between requests; only
name, sizes, prices, availability and link are kept. A reading runs in the background and
waits in `AggiornamentoCatalogo`; nothing changes until someone applies it. If the site does
not answer, the catalog already loaded stays.

Every night (DEC-501) `aggiorna_di_notte` reads the site and applies by itself prices and
availability, and takes away what is no longer there; it never touches an item corrected by
hand, and leaves the new items to the preview. The capigruppo are told what needs them.
"""

import html
import logging
import threading
import time
from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlsplit

import requests
from django.db import close_old_connections, transaction
from django.utils import timezone

from .models import (
    AggiornamentoCatalogo,
    ArticoloShop,
    CategoriaShop,
    CategoriaSitoShop,
    NovitaVistaShop,
)

log = logging.getLogger(__name__)

SITO = "https://www.scoutshopcampania.it"
API = f"{SITO}/wp-json/wc/store/v1/products"
API_CATEGORIE = f"{API}/categories"
# "Uniforme Scout AGESCI" and "Distintivi AGESCI" (read 02/12/2026): always read, never
# switched off (DEC-509). The other categories are the group's choice (`CategoriaSitoShop`).
FISSE = {
    340: CategoriaShop.UNIFORME,
    343: CategoriaShop.DISTINTIVI,
}
# The tab proposed for a category from its nearest ancestor among these (DEC-509).
PROPOSTE = {**FISSE, 363: CategoriaShop.ABBIGLIAMENTO}
PAUSA = 0.5  # seconds between two requests
# A reading still running after this long was interrupted (a restart of the server): it is
# closed as failed, so a new one can start (DEC-484).
ABBANDONATA_DOPO = timedelta(minutes=30)
INTESTAZIONI = {"User-Agent": "QdC - catalogo ordini del gruppo scout"}
# Tests read synchronously, without the network.
SINCRONO = False
# Nights in a row without an answer from the site before the capigruppo are told (DEC-501).
NOTTI_SENZA_RISPOSTA = 3
LINK_CATALOGO = "/scoutshop/catalogo"


def link_del_negozio(valore) -> str:
    """The address of an item only if it is https on the shop's own host, otherwise empty:
    it is shown as a link to the families."""
    if not isinstance(valore, str) or len(valore) > 500:
        return ""
    if any(c <= " " or c == "\\" for c in valore):
        return ""
    try:
        parti = urlsplit(valore)
    except ValueError:
        return ""
    if parti.scheme != "https" or parti.netloc.lower() != urlsplit(SITO).netloc:
        return ""
    return valore


def _prezzo(dati: dict) -> Decimal:
    prezzi = dati["prices"]
    cifre = int(prezzi.get("currency_minor_unit", 2))
    return (Decimal(prezzi["price"]) / (10**cifre)).quantize(Decimal("0.01"))


def _get(url: str, **parametri) -> requests.Response:
    risposta = requests.get(url, params=parametri, headers=INTESTAZIONI, timeout=20)
    risposta.raise_for_status()
    time.sleep(PAUSA)
    return risposta


# --- The site's categories (DEC-509) ------------------------------------------------------------


def _livello(codice: int, genitori: dict[int, int | None]) -> int:
    livello, visti = 0, {codice}
    while (codice := genitori.get(codice)) is not None and codice not in visti:
        visti.add(codice)
        livello += 1
    return livello


def proposta(codice: int, genitori: dict[int, int | None]) -> str:
    """The tab of the nearest ancestor (itself first) the app knows; otherwise Altro."""
    visti: set[int] = set()
    while codice is not None and codice not in visti:
        if codice in PROPOSTE:
            return PROPOSTE[codice]
        visti.add(codice)
        codice = genitori.get(codice)
    return CategoriaShop.ALTRO


def leggi_categorie(get=None) -> list[CategoriaSitoShop]:
    """The site's list of categories into `CategoriaSitoShop`: new ones off, with the tab
    proposed; the names follow the site; the ones gone are marked. Raises
    `requests.RequestException` if the site does not answer."""
    get = get or _get
    dal_sito = []
    pagina, pagine = 1, 1
    while pagina <= pagine:
        risposta = get(API_CATEGORIE, per_page=100, page=pagina)
        pagine = int(risposta.headers.get("X-WP-TotalPages", 1))
        dal_sito.extend(risposta.json())
        pagina += 1
    genitori = {int(c["id"]): (int(c["parent"]) or None) for c in dal_sito}
    with transaction.atomic():
        for c in dal_sito:
            codice = int(c["id"])
            nome = html.unescape(c["name"]).strip()[:200]
            categoria, nuova = CategoriaSitoShop.objects.get_or_create(
                codice_sito=codice,
                defaults={
                    "nome": nome,
                    "genitore": genitori[codice],
                    "categoria": proposta(codice, genitori),
                    "attiva": codice in FISSE,
                },
            )
            if not nuova:
                categoria.nome, categoria.genitore, categoria.sul_sito = (
                    nome,
                    genitori[codice],
                    True,
                )
                categoria.save(update_fields=["nome", "genitore", "sul_sito"])
        CategoriaSitoShop.objects.exclude(codice_sito__in=genitori).update(sul_sito=False)
    return list(CategoriaSitoShop.objects.all())


def da_leggere() -> list[tuple[int, str]]:
    """The categories to read, in order, with their tab: the two fixed ones first, then the
    ones switched on, the most specific first, since a product in more than one is read once
    (DEC-509)."""
    attive = list(CategoriaSitoShop.objects.filter(attiva=True).exclude(codice_sito__in=FISSE))
    genitori = dict(CategoriaSitoShop.objects.values_list("codice_sito", "genitore"))
    attive.sort(key=lambda c: (-_livello(c.codice_sito, genitori), c.nome))
    return [*FISSE.items(), *((c.codice_sito, c.categoria) for c in attive)]


def leggi(get=None, categorie: list[tuple[int, str]] | None = None) -> list[dict]:
    """Every product of the categories switched on, with its sizes."""
    get = get or _get
    letti = []
    gia_letti: set[int] = set()
    for id_categoria, categoria in categorie if categorie is not None else da_leggere():
        pagina, pagine = 1, 1
        while pagina <= pagine:
            risposta = get(API, category=id_categoria, per_page=100, page=pagina)
            pagine = int(risposta.headers.get("X-WP-TotalPages", 1))
            for prodotto in risposta.json():
                if prodotto["id"] in gia_letti:
                    continue  # already read in an earlier category (DEC-507)
                gia_letti.add(prodotto["id"])
                taglie = []
                for variante in prodotto.get("variations") or []:
                    dettaglio = get(f"{API}/{variante['id']}").json()
                    nome = html.unescape(dettaglio.get("variation") or "")
                    taglie.append(
                        {
                            "id": variante["id"],
                            "taglia": nome.split(": ", 1)[-1] or nome,
                            "prezzo": str(_prezzo(dettaglio)),
                            "disponibile": bool(dettaglio.get("is_in_stock")),
                        }
                    )
                letti.append(
                    {
                        "codice_sito": prodotto["id"],
                        "categoria": categoria,
                        "nome": html.unescape(prodotto["name"]).strip()[:200],
                        "link": link_del_negozio(prodotto.get("permalink")),
                        "prezzo": None if taglie else str(_prezzo(prodotto)),
                        "disponibile": bool(prodotto.get("is_in_stock")),
                        "taglie": taglie,
                    }
                )
            pagina += 1
    return letti


def _in_sottofondo(aggiornamento_id: int) -> None:
    """In its own thread: its own database connection, closed at the end."""
    close_old_connections()
    try:
        _esegui(aggiornamento_id)
    finally:
        close_old_connections()


def _esegui(aggiornamento_id: int) -> None:
    aggiornamento = AggiornamentoCatalogo.objects.get(pk=aggiornamento_id)
    try:
        aggiornamento.letti = leggi()
    except (requests.RequestException, ValueError, KeyError) as errore:
        log.warning("Catalogo ScoutShop non letto: %s", type(errore).__name__)
        aggiornamento.errore = "Il sito dello ScoutShop non ha risposto: riprova più tardi."
    except Exception:  # never left running: the page would wait for ever
        log.exception("Lettura del catalogo ScoutShop interrotta")
        aggiornamento.errore = "La lettura del sito si è interrotta: riprova."
    aggiornamento.finito_il = timezone.now()
    aggiornamento.save()


def chiudi_abbandonate() -> None:
    """Readings started too long ago and never finished end as failed."""
    AggiornamentoCatalogo.objects.filter(
        finito_il__isnull=True, avviato_il__lt=timezone.now() - ABBANDONATA_DOPO
    ).update(finito_il=timezone.now(), errore="La lettura del sito si è interrotta: riprova.")


def avvia(utente) -> AggiornamentoCatalogo:
    """A new reading, unless one is still running."""
    chiudi_abbandonate()
    in_corso = AggiornamentoCatalogo.objects.filter(finito_il__isnull=True).first()
    if in_corso is not None:
        return in_corso
    aggiornamento = AggiornamentoCatalogo.objects.create(avviato_da=utente)
    if SINCRONO:
        _esegui(aggiornamento.pk)
        aggiornamento.refresh_from_db()
    else:
        transaction.on_commit(
            lambda: threading.Thread(
                target=_in_sottofondo, args=(aggiornamento.pk,), daemon=True
            ).start()
        )
    return aggiornamento


# --- Preview and apply ------------------------------------------------------------------------


def _prezzi(dati: dict) -> dict[str, str]:
    if dati.get("taglie"):
        return {t["taglia"]: str(t["prezzo"]) for t in dati["taglie"]}
    return {"": str(dati.get("prezzo"))}


def _esauriti(dati: dict) -> set[str]:
    if dati.get("taglie"):
        return {t["taglia"] for t in dati["taglie"] if not t["disponibile"]}
    return set() if dati.get("disponibile") else {""}


def tolto_a_mano(articolo: ArticoloShop) -> bool:
    """Taken away from the catalog by hand: it stays away while still on the site, until put
    back by hand (DEC-507)."""
    return not articolo.attivo and articolo.corretto_a_mano_il is not None


def anteprima(aggiornamento: AggiornamentoCatalogo) -> dict:
    """New products, changed prices, sold out and gone, against the catalog loaded. The
    first reading (no item from the site yet) is said as such: the page shows how many per
    category, and the list only on request (DEC-496)."""
    attuali = {a.codice_sito: a for a in ArticoloShop.objects.filter(codice_sito__isnull=False)}
    nuovi, prezzi, esauriti = [], [], []
    visti = set()
    for dati in aggiornamento.letti:
        visti.add(dati["codice_sito"])
        articolo = attuali.get(dati["codice_sito"])
        if articolo is not None and tolto_a_mano(articolo):
            continue
        if articolo is None or not articolo.attivo:
            nuovi.append(
                {
                    "nome": dati["nome"],
                    "categoria": dati["categoria"],
                    "prezzo": dati.get("prezzo"),
                    "taglie": dati.get("taglie") or [],
                }
            )
            continue
        vecchio = _valore_di(articolo)
        prima, dopo = _prezzi(vecchio), _prezzi(dati)
        for taglia, prezzo in dopo.items():
            if taglia in prima and Decimal(prima[taglia] or 0) != Decimal(prezzo or 0):
                nome = f"{dati['nome']} {taglia}".strip()
                prezzi.append({"nome": nome, "prima": prima[taglia], "dopo": prezzo})
        for taglia in sorted(_esauriti(dati) - _esauriti(vecchio)):
            esauriti.append(f"{dati['nome']} {taglia}".strip())
    tolti = [a.nome for c, a in attuali.items() if c not in visti and a.attivo]
    trovate = novita(aggiornamento)
    return {
        "primo": not attuali,
        "a_mano": sorted(n["nome"] for n in trovate.values() if n["tipo"] == "a_mano"),
        "da_vedere": len(non_viste(trovate)),
        "nuovi": nuovi,
        "prezzi": prezzi,
        "esauriti": esauriti,
        "tolti": tolti,
    }


def _valore_di(articolo: ArticoloShop) -> dict:
    return {
        "taglie": articolo.taglie,
        "prezzo": articolo.prezzo,
        "disponibile": articolo.disponibile,
    }


def novita(aggiornamento: AggiornamentoCatalogo) -> dict[int, dict]:
    """What only a person can settle (DEC-598), by the site's code: the new items and the
    ones corrected by hand that changed on the site, or left it. `valore` is what «Visto»
    remembers: for an item corrected by hand, the site's prices and sizes sold out."""
    attuali = {a.codice_sito: a for a in ArticoloShop.objects.filter(codice_sito__isnull=False)}
    uscita = {}
    visti = set()
    for dati in aggiornamento.letti:
        codice = dati["codice_sito"]
        visti.add(codice)
        articolo = attuali.get(codice)
        if articolo is not None and tolto_a_mano(articolo):
            continue
        if articolo is None or not articolo.attivo:
            uscita[codice] = {"tipo": "nuovi", "nome": dati["nome"], "valore": "nuovo"}
        elif articolo.corretto_a_mano_il is not None and not _uguali(articolo, dati):
            prezzi = {t: str(Decimal(p or 0)) for t, p in _prezzi(dati).items()}
            uscita[codice] = {
                "tipo": "a_mano",
                "nome": articolo.nome,
                "valore": {"prezzi": prezzi, "esauriti": sorted(_esauriti(dati))},
            }
    for codice, articolo in attuali.items():
        if codice not in visti and articolo.attivo and articolo.corretto_a_mano_il is not None:
            uscita[codice] = {
                "tipo": "a_mano",
                "nome": f"{articolo.nome} (non più sul sito)",
                "valore": "tolto",
            }
    return uscita


def non_viste(trovate: dict[int, dict]) -> dict[int, dict]:
    viste = dict(NovitaVistaShop.objects.values_list("codice_sito", "valore"))
    return {c: n for c, n in trovate.items() if viste.get(c) != n["valore"]}


def segna_viste(aggiornamento: AggiornamentoCatalogo) -> None:
    """«Visto»: nothing enters the catalog, and nothing is told again until it changes."""
    for codice, trovata in novita(aggiornamento).items():
        NovitaVistaShop.objects.update_or_create(
            codice_sito=codice, defaults={"valore": trovata["valore"]}
        )


def quante_da_vedere() -> int:
    """The number in the menu: from the reading the catalog page shows, the last one."""
    ultima = AggiornamentoCatalogo.objects.defer("letti").first()
    if ultima is None or ultima.finito_il is None or ultima.errore or ultima.applicato_il:
        return 0
    return len(non_viste(novita(ultima)))


@transaction.atomic
def applica(aggiornamento: AggiornamentoCatalogo) -> None:
    """The catalog becomes the site's: products gone stay, inactive, for the requests."""
    visti = set()
    for dati in aggiornamento.letti:
        visti.add(dati["codice_sito"])
        if ArticoloShop.objects.filter(
            codice_sito=dati["codice_sito"], attivo=False, corretto_a_mano_il__isnull=False
        ).exists():
            continue  # taken away by hand: it stays away (DEC-507)
        ArticoloShop.objects.update_or_create(
            codice_sito=dati["codice_sito"],
            defaults={
                "categoria": dati["categoria"],
                "nome": dati["nome"],
                "link": link_del_negozio(dati["link"]),  # a reading may be an older one
                "prezzo": dati["prezzo"],
                "disponibile": dati["disponibile"],
                "taglie": dati["taglie"],
                "attivo": True,
                "corretto_a_mano_il": None,
            },
        )
    ArticoloShop.objects.filter(codice_sito__isnull=False).exclude(codice_sito__in=visti).update(
        attivo=False
    )
    NovitaVistaShop.objects.all().delete()  # nothing is left waiting
    aggiornamento.applicato_il = timezone.now()
    aggiornamento.save(update_fields=["applicato_il"])


# --- Every night (DEC-501) -----------------------------------------------------------------------


def _uguali(articolo: ArticoloShop, dati: dict) -> bool:
    vecchio = _valore_di(articolo)
    prima, dopo = _prezzi(vecchio), _prezzi(dati)
    return {t: Decimal(p or 0) for t, p in prima.items()} == {
        t: Decimal(p or 0) for t, p in dopo.items()
    } and _esauriti(vecchio) == _esauriti(dati)


@transaction.atomic
def applica_prezzi_e_disponibilita(aggiornamento: AggiornamentoCatalogo) -> dict:
    """The nightly part: prices, sizes and availability of the items already in the
    catalog, and away what the site no longer has. Items corrected by hand stay as they are;
    new items wait for the preview. Returns what to tell the capigruppo (without what was
    already seen, DEC-598) and if anything waits in the preview."""
    trovate = novita(aggiornamento)
    # What is not news any more is forgotten: if it comes back, it is told again.
    NovitaVistaShop.objects.exclude(codice_sito__in=trovate).delete()
    attuali = {a.codice_sito: a for a in ArticoloShop.objects.filter(codice_sito__isnull=False)}
    tolti = []
    visti = set()
    for dati in aggiornamento.letti:
        visti.add(dati["codice_sito"])
        articolo = attuali.get(dati["codice_sito"])
        if articolo is None or not articolo.attivo or articolo.corretto_a_mano_il is not None:
            continue
        if _uguali(articolo, dati):
            continue
        articolo.prezzo = dati["prezzo"]
        articolo.disponibile = dati["disponibile"]
        articolo.taglie = dati["taglie"]
        articolo.save(update_fields=["prezzo", "disponibile", "taglie", "aggiornato_il"])
    for codice, articolo in attuali.items():
        if codice in visti or not articolo.attivo or articolo.corretto_a_mano_il is not None:
            continue
        articolo.attivo = False
        articolo.save(update_fields=["attivo", "aggiornato_il"])
        tolti.append(articolo.nome)
    da_dire = non_viste(trovate).values()
    return {
        "cambiamenti": {
            "nuovi": [n["nome"] for n in da_dire if n["tipo"] == "nuovi"],
            "tolti": tolti,
            "a_mano": [n["nome"] for n in da_dire if n["tipo"] == "a_mano"],
        },
        "in_attesa": bool(trovate),
    }


def _ai_capigruppo(tipo: str, valori: dict[str, str]) -> None:
    from django.conf import settings

    from apps.impostazioni.email import invia

    from .servizi import _indirizzi, staff_da_avvisare

    persone = staff_da_avvisare(None)
    invia(tipo, {**valori, "Link": f"{settings.FRONTEND_URL}{LINK_CATALOGO}"}, _indirizzi(persone))


def _cambiamenti(esito: dict) -> str:
    righe = []
    for chiave, titolo in (
        ("nuovi", "Articoli nuovi, da aggiungere dall'anteprima del catalogo"),
        ("tolti", "Non più sul sito, tolti dal catalogo"),
        ("a_mano", "Corretti a mano nell'app e cambiati sul sito, lasciati come sono"),
    ):
        if esito[chiave]:
            righe.append(f"{titolo}: {', '.join(sorted(esito[chiave]))}.")
    return "\n".join(righe)


def _notti_senza_risposta() -> int:
    """The nightly readings in a row, the last one first, that ended without the site."""
    notti = 0
    for errore in AggiornamentoCatalogo.objects.filter(automatico=True).values_list(
        "errore", flat=True
    ):  # newest first (Meta.ordering)
        if not errore:
            break
        notti += 1
    return notti


def aggiorna_di_notte() -> AggiornamentoCatalogo | None:
    """The nightly reading (DEC-501), in the cron's command. Nothing if a reading started by
    hand is still running."""
    chiudi_abbandonate()
    if AggiornamentoCatalogo.objects.filter(finito_il__isnull=True).exists():
        return None
    aggiornamento = AggiornamentoCatalogo.objects.create(automatico=True)
    _esegui(aggiornamento.pk)
    aggiornamento.refresh_from_db()
    if aggiornamento.errore:
        if _notti_senza_risposta() == NOTTI_SENZA_RISPOSTA:  # told once, on that night
            _ai_capigruppo("scoutshop_catalogo_fermo", {"Notti": str(NOTTI_SENZA_RISPOSTA)})
        return aggiornamento
    esito = applica_prezzi_e_disponibilita(aggiornamento)
    if not esito["in_attesa"]:
        # Nothing left for the preview.
        aggiornamento.applicato_il = timezone.now()
        aggiornamento.save(update_fields=["applicato_il"])
    if any(esito["cambiamenti"].values()):
        _ai_capigruppo("scoutshop_catalogo", {"Cambiamenti": _cambiamenti(esito["cambiamenti"])})
    return aggiornamento
