"""The stock of the ScoutShop items (DEC-543, from the group's own items of DEC-506): one of the
group and one for each unit, two linked units of the same branch sharing theirs. Counted by
item and size as the sum of `MovimentoScorta`.

A request confirmed from the stock books its pieces until the delivery: what is available is
what the stock holds less what is booked. When the pieces are not enough the request is split
in parts, one row each (`RichiestaShop.divisa_da`); the family always sees one.

Every change locks the items first (`blocca`), so two capi never book the same piece.
"""

from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum

from apps.organizzazione.models import TipoUnita, Unita

from .models import (
    ArticoloShop,
    MovimentoScorta,
    RichiestaShop,
    SceltaMancante,
    SogliaScorta,
    StatoRichiesta,
)

PRENOTATE = (StatoRichiesta.CONFERMATA, StatoRichiesta.PRONTA)
IN_ARRIVO = (StatoRichiesta.ORDINATA, StatoRichiesta.PRONTA)
MASSIMO = 9999
GRUPPO = "Gruppo"


# --- Which stock ------------------------------------------------------------------------------


def deposito_di(unita: Unita | None) -> Unita | None:
    """The unit whose name the stock is kept under; None = the group's, also for the Co.Ca.
    Two linked units of the same branch have one, under the first created."""
    if unita is None or unita.tipo == TipoUnita.COMUNITA_CAPI:
        return None
    altra = unita.collegata_a
    if altra is not None and altra.branca == unita.branca and altra.pk < unita.pk:
        return altra
    return unita


def nome_deposito(unita: Unita | None) -> str:
    if unita is None:
        return GRUPPO
    altra = unita.collegata_a
    if altra is not None and altra.branca == unita.branca:
        return f"{unita} e {altra}"
    return str(unita)


def depositi() -> list[Unita | None]:
    """The group's, then the active units'; a closed unit's as long as it holds something."""
    pieni = {u for (_, _, u), n in Conti().pezzi.items() if n and u is not None}
    unita = {
        d.pk: d
        for u in Unita.objects.select_related("collegata_a").exclude(tipo=TipoUnita.COMUNITA_CAPI)
        if (u.attiva or u.pk in pieni) and (d := deposito_di(u)) is not None
    }
    return [None, *sorted(unita.values(), key=str)]


# --- What it holds ----------------------------------------------------------------------------

Chiave = tuple[int, str, int | None]  # item, size, unit (None = the group)


class Conti:
    """What every stock holds and has booked, read at once. `senza`: a request whose own
    booking does not count, because it is about to be assigned again."""

    def __init__(self, articoli: list[int] | None = None, senza: int | None = None) -> None:
        movimenti = MovimentoScorta.objects.order_by()
        richieste = RichiestaShop.objects.order_by().filter(
            dal_deposito=True, stato__in=PRENOTATE, articolo__isnull=False
        )
        if articoli is not None:
            movimenti = movimenti.filter(articolo_id__in=articoli)
            richieste = richieste.filter(articolo_id__in=articoli)
        if senza is not None:
            richieste = richieste.exclude(pk=senza)
        self.pezzi: dict[Chiave, int] = {
            (a, t, u): n
            for a, t, u, n in movimenti.values_list("articolo_id", "taglia", "unita_id").annotate(
                n=Sum("quantita")
            )
        }
        self.prenotati: dict[Chiave, int] = {
            (a, t, u): n
            for a, t, u, n in richieste.values_list(
                "articolo_id", "taglia", "deposito_id"
            ).annotate(n=Sum("quantita"))
        }

    def disponibili(self, articolo_id: int | None, taglia: str, unita: Unita | None) -> int:
        if articolo_id is None:
            return 0
        chiave = (articolo_id, taglia, unita.pk if unita else None)
        return max(0, self.pezzi.get(chiave, 0) - self.prenotati.get(chiave, 0))

    def prenota(self, articolo_id: int, taglia: str, unita: Unita | None, quantita: int) -> None:
        chiave = (articolo_id, taglia, unita.pk if unita else None)
        self.prenotati[chiave] = self.prenotati.get(chiave, 0) + quantita

    def in_deposito(self, articolo_id: int) -> bool:
        """Something available in any stock: said to the families for the group's own items."""
        return any(
            n - self.prenotati.get(chiave, 0) > 0
            for chiave, n in self.pezzi.items()
            if chiave[0] == articolo_id
        )


def blocca(articoli) -> None:
    """Locks the items, always in the same order, until the end of the transaction."""
    ids = {a for a in articoli if a is not None}
    list(ArticoloShop.objects.select_for_update().filter(pk__in=ids).order_by("pk"))


# --- A request served from the stock ----------------------------------------------------------


@dataclass(frozen=True)
class DaDove:
    """How many pieces from the unit's stock and from the group's; the rest is to order."""

    unita: int = 0
    gruppo: int = 0


def proposta(richiesta: RichiestaShop, conti: Conti) -> DaDove:
    """The unit's stock first, then the group's (DEC-543)."""
    deposito = deposito_di(richiesta.unita)
    da_unita = 0
    if deposito is not None:
        libere = conti.disponibili(richiesta.articolo_id, richiesta.taglia, deposito)
        da_unita = min(richiesta.quantita, libere)
    libere = conti.disponibili(richiesta.articolo_id, richiesta.taglia, None)
    return DaDove(da_unita, min(richiesta.quantita - da_unita, libere))


def del_gruppo(richiesta: RichiestaShop) -> bool:
    """The group's own item (DEC-506)."""
    return richiesta.articolo_id is not None and richiesta.articolo.del_gruppo


def _copia(richiesta: RichiestaShop) -> RichiestaShop:
    campi = {
        f.attname: getattr(richiesta, f.attname)
        for f in RichiestaShop._meta.concrete_fields
        if not f.primary_key
    }
    nuova = RichiestaShop(**campi)
    nuova.divisa_da_id = richiesta.divisa_da_id or richiesta.pk
    return nuova


def assegna(richiesta: RichiestaShop, da_dove: DaDove | None, conti: Conti) -> list[RichiestaShop]:
    """The request's pieces taken from the stocks and the rest to order: the parts, the first
    being the request itself, for the caller to save. Without a choice, a shop's item is all
    to order (as before the stock) and the group's own follows the proposal: it is never
    ordered one by one, what is missing waits for the next bulk purchase (DEC-506)."""
    proprio = del_gruppo(richiesta)
    if da_dove is None:
        da_dove = proposta(richiesta, conti) if proprio else DaDove()
    deposito = deposito_di(richiesta.unita)
    if da_dove.unita < 0 or da_dove.gruppo < 0:
        raise ValidationError("I pezzi dal deposito non possono essere negativi.")
    if da_dove.unita + da_dove.gruppo > richiesta.quantita:
        raise ValidationError(
            f"Per {richiesta.nome_articolo} hai scelto dal deposito più pezzi di quelli chiesti."
        )
    parti: list[tuple[int, bool, Unita | None]] = []
    for quantita, da in ((da_dove.unita, deposito), (da_dove.gruppo, None)):
        if not quantita:
            continue
        if quantita > conti.disponibili(richiesta.articolo_id, richiesta.taglia, da):
            raise ValidationError(
                f"{richiesta.nome_articolo} {richiesta.taglia}".strip()
                + ": nel deposito non ci sono abbastanza pezzi liberi. Ricarica la pagina e "
                "scegli di nuovo."
            )
        conti.prenota(richiesta.articolo_id, richiesta.taglia, da, quantita)
        parti.append((quantita, True, da))
    resto = richiesta.quantita - da_dove.unita - da_dove.gruppo
    if resto and proprio:
        # It waits in the group's stock, in one row with what is already there.
        conti.prenota(richiesta.articolo_id, richiesta.taglia, None, resto)
        if da_dove.gruppo:
            parti.pop()
        parti.append((da_dove.gruppo + resto, True, None))
    elif resto:
        parti.append((resto, False, None))
    righe = [richiesta, *(_copia(richiesta) for _ in parti[1:])]
    for riga, (quantita, dal_deposito, da) in zip(righe, parti, strict=True):
        riga.quantita = quantita
        riga.dal_deposito = dal_deposito
        riga.deposito = da
        if dal_deposito:
            riga.mancante_il = riga.promemoria_mancante_il = None
            riga.scelta_mancante = ""
    return righe


def salva(righe: list[RichiestaShop]) -> None:
    """The parts, asked for on the day of the request they come from."""
    for riga in righe:
        nuova = riga.pk is None
        riga.save()
        if nuova:
            riga.creato_il = riga.divisa_da.creato_il
            RichiestaShop.objects.filter(pk=riga.pk).update(creato_il=riga.creato_il)


@transaction.atomic
def cambia_provenienza(richiesta: RichiestaShop, da_dove: DaDove) -> list[RichiestaShop]:
    """Chosen again after the confirmation, for instance for an item missing at the shop."""
    blocca([richiesta.articolo_id])
    richiesta.refresh_from_db(fields=["stato", "quantita", "scelta_mancante"])
    if richiesta.stato != StatoRichiesta.CONFERMATA:
        raise ValidationError(
            "Da dove prendere i pezzi si sceglie prima dell'ordine e prima che sia pronta."
        )
    if richiesta.per_deposito:
        raise ValidationError("Questa richiesta serve a riempire il deposito: si ordina.")
    if richiesta.scelta_mancante == SceltaMancante.ANNULLA:
        raise ValidationError("La famiglia ha scelto di annullarla: annulla la richiesta.")
    righe = assegna(richiesta, da_dove, Conti([richiesta.articolo_id], senza=richiesta.pk))
    salva(righe)
    return righe


def pezzi(articolo: ArticoloShop, taglia: str = "", unita: Unita | None = None) -> int:
    """What the stock holds, booked pieces included."""
    return Conti([articolo.pk]).pezzi.get((articolo.pk, taglia, unita.pk if unita else None), 0)


def controlla_pezzi(*richieste: RichiestaShop) -> None:
    """The pieces are really there, for all of them together: a count by hand may have taken
    away booked ones."""
    servono: dict[tuple, int] = {}
    for r in richieste:
        chiave = (r.articolo, r.taglia, r.deposito)
        servono[chiave] = servono.get(chiave, 0) + r.quantita
    for (articolo, taglia, unita), quanti in servono.items():
        rimasti = pezzi(articolo, taglia, unita)
        if rimasti < quanti:
            raise ValidationError(
                f"{articolo.nome} {taglia}".strip()
                + f": nel deposito ci sono solo {rimasti} pezzi. Correggi il conto, ricomprali o "
                "scegli di nuovo da dove prenderli."
            )


def esce(richiesta: RichiestaShop, utente) -> None:
    controlla_pezzi(richiesta)
    MovimentoScorta.objects.create(
        articolo=richiesta.articolo,
        taglia=richiesta.taglia,
        unita=richiesta.deposito,
        quantita=-richiesta.quantita,
        motivo="Consegna di una richiesta",
        richiesta=richiesta,
        registrato_da=utente,
    )


def entra(richiesta: RichiestaShop, utente) -> None:
    if richiesta.articolo_id is None:
        raise ValidationError("L'articolo non è più nel catalogo.")
    MovimentoScorta.objects.create(
        articolo=richiesta.articolo,
        taglia=richiesta.taglia,
        unita=deposito_di(richiesta.unita),
        quantita=richiesta.quantita,
        motivo="Arrivati con un ordine per il deposito",
        richiesta=richiesta,
        registrato_da=utente,
    )


# --- By hand ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Conteggio:
    """What was counted of an item and size. `prima` is what the page, or the file's preview,
    showed: if the stock changed since, nothing is written. None leaves it as it is; a
    threshold of 0 takes it away."""

    articolo_id: int
    taglia: str
    prima: int
    pezzi: int | None = None
    soglia: int | None = None


@transaction.atomic
def conta(unita: Unita | None, righe: list[Conteggio], motivo: str, utente) -> int:
    """The stock as counted, all or none; how many rows changed."""
    if not motivo.strip():
        raise ValidationError("Indica il motivo, per esempio «Conteggio in sede».")
    if len({(r.articolo_id, r.taglia) for r in righe}) != len(righe):
        raise ValidationError("Lo stesso articolo compare due volte.")
    blocca(r.articolo_id for r in righe)
    articoli = ArticoloShop.objects.in_bulk({r.articolo_id for r in righe})
    conti = Conti(list(articoli))
    cambiate = 0
    for r in righe:
        articolo = articoli.get(r.articolo_id)
        if articolo is None:
            raise ValidationError("Un articolo non è più nel catalogo.")
        for numero in (r.pezzi, r.soglia):
            if numero is not None and not 0 <= numero <= MASSIMO:
                raise ValidationError(f"I pezzi vanno da 0 a {MASSIMO}.")
        chiave = (r.articolo_id, r.taglia, unita.pk if unita else None)
        attuali = conti.pezzi.get(chiave, 0)
        if not _taglia_nota(articolo, r.taglia) and chiave not in conti.pezzi:
            raise ValidationError(f"{articolo.nome}: questa taglia non c'è.")
        cambiata = False
        if r.pezzi is not None:
            if attuali != r.prima:
                raise ValidationError(
                    f"{articolo.nome} {r.taglia}".strip()
                    + f": nel frattempo il deposito è cambiato, ora ce ne sono {attuali}. "
                    "Ricarica e riprova."
                )
            if r.pezzi != attuali:
                MovimentoScorta.objects.create(
                    articolo=articolo,
                    taglia=r.taglia,
                    unita=unita,
                    quantita=r.pezzi - attuali,
                    motivo=motivo.strip()[:300],
                    registrato_da=utente,
                )
                cambiata = True
        if r.soglia is not None:
            cambiata = _imposta_soglia(articolo, r.taglia, unita, r.soglia) or cambiata
        cambiate += cambiata
    return cambiate


def _taglia_nota(articolo: ArticoloShop, taglia: str) -> bool:
    if articolo.taglie:
        return any(t["taglia"] == taglia for t in articolo.taglie)
    return taglia == ""


def _imposta_soglia(articolo, taglia: str, unita, pezzi: int) -> bool:
    soglia = SogliaScorta.objects.filter(articolo=articolo, taglia=taglia, unita=unita).first()
    if soglia is None:
        if not pezzi:
            return False
        SogliaScorta.objects.create(articolo=articolo, taglia=taglia, unita=unita, pezzi=pezzi)
        return True
    if soglia.pezzi == pezzi:
        return False
    if pezzi:
        soglia.pezzi = pezzi
        soglia.save()
    else:
        soglia.delete()
    return True


@transaction.atomic
def sposta(
    articolo: ArticoloShop,
    taglia: str,
    da: Unita | None,
    a: Unita | None,
    quantita: int,
    utente,
) -> None:
    """Free pieces from a stock to another; the booked ones stay where they are."""
    if da == a:
        raise ValidationError("Scegli due depositi diversi.")
    if quantita < 1:
        raise ValidationError("Indica quanti pezzi spostare.")
    blocca([articolo.pk])
    liberi = Conti([articolo.pk]).disponibili(articolo.pk, taglia, da)
    if quantita > liberi:
        raise ValidationError(f"Si possono spostare al massimo {liberi} pezzi, quelli liberi.")
    motivo = f"Spostati da {nome_deposito(da)} a {nome_deposito(a)}"[:300]
    for unita, segno in ((da, -1), (a, 1)):
        MovimentoScorta.objects.create(
            articolo=articolo,
            taglia=taglia,
            unita=unita,
            quantita=segno * quantita,
            motivo=motivo,
            registrato_da=utente,
        )


@transaction.atomic
def unisci(una: Unita, altra: Unita) -> None:
    """Two units just linked: one stock from now on, with the pieces of both. Unlinked, it all
    stays with the first; the capi move what is the other's."""
    if una.branca != altra.branca:
        return
    tiene, lascia = sorted((una, altra), key=lambda u: u.pk)
    blocca(MovimentoScorta.objects.filter(unita=lascia).values_list("articolo_id", flat=True))
    for (articolo_id, taglia, unita_id), n in Conti().pezzi.items():
        if unita_id != lascia.pk or not n:
            continue
        for unita, quantita in ((lascia, -n), (tiene, n)):
            MovimentoScorta.objects.create(
                articolo_id=articolo_id,
                taglia=taglia,
                unita=unita,
                quantita=quantita,
                motivo="Depositi uniti: le due unità sono collegate",
            )
    for soglia in SogliaScorta.objects.filter(unita=lascia):
        if SogliaScorta.objects.filter(
            articolo_id=soglia.articolo_id, taglia=soglia.taglia, unita=tiene
        ).exists():
            soglia.delete()
        else:
            soglia.unita = tiene
            soglia.save()
    for richiesta in RichiestaShop.objects.filter(
        dal_deposito=True, deposito=lascia, stato__in=PRENOTATE
    ):
        richiesta.deposito = tiene
        richiesta.save(update_fields=["deposito", "aggiornato_il"])


# --- The page ---------------------------------------------------------------------------------


def _ordine_taglia(articolo: ArticoloShop, taglia: str) -> int:
    nomi = [t["taglia"] for t in articolo.taglie]
    return nomi.index(taglia) if taglia in nomi else len(nomi)


def contenuto(unita: Unita | None) -> list[dict]:
    """Every item and size of the catalog with what this stock holds; also what is no longer
    in the catalog, or a size the shop renamed, as long as some pieces are left."""
    conti = Conti()
    unita_id = unita.pk if unita else None
    soglie = {(s.articolo_id, s.taglia): s.pezzi for s in SogliaScorta.objects.filter(unita=unita)}
    qui = {(a, t): n for (a, t, u), n in conti.pezzi.items() if u == unita_id}
    righe = []
    for articolo in ArticoloShop.objects.all():
        taglie = [t["taglia"] for t in articolo.taglie] or [""]
        chiavi = [(articolo.pk, t) for t in taglie] if articolo.attivo else []
        chiavi += [c for c, n in qui.items() if c[0] == articolo.pk and n and c not in chiavi]
        for chiave in sorted(chiavi, key=lambda c: _ordine_taglia(articolo, c[1])):
            righe.append(
                {
                    "articolo_id": articolo.pk,
                    "nome_articolo": articolo.nome,
                    "categoria": articolo.categoria,
                    "taglia": chiave[1],
                    "attivo": articolo.attivo and _taglia_nota(articolo, chiave[1]),
                    "del_gruppo": articolo.del_gruppo,
                    "pezzi": qui.get(chiave, 0),
                    # Counted at least once: 0 is then a count, not a blank.
                    "contato": chiave in qui,
                    "prenotati": conti.prenotati.get((*chiave, unita_id), 0),
                    "soglia": soglie.get(chiave),
                }
            )
    return righe


def da_ricomprare(gestite: set[int] | None) -> list[dict]:
    """What is below its threshold in the group's stock and in those of the units handled
    (None = every one), unless what is already ordered for it is enough."""
    conti = Conti()
    in_arrivo: dict[Chiave, int] = {}
    for r in RichiestaShop.objects.filter(
        per_deposito=True, stato__in=IN_ARRIVO, articolo__isnull=False
    ).select_related("unita__collegata_a"):
        deposito = deposito_di(r.unita)
        chiave = (r.articolo_id, r.taglia, deposito.pk if deposito else None)
        in_arrivo[chiave] = in_arrivo.get(chiave, 0) + r.quantita
    uscita = []
    for soglia in SogliaScorta.objects.select_related("articolo", "unita__collegata_a").order_by(
        "articolo__nome", "taglia", "unita_id"
    ):
        di_altri = (
            gestite is not None
            and soglia.unita_id is not None
            and not {soglia.unita_id, soglia.unita.collegata_a_id} & gestite
        )
        if di_altri or not soglia.articolo.attivo:
            continue
        chiave = (soglia.articolo_id, soglia.taglia, soglia.unita_id)
        liberi = conti.disponibili(soglia.articolo_id, soglia.taglia, soglia.unita)
        if liberi + in_arrivo.get(chiave, 0) < soglia.pezzi:
            uscita.append(
                {
                    "nome_articolo": soglia.articolo.nome,
                    "taglia": soglia.taglia,
                    "deposito": nome_deposito(soglia.unita),
                    "scorta": liberi,
                    "in_arrivo": in_arrivo.get(chiave, 0),
                    "soglia": soglia.pezzi,
                }
            )
    return uscita
