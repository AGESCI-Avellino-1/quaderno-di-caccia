"""The bank statement (see models): loading (the bank's, PayPal's, Nexi's POS payments,
another bank's with the account's own format and the optional AI, DEC-503), the lines to match with their proposals, the confirmations; the debit cards of the units. Who: apps.permessi.policy. Online
only."""

from datetime import date, datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from ninja import File, Form, Router, Schema, Status
from ninja.errors import HttpError
from ninja.files import UploadedFile

from apps.cassa import servizi as cassa_servizi
from apps.cassa.models import Cassa, TipoCassa
from apps.eventi.models import Evento
from apps.impostazioni import funzioni
from apps.organizzazione.models import Unita
from apps.permessi import policy
from apps.quote.models import Quota
from apps.quote.servizi import Riga

from . import configurabile, ia, servizi
from .models import CartaUnita, FormatoData, FormatoEstratto, RigaBanca

router = Router(tags=["banca"])

DIMENSIONE_MASSIMA = 5 * 1024 * 1024


def _gestore(request) -> None:
    if not policy.puo_gestire_estratto_conto(request.auth):
        raise HttpError(
            403, "L'estratto conto lo gestiscono il tesoriere di gruppo e i capigruppo."
        )


def _conto(cassa_id: int) -> Cassa:
    return get_object_or_404(Cassa, pk=cassa_id, tipo__in=(TipoCassa.BANCA, TipoCassa.PAYPAL))


def _esegui(funzione, *argomenti, **opzioni):
    try:
        return funzione(*argomenti, **opzioni)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore


# --- Cards of the units ------------------------------------------------------------------


class CartaOut(Schema):
    id: int
    unita_id: int
    unita: str
    ultime_cifre: str


class CarteOut(Schema):
    carte: list[CartaOut]
    puo_configurare: bool


def _carte(request) -> dict:
    return {
        "carte": [
            {
                "id": c.pk,
                "unita_id": c.unita_id,
                "unita": str(c.unita),
                "ultime_cifre": c.ultime_cifre,
            }
            for c in CartaUnita.objects.select_related("unita")
        ],
        "puo_configurare": policy.puo_configurare_carte(request.auth),
    }


@router.get("/banca/carte", response=CarteOut)
def carte(request):
    _gestore(request)
    return _carte(request)


class CartaIn(Schema):
    unita_id: int
    ultime_cifre: str


@router.post("/banca/carte", response={201: CarteOut})
def nuova_carta(request, dati: CartaIn):
    if not policy.puo_configurare_carte(request.auth):
        raise HttpError(403, "Le carte delle unità le registrano i capigruppo.")
    carta = CartaUnita(
        unita=get_object_or_404(Unita, pk=dati.unita_id), ultime_cifre=dati.ultime_cifre.strip()
    )
    _esegui(carta.full_clean)
    carta.save()
    return Status(201, _carte(request))


@router.delete("/banca/carte/{carta_id}", response=CarteOut)
def togli_carta(request, carta_id: int):
    if not policy.puo_configurare_carte(request.auth):
        raise HttpError(403, "Le carte delle unità le registrano i capigruppo.")
    get_object_or_404(CartaUnita, pk=carta_id).delete()
    return _carte(request)


# --- Loading ----------------------------------------------------------------------------


class SaldoOut(Schema):
    al: date
    banca: Decimal
    prima_nota: Decimal
    differenza: Decimal


class EsitoOut(Schema):
    # "banca", "paypal", "pos" (the lines are Nexi's payments) or "configurato" (DEC-503).
    formato: str
    # A file without balances loaded without them: nothing to compare (DEC-503).
    senza_controllo_saldi: bool = False
    righe_nuove: int
    righe_gia_presenti: int
    saldo_iniziale: Decimal | None = None
    saldo_finale: Decimal | None = None
    data_finale: date | None = None
    # POS payouts of the bank that found their payments (DEC-495).
    abbinate: int = 0


class SaldiForm(Schema):
    # For a file without balances (DEC-503): both, or neither to skip the check.
    saldo_iniziale: Decimal | None = None
    saldo_finale: Decimal | None = None


@router.post("/banca/{cassa_id}/estratti", response={201: EsitoOut})
def carica(request, cassa_id: int, file: File[UploadedFile], saldi: Form[SaldiForm] = None):
    """The bank's "Lista Movimenti" (XLSX), PayPal's activity or Nexi's POS payments
    (CSV), recognised from the content, or another bank's file with the account's own
    format (DEC-503). The file itself is not kept."""
    _gestore(request)
    if file.size > DIMENSIONE_MASSIMA:
        raise HttpError(400, "Il file è troppo grande.")
    saldi = saldi or SaldiForm()
    esito = _esegui(
        servizi.carica_file,
        _conto(cassa_id),
        file.read(),
        request.auth,
        saldi.saldo_iniziale,
        saldi.saldo_finale,
    )
    return Status(201, esito)


# --- The account's own format and the optional AI (DEC-503) ---------------------------------


class FormatoIO(Schema):
    riga_intestazione: int = 1
    colonna_data: str = ""
    colonna_descrizione: str = ""
    colonna_dettaglio: str = ""
    colonna_importo: str = ""
    colonna_accrediti: str = ""
    colonna_addebiti: str = ""
    colonna_data_valuta: str = ""
    colonna_saldo: str = ""
    formato_data: str = FormatoData.GG_MM_AAAA
    separatore_decimali: str = ","


class FormatoContoOut(Schema):
    formato: FormatoIO | None
    formati_data: list[dict]
    # The optional AI is on and set (DEC-503).
    ia: bool


class MovimentoLetto(Schema):
    data: date
    descrizione: str
    dettaglio: str
    importo: Decimal
    saldo: Decimal | None = None


class AnteprimaFormatoOut(Schema):
    inizio: list[list[str]]
    intestazioni: list[str]
    movimenti: list[MovimentoLetto]
    letti: int
    errore: str
    # What the AI proposed, when asked.
    proposta: FormatoIO | None = None


CAMPI_FORMATO = list(FormatoIO.model_fields)


def _conto_bancario(cassa_id: int) -> Cassa:
    return get_object_or_404(Cassa, pk=cassa_id, tipo=TipoCassa.BANCA)


def _formato_da(cassa: Cassa, dati: FormatoIO) -> FormatoEstratto:
    if dati.formato_data not in FormatoData.values:
        raise HttpError(400, "Scegli il formato delle date.")
    if dati.separatore_decimali not in (",", "."):
        raise HttpError(400, "Scegli il separatore dei decimali.")
    valori = {c: getattr(dati, c) for c in CAMPI_FORMATO}
    for campo, valore in valori.items():
        if isinstance(valore, str):
            valori[campo] = valore.strip()[:100]
    return FormatoEstratto(cassa=cassa, **valori)


def _ia_pronta() -> bool:
    from apps.impostazioni.models import Impostazioni

    return funzioni.attiva(funzioni.IA_ESTRATTO) and bool(Impostazioni.carica().ia_servizio)


@router.get("/banca/{cassa_id}/formato", response=FormatoContoOut)
def formato_del_conto(request, cassa_id: int):
    _gestore(request)
    cassa = _conto_bancario(cassa_id)
    formato = servizi.formato_del_conto(cassa)
    return {
        "formato": {c: getattr(formato, c) for c in CAMPI_FORMATO} if formato else None,
        "formati_data": [{"valore": v, "nome": n} for v, n in FormatoData.choices],
        "ia": _ia_pronta(),
    }


@router.put("/banca/{cassa_id}/formato", response=FormatoContoOut)
def salva_formato(request, cassa_id: int, dati: FormatoIO):
    """The account's own format, checked; it replaces the one before."""
    _gestore(request)
    cassa = _conto_bancario(cassa_id)
    nuovo = _formato_da(cassa, dati)
    _esegui(configurabile.controlla, nuovo)
    formato, _ = FormatoEstratto.objects.get_or_create(
        cassa=cassa, defaults={c: getattr(nuovo, c) for c in CAMPI_FORMATO}
    )
    for campo in CAMPI_FORMATO:
        setattr(formato, campo, getattr(nuovo, campo))
    formato.configurato_da = request.auth
    formato.save()
    return formato_del_conto(request, cassa_id)


@router.delete("/banca/{cassa_id}/formato", response=FormatoContoOut)
def togli_formato(request, cassa_id: int):
    _gestore(request)
    FormatoEstratto.objects.filter(cassa=_conto_bancario(cassa_id)).delete()
    return formato_del_conto(request, cassa_id)


@router.post("/banca/{cassa_id}/formato/anteprima", response=AnteprimaFormatoOut)
def anteprima_formato(
    request, cassa_id: int, file: File[UploadedFile], dati: Form[FormatoIO] = None
):
    """A sample file read with the format being written: its first lines, its headers and
    what the format reads from it. Nothing is stored."""
    _gestore(request)
    if file.size > DIMENSIONE_MASSIMA:
        raise HttpError(400, "Il file è troppo grande.")
    cassa = _conto_bancario(cassa_id)
    formato = _formato_da(cassa, dati) if dati and dati.colonna_data else None
    return _esegui(configurabile.anteprima, file.read(), formato)


@router.post("/banca/{cassa_id}/formato/proposta", response=AnteprimaFormatoOut)
def proponi_formato(request, cassa_id: int, file: File[UploadedFile]):
    """The AI's proposal (DEC-503), with the preview of what it reads: to check, not saved."""
    _gestore(request)
    funzioni.richiedi(funzioni.IA_ESTRATTO)
    if file.size > DIMENSIONE_MASSIMA:
        raise HttpError(400, "Il file è troppo grande.")
    cassa = _conto_bancario(cassa_id)
    contenuto = file.read()
    proposta = _esegui(ia.proponi, contenuto)
    formato = _formato_da(cassa, FormatoIO(**proposta))
    esito = _esegui(configurabile.anteprima, contenuto, formato)
    return {**esito, "proposta": proposta}


# --- Lines to match ---------------------------------------------------------------------


class QuotaProposta(Schema):
    id: int
    persona: str
    descrizione: str
    residuo: Decimal
    # The share proposed for this line; 0 when the treasurer splits it.
    proposto: Decimal


class FamigliaProposta(Schema):
    quote: list[QuotaProposta]


class RegistratoProposto(Schema):
    movimenti: list[int]
    descrizione: str
    data: date


class UscitaProposta(Schema):
    tipo: str
    unita_id: int | None
    voce_id: str = ""
    cassa_destinazione_id: int | None = None


class TransazionePOSOut(Schema):
    id: int
    data: date
    importo: Decimal
    commissione: Decimal
    circuito: str


class ImparataOut(Schema):
    """What was chosen last time for a line with the same text (DEC-513)."""

    azione: str  # "movimento" or "giroconto"
    voce_id: str
    unita_id: int | None
    # The other box of a transfer: where the money goes, or, for money in, where it comes from.
    altra_cassa_id: int | None
    descrizione: str


class RigaOut(Schema):
    id: int
    data: date
    operazione: str
    dettaglio: str
    importo: Decimal
    # The fee kept on the way (negative or zero) and the money moved before it.
    commissione: Decimal
    lordo: Decimal
    # Nexi's payments a POS payout is made of (DEC-495), and those the treasurer may add.
    transazioni_pos: list[TransazionePOSOut]
    pos_liberi: list[TransazionePOSOut] = []
    pos_a_mano: bool = False
    # For money in: the box it comes from, proposed for money between bank and PayPal.
    cassa_origine_id: int | None = None
    ordinante: str
    registrati: list[RegistratoProposto]
    famiglie: list[FamigliaProposta]
    uscita: UscitaProposta | None
    imparata: ImparataOut | None = None


class RigheOut(Schema):
    righe: list[RigaOut]
    confermate: int
    saldo: SaldoOut | None
    # The optional AI may propose the categories of the lines without one (DEC-513).
    ia: bool = False


def _riga_out(riga: RigaBanca) -> dict:
    uscita = None
    famiglie = []
    if riga.importo < 0:
        p = servizi.proposta_uscita(riga)
        uscita = {
            "tipo": p["tipo"],
            "unita_id": p["unita"].pk if p.get("unita") else None,
            "voce_id": p.get("voce_id", ""),
            "cassa_destinazione_id": (
                p["cassa_destinazione"].pk if p.get("cassa_destinazione") else None
            ),
        }
        origine = None
    else:
        origine = servizi.proposta_entrata(riga)["cassa_origine"]
        famiglie = [
            {
                "quote": [
                    {
                        "id": q.pk,
                        "persona": f"{q.persona.cognome} {q.persona.nome}",
                        "descrizione": q.descrizione,
                        "residuo": q.residuo,
                        "proposto": f["ripartizione"].get(q.pk, Decimal("0")),
                    }
                    for q in f["quote"]
                ]
            }
            for f in servizi.quote_proposte(riga)
        ]
    return {
        "id": riga.pk,
        "data": riga.data,
        "operazione": riga.operazione,
        "dettaglio": riga.dettaglio,
        "importo": riga.importo,
        "commissione": riga.commissione,
        "lordo": riga.lordo,
        "transazioni_pos": list(riga.transazioni_pos.order_by("data", "pk")),
        "pos_liberi": servizi.pos_liberi(riga),
        "pos_a_mano": riga.pos_a_mano_il is not None,
        "cassa_origine_id": origine.pk if origine else None,
        "ordinante": servizi.ordinante(riga),
        "registrati": servizi.movimenti_registrati(riga),
        "famiglie": famiglie,
        "uscita": uscita,
        "imparata": _imparata_out(servizi.imparata(riga)),
    }


def _imparata_out(voce) -> dict | None:
    if voce is None:
        return None
    return {
        "azione": voce.azione,
        "voce_id": voce.voce_id,
        "unita_id": voce.unita_id,
        "altra_cassa_id": voce.altra_cassa_id,
        "descrizione": voce.descrizione,
    }


@router.get("/banca/{cassa_id}/righe", response=RigheOut)
def righe(request, cassa_id: int):
    _gestore(request)
    conto = _conto(cassa_id)
    da_fare = list(servizi.da_abbinare(conto))
    return {
        "righe": [_riga_out(r) for r in da_fare],
        "confermate": RigaBanca.objects.filter(cassa=conto).count() - len(da_fare),
        "saldo": servizi.verifica_saldo(conto),
        "ia": _ia_pronta(),
    }


class PropostaIA(Schema):
    riga_id: int
    voce_id: str


class ProposteIAOut(Schema):
    proposte: list[PropostaIA]


@router.post("/banca/{cassa_id}/righe/proposte-ia", response=ProposteIAOut)
def proposte_ia(request, cassa_id: int):
    """The AI's categories for the lines still without one (DEC-513): no choice of last time,
    no fees of a family to propose, not money moved between the group's boxes, no category
    proposed by the app. Only proposals: the treasurer confirms each line."""
    _gestore(request)
    funzioni.richiedi(funzioni.IA_ESTRATTO)
    conto = _conto(cassa_id)
    righe = [r for r in servizi.da_abbinare(conto) if servizi.senza_voce(r)]
    if not righe:
        return {"proposte": []}
    proposte = _esegui(ia.proponi_voci, righe)
    return {"proposte": [{"riga_id": k, "voce_id": v} for k, v in proposte.items()]}


class PosIn(Schema):
    transazioni: list[int] = []


@router.post("/banca/righe/{riga_id}/pos", response=RigaOut)
def cambia_pos(request, riga_id: int, dati: PosIn):
    """The treasurer changes which POS payments make a payout (DEC-495)."""
    _gestore(request)
    riga = get_object_or_404(RigaBanca, pk=riga_id)
    return _riga_out(_esegui(servizi.cambia_pos, riga, dati.transazioni))


class QuotaIn(Schema):
    quota_id: int
    importo: Decimal


class ConfermaIn(Schema):
    # "collega": movements recorded by hand; "quote": a fee payment; "movimento": a new
    # income or outflow; "giroconto": to another box, or, for money in, from another box
    # (`cassa_origine_id`, DEC-465, DEC-494).
    azione: str
    movimenti: list[int] = []
    quote: list[QuotaIn] = []
    versato_da: str = ""
    descrizione: str = ""
    voce_id: str = ""
    unita_id: int | None = None
    evento_id: int | None = None
    cassa_destinazione_id: int | None = None
    cassa_origine_id: int | None = None


class ConfermataOut(Schema):
    id: int
    confermata_il: datetime | None
    # An outflow that took its unit below zero (DEC-463), a cash check that no longer matches;
    # never a block.
    avviso: str | None = None


@router.post("/banca/righe/{riga_id}/conferma", response=ConfermataOut)
def conferma(request, riga_id: int, dati: ConfermaIn):
    riga = _conferma(request, riga_id, dati)
    return {
        "id": riga.pk,
        "confermata_il": riga.confermata_il,
        "avviso": cassa_servizi.avvisi(riga.movimenti.all()),
    }


def _conferma(request, riga_id: int, dati: ConfermaIn):
    _gestore(request)
    riga = get_object_or_404(RigaBanca, pk=riga_id)
    utente = request.auth
    unita = get_object_or_404(Unita, pk=dati.unita_id) if dati.unita_id else None
    evento = get_object_or_404(Evento, pk=dati.evento_id) if dati.evento_id else None
    if dati.azione == "collega":
        return _esegui(servizi.collega, riga, dati.movimenti, utente)
    if dati.azione == "quote":
        righe_quote = [
            Riga(get_object_or_404(Quota, pk=q.quota_id), q.importo)
            for q in dati.quote
            if q.importo
        ]
        return _esegui(servizi.paga_quote, riga, righe_quote, dati.versato_da, utente)
    if dati.azione == "movimento":
        return _esegui(
            servizi.nuovo_movimento,
            riga,
            utente=utente,
            descrizione=dati.descrizione,
            voce_id=dati.voce_id,
            unita=unita,
            evento=evento,
        )
    if dati.azione == "giroconto" and dati.cassa_origine_id:
        origine = get_object_or_404(Cassa, pk=dati.cassa_origine_id, attiva=True)
        predefinita = {
            TipoCassa.PAYPAL: "Trasferimento da PayPal",
            TipoCassa.CONTANTI: "Versamento di contanti",
        }.get(origine.tipo, f"Trasferimento da «{origine.nome}»")
        return _esegui(
            servizi.nuovo_movimento,
            riga,
            utente=utente,
            descrizione=dati.descrizione or predefinita,
            cassa_origine=origine,
        )
    if dati.azione == "giroconto":
        destinazione = get_object_or_404(Cassa, pk=dati.cassa_destinazione_id, attiva=True)
        predefinita = (
            "Prelievo con la carta"
            if destinazione.tipo == TipoCassa.CONTANTI
            else f"Trasferimento verso «{destinazione.nome}»"
        )
        return _esegui(
            servizi.nuovo_movimento,
            riga,
            utente=utente,
            descrizione=dati.descrizione or predefinita,
            unita=destinazione.unita,
            cassa_destinazione=destinazione,
        )
    raise HttpError(400, "Scegli cosa fare di questa riga.")
