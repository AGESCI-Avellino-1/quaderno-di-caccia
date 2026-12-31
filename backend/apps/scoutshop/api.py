"""ScoutShop orders (DEC-483…DEC-489): the catalog, the families' requests, the staff's
confirmations and orders; the requests of a unit (DEC-497), the kits (DEC-498, DEC-499), the
list for the order (DEC-500), the items missing at the shop (DEC-502), the closing for an
update (DEC-504), the generic items (DEC-505), the group's own items (DEC-506), the site's
categories the group reads (DEC-509). The stocks are in `api_deposito.py` (DEC-543). A feature the group may switch off (DEC-421).
Online only.
"""

from datetime import date, datetime
from decimal import Decimal

import requests
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.errors import HttpError

from apps.anagrafica.models import Persona
from apps.core.limiti import limita
from apps.impostazioni import funzioni
from apps.organizzazione.models import Branca, Unita
from apps.permessi import policy

from . import deposito, servizi, sito
from .branche import branca_articolo
from .models import (
    AggiornamentoCatalogo,
    ArticoloShop,
    CategoriaShop,
    CategoriaSitoShop,
    ChiusuraShop,
    KitShop,
    OrdineShop,
    RichiestaShop,
    SceltaMancante,
    StatoRichiesta,
    VoceShop,
)

router = Router(tags=["scoutshop"])
# Each one is an email to the staff.
LIMITE_FAMIGLIA = "30/h"


def _attiva() -> None:
    funzioni.richiedi(funzioni.SCOUTSHOP)


CHIUSO = "Lo ScoutShop è chiuso per aggiornamento: riapre a breve."


def _messaggio_chiusura(chiusura: ChiusuraShop) -> str:
    return f"{CHIUSO} {chiusura.nota}".strip() if chiusura.nota else CHIUSO


def _aperto(request) -> None:
    """Closed for an update (DEC-504): who manages it goes on; nobody else asks anything new."""
    chiusura = ChiusuraShop.carica()
    if chiusura.chiuso and not policy.puo_chiudere_shop(request.auth):
        raise HttpError(403, _messaggio_chiusura(chiusura))


def _esegui(funzione, *argomenti, **opzioni):
    try:
        return funzione(*argomenti, **opzioni)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore


# --- Catalog -----------------------------------------------------------------------------------


class Taglia(Schema):
    id: int | None = None
    taglia: str
    prezzo: Decimal
    disponibile: bool = True


class ArticoloOut(Schema):
    id: int
    categoria: CategoriaShop
    nome: str
    link: str
    prezzo: Decimal | None
    disponibile: bool
    taglie: list[Taglia]
    attivo: bool
    corretto_a_mano: bool
    # The one branch the item is for, from its name; None = every branch (DEC-496).
    branca: str | None = None
    # The group's own item, not on the online shop (DEC-506): only for these the families are
    # told that some pieces are in stock, never how many (DEC-543).
    del_gruppo: bool = False
    in_deposito: bool = False


def _articolo_out(a: ArticoloShop) -> dict:
    return {
        "id": a.pk,
        "categoria": a.categoria,
        "nome": a.nome,
        "link": a.link,
        "prezzo": a.prezzo,
        "disponibile": a.disponibile,
        "taglie": a.taglie,
        "attivo": a.attivo,
        "corretto_a_mano": a.corretto_a_mano_il is not None,
        "branca": branca_articolo(a.nome),
        "del_gruppo": a.del_gruppo,
        "in_deposito": a.del_gruppo and deposito.Conti([a.pk]).in_deposito(a.pk),
    }


def branche_del_gruppo() -> set[str]:
    """The branches with at least one active unit."""
    return {u.branca.value for u in Unita.objects.filter(attiva=True)}


@router.get("/scoutshop/catalogo", response=list[ArticoloOut])
def catalogo(request, tutti: bool = False):
    """The active items for who may ask, without those of a branch the group has none of
    (DEC-496); also the inactive ones, and every branch, for who keeps the catalog."""
    _attiva()
    _aperto(request)
    articoli = ArticoloShop.objects.all()
    if tutti and policy.puo_aggiornare_catalogo_shop(request.auth):
        return [_articolo_out(a) for a in articoli]
    presenti = branche_del_gruppo()
    uscita = [_articolo_out(a) for a in articoli.filter(attivo=True)]
    return [a for a in uscita if a["branca"] is None or a["branca"] in presenti]


class ArticoloIn(Schema):
    nome: str
    categoria: CategoriaShop
    prezzo: Decimal | None = None
    disponibile: bool = True
    taglie: list[Taglia] = []
    attivo: bool = True
    del_gruppo: bool = False


def _gestore_catalogo(request) -> None:
    _attiva()
    if not policy.puo_aggiornare_catalogo_shop(request.auth):
        raise HttpError(403, "Il catalogo lo tengono gli staff e i capigruppo.")


def _salva_articolo(articolo: ArticoloShop, dati: ArticoloIn) -> dict:
    if not dati.nome.strip():
        raise HttpError(400, "Scrivi il nome dell'articolo.")
    if not dati.taglie and dati.prezzo is None:
        raise HttpError(400, "Indica il prezzo, o le taglie con il loro prezzo.")
    if any(t.prezzo < 0 for t in dati.taglie) or (dati.prezzo is not None and dati.prezzo < 0):
        raise HttpError(400, "Il prezzo non può essere negativo.")
    articolo.nome = dati.nome.strip()[:200]
    articolo.categoria = dati.categoria
    articolo.prezzo = None if dati.taglie else dati.prezzo
    articolo.disponibile = dati.disponibile
    articolo.taglie = [
        {**t.dict(), "prezzo": str(t.prezzo), "taglia": t.taglia.strip()} for t in dati.taglie
    ]
    articolo.attivo = dati.attivo
    if dati.del_gruppo and articolo.codice_sito is not None:
        raise HttpError(400, "Un articolo del sito dello ScoutShop non è del gruppo.")
    articolo.del_gruppo = dati.del_gruppo
    articolo.corretto_a_mano_il = timezone.now()
    articolo.save()
    return _articolo_out(articolo)


@router.post("/scoutshop/catalogo", response={201: ArticoloOut})
def nuovo_articolo(request, dati: ArticoloIn):
    """An item written by hand (DEC-484)."""
    _gestore_catalogo(request)
    return Status(201, _salva_articolo(ArticoloShop(), dati))


@router.put("/scoutshop/catalogo/{articolo_id}", response=ArticoloOut)
def correggi_articolo(request, articolo_id: int, dati: ArticoloIn):
    _gestore_catalogo(request)
    return _salva_articolo(get_object_or_404(ArticoloShop, pk=articolo_id), dati)


class PrezzoCambiato(Schema):
    nome: str
    prima: str
    dopo: str


class NuovoArticolo(Schema):
    nome: str
    categoria: CategoriaShop
    prezzo: Decimal | None = None
    taglie: list[Taglia] = []


class AggiornamentoOut(Schema):
    id: int
    avviato_il: datetime
    finito: bool
    errore: str
    applicato: bool
    # The nightly reading (DEC-501): prices and availability already applied.
    automatico: bool = False
    # The first reading of the site: the catalog was empty (DEC-496).
    primo: bool = False
    # New items and items corrected by hand not seen yet: the number in the menu (DEC-598).
    da_vedere: int = 0
    # Corrected by hand and changed on the site, or no longer there.
    a_mano: list[str] = []
    nuovi: list[NuovoArticolo] = []
    prezzi: list[PrezzoCambiato] = []
    esauriti: list[str] = []
    tolti: list[str] = []


def _aggiornamento_out(a: AggiornamentoCatalogo | None) -> dict | None:
    if a is None:
        return None
    uscita = {
        "id": a.pk,
        "avviato_il": a.avviato_il,
        "finito": a.finito_il is not None,
        "errore": a.errore,
        "applicato": a.applicato_il is not None,
        "automatico": a.automatico,
    }
    if a.finito_il and not a.errore and not a.applicato_il:
        uscita.update(sito.anteprima(a))
    return uscita


@router.get("/scoutshop/aggiornamento", response=AggiornamentoOut | None)
def ultimo_aggiornamento(request):
    _gestore_catalogo(request)
    sito.chiudi_abbandonate()
    return _aggiornamento_out(AggiornamentoCatalogo.objects.first())


@router.post("/scoutshop/aggiornamento", response={202: AggiornamentoOut})
def aggiorna_dal_sito(request):
    """Reads the site in the background (DEC-484): ask again for the preview."""
    _gestore_catalogo(request)
    return Status(202, _aggiornamento_out(sito.avvia(request.auth)))


def _da_guardare(aggiornamento_id: int) -> AggiornamentoCatalogo:
    aggiornamento = get_object_or_404(AggiornamentoCatalogo, pk=aggiornamento_id)
    if aggiornamento.finito_il is None or aggiornamento.errore or aggiornamento.applicato_il:
        raise HttpError(400, "Questa lettura del sito non si può applicare.")
    return aggiornamento


@router.post("/scoutshop/aggiornamento/{aggiornamento_id}/applica", response=AggiornamentoOut)
def applica_aggiornamento(request, aggiornamento_id: int):
    _gestore_catalogo(request)
    aggiornamento = _da_guardare(aggiornamento_id)
    sito.applica(aggiornamento)
    return _aggiornamento_out(aggiornamento)


@router.post("/scoutshop/aggiornamento/{aggiornamento_id}/visto", response=AggiornamentoOut)
def aggiornamento_visto(request, aggiornamento_id: int):
    """Switches the number in the menu off for everybody, without applying (DEC-598)."""
    _gestore_catalogo(request)
    aggiornamento = _da_guardare(aggiornamento_id)
    sito.segna_viste(aggiornamento)
    return _aggiornamento_out(aggiornamento)


# --- Requests ----------------------------------------------------------------------------------


class RichiestaOut(Schema):
    """What everybody may read, the families too: never a word on the stock (DEC-543)."""

    id: int
    # None: the unit's (or the group's) own request (DEC-497).
    persona_id: int | None
    persona: str
    della_unita: bool = False
    unita: str | None
    unita_id: int | None = None
    nome_articolo: str
    link: str
    taglia: str
    quantita: int
    prezzo: Decimal
    totale: Decimal
    stato: StatoRichiesta
    stato_nome: str
    quando_pagare: str
    scadenza_quota: date | None
    # The fee: amount still to pay; None when there is none yet. A fee may be shared by the
    # requests of one person confirmed together (DEC-534): how many are in it.
    da_pagare: Decimal | None
    pagata: bool
    articoli_nella_quota: int = 0
    note: str
    motivo_annullamento: str
    dallo_staff: bool
    creata_il: datetime
    ordine_id: int | None
    puo_annullare: bool  # the family, until confirmed
    # Missing at the shop (DEC-502): since when, and what was chosen ("" = still to choose).
    mancante_il: date | None = None
    scelta_mancante: str = ""
    # How many pieces are missing, or already delivered, when not all (DEC-543).
    pezzi_mancanti: int = 0
    consegnati: int = 0


class ProvenienzaOut(Schema):
    """Where the pieces may come from (DEC-543): how many are free, and what the app proposes."""

    nome_unita: str | None  # the unit's stock; None for the group's own requests
    liberi_unita: int
    liberi_gruppo: int
    da_unita: int
    da_gruppo: int


class RichiestaStaffOut(RichiestaOut):
    dal_deposito: bool = False
    nome_deposito: str = ""
    per_deposito: bool = False
    divisa: bool = False  # a part of a request split between the stock and the order
    del_gruppo: bool = False
    # For a request to confirm, or confirmed and not ordered yet.
    provenienza: ProvenienzaOut | None = None


def _articoli_nella_quota(quota) -> int:
    """How many requests share the fee; one split in parts counts once (DEC-543)."""
    if quota is None:
        return 0
    return len(servizi.riunisci(quota.richieste_shop.exclude(stato=StatoRichiesta.ANNULLATA)))


def _famiglia_out(parti: list[RichiestaShop]) -> dict:
    """One request as the family sees it, also when split between the stock and the order
    (DEC-543): every piece, one state, what is left to pay."""
    prima, vive = parti[0], servizi.valide(parti)
    stato = servizi.stato_per_la_famiglia(parti)
    uscita = _richiesta_out(prima, per_la_famiglia=True)
    quote = {
        r.quota_id: r.quota
        for r in vive
        if r.quota_id and not r.quota.annullata_il and r.stato != StatoRichiesta.ANNULLATA
    }
    mancanti = [r for r in vive if r.stato == StatoRichiesta.CONFERMATA and r.mancante_il]
    consegnati = sum(r.quantita for r in vive if r.stato == StatoRichiesta.CONSEGNATA)
    residuo = sum((q.residuo for q in quote.values()), Decimal("0"))
    uscita.update(
        {
            "quantita": sum(r.quantita for r in vive),
            "prezzo": vive[-1].prezzo,
            "totale": sum((r.totale for r in vive), Decimal("0")),
            "stato": stato,
            "stato_nome": stato.label,
            "da_pagare": residuo if quote else None,
            "pagata": bool(quote) and residuo <= 0 and all(r.quota_id for r in vive),
            "articoli_nella_quota": max(map(_articoli_nella_quota, quote.values()), default=0),
            "motivo_annullamento": (
                vive[0].motivo_annullamento if stato == StatoRichiesta.ANNULLATA else ""
            ),
            "ordine_id": None,
            "mancante_il": mancanti[0].mancante_il if mancanti else None,
            "scelta_mancante": mancanti[0].scelta_mancante if mancanti else "",
            "pezzi_mancanti": sum(r.quantita for r in mancanti),
            "consegnati": consegnati if stato != StatoRichiesta.CONSEGNATA else 0,
        }
    )
    return uscita


def _staff_out(
    r: RichiestaShop, provenienza: dict | None = None, divise: set[int] | None = None
) -> dict:
    if divise is None:
        divisa = r.divisa_da_id is not None or r.parti.exists()
    else:
        divisa = r.divisa_da_id is not None or r.pk in divise
    return {
        **_richiesta_out(r),
        "dal_deposito": r.dal_deposito,
        "nome_deposito": deposito.nome_deposito(r.deposito) if r.dal_deposito else "",
        "per_deposito": r.per_deposito,
        "divisa": divisa,
        "del_gruppo": deposito.del_gruppo(r),
        "provenienza": provenienza,
    }


def _provenienze(richieste: list[RichiestaShop]) -> dict[int, dict]:
    """For what is still to confirm or to order: the free pieces and the proposal. The requests
    to confirm share the pieces, who asked first comes first."""
    aperte = [
        r
        for r in richieste
        if r.stato in servizi.APERTE and not r.per_deposito and r.articolo_id is not None
    ]
    articoli = list({r.articolo_id for r in aperte})
    conti, promessi = deposito.Conti(articoli), deposito.Conti(articoli)
    uscita = {}
    for r in sorted(aperte, key=lambda r: (r.creato_il, r.pk)):
        della_unita = deposito.deposito_di(r.unita)
        liberi = {d: conti.disponibili(r.articolo_id, r.taglia, d) for d in {della_unita, None}}
        if r.stato == StatoRichiesta.INVIATA:
            proposta = deposito.proposta(r, promessi)
            for quantita, da in ((proposta.unita, della_unita), (proposta.gruppo, None)):
                promessi.prenota(r.articolo_id, r.taglia, da, quantita)
        elif r.dal_deposito:
            # Its own booked pieces are free for it.
            suoi = deposito.Conti([r.articolo_id], senza=r.pk)
            liberi = {d: suoi.disponibili(r.articolo_id, r.taglia, d) for d in liberi}
            da_unita = r.deposito_id is not None
            proposta = deposito.DaDove(
                r.quantita if da_unita else 0, 0 if da_unita else min(r.quantita, liberi[None])
            )
        else:
            proposta = deposito.DaDove()
        uscita[r.pk] = {
            "nome_unita": deposito.nome_deposito(della_unita) if della_unita else None,
            "liberi_unita": liberi[della_unita] if della_unita else 0,
            "liberi_gruppo": liberi[None],
            "da_unita": proposta.unita,
            "da_gruppo": proposta.gruppo,
        }
    return uscita


def _richiesta_out(r: RichiestaShop, per_la_famiglia: bool = False) -> dict:
    quota = r.quota if r.quota_id and not r.quota.annullata_il else None
    if r.stato == StatoRichiesta.ANNULLATA:
        quota = None  # no longer part of the fee (DEC-534)
    return {
        "id": r.pk,
        "persona_id": r.persona_id,
        "persona": r.per_chi,
        "della_unita": r.persona_id is None,
        "unita": str(r.unita) if r.unita_id else None,
        "unita_id": r.unita_id,
        "nome_articolo": r.nome_articolo,
        "link": r.articolo.link if r.articolo_id else "",
        "taglia": r.taglia,
        "quantita": r.quantita,
        "prezzo": r.prezzo,
        "totale": r.totale,
        "stato": r.stato,
        "stato_nome": r.get_stato_display(),
        "quando_pagare": r.quando_pagare,
        "scadenza_quota": r.scadenza_quota,
        "da_pagare": quota.residuo if quota else None,
        "pagata": bool(quota and quota.residuo <= 0),
        "articoli_nella_quota": _articoli_nella_quota(quota),
        "note": r.note,
        "motivo_annullamento": r.motivo_annullamento,
        "dallo_staff": r.dallo_staff,
        "creata_il": r.creato_il,
        "ordine_id": r.ordine_id,
        "puo_annullare": per_la_famiglia and r.stato == StatoRichiesta.INVIATA,
        "mancante_il": r.mancante_il if r.stato == StatoRichiesta.CONFERMATA else None,
        "scelta_mancante": r.scelta_mancante,
    }


class PerChi(Schema):
    id: int
    nome: str
    # The branch of their unit, for the catalog's filter; None for the Co.Ca. (DEC-496).
    branca: str | None = None


class MieRichiesteOut(Schema):
    richieste: list[RichiestaOut]
    # Closed for an update (DEC-504): the message the families see, and who may reopen.
    chiuso: bool = False
    messaggio_chiusura: str = ""
    puo_chiudere: bool = False
    # Who the user may ask for: themself (an adult member), their minor children.
    per_chi: list[PerChi]
    # The units whose requests the user handles (staff, capigruppo).
    gestisce: bool


def _per_chi(user) -> list[Persona]:
    propria = policy.persona_di(user)
    candidati = list(policy.tutelati(user))
    if propria is not None:
        candidati.insert(0, propria)
    return [
        p
        for p in candidati
        if policy.puo_chiedere_shop(user, p) and servizi._unita_di(p) is not None
    ]


def _per_chi_out(p: Persona) -> dict:
    unita = servizi._unita_di(p)
    branca = unita.branca if unita is not None else None
    return {
        "id": p.pk,
        "nome": f"{p.nome} {p.cognome}",
        "branca": branca.value if branca and branca != Branca.COCA else None,
    }


@router.get("/scoutshop/mie", response=MieRichiesteOut)
def mie_richieste(request):
    """The family's page: its requests with state, price and fee (DEC-485)."""
    _attiva()
    user = request.auth
    propria = policy.persona_di(user)
    # A request carries the item and its fee: as the fees (DEC-581).
    persone = {p.pk for p in policy.figli_visibili(user, "quote")}
    if propria is not None:
        persone.add(propria.pk)
    richieste = (
        RichiestaShop.objects.filter(persona_id__in=persone)
        .select_related("persona", "unita", "articolo", "quota__tipo")
        .order_by("-creato_il", "pk")
    )
    chiusura = ChiusuraShop.carica()
    return {
        "chiuso": chiusura.chiuso,
        "messaggio_chiusura": _messaggio_chiusura(chiusura) if chiusura.chiuso else "",
        "puo_chiudere": policy.puo_chiudere_shop(user),
        "richieste": [_famiglia_out(parti) for parti in servizi.riunisci(richieste)],
        "per_chi": [_per_chi_out(p) for p in _per_chi(user)],
        "gestisce": policy.unita_shop(user) != set(),
    }


class RichiestaIn(Schema):
    persona_id: int
    articolo_id: int
    taglia: str = ""
    quantita: int = 1
    note: str = ""


@router.post("/scoutshop/richieste", response={201: RichiestaOut})
def nuova_richiesta(request, dati: RichiestaIn):
    """A family for its member, or the staff for a family (DEC-485)."""
    _attiva()
    persona = get_object_or_404(Persona, pk=dati.persona_id)
    articolo = get_object_or_404(ArticoloShop, pk=dati.articolo_id)
    famiglia = policy.puo_chiedere_shop(request.auth, persona)
    staff = not famiglia and policy.puo_gestire_shop(
        request.auth, getattr(servizi._unita_di(persona), "pk", None)
    )
    if not (famiglia or staff):
        raise HttpError(403, "Chiedono i genitori per i figli minorenni e i soci adulti per sé.")
    if not staff:
        _aperto(request)
        limita(request, "scoutshop", LIMITE_FAMIGLIA)
    richiesta = _esegui(
        servizi.chiedi,
        persona=persona,
        articolo=articolo,
        taglia=dati.taglia,
        quantita=dati.quantita,
        utente=request.auth,
        dallo_staff=staff,
        note=dati.note,
    )
    return Status(201, _richiesta_out(richiesta, per_la_famiglia=famiglia))


class CarrelloIn(Schema):
    righe: list[RichiestaIn]


@router.post("/scoutshop/carrello", response={201: list[RichiestaOut]})
def invia_carrello(request, dati: CarrelloIn):
    """The family's cart (DEC-496): one request per line, all or none, for the family's
    members only; the staff is told once per member."""
    _attiva()
    _aperto(request)
    if not dati.righe:
        raise HttpError(400, "Il carrello è vuoto.")
    if len(dati.righe) > 30:
        raise HttpError(400, "Troppi articoli in una volta: al massimo 30.")
    righe = []
    for riga in dati.righe:
        persona = get_object_or_404(Persona, pk=riga.persona_id)
        if not policy.puo_chiedere_shop(request.auth, persona):
            raise HttpError(
                403, "Chiedono i genitori per i figli minorenni e i soci adulti per sé."
            )
        articolo = get_object_or_404(ArticoloShop, pk=riga.articolo_id)
        righe.append(
            {
                "persona": persona,
                "articolo": articolo,
                "taglia": riga.taglia,
                "quantita": riga.quantita,
                "note": riga.note,
            }
        )
    limita(request, "scoutshop", LIMITE_FAMIGLIA)  # a whole cart counts as one
    richieste = _esegui(servizi.chiedi_carrello, righe, request.auth)
    return Status(201, [_famiglia_out([r]) for r in richieste])


@router.delete("/scoutshop/richieste/{richiesta_id}", response=RichiestaOut)
def annulla_mia(request, richiesta_id: int):
    _attiva()
    richiesta = get_object_or_404(RichiestaShop, pk=richiesta_id)
    if not policy.puo_chiedere_shop(request.auth, richiesta.persona):
        raise HttpError(404, "Richiesta non trovata.")
    _esegui(servizi.annulla_dalla_famiglia, richiesta)
    return _richiesta_out(richiesta, per_la_famiglia=True)


# --- The staff ---------------------------------------------------------------------------------


def _da_gestire(request, richiesta_id: int) -> RichiestaShop:
    _attiva()
    richiesta = get_object_or_404(
        RichiestaShop.objects.select_related("persona", "unita", "articolo", "quota"),
        pk=richiesta_id,
    )
    if not policy.puo_gestire_shop(request.auth, richiesta.unita_id):
        raise HttpError(404, "Richiesta non trovata.")
    return richiesta


class SociOut(Schema):
    id: int
    nome: str
    unita: str


class UnitaShop(Schema):
    id: int
    nome: str


class OrdineDaRimborsare(Schema):
    id: int
    data: date
    importo: Decimal
    unita_id: int | None
    mancanti: list[str]
    # The prices of what is missing: what the shop should give back.
    proposta: Decimal


class GestioneOut(Schema):
    richieste: list[RichiestaStaffOut]
    # Orders with items the shop did not have, whose refund is not recorded yet (DEC-502).
    ordini_da_rimborsare: list[OrdineDaRimborsare] = []
    # The members the user may write a request for.
    soci: list[SociOut]
    # The units the user may ask for (DEC-497) and prepare kits for (DEC-498).
    unita: list[UnitaShop] = []
    puo_ordinare_per_il_gruppo: bool
    puo_aggiornare_catalogo: bool


def _unita_gestite(user) -> list[Unita]:
    unita = policy.unita_shop(user)
    attive = Unita.objects.filter(attiva=True)
    if unita is not None:
        attive = attive.filter(pk__in=unita)
    return sorted(attive, key=str)


@router.get("/scoutshop/gestione", response=GestioneOut)
def gestione(request, anche_chiuse: bool = False):
    """The requests of the units the user serves; all of them for the capigruppo."""
    _attiva()
    unita = policy.unita_shop(request.auth)
    if unita == set():
        raise HttpError(403, "Le richieste le gestiscono gli staff e i capigruppo.")
    richieste = RichiestaShop.objects.select_related(
        "persona", "unita__collegata_a", "articolo", "quota", "deposito__collegata_a"
    ).order_by("stato", "creato_il", "pk")
    if unita is not None:
        richieste = richieste.filter(unita_id__in=unita)
    if not anche_chiuse:
        richieste = richieste.exclude(
            stato__in=[StatoRichiesta.CONSEGNATA, StatoRichiesta.ANNULLATA]
        )
    from apps.anagrafica.models import Appartenenza

    appartenenze = Appartenenza.objects.attive().select_related("persona", "unita")
    if unita is not None:
        appartenenze = appartenenze.filter(unita_id__in=unita)
    soci = {
        a.persona_id: {
            "id": a.persona_id,
            "nome": f"{a.persona.cognome} {a.persona.nome}",
            "unita": str(a.unita),
        }
        for a in appartenenze.order_by("persona__cognome", "persona__nome")
    }
    richieste = list(richieste)
    provenienze = _provenienze(richieste)
    divise = set(
        RichiestaShop.objects.filter(divisa_da__in=richieste).values_list("divisa_da_id", flat=True)
    )
    return {
        "richieste": [_staff_out(r, provenienze.get(r.pk), divise) for r in richieste],
        "soci": list(soci.values()),
        "unita": [{"id": u.pk, "nome": str(u)} for u in _unita_gestite(request.auth)],
        "ordini_da_rimborsare": _ordini_da_rimborsare(request.auth),
        "puo_ordinare_per_il_gruppo": unita is None,
        "puo_aggiornare_catalogo": policy.puo_aggiornare_catalogo_shop(request.auth),
    }


def _ordini_da_rimborsare(user) -> list[dict]:
    ordini = (
        OrdineShop.objects.filter(rimborso__isnull=True, mancanti__isnull=False)
        .distinct()
        .order_by("data", "pk")
    )
    uscita = []
    for o in ordini:
        if not policy.puo_gestire_shop(user, o.unita_id):
            continue
        mancanti = list(o.mancanti.all())
        uscita.append(
            {
                "id": o.pk,
                "data": o.data,
                "importo": o.importo,
                "unita_id": o.unita_id,
                "mancanti": [f"{r.nome_articolo} {r.taglia}".strip() for r in mancanti],
                "proposta": servizi.proposta_importo(mancanti),
            }
        )
    return uscita


class RichiestaUnitaIn(Schema):
    unita_id: int | None = None  # None: the group's own (the capigruppo)
    articolo_id: int
    taglia: str = ""
    quantita: int = 1
    note: str = ""
    per_deposito: bool = False  # to fill the unit's, or the group's, stock (DEC-543)


@router.post("/scoutshop/richieste-unita", response={201: RichiestaStaffOut})
def nuova_richiesta_unita(request, dati: RichiestaUnitaIn):
    """What a unit, or the group, needs: confirmed at once, no fee (DEC-497)."""
    _attiva()
    if not policy.puo_chiedere_per_unita_shop(request.auth, dati.unita_id):
        raise HttpError(403, "Per un'unità chiedono il suo staff e i capigruppo.")
    unita = None
    if dati.unita_id is not None:
        unita = get_object_or_404(Unita, pk=dati.unita_id, attiva=True)
    articolo = get_object_or_404(ArticoloShop, pk=dati.articolo_id)
    richiesta = _esegui(
        servizi.chiedi_per_unita,
        unita=unita,
        articolo=articolo,
        taglia=dati.taglia,
        quantita=dati.quantita,
        utente=request.auth,
        note=dati.note,
        per_deposito=dati.per_deposito,
    )
    return Status(201, _staff_out(richiesta))


# --- The list for the order (DEC-500) ----------------------------------------------------------


class PerChiElenco(Schema):
    nome: str
    unita: str
    quantita: int
    della_unita: bool
    mancante_il: date | None = None


class RigaElenco(Schema):
    nome_articolo: str
    taglia: str
    link: str
    categoria: str
    disponibile: bool
    quantita: int
    prezzi: list[Decimal]
    totale: Decimal
    per_chi: list[PerChiElenco]


class DaRicomprare(Schema):
    nome_articolo: str
    taglia: str
    deposito: str
    scorta: int  # the free pieces
    in_arrivo: int
    soglia: int


class ElencoOut(Schema):
    titolo: str
    righe: list[RigaElenco]
    totale: Decimal
    # What is below its threshold in the stocks (DEC-506, DEC-543).
    da_ricomprare: list[DaRicomprare] = []


@router.get("/scoutshop/elenco", response=ElencoOut)
def elenco_per_ordine(request, unita_id: int | None = None):
    """The confirmed requests still to order, by item and size: of one unit, or of every unit
    the user handles (for the capigruppo the whole group, its own requests too)."""
    _attiva()
    gestite = policy.unita_shop(request.auth)
    if gestite == set():
        raise HttpError(403, "L'elenco lo vedono gli staff e i capigruppo.")
    richieste = (
        RichiestaShop.objects.filter(stato=StatoRichiesta.CONFERMATA)
        .exclude(scelta_mancante=SceltaMancante.ANNULLA)  # not to order (DEC-502)
        .select_related("persona", "unita", "articolo")
    )
    if unita_id is not None:
        if not policy.puo_gestire_shop(request.auth, unita_id):
            raise HttpError(404, "Unità non trovata.")
        unita = get_object_or_404(Unita, pk=unita_id)
        richieste = richieste.filter(unita_id=unita_id)
        titolo = str(unita)
    elif gestite is not None:
        richieste = richieste.filter(unita_id__in=gestite)
        titolo = "Le tue unità"
    else:
        titolo = "Tutto il gruppo"
    righe_elenco = servizi.elenco_per_ordine(list(richieste))
    return {
        "titolo": titolo,
        "righe": righe_elenco,
        "totale": sum((r["totale"] for r in righe_elenco), Decimal("0")),
        "da_ricomprare": deposito.da_ricomprare(gestite if unita_id is None else {unita_id}),
    }


class DaDoveIn(Schema):
    """The pieces taken from the stocks; the rest is to order (DEC-543)."""

    unita: int = 0
    gruppo: int = 0


def _da_dove(dati: DaDoveIn | None) -> deposito.DaDove | None:
    return None if dati is None else deposito.DaDove(dati.unita, dati.gruppo)


class ConfermaIn(Schema):
    quando_pagare: str  # SUBITO, CONSEGNA
    scadenza: date | None = None
    prezzo: Decimal | None = None
    da_dove: DaDoveIn | None = None


@router.post("/scoutshop/richieste/{richiesta_id}/conferma", response=RichiestaStaffOut)
def conferma(request, richiesta_id: int, dati: ConfermaIn):
    richiesta = _da_gestire(request, richiesta_id)
    _esegui(
        servizi.conferma,
        richiesta,
        utente=request.auth,
        quando_pagare=dati.quando_pagare,
        scadenza=dati.scadenza,
        prezzo=dati.prezzo,
        da_dove=_da_dove(dati.da_dove),
    )
    return _staff_out(richiesta)


@router.post("/scoutshop/richieste/{richiesta_id}/provenienza", response=list[RichiestaStaffOut])
def cambia_provenienza(request, richiesta_id: int, dati: DaDoveIn):
    """From the stock or to order, chosen again after the confirmation (DEC-543)."""
    richiesta = _da_gestire(request, richiesta_id)
    parti = _esegui(deposito.cambia_provenienza, richiesta, _da_dove(dati))
    return [_staff_out(r) for r in parti]


class DaConfermare(Schema):
    id: int
    prezzo: Decimal | None = None
    da_dove: DaDoveIn | None = None


class ConfermaMolteIn(Schema):
    richieste: list[DaConfermare]
    quando_pagare: str  # SUBITO, CONSEGNA
    scadenza: date | None = None


@router.post("/scoutshop/conferme", response=list[RichiestaStaffOut])
def conferma_molte(request, dati: ConfermaMolteIn):
    """Several at once: one fee per person, one message per family (DEC-534). Every part of
    those split between the stock and the order is in the answer (DEC-543)."""
    ids = list(dict.fromkeys(r.id for r in dati.richieste))
    richieste = [_da_gestire(request, i) for i in ids]
    parti = _esegui(
        servizi.conferma_molte,
        richieste,
        utente=request.auth,
        quando_pagare=dati.quando_pagare,
        scadenza=dati.scadenza,
        prezzi={r.id: r.prezzo for r in dati.richieste},
        da_dove={r.id: _da_dove(r.da_dove) for r in dati.richieste},
    )
    return [_staff_out(r) for r in parti]


class MotivoIn(Schema):
    motivo: str


@router.post("/scoutshop/richieste/{richiesta_id}/annulla", response=RichiestaStaffOut)
def annulla(request, richiesta_id: int, dati: MotivoIn):
    richiesta = _da_gestire(request, richiesta_id)
    _esegui(servizi.annulla, richiesta, dati.motivo)
    return _staff_out(richiesta)


class PrezzoIn(Schema):
    prezzo: Decimal
    motivo: str


@router.post("/scoutshop/richieste/{richiesta_id}/prezzo", response=RichiestaStaffOut)
def cambia_prezzo(request, richiesta_id: int, dati: PrezzoIn):
    richiesta = _da_gestire(request, richiesta_id)
    _esegui(servizi.cambia_prezzo, richiesta, dati.prezzo, dati.motivo)
    return _staff_out(richiesta)


@router.post("/scoutshop/richieste/{richiesta_id}/mancante", response=RichiestaStaffOut)
def mancante(request, richiesta_id: int):
    """The shop has not got it, also after the order (DEC-502)."""
    richiesta = _da_gestire(request, richiesta_id)
    _esegui(servizi.segna_mancante, richiesta)
    return _staff_out(richiesta)


class SceltaIn(Schema):
    scelta: SceltaMancante


@router.post("/scoutshop/richieste/{richiesta_id}/scelta", response=RichiestaOut)
def scelta_mancante(request, richiesta_id: int, dati: SceltaIn):
    """Wait or cancel an item missing at the shop: the family, or the staff for it (DEC-502)."""
    _attiva()
    richiesta = get_object_or_404(
        RichiestaShop.objects.select_related("persona", "unita", "articolo", "quota"),
        pk=richiesta_id,
    )
    famiglia = richiesta.persona_id is not None and policy.puo_chiedere_shop(
        request.auth, richiesta.persona
    )
    if not famiglia and not policy.puo_gestire_shop(request.auth, richiesta.unita_id):
        raise HttpError(404, "Richiesta non trovata.")
    if not famiglia:
        _esegui(servizi.scegli_mancante, richiesta, dati.scelta, dalla_famiglia=False)
        richiesta.refresh_from_db()
        return _richiesta_out(richiesta)
    # The family sees one request: its choice is for the parts missing at the shop (DEC-543).
    mancanti = [
        r
        for r in servizi._parti(richiesta)
        if r.stato == StatoRichiesta.CONFERMATA and r.mancante_il
    ]
    with transaction.atomic():
        for parte in mancanti or [richiesta]:
            _esegui(servizi.scegli_mancante, parte, dati.scelta, dalla_famiglia=True)
    return _famiglia_out(servizi._parti(richiesta))


@router.post("/scoutshop/richieste/{richiesta_id}/pronta", response=RichiestaStaffOut)
def pronta(request, richiesta_id: int):
    richiesta = _da_gestire(request, richiesta_id)
    _esegui(servizi.segna_pronta, richiesta)
    return _staff_out(richiesta)


@router.post("/scoutshop/richieste/{richiesta_id}/consegnata", response=RichiestaStaffOut)
def consegnata(request, richiesta_id: int):
    richiesta = _da_gestire(request, richiesta_id)
    _esegui(servizi.consegna, richiesta, request.auth)
    return _staff_out(richiesta)


class RichiesteIn(Schema):
    richieste: list[int]


@router.post("/scoutshop/pronte", response=list[RichiestaStaffOut])
def pronte(request, dati: RichiesteIn):
    """Several ready at once, one message per family (DEC-544)."""
    richieste = [_da_gestire(request, i) for i in dict.fromkeys(dati.richieste)]
    _esegui(servizi.segna_pronte, richieste)
    return [_staff_out(r) for r in richieste]


@router.post("/scoutshop/consegne", response=list[RichiestaStaffOut])
def consegne(request, dati: RichiesteIn):
    """Several delivered at once, one message per family (DEC-544)."""
    richieste = [_da_gestire(request, i) for i in dict.fromkeys(dati.richieste)]
    _esegui(servizi.consegna_molte, richieste, request.auth)
    return [_staff_out(r) for r in richieste]


class OrdineIn(Schema):
    richieste: list[int]
    data: date
    importo: Decimal
    cassa_id: int
    # True: the group's order, several units together (the capigruppo).
    del_gruppo: bool = False
    giustificativo: str = ""


class OrdineOut(Schema):
    id: int
    data: date
    importo: Decimal
    richieste: int


@router.post("/scoutshop/ordini", response={201: OrdineOut})
def ordina(request, dati: OrdineIn):
    """Confirmed requests ordered at once; the outflow is the amount paid (DEC-488)."""
    from apps.cassa.models import CASSE_DI_GRUPPO, Cassa
    from apps.cassa.servizi import giustificativo_da_testo

    _attiva()
    richieste = list(
        RichiestaShop.objects.filter(pk__in=dati.richieste).select_related("unita", "persona")
    )
    if len(richieste) != len(set(dati.richieste)) or not richieste:
        raise HttpError(404, "Richiesta non trovata.")
    if not all(policy.puo_gestire_shop(request.auth, r.unita_id) for r in richieste):
        raise HttpError(404, "Richiesta non trovata.")
    unita_richieste = {r.unita_id for r in richieste}
    if dati.del_gruppo:
        if policy.unita_shop(request.auth) is not None:
            raise HttpError(403, "Gli ordini del gruppo li fanno i capigruppo.")
        unita = None
    else:
        if len(unita_richieste) > 1:
            raise HttpError(400, "Richieste di più unità: fai un ordine del gruppo.")
        unita = richieste[0].unita
    cassa = get_object_or_404(Cassa, pk=dati.cassa_id, attiva=True)
    # A unit's order: its cash box, or a group account for the unit (DEC-488).
    if unita is not None and not (
        cassa.tipo in CASSE_DI_GRUPPO or cassa.unita_id in servizi_coppia(unita.pk)
    ):
        raise HttpError(400, "Scegli la cassa dell'unità o il conto del gruppo.")
    file = _esegui(giustificativo_da_testo, dati.giustificativo)
    ordine = _esegui(
        servizi.ordina,
        richieste,
        unita=unita,
        data=dati.data,
        importo=dati.importo,
        cassa=cassa,
        utente=request.auth,
        giustificativo=file,
    )
    return Status(
        201,
        {
            "id": ordine.pk,
            "data": ordine.data,
            "importo": ordine.importo,
            "richieste": len(richieste),
        },
    )


class RimborsoIn(Schema):
    importo: Decimal
    data: date
    cassa_id: int


@router.post("/scoutshop/ordini/{ordine_id}/rimborso", response=OrdineOut)
def rimborso_ordine(request, ordine_id: int, dati: RimborsoIn):
    """What the shop gave back for the missing items: a negative outflow (DEC-502)."""
    from apps.cassa.models import CASSE_DI_GRUPPO, Cassa

    _attiva()
    ordine = get_object_or_404(OrdineShop, pk=ordine_id)
    if not policy.puo_gestire_shop(request.auth, ordine.unita_id):
        raise HttpError(404, "Ordine non trovato.")
    cassa = get_object_or_404(Cassa, pk=dati.cassa_id, attiva=True)
    if ordine.unita_id is not None and not (
        cassa.tipo in CASSE_DI_GRUPPO or cassa.unita_id in servizi_coppia(ordine.unita_id)
    ):
        raise HttpError(400, "Scegli la cassa dell'unità o il conto del gruppo.")
    _esegui(
        servizi.rimborso_dallo_shop,
        ordine,
        importo=dati.importo,
        data=dati.data,
        cassa=cassa,
        utente=request.auth,
    )
    return {
        "id": ordine.pk,
        "data": ordine.data,
        "importo": ordine.importo,
        "richieste": ordine.richieste.count(),
    }


def servizi_coppia(unita_id: int) -> set[int]:
    from apps.cassa.servizi import coppia

    return coppia(unita_id)


@router.get("/scoutshop/casse", response=list[PerChi])
def casse_per_ordinare(request, del_gruppo: bool = False, unita_id: int | None = None):
    """The boxes an order may be paid from: the unit's cash box and the group's accounts; for
    the group's order every active box."""
    from apps.cassa.models import CASSE_DI_GRUPPO, Cassa

    _attiva()
    if policy.unita_shop(request.auth) == set():
        raise HttpError(403, "Gli ordini li fanno gli staff e i capigruppo.")
    casse = Cassa.objects.filter(attiva=True)
    if not del_gruppo:
        if unita_id is None or not policy.puo_gestire_shop(request.auth, unita_id):
            raise HttpError(404, "Unità non trovata.")
        casse = casse.filter(Q(tipo__in=CASSE_DI_GRUPPO) | Q(unita_id__in=servizi_coppia(unita_id)))
    return [{"id": c.pk, "nome": c.nome} for c in casse]


# --- Kits (DEC-498, DEC-499) -------------------------------------------------------------------


class VoceOut(Schema):
    id: int
    nome: str
    categoria: CategoriaShop
    # Its versions: the shop's items, only those still on the catalog.
    articoli: list[ArticoloOut]
    # A version of text only, bought elsewhere (DEC-508).
    alternativa: str = ""


class RigaKitOut(Schema):
    # An item, or a generic item whose version the family chooses (DEC-505).
    articolo: ArticoloOut | None = None
    voce: VoceOut | None = None
    # Or text only, a reminder to tick (DEC-508).
    testo: str = ""
    quantita: int
    facoltativo: bool


class KitOut(Schema):
    id: int
    nome: str
    descrizione: str
    unita_id: int | None
    branca: str
    # Whose kit: the unit's name, "Branca E/G", "Gruppo".
    di_chi: str
    per_chi_entra: bool
    righe: list[RigaKitOut]
    # For the family: the members it is for, and those it is shown first to (DEC-499).
    per: list[int] = []
    in_evidenza: list[int] = []


NOMI_BRANCA = {"LC": "L/C", "EG": "E/G", "RS": "R/S"}


def _voce_out(voce: VoceShop, tutti: bool = False) -> dict:
    articoli = voce.articoli.all() if tutti else voce.articoli.filter(attivo=True)
    return {
        "id": voce.pk,
        "nome": voce.nome,
        "categoria": voce.categoria,
        "articoli": [_articolo_out(a) for a in articoli.order_by("nome")],
        "alternativa": voce.alternativa,
    }


def _kit_out(kit: KitShop, per: list[int] | None = None, in_evidenza=None) -> dict:
    if kit.unita_id:
        di_chi = str(kit.unita)
    elif kit.branca:
        di_chi = f"Branca {NOMI_BRANCA.get(kit.branca, kit.branca)}"
    else:
        di_chi = "Gruppo"
    return {
        "id": kit.pk,
        "nome": kit.nome,
        "descrizione": kit.descrizione,
        "unita_id": kit.unita_id,
        "branca": kit.branca,
        "di_chi": di_chi,
        "per_chi_entra": kit.per_chi_entra,
        "righe": [
            {
                "articolo": _articolo_out(r.articolo) if r.articolo_id else None,
                "voce": _voce_out(r.voce) if r.voce_id else None,
                "testo": r.testo,
                "quantita": r.quantita,
                "facoltativo": r.facoltativo,
            }
            for r in kit.righe.select_related("articolo", "voce")
        ],
        "per": per or [],
        "in_evidenza": in_evidenza or [],
    }


@router.get("/scoutshop/kit", response=list[KitOut])
def kit_per_la_famiglia(request):
    """The kits for the members the user asks for: of their unit, branch and group; the ones
    for who enters first, for a member who entered this year (DEC-498, DEC-499)."""
    _attiva()
    _aperto(request)
    kit: dict[int, KitShop] = {}
    per: dict[int, list[int]] = {}
    evidenza: dict[int, list[int]] = {}
    for persona in _per_chi(request.auth):
        nuovo = servizi.entrato_quest_anno(persona)
        for k in servizi.kit_della_persona(persona).select_related("unita"):
            kit[k.pk] = k
            per.setdefault(k.pk, []).append(persona.pk)
            if k.per_chi_entra and nuovo:
                evidenza.setdefault(k.pk, []).append(persona.pk)
    ordinati = sorted(kit.values(), key=lambda k: (k.pk not in evidenza, k.nome))
    return [_kit_out(k, per[k.pk], evidenza.get(k.pk)) for k in ordinati]


@router.get("/scoutshop/kit/gestione", response=list[KitOut])
def kit_da_gestire(request):
    """The kits the user may change: of their units; every kit for the capigruppo."""
    _attiva()
    unita = policy.unita_shop(request.auth)
    if unita == set():
        raise HttpError(403, "I kit li preparano gli staff e i capigruppo.")
    kit = KitShop.objects.select_related("unita")
    if unita is not None:
        kit = kit.filter(unita_id__in=unita)
    return [_kit_out(k) for k in kit]


class RigaKitIn(Schema):
    # One of the two (DEC-505).
    articolo_id: int | None = None
    voce_id: int | None = None
    testo: str = ""
    quantita: int = 1
    facoltativo: bool = False


class KitIn(Schema):
    nome: str
    descrizione: str = ""
    unita_id: int | None = None
    branca: str = ""
    per_chi_entra: bool = False
    righe: list[RigaKitIn]


def _salva_kit(request, kit: KitShop, dati: KitIn) -> KitShop:
    if not policy.puo_gestire_kit_shop(request.auth, dati.unita_id):
        raise HttpError(403, "I kit di una branca o del gruppo li preparano i capigruppo.")
    unita = None
    if dati.unita_id is not None:
        unita = get_object_or_404(Unita, pk=dati.unita_id, attiva=True)
    articoli = ArticoloShop.objects.in_bulk([r.articolo_id for r in dati.righe if r.articolo_id])
    voci = VoceShop.objects.in_bulk([r.voce_id for r in dati.righe if r.voce_id])
    if any(r.articolo_id and r.articolo_id not in articoli for r in dati.righe):
        raise HttpError(404, "Articolo non trovato.")
    if any(r.voce_id and r.voce_id not in voci for r in dati.righe):
        raise HttpError(404, "Voce non trovata.")
    righe = [
        {
            "articolo": articoli.get(r.articolo_id) if r.articolo_id else None,
            "voce": voci.get(r.voce_id) if r.voce_id else None,
            "testo": r.testo,
            "quantita": r.quantita,
            "facoltativo": r.facoltativo,
        }
        for r in dati.righe
    ]
    return _esegui(
        servizi.salva_kit,
        kit,
        nome=dati.nome,
        descrizione=dati.descrizione,
        unita=unita,
        branca=dati.branca,
        per_chi_entra=dati.per_chi_entra,
        righe=righe,
        utente=request.auth,
    )


def _kit_da_cambiare(request, kit_id: int) -> KitShop:
    _attiva()
    kit = get_object_or_404(KitShop.objects.select_related("unita"), pk=kit_id)
    if not policy.puo_gestire_kit_shop(request.auth, kit.unita_id):
        raise HttpError(404, "Kit non trovato.")
    return kit


@router.post("/scoutshop/kit", response={201: KitOut})
def nuovo_kit(request, dati: KitIn):
    _attiva()
    return Status(201, _kit_out(_salva_kit(request, KitShop(), dati)))


@router.put("/scoutshop/kit/{kit_id}", response=KitOut)
def cambia_kit(request, kit_id: int, dati: KitIn):
    kit = _kit_da_cambiare(request, kit_id)
    return _kit_out(_salva_kit(request, kit, dati))


@router.delete("/scoutshop/kit/{kit_id}", response={204: None})
def togli_kit(request, kit_id: int):
    _kit_da_cambiare(request, kit_id).delete()
    return Status(204, None)


# --- Closed for an update (DEC-504) -----------------------------------------------------------


class ChiusuraOut(Schema):
    chiuso: bool
    nota: str
    chiuso_il: datetime | None
    chiuso_da: str


class ChiusuraIn(Schema):
    chiuso: bool
    nota: str = ""


def _chiusura_out(c: ChiusuraShop) -> dict:
    persona = policy.persona_di(c.chiuso_da) if c.chiuso_da_id else None
    return {
        "chiuso": c.chiuso,
        "nota": c.nota,
        "chiuso_il": c.chiuso_il,
        "chiuso_da": f"{persona.nome} {persona.cognome}" if persona else "",
    }


@router.get("/scoutshop/chiusura", response=ChiusuraOut)
def chiusura(request):
    _attiva()
    if not policy.puo_chiudere_shop(request.auth):
        raise HttpError(403, "Lo ScoutShop lo chiudono gli staff e i capigruppo.")
    return _chiusura_out(ChiusuraShop.carica())


@router.put("/scoutshop/chiusura", response=ChiusuraOut)
def chiudi_o_riapri(request, dati: ChiusuraIn):
    """Closed for an update, or open again; only by hand (DEC-504)."""
    _attiva()
    if not policy.puo_chiudere_shop(request.auth):
        raise HttpError(403, "Lo ScoutShop lo chiudono gli staff e i capigruppo.")
    c = ChiusuraShop.carica()
    c.chiuso = dati.chiuso
    c.nota = dati.nota.strip()[:300] if dati.chiuso else ""
    if dati.chiuso:
        c.chiuso_il, c.chiuso_da = timezone.now(), request.auth
    else:
        c.chiuso_il, c.chiuso_da = None, None
    c.save()
    return _chiusura_out(c)


# --- The site's categories (DEC-509) ------------------------------------------------------------


class CategoriaSitoOut(Schema):
    codice_sito: int
    nome: str
    genitore: int | None
    livello: int
    attiva: bool
    categoria: CategoriaShop
    fissa: bool
    sul_sito: bool
    # The category switched on that already brings this one's products, if any.
    compresa_in: str


class CategoriaSitoIn(Schema):
    attiva: bool
    categoria: CategoriaShop


def _categorie_out() -> list[dict]:
    """In the site's tree order: each category followed by its subcategories."""
    tutte = list(CategoriaSitoShop.objects.all())
    per_codice = {c.codice_sito: c for c in tutte}
    figli: dict[int | None, list[CategoriaSitoShop]] = {}
    for c in tutte:
        padre = c.genitore if c.genitore in per_codice else None
        figli.setdefault(padre, []).append(c)
    uscita: list[dict] = []

    def aggiungi(padre: int | None, livello: int, compresa_in: str) -> None:
        for c in sorted(figli.get(padre, []), key=lambda c: c.nome.lower()):
            attiva = c.attiva or c.codice_sito in sito.FISSE
            uscita.append(
                {
                    "codice_sito": c.codice_sito,
                    "nome": c.nome,
                    "genitore": c.genitore,
                    "livello": livello,
                    "attiva": attiva,
                    "categoria": sito.FISSE.get(c.codice_sito, c.categoria),
                    "fissa": c.codice_sito in sito.FISSE,
                    "sul_sito": c.sul_sito,
                    "compresa_in": compresa_in,
                }
            )
            aggiungi(c.codice_sito, livello + 1, compresa_in or (c.nome if attiva else ""))

    aggiungi(None, 0, "")
    return uscita


@router.get("/scoutshop/categorie-sito", response=list[CategoriaSitoOut])
def categorie_sito(request):
    _gestore_catalogo(request)
    return _categorie_out()


@router.post("/scoutshop/categorie-sito/leggi", response=list[CategoriaSitoOut])
def leggi_categorie_sito(request):
    """The list of categories read again from the site: one or two requests."""
    _gestore_catalogo(request)
    try:
        sito.leggi_categorie()
    except (requests.RequestException, ValueError, KeyError) as errore:
        raise HttpError(
            502, "Il sito dello ScoutShop non ha risposto: riprova più tardi."
        ) from errore
    return _categorie_out()


@router.put("/scoutshop/categorie-sito/{codice}", response=list[CategoriaSitoOut])
def cambia_categoria_sito(request, codice: int, dati: CategoriaSitoIn):
    """On or off, and its tab. The two fixed ones stay as they are (DEC-509)."""
    _gestore_catalogo(request)
    categoria = get_object_or_404(CategoriaSitoShop, codice_sito=codice)
    if codice in sito.FISSE:
        raise HttpError(400, "Uniforme e Distintivi si leggono sempre.")
    categoria.attiva = dati.attiva
    categoria.categoria = dati.categoria
    categoria.save(update_fields=["attiva", "categoria"])
    return _categorie_out()


# --- Generic items (DEC-505) ------------------------------------------------------------------


@router.get("/scoutshop/voci", response=list[VoceOut])
def voci(request, tutti: bool = False):
    """The generic items with their versions still on the catalog; every version for who
    keeps the catalog."""
    _attiva()
    gestore = tutti and policy.puo_aggiornare_catalogo_shop(request.auth)
    if not gestore:
        _aperto(request)
    uscita = [_voce_out(v, gestore) for v in VoceShop.objects.prefetch_related("articoli")]
    return uscita if gestore else [v for v in uscita if v["articoli"]]


class VoceIn(Schema):
    nome: str
    categoria: CategoriaShop
    articoli: list[int]
    alternativa: str = ""


def _salva_voce(request, voce: VoceShop, dati: VoceIn) -> dict:
    _gestore_catalogo(request)
    articoli = list(ArticoloShop.objects.filter(pk__in=dati.articoli))
    if len(articoli) != len(set(dati.articoli)):
        raise HttpError(404, "Articolo non trovato.")
    _esegui(
        servizi.salva_voce,
        voce,
        nome=dati.nome,
        categoria=dati.categoria,
        articoli=articoli,
        alternativa=dati.alternativa,
    )
    return _voce_out(voce, tutti=True)


@router.post("/scoutshop/voci", response={201: VoceOut})
def nuova_voce(request, dati: VoceIn):
    return Status(201, _salva_voce(request, VoceShop(), dati))


@router.put("/scoutshop/voci/{voce_id}", response=VoceOut)
def cambia_voce(request, voce_id: int, dati: VoceIn):
    return _salva_voce(request, get_object_or_404(VoceShop, pk=voce_id), dati)


@router.delete("/scoutshop/voci/{voce_id}", response={204: None})
def togli_voce(request, voce_id: int):
    _gestore_catalogo(request)
    _esegui(servizi.togli_voce, get_object_or_404(VoceShop, pk=voce_id))
    return Status(204, None)
