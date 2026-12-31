"""Cash book (see models). Every endpoint asks the policy."""

from datetime import date, datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.anagrafica.models import Persona
from apps.core.anno import AnnoAssociativo
from apps.core.chiusura import controlla_anno_aperto
from apps.organizzazione.models import Unita
from apps.permessi import policy
from apps.quote.models import MetodoPagamento

from . import servizi
from .catalogo import catalogo
from .models import (
    CASSE_DI_GRUPPO,
    AssegnazioneConto,
    Cassa,
    Movimento,
    SpesaAnticipata,
    TipoCassa,
    TipoMovimento,
    VerificaCassa,
)

router = Router(tags=["cassa"])


def _errore(errore: ValidationError) -> HttpError:
    return HttpError(400, " ".join(errore.messages))


def _anno(anno: int | None) -> AnnoAssociativo:
    return AnnoAssociativo(anno) if anno else AnnoAssociativo.corrente()


def _nome_utente(utente) -> str | None:
    persona = getattr(utente, "persona", None) if utente else None
    return f"{persona.nome} {persona.cognome}" if persona else None


def _visibili(user):
    """Movements the user may see: all for the Co.Ca., their units' for an R/S
    treasurer (DEC-92 style: the money of others is the Co.Ca.'s business)."""
    unita = policy.unita_cassa_visibili(user)
    movimenti = Movimento.objects.all()
    return movimenti if unita is None else movimenti.filter(unita_id__in=unita)


def _coperto(user, m: Movimento) -> bool:
    """A refund to a capo, or its reversal, for who sees only the amount (DEC-586)."""
    originale = m.storno_di if m.storno_di_id else m
    return hasattr(originale, "spesa_anticipata") and not policy.vede_rimborsi_ai_capi(user)


def _guardia(request) -> None:
    if not policy.puo_vedere_cassa(request.auth):
        raise HttpError(403, "La prima nota la vedono la Co.Ca. e i tesorieri.")


# --- Categories --------------------------------------------------------------------------------


class VoceOut(Schema):
    id: str
    lato: str
    riga: str
    titolo_riga: str
    nome: str


@router.get("/voci-modello-d", response=list[VoceOut])
def voci(request, anno: int | None = None):
    """The categories of a balance year (the end year of the associative year, as
    elsewhere); the current one by default."""
    _guardia(request)
    return [v.__dict__ for v in catalogo(anno).voci if v.a_mano]


# --- Cash boxes ------------------------------------------------------------------------------


class CassaIn(Schema):
    nome: str
    tipo: TipoCassa
    unita_id: int | None = None
    saldo_iniziale: Decimal
    data_saldo_iniziale: date
    attiva: bool = True
    # Required to correct the initial balance after the first movements (DEC-491).
    motivo_saldo: str = ""


class CassaOut(Schema):
    id: int
    nome: str
    tipo: TipoCassa
    unita_id: int | None
    saldo_iniziale: Decimal | None  # hidden with `saldo`
    data_saldo_iniziale: date
    attiva: bool
    # With movements the initial balance is corrected only with a reason (DEC-491).
    ha_movimenti: bool = False
    saldo: Decimal | None  # hidden from an R/S treasurer on the group's accounts
    puo_registrare: bool
    senza_giustificativo: int
    # Of the balance, what is still the families': their credits (DEC-553).
    crediti: Decimal | None = None
    # The day of the last cash check when the balance no longer matches what was counted: a new
    # one is needed (hidden with `saldo`).
    verifica_superata: date | None = None


def _cassa_out(user, cassa: Cassa, crediti: dict | None = None) -> dict:
    vede_saldo = policy.vede_saldo(user, cassa)
    if crediti is None:
        crediti = servizi.crediti_per_cassa()
    superata = servizi.verifica_superata(cassa) if vede_saldo else None
    return {
        "id": cassa.pk,
        "nome": cassa.nome,
        "tipo": cassa.tipo,
        "unita_id": cassa.unita_id,
        "saldo_iniziale": cassa.saldo_iniziale if vede_saldo else None,
        "data_saldo_iniziale": cassa.data_saldo_iniziale,
        "attiva": cassa.attiva,
        "ha_movimenti": cassa.movimenti.exists() or cassa.giroconti_ricevuti.exists(),
        "saldo": cassa.saldo() if vede_saldo else None,
        "crediti": crediti.get(cassa.pk, Decimal("0")) if vede_saldo else None,
        "verifica_superata": superata.data if superata else None,
        "puo_registrare": policy.puo_registrare_in_cassa(user, cassa),
        "senza_giustificativo": sum(
            1
            for m in _visibili(user).filter(cassa=cassa, tipo=TipoMovimento.USCITA)
            if m.senza_giustificativo and not hasattr(m, "storno") and not _coperto(user, m)
        ),
    }


def _casse_visibili(user):
    unita = policy.unita_cassa_visibili(user)
    casse = Cassa.objects.all()
    if unita is None:
        return casse
    return casse.filter(unita_id__in=unita) | casse.filter(tipo__in=CASSE_DI_GRUPPO)


@router.get("/casse", response=list[CassaOut])
def casse(request):
    _guardia(request)
    crediti = servizi.crediti_per_cassa()
    return [_cassa_out(request.auth, c, crediti) for c in _casse_visibili(request.auth)]


def _salva_cassa(request, cassa: Cassa, dati: CassaIn) -> dict:
    if not policy.puo_gestire_casse(request.auth):
        raise HttpError(403, "Le casse le configurano i capigruppo e il tesoriere di gruppo.")
    usata = cassa.pk and (cassa.movimenti.exists() or cassa.giroconti_ricevuti.exists())
    if usata and cassa.data_saldo_iniziale != dati.data_saldo_iniziale:
        raise HttpError(400, "La data del saldo iniziale non si cambia dopo i primi movimenti.")
    if usata and cassa.saldo_iniziale != dati.saldo_iniziale:
        # A wrong initial balance is corrected, with a reason (DEC-491): not in a closed
        # year, not once a cash check counted the balance (a new check corrects it then).
        if not dati.motivo_saldo.strip():
            raise HttpError(400, "Scrivi perché correggi il saldo iniziale.")
        if cassa.verifiche.exists():
            raise HttpError(
                400,
                "Una verifica di cassa ha già contato il saldo: correggilo con una nuova verifica.",
            )
        try:
            controlla_anno_aperto(cassa.data_saldo_iniziale)
        except ValidationError as errore:
            raise _errore(errore) from errore
        cassa.motivo_saldo_iniziale = dati.motivo_saldo.strip()[:300]
    cassa.nome = dati.nome.strip()
    cassa.tipo = dati.tipo
    cassa.unita = get_object_or_404(Unita, pk=dati.unita_id) if dati.unita_id else None
    cassa.saldo_iniziale = dati.saldo_iniziale
    cassa.data_saldo_iniziale = dati.data_saldo_iniziale
    cassa.attiva = dati.attiva
    try:
        cassa.full_clean()
    except ValidationError as errore:
        raise _errore(errore) from errore
    cassa.save()
    return _cassa_out(request.auth, cassa)


@router.post("/casse", response={201: CassaOut})
def crea_cassa(request, dati: CassaIn):
    return Status(201, _salva_cassa(request, Cassa(), dati))


@router.put("/casse/{cassa_id}", response=CassaOut)
def modifica_cassa(request, cassa_id: int, dati: CassaIn):
    return _salva_cassa(request, get_object_or_404(Cassa, pk=cassa_id), dati)


# --- Movements ---------------------------------------------------------------------------------


class MovimentoIn(Schema):
    cassa_id: int
    tipo: TipoMovimento
    data: date
    importo: Decimal
    descrizione: str
    voce_id: str = ""
    unita_id: int | None = None
    cassa_destinazione_id: int | None = None
    evento_id: int | None = None
    # Base64 (optionally a data: URL), so the record can wait in the offline queue.
    giustificativo: str = ""


class MovimentoOut(Schema):
    id: int
    cassa_id: int
    cassa: str
    tipo: TipoMovimento
    tipo_nome: str
    data: date
    importo: Decimal
    effetto: Decimal
    descrizione: str
    voce_id: str = ""
    voce_riga: str
    voce_nome: str
    unita_id: int | None
    cassa_destinazione: str | None
    ha_giustificativo: bool
    senza_giustificativo: bool
    storno_di: int | None
    stornato: bool
    motivo_storno: str
    da_quote: bool
    # The fee payment it comes from (DEC-462): its receipt number and how it was paid,
    # the detail to who sees those fees.
    pagamento_id: int | None = None
    ricevuta: str | None = None
    metodo_nome: str | None = None
    puo_vedere_pagamento: bool = False
    motivo_spostamento: str = ""
    spostabile: bool = False
    # A reversed movement made by mistake, deleted with its reversal (DEC-492).
    cancellabile: bool = False
    # Date, description, category, unit, event and box change, with a reason (DEC-493,
    # DEC-555).
    modificabile: bool = False
    evento_id: int | None
    evento: str | None
    registrato_da: str | None
    creato_il: datetime
    # After an outflow: its unit is now below zero (DEC-463). After any movement: the last cash
    # check no longer matches. Never a block.
    avviso: str | None = None


def _descrizione(m: Movimento, coperto: bool) -> str:
    if not coperto:
        return m.descrizione
    return "Storno: Rimborso di una spesa" if m.storno_di_id else "Rimborso di una spesa"


def _movimento_out(m: Movimento, user=None, pagamenti_visibili: dict | None = None) -> dict:
    pagamento = m.pagamento if m.pagamento_id else None
    visibile = False
    if pagamento is not None and user is not None:
        cache = pagamenti_visibili if pagamenti_visibili is not None else {}
        if pagamento.pk not in cache:
            cache[pagamento.pk] = policy.puo_vedere_pagamento(user, pagamento)
        visibile = cache[pagamento.pk]
    coperto = _coperto(user, m)
    return {
        "pagamento_id": pagamento.pk if pagamento else None,
        "ricevuta": pagamento.numero if pagamento else None,
        "metodo_nome": pagamento.get_metodo_display() if pagamento else None,
        "puo_vedere_pagamento": visibile,
        "motivo_spostamento": "" if coperto else m.motivo_spostamento,
        "spostabile": user is not None
        and policy.puo_spostare_movimenti(user)
        and servizi.spostabile(m),
        "cancellabile": user is not None
        and policy.puo_cancellare_movimenti(user)
        and servizi.coppia_stornata(m) is not None,
        "modificabile": user is not None
        and policy.puo_cancellare_movimenti(user)
        and servizi.modificabile(m),
        "voce_id": m.voce_id,
        "id": m.pk,
        "cassa_id": m.cassa_id,
        "cassa": m.cassa.nome,
        "tipo": m.tipo,
        "tipo_nome": m.get_tipo_display(),
        "data": m.data,
        "importo": m.importo,
        "effetto": m.effetto,
        "descrizione": _descrizione(m, coperto),
        "voce_riga": m.voce_riga,
        "voce_nome": m.voce_nome,
        "unita_id": m.unita_id,
        "cassa_destinazione": m.cassa_destinazione.nome if m.cassa_destinazione else None,
        "ha_giustificativo": bool(m.giustificativo) and not coperto,
        "senza_giustificativo": m.senza_giustificativo and not hasattr(m, "storno") and not coperto,
        "storno_di": m.storno_di_id,
        "stornato": hasattr(m, "storno"),
        "motivo_storno": "" if coperto else m.motivo_storno,
        "da_quote": m.pagamento_id is not None,
        "evento_id": m.evento_id,
        "evento": m.evento.titolo if m.evento_id else None,
        # Often the capo refunded, or who refunded them.
        "registrato_da": None if coperto else _nome_utente(m.registrato_da),
        "creato_il": m.creato_il,
    }


@router.get("/movimenti", response=list[MovimentoOut])
def movimenti(request, cassa: int | None = None, anno: int | None = None, unita: int | None = None):
    _guardia(request)
    periodo = _anno(anno)
    elenco = _visibili(request.auth).filter(data__gte=periodo.inizio, data__lte=periodo.fine)
    if cassa is not None:
        elenco = elenco.filter(cassa_id=cassa) | elenco.filter(cassa_destinazione_id=cassa)
    if unita is not None:
        # Two linked units with shared cash: their movements together (DEC-288).
        elenco = elenco.filter(unita_id__in=servizi.coppia(unita))
    elenco = elenco.select_related(
        "cassa",
        "cassa_destinazione",
        "registrato_da__persona",
        "evento",
        "pagamento",
        "storno",
        "spesa_anticipata",
        "storno_di__spesa_anticipata",
    )
    visibili: dict[int, bool] = {}
    return [_movimento_out(m, request.auth, visibili) for m in elenco.order_by("-data", "-pk")]


@router.post("/movimenti", response={201: MovimentoOut})
def registra_movimento(request, dati: MovimentoIn):
    """Also offline (queued with an Idempotency-Key, DEC-96)."""
    utente = request.auth
    if dati.tipo == TipoMovimento.RETTIFICA:
        raise HttpError(400, "Una rettifica si registra solo con una verifica di cassa.")
    cassa = get_object_or_404(Cassa, pk=dati.cassa_id)
    unita_id = cassa.unita_id if cassa.tipo == TipoCassa.CONTANTI else dati.unita_id
    if not policy.puo_registrare_in_cassa(utente, cassa) or not (
        policy.puo_registrare_movimenti(utente, unita_id)
    ):
        raise HttpError(403, "Non puoi registrare movimenti su questa cassa per questa unità.")
    evento = None
    if dati.evento_id is not None:
        evento = get_object_or_404(policy.eventi_visibili(utente), pk=dati.evento_id)
    destinazione = None
    if dati.cassa_destinazione_id:
        destinazione = get_object_or_404(Cassa, pk=dati.cassa_destinazione_id)
        if not policy.puo_registrare_in_cassa(utente, destinazione):
            raise HttpError(403, "Non puoi versare in quella cassa.")
    try:
        movimento = servizi.registra(
            cassa=cassa,
            tipo=dati.tipo,
            data=dati.data,
            importo=dati.importo,
            descrizione=dati.descrizione,
            voce_id=dati.voce_id,
            unita=Unita.objects.filter(pk=unita_id).first() if unita_id else None,
            cassa_destinazione=destinazione,
            giustificativo=servizi.giustificativo_da_testo(dati.giustificativo),
            evento=evento,
            utente=utente,
        )
    except ValidationError as errore:
        raise _errore(errore) from errore
    return Status(201, {**_movimento_out(movimento, utente), "avviso": servizi.avvisi([movimento])})


def _movimento(request, movimento_id: int) -> Movimento:
    _guardia(request)
    return get_object_or_404(_visibili(request.auth), pk=movimento_id)


class Motivo(Schema):
    motivo: str


@router.post("/movimenti/{movimento_id}/storno", response=MovimentoOut)
def storna(request, movimento_id: int, dati: Motivo):
    movimento = _movimento(request, movimento_id)
    if not policy.puo_registrare_movimenti(request.auth, movimento.unita_id):
        raise HttpError(403, "Non puoi stornare questo movimento.")
    if movimento.cassa_destinazione_id and not all(
        policy.puo_registrare_in_cassa(request.auth, c)
        for c in (movimento.cassa, movimento.cassa_destinazione)
    ):
        raise HttpError(403, "Un giroconto lo storna chi può registrare in tutte e due le casse.")
    if movimento.pagamento_id and not movimento.pagamento.annullato_il:
        raise HttpError(400, "È l'incasso di un pagamento di quote: annulla il pagamento.")
    try:
        storno = servizi.storna(movimento, request.auth, dati.motivo)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return {**_movimento_out(storno, request.auth), "avviso": servizi.avvisi([storno])}


class ModificaIn(Schema):
    motivo: str
    data: date
    descrizione: str
    voce_id: str = ""
    unita_id: int | None = None
    evento_id: int | None = None
    # The right cash box, checked as when it is moved (DEC-555); None leaves it.
    cassa_id: int | None = None


@router.put("/movimenti/{int:movimento_id}", response=MovimentoOut)
def modifica(request, movimento_id: int, dati: ModificaIn):
    """Everything but amount and type, with a reason (DEC-493)."""
    movimento = _movimento(request, movimento_id)
    if not policy.puo_cancellare_movimenti(request.auth):
        raise HttpError(403, "I movimenti li modificano i capigruppo e il tesoriere di gruppo.")
    unita = get_object_or_404(Unita, pk=dati.unita_id) if dati.unita_id else None
    evento = (
        get_object_or_404(policy.eventi_visibili(request.auth), pk=dati.evento_id)
        if dati.evento_id
        else None
    )
    cassa = get_object_or_404(Cassa, pk=dati.cassa_id) if dati.cassa_id else None
    try:
        servizi.modifica(
            movimento,
            motivo=dati.motivo,
            data=dati.data,
            descrizione=dati.descrizione,
            voce_id=dati.voce_id,
            unita=unita,
            evento=evento,
            cassa=cassa,
        )
    except ValidationError as errore:
        raise _errore(errore) from errore
    return _movimento_out(movimento, request.auth)


@router.post("/movimenti/{movimento_id}/cancella", response={204: None})
def cancella(request, movimento_id: int, dati: Motivo):
    """A reversed movement made by mistake, deleted with its reversal (DEC-492)."""
    movimento = _movimento(request, movimento_id)
    if not policy.puo_cancellare_movimenti(request.auth):
        raise HttpError(403, "I movimenti li cancellano i capigruppo e il tesoriere di gruppo.")
    try:
        servizi.cancella(movimento, dati.motivo, request.auth)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return Status(204, None)


class Giustificativo(Schema):
    giustificativo: str


@router.post("/movimenti/{movimento_id}/giustificativo", response=MovimentoOut)
def aggiungi_giustificativo(request, movimento_id: int, dati: Giustificativo):
    """The photo may come later; once there, it stays (it is part of the record)."""
    movimento = _movimento(request, movimento_id)
    if not policy.puo_registrare_movimenti(request.auth, movimento.unita_id):
        raise HttpError(403, "Non puoi modificare questo movimento.")
    if _coperto(request.auth, movimento):
        raise HttpError(403, "I giustificativi dei rimborsi li vedono i capi.")
    if movimento.giustificativo:
        raise HttpError(400, "Il movimento ha già il suo giustificativo.")
    try:
        movimento.giustificativo = servizi.giustificativo_da_testo(dati.giustificativo)
    except ValidationError as errore:
        raise _errore(errore) from errore
    movimento.save(update_fields=["giustificativo", "aggiornato_il"])
    return _movimento_out(movimento, request.auth)


class SpostaIn(Schema):
    movimenti: list[int]
    cassa_id: int
    motivo: str
    # In the bank or PayPal account: each its proposed unit, or `unita_id` (None = the
    # group) for all. Ignored for a cash box, whose unit it is.
    unita_proposta: bool = True
    unita_id: int | None = None
    # The way the fees were paid, corrected with the move (DEC-462).
    metodo: MetodoPagamento | None = None


class SpostatiOut(Schema):
    spostati: int
    movimenti: list[MovimentoOut]


@router.post("/movimenti/sposta", response=SpostatiOut)
def sposta(request, dati: SpostaIn):
    """To the right cash box or unit, all together or none (DEC-462). Online only."""
    _guardia(request)
    if not policy.puo_spostare_movimenti(request.auth):
        raise HttpError(403, "I movimenti li spostano i capigruppo e il tesoriere di gruppo.")
    cassa = get_object_or_404(Cassa, pk=dati.cassa_id)
    scelti = list(_visibili(request.auth).filter(pk__in=set(dati.movimenti)))
    if len(scelti) != len(set(dati.movimenti)):
        raise HttpError(404, "Movimento non trovato.")
    unita = servizi.PROPOSTA
    if not dati.unita_proposta:
        unita = get_object_or_404(Unita, pk=dati.unita_id) if dati.unita_id else None
    try:
        spostati = servizi.sposta(scelti, cassa, dati.motivo, unita=unita, metodo=dati.metodo)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return {
        "spostati": len(spostati),
        "movimenti": [_movimento_out(m, request.auth) for m in spostati],
    }


def _file(campo):
    if not campo:
        raise HttpError(404, "Nessun giustificativo.")
    return FileResponse(campo.open("rb"), filename=campo.name.rsplit("/", 1)[-1])


@router.get("/movimenti/{movimento_id}/giustificativo")
def giustificativo(request, movimento_id: int):
    movimento = _movimento(request, movimento_id)
    if _coperto(request.auth, movimento):
        raise HttpError(404, "Nessun giustificativo.")
    return _file(movimento.giustificativo)


# --- Cash checks (DEC-11) ----------------------------------------------------------------------


class VerificaIn(Schema):
    data: date
    saldo_contato: Decimal
    motivo: str = ""


class VerificaOut(Schema):
    id: int
    data: date
    saldo_contato: Decimal
    saldo_app: Decimal
    differenza: Decimal
    motivo: str
    registrata_da: str | None


def _verifica_out(v: VerificaCassa) -> dict:
    return {
        "id": v.pk,
        "data": v.data,
        "saldo_contato": v.saldo_contato,
        "saldo_app": v.saldo_app,
        "differenza": v.differenza,
        "motivo": v.motivo,
        "registrata_da": _nome_utente(v.registrata_da),
    }


def _cassa_verificabile(request, cassa_id: int) -> Cassa:
    cassa = get_object_or_404(Cassa, pk=cassa_id)
    if cassa.unita_id is None and not policy.puo_gestire_casse(request.auth):
        raise HttpError(403, "Il conto del gruppo lo verificano capigruppo e tesoriere di gruppo.")
    if not policy.puo_registrare_in_cassa(request.auth, cassa):
        raise HttpError(403, "La verifica la fanno il tesoriere o il capo unità.")
    return cassa


@router.get("/casse/{cassa_id}/verifiche", response=list[VerificaOut])
def verifiche(request, cassa_id: int):
    _guardia(request)
    cassa = get_object_or_404(_casse_visibili(request.auth), pk=cassa_id)
    if not policy.vede_saldo(request.auth, cassa):
        raise HttpError(403, "Le verifiche dei conti del gruppo le vedono i capi.")
    return [_verifica_out(v) for v in cassa.verifiche.select_related("registrata_da__persona")]


@router.post("/casse/{cassa_id}/verifiche", response={201: VerificaOut})
def verifica(request, cassa_id: int, dati: VerificaIn):
    cassa = _cassa_verificabile(request, cassa_id)
    try:
        esito = servizi.verifica(
            cassa,
            data=dati.data,
            saldo_contato=dati.saldo_contato,
            motivo=dati.motivo,
            utente=request.auth,
        )
    except ValidationError as errore:
        raise _errore(errore) from errore
    return Status(201, _verifica_out(esito))


# --- Expenses paid by a capo (DEC-86) ----------------------------------------------------------


class SpesaIn(Schema):
    capo_id: int | None = None  # default: the user
    data: date
    importo: Decimal
    descrizione: str
    unita_id: int | None = None
    evento_id: int | None = None
    giustificativo: str = ""


class SpesaOut(Schema):
    id: int
    capo_id: int
    capo: str
    data: date
    importo: Decimal
    descrizione: str
    unita_id: int | None
    evento_id: int | None = None
    evento: str | None = None
    ha_giustificativo: bool
    stato: str  # da_rimborsare, rimborsata, respinta
    rimborsata_il: date | None
    motivo_rifiuto: str
    puo_rimborsare: bool
    avviso: str | None = None  # the refund took the unit below zero (DEC-463)


def _spesa_out(user, s: SpesaAnticipata) -> dict:
    stato = "rimborsata" if s.rimborso_id else "respinta" if s.respinta_il else "da_rimborsare"
    return {
        "id": s.pk,
        "capo_id": s.capo_id,
        "capo": f"{s.capo.nome} {s.capo.cognome}",
        "data": s.data,
        "importo": s.importo,
        "descrizione": s.descrizione,
        "unita_id": s.unita_id,
        "evento_id": s.evento_id,
        "evento": s.evento.titolo if s.evento_id else None,
        "ha_giustificativo": bool(s.giustificativo),
        "stato": stato,
        "rimborsata_il": s.rimborso.data if s.rimborso_id else None,
        "motivo_rifiuto": s.motivo_rifiuto,
        "puo_rimborsare": stato == "da_rimborsare"
        and policy.puo_rimborsare_spesa(user, s.unita_id),
    }


def _spese_visibili(user):
    spese = SpesaAnticipata.objects.select_related("capo", "rimborso", "evento")
    if policy.unita_cassa_visibili(user) is None and policy.e_capo_censito(user):
        return spese  # the Co.Ca.
    propria = policy.persona_di(user)
    return spese.filter(capo=propria) if propria else spese.none()


@router.get("/spese-anticipate", response=list[SpesaOut])
def spese_anticipate(request):
    return [_spesa_out(request.auth, s) for s in _spese_visibili(request.auth)]


@router.post("/spese-anticipate", response={201: SpesaOut})
def registra_spesa(request, dati: SpesaIn):
    utente = request.auth
    capo = (
        Persona.objects.filter(pk=dati.capo_id).first()
        if dati.capo_id
        else policy.persona_di(utente)
    )
    if capo is None or not policy.puo_registrare_spesa_anticipata(utente, capo, dati.unita_id):
        # The same answer for any id: it never tells whose it is (DEC-587).
        raise HttpError(
            403,
            "Una spesa la registra il capo che l'ha pagata, o chi può rimborsarla per quell'unità.",
        )
    if dati.data > date.today():
        raise HttpError(400, "La data non può essere nel futuro.")
    if dati.importo <= 0:
        raise HttpError(400, "L'importo deve essere positivo.")
    try:
        file = servizi.giustificativo_da_testo(dati.giustificativo)
    except ValidationError as errore:
        raise _errore(errore) from errore
    spesa = SpesaAnticipata(
        capo=capo,
        data=dati.data,
        importo=dati.importo,
        descrizione=dati.descrizione.strip(),
        unita=get_object_or_404(Unita, pk=dati.unita_id) if dati.unita_id else None,
        evento=(
            get_object_or_404(policy.eventi_visibili(utente), pk=dati.evento_id)
            if dati.evento_id
            else None
        ),
        registrata_da=utente,
    )
    if file is not None:
        spesa.giustificativo = file
    spesa.save()
    transaction.on_commit(lambda: servizi.avvisa_spesa_da_rimborsare(spesa))
    return Status(201, _spesa_out(utente, spesa))


class RimborsoIn(Schema):
    cassa_id: int
    data: date | None = None


def _spesa(request, spesa_id: int) -> SpesaAnticipata:
    return get_object_or_404(_spese_visibili(request.auth), pk=spesa_id)


@router.post("/spese-anticipate/{spesa_id}/rimborsa", response=SpesaOut)
def rimborsa(request, spesa_id: int, dati: RimborsoIn):
    spesa = _spesa(request, spesa_id)
    cassa = get_object_or_404(Cassa, pk=dati.cassa_id)
    utente = request.auth
    if not policy.puo_rimborsare_spesa(utente, spesa.unita_id) or not (
        policy.puo_registrare_in_cassa(utente, cassa)
    ):
        raise HttpError(403, "I rimborsi li registrano i tesorieri e il capo unità.")
    try:
        with transaction.atomic():
            movimento = servizi.rimborsa(spesa, cassa, utente, dati.data)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return {**_spesa_out(utente, spesa), "avviso": servizi.avvisi([movimento])}


@router.post("/spese-anticipate/{spesa_id}/respingi", response=SpesaOut)
def respingi(request, spesa_id: int, dati: Motivo):
    spesa = _spesa(request, spesa_id)
    if not policy.puo_rimborsare_spesa(request.auth, spesa.unita_id):
        raise HttpError(403, "Le spese le valutano i tesorieri e il capo unità.")
    try:
        servizi.respingi(spesa, dati.motivo)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return _spesa_out(request.auth, spesa)


@router.get("/spese-anticipate/{spesa_id}/giustificativo")
def giustificativo_spesa(request, spesa_id: int):
    return _file(_spesa(request, spesa_id).giustificativo)


# --- Each unit's money (DEC-463) ---------------------------------------------------------------


class SoldiUnitaOut(Schema):
    # Empty: the group; two ids: linked units with their cash united (DEC-288).
    unita_ids: list[int]
    conto: Decimal
    paypal: Decimal
    cassa: Decimal
    totale: Decimal
    sotto_zero: bool


class AssegnazioneOut(Schema):
    id: int
    conto_id: int
    conto: str
    data: date
    importo: Decimal
    unita_id: int
    al_unita: bool
    motivo: str
    registrata_da: str | None


class SoldiPerUnitaOut(Schema):
    dal: date
    righe: list[SoldiUnitaOut]
    # Parts of the accounts given to units or back (DEC-463), those of the rows shown.
    assegnazioni: list[AssegnazioneOut] = []
    puo_assegnare: bool = False


def _assegnazione_out(a: AssegnazioneConto) -> dict:
    return {
        "id": a.pk,
        "conto_id": a.conto_id,
        "conto": a.conto.nome,
        "data": a.data,
        "importo": a.importo,
        "unita_id": a.unita_id,
        "al_unita": a.al_unita,
        "motivo": a.motivo,
        "registrata_da": _nome_utente(a.registrata_da),
    }


@router.get("/soldi-per-unita", response=SoldiPerUnitaOut)
def soldi_per_unita(request):
    """The Co.Ca. every row; an R/S treasurer only their unit's (not the account's balance,
    DEC-151)."""
    _guardia(request)
    visibili = policy.unita_cassa_visibili(request.auth)
    righe = servizi.soldi_per_unita()
    assegnazioni = AssegnazioneConto.objects.select_related("conto", "registrata_da__persona")
    if visibili is not None:
        righe = [r for r in righe if set(r["unita_ids"]) & visibili]
        assegnazioni = assegnazioni.filter(unita_id__in=visibili)
    return {
        "dal": servizi.INIZIO_PER_UNITA,
        "righe": righe,
        "assegnazioni": [_assegnazione_out(a) for a in assegnazioni],
        "puo_assegnare": policy.puo_assegnare_parti_del_conto(request.auth),
    }


class AssegnazioneIn(Schema):
    conto_id: int
    unita_id: int
    importo: Decimal
    data: date
    al_unita: bool = True
    motivo: str


class AssegnataOut(Schema):
    assegnazione: AssegnazioneOut
    avviso: str | None = None


@router.post("/assegnazioni-conto", response={201: AssegnataOut})
def assegna(request, dati: AssegnazioneIn):
    """A part of the bank or PayPal account to a unit, or back to the group (DEC-463)."""
    if not policy.puo_assegnare_parti_del_conto(request.auth):
        raise HttpError(
            403, "Le parti del conto le assegnano il tesoriere di gruppo e i capigruppo."
        )
    conto = get_object_or_404(Cassa, pk=dati.conto_id)
    unita = get_object_or_404(Unita, pk=dati.unita_id)
    try:
        assegnazione, avviso = servizi.assegna(
            conto=conto,
            unita=unita,
            importo=dati.importo,
            data=dati.data,
            al_unita=dati.al_unita,
            motivo=dati.motivo,
            utente=request.auth,
        )
    except ValidationError as errore:
        raise _errore(errore) from errore
    return Status(201, {"assegnazione": _assegnazione_out(assegnazione), "avviso": avviso})


# --- Totals for the national report (DEC-87) -----------------------------------------------


class RigaModelloD(Schema):
    lato: str
    riga: str
    titolo: str
    totale: Decimal


class ModelloDOut(Schema):
    anno_bilancio: str
    anno_etichetta: str
    righe: list[RigaModelloD]
    entrate: Decimal
    uscite: Decimal
    rettifiche: Decimal
    saldi: list[CassaOut]


@router.get("/modello-d", response=ModelloDOut)
def modello_d(request, anno: int | None = None):
    """The totals to copy by hand into the national report (DEC-06, DEC-87)."""
    if policy.unita_cassa_visibili(request.auth) is not None:
        raise HttpError(403, "Il rendiconto lo vede la Co.Ca.")
    periodo = _anno(anno)
    return {
        **servizi.modello_d(periodo),
        "anno_etichetta": periodo.etichetta,
        "saldi": [_cassa_out(request.auth, c) for c in Cassa.objects.all()],
    }


# --- The complete Modello D (DEC-477) -------------------------------------------------------


class Coppia(Schema):
    corrente: Decimal
    precedente: Decimal


class RigaRendiconto(Schema):
    riga: str
    numero: str
    titolo: str
    corrente: Decimal
    precedente: Decimal


class SezioneRendiconto(Schema):
    lato: str
    lettera: str  # empty for investments and divestments, unlettered on the form
    titolo: str
    righe: list[RigaRendiconto]
    corrente: Decimal
    precedente: Decimal


class Saldi(Schema):
    cassa: Decimal
    depositi: Decimal
    totale: Decimal


class SaldiAnni(Schema):
    corrente: Saldi
    precedente: Saldi | None  # None: the year before written by hand has no start


class RendicontoOut(Schema):
    anno_bilancio: str
    anno_etichetta: str
    precedente_etichetta: str
    sezioni: list[SezioneRendiconto]
    entrate_gestione: Coppia
    uscite_gestione: Coppia
    avanzo_gestione: Coppia
    entrate_investimenti: Coppia
    uscite_investimenti: Coppia
    avanzo_investimenti: Coppia
    avanzo_complessivo: Coppia
    inizio: SaldiAnni
    fine: SaldiAnni
    precedente_a_mano: bool
    precedente_scrivibile: bool
    quadra: bool


def _rendiconto(request, anno: int | None) -> dict:
    from .rendiconto import rendiconto

    if policy.unita_cassa_visibili(request.auth) is not None:
        raise HttpError(403, "Il rendiconto lo vede la Co.Ca.")
    return rendiconto(_anno(anno))


@router.get("/modello-d/completo", response=RendicontoOut)
def modello_d_completo(request, anno: int | None = None):
    """The whole form, as the official one; online only."""
    return _rendiconto(request, anno)


def _scaricabile(contenuto: bytes, tipo: str, nome: str) -> HttpResponse:
    risposta = HttpResponse(contenuto, content_type=tipo)
    risposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    return risposta


@router.get("/modello-d.pdf")
def modello_d_pdf(request, anno: int | None = None):
    from .rendiconto import pdf

    dati = _rendiconto(request, anno)
    nome = f"modello-d-{dati['anno_etichetta'].replace('/', '-')}.pdf"
    return _scaricabile(pdf(dati), "application/pdf", nome)


@router.get("/modello-d.xlsx")
def modello_d_xlsx(request, anno: int | None = None):
    from .rendiconto import xlsx

    dati = _rendiconto(request, anno)
    nome = f"modello-d-{dati['anno_etichetta'].replace('/', '-')}.xlsx"
    tipo = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return _scaricabile(xlsx(dati), tipo, nome)


class AnnoAManoIn(Schema):
    # {"E:A.1": "1234.56", …}: side and line of the Modello D; missing = zero.
    righe: dict[str, Decimal]
    cassa: Decimal
    depositi: Decimal


@router.put("/modello-d/anno-a-mano/{anno}", response=RendicontoOut)
def scrivi_anno_a_mano(request, anno: int, dati: AnnoAManoIn):
    """The totals of a year outside the cash book, for the "previous year" column of the
    next one (DEC-478): the group's treasurers and the capigruppo."""
    from .models import AnnoFuoriPrimaNota
    from .rendiconto import nel_libro

    if not policy.puo_gestire_casse(request.auth):
        raise HttpError(403, "L'anno precedente lo scrivono i capigruppo e il tesoriere di gruppo.")
    periodo = AnnoAssociativo(anno)
    if nel_libro(periodo):
        raise HttpError(400, "Quest'anno è già in prima nota: i suoi totali vengono da lì.")
    righe_valide = {f"{lato}:{riga}" for lato, riga, _ in catalogo(periodo.successivo()).righe}
    if set(dati.righe) - righe_valide:
        raise HttpError(400, "Una riga non è del Modello D.")
    AnnoFuoriPrimaNota.objects.update_or_create(
        anno=anno,
        defaults={
            "righe": {k: str(v) for k, v in dati.righe.items() if v},
            "cassa": dati.cassa,
            "depositi": dati.depositi,
            "scritto_da": request.auth,
        },
    )
    return _rendiconto(request, anno + 1)


# --- Fees sent to the national, Zona and regional levels (DEC-475) --------------------------


class VersatiOut(Schema):
    nazionale: Decimal
    zona: Decimal
    regione: Decimal


class CensimentiOut(Schema):
    anno_etichetta: str
    incassato: Decimal
    versati: VersatiOut
    proposta: Decimal


class VersamentoIn(Schema):
    livello: str  # nazionale, zona, regione
    importo: Decimal
    data: date
    cassa_id: int


def _tesoreria_di_gruppo(request) -> None:
    if not policy.puo_gestire_casse(request.auth):
        raise HttpError(403, "I censimenti li versano i capigruppo e il tesoriere di gruppo.")


@router.get("/censimenti", response=CensimentiOut)
def censimenti(request, anno: int | None = None):
    _tesoreria_di_gruppo(request)
    periodo = _anno(anno)
    return {**servizi.censimenti(periodo), "anno_etichetta": periodo.etichetta}


@router.post("/censimenti/versamenti", response={201: CensimentiOut})
def versa_censimenti(request, dati: VersamentoIn):
    _tesoreria_di_gruppo(request)
    cassa = get_object_or_404(Cassa, pk=dati.cassa_id)
    try:
        servizi.versa_censimenti(
            livello=dati.livello,
            importo=dati.importo,
            data=dati.data,
            cassa=cassa,
            utente=request.auth,
        )
    except ValidationError as errore:
        raise _errore(errore) from errore
    periodo = AnnoAssociativo.da_data(dati.data)
    return Status(201, {**servizi.censimenti(periodo), "anno_etichetta": periodo.etichetta})


# --- Fee payments recorded before the boxes were set up -------------------------------------


class FuoriPrimaNota(Schema):
    pagamenti: int
    importo: Decimal


class Riporto(Schema):
    cassa_id: int | None = None


class Riportati(Schema):
    riportati: int


@router.get("/pagamenti-fuori-prima-nota", response=FuoriPrimaNota)
def fuori_prima_nota(request):
    if not policy.puo_gestire_casse(request.auth):
        raise HttpError(403, "Le casse le configurano i capigruppo e il tesoriere di gruppo.")
    pagamenti = servizi.pagamenti_fuori_prima_nota()
    return {
        "pagamenti": pagamenti.count(),
        "importo": sum(pagamenti.values_list("importo", flat=True), Decimal("0")),
    }


@router.post("/pagamenti-fuori-prima-nota", response=Riportati)
def riporta(request, dati: Riporto):
    if not policy.puo_gestire_casse(request.auth):
        raise HttpError(403, "Le casse le configurano i capigruppo e il tesoriere di gruppo.")
    cassa = get_object_or_404(Cassa, pk=dati.cassa_id) if dati.cassa_id else None
    try:
        return {"riportati": servizi.riporta_in_prima_nota(request.auth, cassa)}
    except ValidationError as errore:
        raise _errore(errore) from errore
