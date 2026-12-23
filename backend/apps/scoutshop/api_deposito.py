"""The stocks of the ScoutShop items, one of the group and one per unit (DEC-543): what they
hold, the count by hand or with an Excel file, the moves between them. For every capo; the
families are never told of it."""

from datetime import datetime

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import File, Form, Router, Schema
from ninja.errors import HttpError
from ninja.files import UploadedFile

from apps.organizzazione.models import TipoUnita, Unita
from apps.permessi import policy

from . import deposito, deposito_excel
from .api import _attiva, _esegui
from .models import ArticoloShop, CategoriaShop, MovimentoScorta

router = Router(tags=["scoutshop"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _capo(request) -> None:
    _attiva()
    if not policy.puo_usare_deposito_shop(request.auth):
        raise HttpError(403, "Il deposito è dei capi.")


def _deposito(unita_id: int | None) -> Unita | None:
    """The stock of a unit, or of the pair it is linked in; None = the group's."""
    if unita_id is None:
        return None
    unita = get_object_or_404(
        Unita.objects.select_related("collegata_a").exclude(tipo=TipoUnita.COMUNITA_CAPI),
        pk=unita_id,
    )
    return deposito.deposito_di(unita)


class DepositoBreve(Schema):
    unita_id: int | None  # None: the group's
    nome: str
    mio: bool  # of a unit the user serves


@router.get("/scoutshop/depositi", response=list[DepositoBreve])
def depositi(request):
    _capo(request)
    mie = policy.unita_shop(request.auth) or set()
    return [
        {
            "unita_id": u.pk if u else None,
            "nome": deposito.nome_deposito(u),
            "mio": u is not None and bool({u.pk, u.collegata_a_id} & mie),
        }
        for u in deposito.depositi()
    ]


class RigaDeposito(Schema):
    articolo_id: int
    nome_articolo: str
    categoria: CategoriaShop
    taglia: str
    attivo: bool  # still in the catalog, with this size
    del_gruppo: bool
    pezzi: int
    prenotati: int
    soglia: int | None


class DepositoOut(Schema):
    unita_id: int | None
    nome: str
    righe: list[RigaDeposito]


@router.get("/scoutshop/deposito", response=DepositoOut)
def contenuto(request, unita_id: int | None = None):
    """Every item and size of the catalog, with the pieces of this stock."""
    _capo(request)
    unita = _deposito(unita_id)
    return {
        "unita_id": unita.pk if unita else None,
        "nome": deposito.nome_deposito(unita),
        "righe": deposito.contenuto(unita),
    }


class RigaConteggio(Schema):
    articolo_id: int
    taglia: str = ""
    prima: int  # the pieces the page showed
    pezzi: int | None = None
    soglia: int | None = None  # 0: none


class ConteggioIn(Schema):
    unita_id: int | None = None
    righe: list[RigaConteggio]
    motivo: str


class ConteggioOut(Schema):
    cambiate: int


@router.post("/scoutshop/deposito/conteggio", response=ConteggioOut)
def conta(request, dati: ConteggioIn):
    """The pieces as counted, by hand or from the previewed file; all or none."""
    _capo(request)
    righe = [deposito.Conteggio(**r.dict()) for r in dati.righe]
    cambiate = _esegui(deposito.conta, _deposito(dati.unita_id), righe, dati.motivo, request.auth)
    return {"cambiate": cambiate}


class SpostaIn(Schema):
    articolo_id: int
    taglia: str = ""
    da_unita_id: int | None = None
    a_unita_id: int | None = None
    quantita: int


@router.post("/scoutshop/deposito/sposta", response=DepositoOut)
def sposta(request, dati: SpostaIn):
    """From a stock to another; the answer is the first as it is now."""
    _capo(request)
    articolo = get_object_or_404(ArticoloShop, pk=dati.articolo_id)
    da, a = _deposito(dati.da_unita_id), _deposito(dati.a_unita_id)
    _esegui(deposito.sposta, articolo, dati.taglia, da, a, dati.quantita, request.auth)
    return contenuto(request, dati.da_unita_id)


class MovimentoOut(Schema):
    quando: datetime
    quantita: int
    motivo: str
    da: str  # who recorded it


@router.get("/scoutshop/deposito/movimenti", response=list[MovimentoOut])
def movimenti(request, articolo_id: int, taglia: str = "", unita_id: int | None = None):
    """The last pieces in and out of an item."""
    _capo(request)
    righe = (
        MovimentoScorta.objects.filter(
            articolo_id=articolo_id, taglia=taglia, unita=_deposito(unita_id)
        )
        .select_related("registrato_da")
        .order_by("-creato_il", "-pk")[:50]
    )
    uscita = []
    for m in righe:
        persona = policy.persona_di(m.registrato_da) if m.registrato_da_id else None
        uscita.append(
            {
                "quando": m.creato_il,
                "quantita": m.quantita,
                "motivo": m.motivo,
                "da": f"{persona.nome} {persona.cognome}" if persona else "",
            }
        )
    return uscita


# --- With an Excel file ------------------------------------------------------------------------


@router.get("/scoutshop/deposito.xlsx")
def scarica(request, unita_id: int | None = None):
    """The catalog by category, to fill in with the pieces counted."""
    _capo(request)
    oggi = timezone.localdate()
    risposta = HttpResponse(deposito_excel.crea(_deposito(unita_id), oggi), content_type=XLSX)
    risposta["Content-Disposition"] = f'attachment; filename="deposito-scoutshop-{oggi}.xlsx"'
    risposta["Cache-Control"] = "no-store"
    return risposta


class Differenza(Schema):
    articolo_id: int
    nome_articolo: str
    categoria: CategoriaShop
    taglia: str
    prima: int
    pezzi: int | None
    soglia_prima: int | None
    soglia: int | None
    al_file: int
    cambiato: bool


class AnteprimaOut(Schema):
    differenze: list[Differenza]
    non_riconosciute: int


class AnteprimaForm(Schema):
    unita_id: int | None = None


@router.post("/scoutshop/deposito/anteprima", response=AnteprimaOut)
def anteprima(request, file: File[UploadedFile], dati: Form[AnteprimaForm]):
    """The differences of the filled-in file; nothing is written until `conteggio`."""
    _capo(request)
    if file.size > deposito_excel.MASSIMO_FILE:
        raise HttpError(400, "Il file è troppo grande: il massimo è 5 MB.")
    return _esegui(deposito_excel.leggi, file.read(), _deposito(dati.unita_id))
