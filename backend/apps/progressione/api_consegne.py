"""The badges to hand over (DEC-556): the unit's page for the capi, the patrol's for the CSQ,
the deliveries. The rules are in `consegne` and `visibilita`."""

from datetime import date, timedelta

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError

from apps.anagrafica.models import Appartenenza, AppartenenzaSquadriglia, RuoloAppartenenza
from apps.organizzazione.models import Unita
from apps.permessi import policy

from . import consegne, distintivi
from .api import (
    DataIn,
    DistintivoOut,
    SchedaOut,
    _distintivo_out,
    _esegui,
    _gestore,
    _persona,
    _quando,
    _scheda,
)

router = Router(tags=["progressione"])

# How long a delivery stays on the unit's page, to undo a mistake.
RECENTI = timedelta(days=30)


class RagazzoBreve(Schema):
    id: int
    nome: str


class ConsegneUnitaOut(Schema):
    unita: str
    branca: str
    puo_gestire: bool
    # The ScoutShop orders are on: the availability is shown.
    con_deposito: bool
    ragazzi: list[RagazzoBreve]
    comunicati: list[DistintivoOut]
    da_comunicare: list[DistintivoOut]
    consegnati: list[DistintivoOut]


@router.get("/unita/{unita_id}/distintivi", response=ConsegneUnitaOut)
def distintivi_unita(request, unita_id: int):
    unita = get_object_or_404(Unita.objects.select_related("collegata_a"), pk=unita_id)
    if not policy.puo_vedere_consegne_unita(request.auth, unita):
        raise HttpError(403, "I distintivi da consegnare dell'unità li vedono i capi.")
    persone = [
        a.persona
        for a in Appartenenza.objects.attive()
        .filter(unita=unita, ruolo=RuoloAppartenenza.RAGAZZO)
        .select_related("persona")
        .order_by("persona__cognome", "persona__nome")
    ]
    voci = consegne.voci_di([p.pk for p in persone])
    immagini = distintivi.immagini()
    depositi = consegne.Depositi([v.chiave for v in voci if not v.consegnato])

    def uscita(scelte) -> list[dict]:
        return [
            _distintivo_out(v, immagini, depositi, unita)
            for v in sorted(scelte, key=lambda v: (v.persona.cognome, v.persona.nome))
        ]

    dal = date.today() - RECENTI
    return {
        "unita": str(unita),
        "branca": unita.branca,
        "puo_gestire": policy.puo_gestire_reparto_progressione(request.auth, unita),
        "con_deposito": depositi.attivi,
        "ragazzi": [{"id": p.pk, "nome": f"{p.cognome} {p.nome}"} for p in persone],
        "comunicati": uscita(v for v in voci if not v.consegnato and not v.oggetto.da_comunicare),
        "da_comunicare": uscita(v for v in voci if v.oggetto.da_comunicare),
        "consegnati": uscita(v for v in voci if v.consegnato and v.consegnato[0] >= dal),
    }


class ConsegneSquadrigliaOut(Schema):
    squadriglia_id: int
    squadriglia: str
    ragazzi: list[RagazzoBreve]
    distintivi: list[DistintivoOut]


@router.get("/squadriglie-guidate/distintivi", response=list[ConsegneSquadrigliaOut])
def distintivi_squadriglia(request):
    """For the CSQ: what the members know and have not received yet."""
    immagini = distintivi.immagini()
    uscita = []
    for squadriglia in policy.squadriglie_guidate(request.auth).order_by("nome"):
        persone = [
            a.persona
            for a in AppartenenzaSquadriglia.objects.attive()
            .filter(squadriglia=squadriglia)
            .select_related("persona")
            .order_by("persona__cognome", "persona__nome")
        ]
        voci = [
            v
            for v in consegne.voci_di([p.pk for p in persone])
            if not v.consegnato and not v.oggetto.da_comunicare
        ]
        uscita.append(
            {
                "squadriglia_id": squadriglia.pk,
                "squadriglia": squadriglia.nome,
                "ragazzi": [
                    {"id": p.pk, "nome": f"{p.nome} {p.cognome}"}
                    for p in persone
                    if policy.puo_segnalare_distintivi(request.auth, p)
                ],
                "distintivi": [_distintivo_out(v, immagini) for v in voci],
            }
        )
    return uscita


# --- Handing over -------------------------------------------------------------------------------


def _voce(request, tipo: str, oggetto_id: int) -> consegne.Voce:
    voce = consegne.trova(tipo, oggetto_id)
    if voce is None:
        raise HttpError(404, "Distintivo non trovato.")
    _persona(request, voce.persona.pk)
    _gestore(request, voce.persona)
    return voce


class ConsegnaIn(DataIn):
    modo: consegne.Modo


@router.post("/distintivi/{tipo}/{oggetto_id}/consegna", response=SchedaOut)
def consegna(request, tipo: str, oggetto_id: int, dati: ConsegnaIn):
    voce = _voce(request, tipo, oggetto_id)
    _esegui(consegne.consegna, voce, dati.modo, _quando(dati), request.auth)
    return _scheda(request.auth, voce.persona)


@router.post("/distintivi/{tipo}/{oggetto_id}/annulla", response=SchedaOut)
def annulla(request, tipo: str, oggetto_id: int):
    voce = _voce(request, tipo, oggetto_id)
    _esegui(consegne.annulla, voce, request.auth)
    return _scheda(request.auth, voce.persona)


class ComunicaIn(Schema):
    comunicato: bool


@router.post("/distintivi/{tipo}/{oggetto_id}/comunica", response=SchedaOut)
def comunica(request, tipo: str, oggetto_id: int, dati: ComunicaIn):
    voce = _voce(request, tipo, oggetto_id)
    _esegui(consegne.comunica, voce, dati.comunicato)
    return _scheda(request.auth, voce.persona)
