"""Reading the ScoutShop Campania catalog (DEC-484), with the shop's agreement.

Only the public WooCommerce Store API, only two categories, a pause between requests; only
name, sizes, prices, availability and link are kept. A reading runs in the background and
waits in `AggiornamentoCatalogo`; nothing changes until someone applies it. If the site does
not answer, the catalog already loaded stays.
"""

import html
import logging
import threading
import time
from datetime import timedelta
from decimal import Decimal

import requests
from django.db import close_old_connections, transaction
from django.utils import timezone

from .models import AggiornamentoCatalogo, ArticoloShop, CategoriaShop

log = logging.getLogger(__name__)

SITO = "https://www.scoutshopcampania.it"
API = f"{SITO}/wp-json/wc/store/v1/products"
# The shop's categories: "Uniforme Scout AGESCI" and "Distintivi AGESCI" (read 02/12/2026).
CATEGORIE = {340: CategoriaShop.UNIFORME, 343: CategoriaShop.DISTINTIVI}
PAUSA = 0.5  # seconds between two requests
# A reading still running after this long was interrupted (a restart of the server): it is
# closed as failed, so a new one can start (DEC-484).
ABBANDONATA_DOPO = timedelta(minutes=30)
INTESTAZIONI = {"User-Agent": "QdC - catalogo ordini del gruppo scout"}
# Tests read synchronously, without the network.
SINCRONO = False


def _prezzo(dati: dict) -> Decimal:
    prezzi = dati["prices"]
    cifre = int(prezzi.get("currency_minor_unit", 2))
    return (Decimal(prezzi["price"]) / (10**cifre)).quantize(Decimal("0.01"))


def _get(url: str, **parametri) -> requests.Response:
    risposta = requests.get(url, params=parametri, headers=INTESTAZIONI, timeout=20)
    risposta.raise_for_status()
    time.sleep(PAUSA)
    return risposta


def leggi(get=None) -> list[dict]:
    """Every product of the two categories, with its sizes."""
    get = get or _get
    letti = []
    for id_categoria, categoria in CATEGORIE.items():
        pagina, pagine = 1, 1
        while pagina <= pagine:
            risposta = get(API, category=id_categoria, per_page=100, page=pagina)
            pagine = int(risposta.headers.get("X-WP-TotalPages", 1))
            for prodotto in risposta.json():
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
                        "link": prodotto.get("permalink", "")[:500],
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
        vecchio = {
            "taglie": articolo.taglie,
            "prezzo": articolo.prezzo,
            "disponibile": articolo.disponibile,
        }
        prima, dopo = _prezzi(vecchio), _prezzi(dati)
        for taglia, prezzo in dopo.items():
            if taglia in prima and Decimal(prima[taglia] or 0) != Decimal(prezzo or 0):
                nome = f"{dati['nome']} {taglia}".strip()
                prezzi.append({"nome": nome, "prima": prima[taglia], "dopo": prezzo})
        for taglia in sorted(_esauriti(dati) - _esauriti(vecchio)):
            esauriti.append(f"{dati['nome']} {taglia}".strip())
    tolti = [a.nome for c, a in attuali.items() if c not in visti and a.attivo]
    return {
        "primo": not attuali,
        "nuovi": nuovi,
        "prezzi": prezzi,
        "esauriti": esauriti,
        "tolti": tolti,
    }


@transaction.atomic
def applica(aggiornamento: AggiornamentoCatalogo) -> None:
    """The catalog becomes the site's: products gone stay, inactive, for the requests."""
    visti = set()
    for dati in aggiornamento.letti:
        visti.add(dati["codice_sito"])
        ArticoloShop.objects.update_or_create(
            codice_sito=dati["codice_sito"],
            defaults={
                "categoria": dati["categoria"],
                "nome": dati["nome"],
                "link": dati["link"],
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
    aggiornamento.applicato_il = timezone.now()
    aggiornamento.save(update_fields=["applicato_il"])
