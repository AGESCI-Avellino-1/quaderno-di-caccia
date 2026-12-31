"""Fees, payments, receipts (see models). Every endpoint asks the policy."""

from datetime import date, datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import File, Router, Schema, UploadedFile
from ninja.errors import HttpError
from ninja.responses import Status

from apps.anagrafica.models import Appartenenza, Persona
from apps.core.anno import AnnoAssociativo
from apps.core.chiusura import anno_chiuso, controlla_anno_aperto
from apps.impostazioni import avvisi_capigruppo
from apps.organizzazione.models import Gruppo, Unita
from apps.permessi import policy

from . import crediti, modi_pagamento, pagamenti_paypal, ricevute, segnalazioni, servizi
from .models import (
    RIMBORSI_IN_ATTESA,
    Agevolazione,
    CategoriaQuota,
    Credito,
    Destinatari,
    LegameConiugale,
    MetodoPagamento,
    Pagamento,
    Quota,
    SegnalazionePagamento,
    StatoSegnalazione,
    TipoQuota,
)
from .ricevute import pdf

router = Router(tags=["quote"])


def _valida(oggetto) -> None:
    try:
        oggetto.full_clean()
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore


def _anno(anno: int | None) -> int:
    return anno or AnnoAssociativo.corrente().anno_fine


# --- Fee types (only the group) ---------------------------------------------------------


class TipoQuotaIn(Schema):
    nome: str
    categoria: CategoriaQuota
    anno: int
    importo: Decimal
    sconto_famiglia: Decimal = Decimal("0")
    destinatari: Destinatari
    unita: list[int] = []
    scadenza: date | None = None
    mesi: list[int] = []
    giorno_scadenza: int | None = None


class TipoQuotaOut(TipoQuotaIn):
    id: int
    categoria_nome: str
    destinatari_nome: str
    anno_etichetta: str
    emesse: int


def _tipo_out(tipo: TipoQuota) -> dict:
    return {
        "id": tipo.pk,
        "nome": tipo.nome,
        "categoria": tipo.categoria,
        "categoria_nome": tipo.get_categoria_display(),
        "anno": tipo.anno,
        "anno_etichetta": tipo.anno_associativo.etichetta,
        "importo": tipo.importo,
        "sconto_famiglia": tipo.sconto_famiglia,
        "destinatari": tipo.destinatari,
        "destinatari_nome": tipo.get_destinatari_display(),
        "unita": [u.pk for u in tipo.unita.all()],
        "scadenza": tipo.scadenza,
        "mesi": tipo.mesi,
        "giorno_scadenza": tipo.giorno_scadenza,
        "emesse": tipo.quote.valide().count(),
    }


def _gestore(request) -> None:
    if not policy.puo_gestire_quote(request.auth):
        raise HttpError(403, "Le quote le gestiscono i capigruppo e il tesoriere di gruppo.")


def _anno_aperto(*anni: int) -> None:
    """No new fee, nor a change to a type, in a closed year (DEC-45)."""
    try:
        controlla_anno_aperto(*(AnnoAssociativo(anno).fine for anno in anni))
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore


def _salva_tipo(tipo: TipoQuota, dati: TipoQuotaIn) -> TipoQuota:
    _anno_aperto(dati.anno, *([tipo.anno] if tipo.pk else []))
    if (
        tipo.pk
        and tipo.quote.exists()
        and (tipo.categoria, tipo.anno) != (dati.categoria, dati.anno)
    ):
        raise HttpError(400, "Categoria e anno non si cambiano dopo l'emissione.")
    for campo in ("nome", "categoria", "anno", "importo", "sconto_famiglia", "destinatari"):
        setattr(tipo, campo, getattr(dati, campo))
    tipo.nome = tipo.nome.strip()
    mensile = dati.categoria == CategoriaQuota.MENSILE
    tipo.scadenza = None if mensile else dati.scadenza
    tipo.mesi = sorted(set(dati.mesi)) if mensile else []
    tipo.giorno_scadenza = dati.giorno_scadenza if mensile else None
    unita = list(Unita.objects.filter(pk__in=dati.unita))
    if dati.destinatari == Destinatari.UNITA and not unita:
        raise HttpError(400, "Scegli almeno un'unità.")
    _valida(tipo)
    with transaction.atomic():
        tipo.save()
        tipo.unita.set(unita if dati.destinatari == Destinatari.UNITA else [])
    return tipo


@router.get("/quote/tipi", response=list[TipoQuotaOut])
def tipi_quota(request, anno: int | None = None):
    if not policy.puo_vedere_situazione_quote(request.auth):
        raise HttpError(403, "Non puoi vedere le quote.")
    # An event's fee is set on the event (DEC-77), a BuonaCaccia one at registration.
    tipi = (
        TipoQuota.objects.filter(anno=_anno(anno))
        .exclude(
            categoria__in=[
                CategoriaQuota.EVENTO,
                CategoriaQuota.BUONACACCIA,
                CategoriaQuota.SCOUTSHOP,
            ]
        )
        .prefetch_related("unita")
    )
    return [_tipo_out(t) for t in tipi]


@router.post("/quote/tipi", response={201: TipoQuotaOut})
def crea_tipo_quota(request, dati: TipoQuotaIn):
    _gestore(request)
    return Status(201, _tipo_out(_salva_tipo(TipoQuota(), dati)))


@router.put("/quote/tipi/{tipo_id}", response=TipoQuotaOut)
def modifica_tipo_quota(request, tipo_id: int, dati: TipoQuotaIn):
    """Fees already issued keep their amount and discount."""
    _gestore(request)
    return _tipo_out(_salva_tipo(get_object_or_404(TipoQuota, pk=tipo_id), dati))


class Emissione(Schema):
    emesse: int


@router.post("/quote/tipi/{tipo_id}/emetti", response=Emissione)
def emetti_tipo(request, tipo_id: int):
    """Issue now what the daily job would issue: periods already started."""
    _gestore(request)
    tipo = get_object_or_404(TipoQuota, pk=tipo_id)
    _anno_aperto(tipo.anno)
    return {"emesse": len(servizi.emetti(tipo))}


# --- Fees of a member ----------------------------------------------------------------------


class AgevolazioneOut(Schema):
    importo: Decimal
    decisa_il: date
    nota: str = ""  # only for the Co.Ca.


class QuotaOut(Schema):
    id: int
    persona_id: int
    persona: str
    descrizione: str
    categoria: CategoriaQuota
    periodo: date
    scadenza: date
    # None for who sees only what was paid and what is left (DEC-586).
    importo: Decimal | None
    sconto: Decimal | None
    agevolazione: AgevolazioneOut | None
    dovuto: Decimal | None
    pagato: Decimal
    residuo: Decimal
    annullata: bool
    motivo_annullamento: str = ""
    # Unpaid from an earlier year, shown with the year asked (DEC-216).
    arretrata: bool = False
    # A payment the family reported waits for the check (DEC-255).
    in_verifica: bool = False


def _quota_out(user, quota: Quota) -> dict:
    agevolazione = getattr(quota, "agevolazione", None)
    coca = policy.puo_vedere_agevolazioni(user)
    vede = policy.puo_vedere_agevolazione_di(user, quota.persona)
    importi = policy.vede_importi_quota(user, quota.persona)
    return {
        "id": quota.pk,
        "persona_id": quota.persona_id,
        "persona": f"{quota.persona.nome} {quota.persona.cognome}",
        "descrizione": quota.descrizione,
        "categoria": quota.tipo.categoria,
        "periodo": quota.periodo,
        "scadenza": quota.scadenza,
        "importo": quota.importo if importi else None,
        "sconto": quota.sconto if importi else None,
        "agevolazione": (
            {
                "importo": agevolazione.importo,
                "decisa_il": agevolazione.decisa_il,
                "nota": agevolazione.nota if coca else "",
            }
            if agevolazione and vede
            else None
        ),
        # With it an R/S treasurer would work out the agevolazione (DEC-586).
        "dovuto": quota.dovuto if importi else None,
        "pagato": quota.pagato,
        "residuo": quota.residuo,
        "annullata": quota.annullata_il is not None,
        "motivo_annullamento": quota.motivo_annullamento if importi else "",
        "arretrata": getattr(quota, "arretrata", False),
    }


def _quote(persone, anno: int) -> list[Quota]:
    """The fees of the year, then those of earlier years still unpaid: they carry over
    as arrears into the following years (DEC-216)."""
    base = Quota.objects.filter(persona__in=persone).select_related(
        "tipo", "persona", "agevolazione"
    )
    ordine = ("persona__cognome", "persona__nome", "periodo", "tipo__nome")
    arretrate = [
        q
        for q in base.filter(tipo__anno__lt=anno, annullata_il__isnull=True).order_by(*ordine)
        if q.residuo > 0
    ]
    for q in arretrate:
        q.arretrata = True
    return list(base.filter(tipo__anno=anno).order_by(*ordine)) + arretrate


def _persona_quote(request, persona_id: int) -> Persona:
    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.puo_vedere_quote(request.auth, persona):
        raise HttpError(404, "Persona non trovata.")
    return persona


class CreditoOut(Schema):
    """What the group owes a family and keeps for its next fees (DEC-553)."""

    id: int
    persona_id: int
    persona: str
    importo: Decimal
    residuo: Decimal
    data: date
    motivo: str
    quota: str
    ricevuta: str
    cassa: str = ""  # for who keeps the cash
    # Left the group, and nobody of the family is in it.
    da_rimborsare: bool = False
    puo_rimborsare: bool = False


def _credito_out(user, credito: Credito) -> dict:
    riga = credito.restituzione.riga
    puo_rimborsare = policy.puo_rimborsare_credito(user)
    return {
        "id": credito.pk,
        "persona_id": credito.persona_id,
        "persona": f"{credito.persona.nome} {credito.persona.cognome}",
        "importo": credito.importo,
        "residuo": credito.residuo,
        "data": credito.restituzione.data,
        "motivo": credito.restituzione.motivo,
        "quota": riga.quota.descrizione,
        "ricevuta": riga.pagamento.numero,
        "cassa": credito.cassa.nome if puo_rimborsare else "",
        "da_rimborsare": crediti.da_rimborsare(credito),
        "puo_rimborsare": puo_rimborsare,
    }


def _crediti_visibili(user, persone) -> list[dict]:
    """Of a brother or sister too, only to who may see their fees; not to an R/S treasurer,
    who sees only what was paid and what is left (DEC-586) [da verificare]."""
    return [
        _credito_out(user, c)
        for c in crediti.della_famiglia(persone)
        if policy.puo_vedere_quote(user, c.persona) and policy.vede_importi_quota(user, c.persona)
    ]


class RinunciaPossibile(Schema):
    """An event the member paid for, to close if they no longer take part (DEC-553)."""

    evento_id: int
    evento: str
    pagato: Decimal
    # What of it was paid on PayPal inside the app, and may go back there.
    su_paypal: Decimal
    partecipa: bool
    buonacaccia: bool
    anticipata: bool
    puo_rimborsare: bool


def _rinunce(user, persona: Persona) -> list[dict]:
    puo_rimborsare = policy.puo_rimborsare_credito(user)
    return [
        {
            **e,
            "evento_id": e["evento"].pk,
            "evento": e["evento"].titolo,
            "puo_rimborsare": puo_rimborsare,
        }
        for e in crediti.eventi_pagati(persona)
        if policy.puo_lasciare_credito(user, e["evento"])
    ]


class QuotePersonaOut(Schema):
    crediti: list[CreditoOut] = []
    rinunce: list[RinunciaPossibile] = []
    quote: list[QuotaOut]
    famiglia: list[QuotaOut]  # open fees of the family, for one payment over several
    puo_registrare: bool
    puo_gestire: bool
    puo_agevolare: bool
    # Who usually pays, proposed in «Chi paga» (DEC-459): the parents and guardians with
    # parental responsibility, an adult member themself; any other name may be written.
    pagatori: list[str] = []


def _pagatori(persona: Persona) -> list[str]:
    nomi = [
        f"{t.tutore.nome} {t.tutore.cognome}"
        for t in persona.tutori.filter(responsabilita_genitoriale=True)
        .select_related("tutore")
        .order_by("tutore__cognome", "tutore__nome")
    ]
    if not persona.e_minorenne():
        nomi.insert(0, f"{persona.nome} {persona.cognome}")
    return list(dict.fromkeys(nomi))


@router.get("/persone/{persona_id}/quote", response=QuotePersonaOut)
def quote_persona(request, persona_id: int, anno: int | None = None):
    persona = _persona_quote(request, persona_id)
    utente = request.auth
    anno = _anno(anno)
    puo_registrare = policy.puo_registrare_pagamenti(utente, persona)
    famiglia = []
    if puo_registrare:
        altri = Persona.objects.filter(pk__in=servizi.famiglia(persona)).exclude(pk=persona.pk)
        famiglia = [
            q
            for q in _quote(altri, anno)
            if not q.annullata_il and q.residuo > 0 and policy.puo_vedere_quote(utente, q.persona)
        ]
    sue = list(_quote([persona], anno))
    # A fee the family reported paid is flagged in the capo's form too (DEC-464).
    da_verificare = segnalazioni.in_verifica(sue + famiglia)
    famiglia = [{**_quota_out(utente, q), "in_verifica": q.pk in da_verificare} for q in famiglia]
    return {
        "crediti": _crediti_visibili(utente, [persona]),
        "rinunce": _rinunce(utente, persona) if policy.e_capo(utente) else [],
        "quote": [{**_quota_out(utente, q), "in_verifica": q.pk in da_verificare} for q in sue],
        "famiglia": famiglia,
        "puo_registrare": puo_registrare,
        "puo_gestire": policy.puo_gestire_quote(utente),
        "puo_agevolare": policy.puo_registrare_agevolazioni(utente),
        "pagatori": _pagatori(persona) if puo_registrare else [],
    }


class Motivo(Schema):
    motivo: str


@router.post("/quote/{quota_id}/annulla", response=QuotaOut)
def annulla_quota(request, quota_id: int, dati: Motivo):
    _gestore(request)
    quota = get_object_or_404(Quota, pk=quota_id)
    try:
        servizi.annulla_quota(quota, request.auth, dati.motivo)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return _quota_out(request.auth, quota)


class AgevolazioneIn(Schema):
    importo: Decimal
    decisa_il: date
    nota: str = ""


def _solo_pendenze(quota: Quota) -> None:
    """In a closed year an agevolazione is still decided on a fee left unpaid, never on
    one already settled (DEC-216)."""
    if anno_chiuso(quota.periodo) and quota.residuo <= 0:
        raise HttpError(
            400, "L'anno di questa quota è chiuso e la quota è pagata: non si cambia più."
        )


@router.put("/quote/{quota_id}/agevolazione", response=QuotaOut)
def agevola(request, quota_id: int, dati: AgevolazioneIn):
    """DEC-82: decided by the Co.Ca., recorded here."""
    if not policy.puo_registrare_agevolazioni(request.auth):
        raise HttpError(403, "Le agevolazioni le registrano i capigruppo e il tesoriere di gruppo.")
    quota = get_object_or_404(Quota.objects.select_related("tipo", "persona"), pk=quota_id)
    if quota.annullata_il:
        raise HttpError(400, "La quota è annullata.")
    _solo_pendenze(quota)
    agevolazione = getattr(quota, "agevolazione", None) or Agevolazione(quota=quota)
    agevolazione.importo = dati.importo
    agevolazione.decisa_il = dati.decisa_il
    agevolazione.nota = dati.nota.strip()
    agevolazione.registrata_da = request.auth
    _valida(agevolazione)
    if quota.importo - quota.sconto - dati.importo < quota.pagato:
        raise HttpError(400, "La famiglia ha già pagato più di quanto resterebbe dovuto.")
    agevolazione.save()
    quota.agevolazione = agevolazione
    return _quota_out(request.auth, quota)


@router.delete("/quote/{quota_id}/agevolazione", response=QuotaOut)
def togli_agevolazione(request, quota_id: int):
    if not policy.puo_registrare_agevolazioni(request.auth):
        raise HttpError(403, "Le agevolazioni le registrano i capigruppo e il tesoriere di gruppo.")
    quota = get_object_or_404(Quota.objects.select_related("tipo", "persona"), pk=quota_id)
    _solo_pendenze(quota)
    Agevolazione.objects.filter(quota=quota).delete()
    return _quota_out(request.auth, Quota.objects.get(pk=quota.pk))


# --- Situation of a unit (DEC-92: the Co.Ca. and the unit's treasurer) -----------------


class RigaSituazione(Schema):
    persona_id: int
    persona: str
    dovuto: Decimal | None  # None for an R/S treasurer (DEC-586)
    pagato: Decimal
    residuo: Decimal
    scadute: int  # open fees past their due date


@router.get("/quote/situazione", response=list[RigaSituazione])
def situazione(request, unita: int, anno: int | None = None):
    unita_obj = get_object_or_404(Unita, pk=unita)
    if not policy.puo_vedere_situazione_quote(request.auth, unita_obj):
        raise HttpError(403, "Non puoi vedere le quote di questa unità.")
    anno = _anno(anno)
    anno_obj = AnnoAssociativo(anno)
    persone = Persona.objects.filter(
        pk__in=Appartenenza.objects.filter(unita=unita_obj, data_inizio__lte=anno_obj.fine)
        .exclude(data_fine__lte=anno_obj.inizio)
        .values("persona_id")
    ).order_by("cognome", "nome")
    oggi = date.today()
    righe = []
    quote = {}
    for quota in _quote(persone, anno):
        if not quota.annullata_il:
            quote.setdefault(quota.persona_id, []).append(quota)
    for persona in persone:
        sue = quote.get(persona.pk, [])
        righe.append(
            {
                "persona_id": persona.pk,
                "persona": f"{persona.cognome} {persona.nome}",
                "dovuto": (
                    sum((q.dovuto for q in sue), Decimal("0"))
                    if policy.vede_importi_quota(request.auth, persona)
                    else None
                ),
                "pagato": sum((q.pagato for q in sue), Decimal("0")),
                "residuo": sum((q.residuo for q in sue), Decimal("0")),
                "scadute": sum(1 for q in sue if q.residuo > 0 and q.scadenza < oggi),
            }
        )
    return righe


# --- Payments and receipts (DEC-83, DEC-84) -----------------------------------------------


class RigaIn(Schema):
    quota_id: int
    importo: Decimal


class PagamentoIn(Schema):
    data: date
    metodo: MetodoPagamento
    versato_da: str
    note: str = ""
    righe: list[RigaIn]
    # The cash box the money goes to; default: the unit's cash box for cash, else the
    # bank account.
    cassa_id: int | None = None
    # PayPal only (DEC-459): the extra the family paid on top of the fees, and what PayPal
    # credited (from its email); with them "Quota PayPal" and "Trattenuta PayPal".
    quota_paypal: Decimal | None = None
    accreditato: Decimal | None = None


class RigaOut(Schema):
    quota_id: int
    persona: str
    descrizione: str
    importo: Decimal
    # Given back to the family so far (DEC-472), and waiting for PayPal (DEC-533).
    restituito: Decimal = Decimal("0")
    in_restituzione: Decimal = Decimal("0")


class PagamentoOut(Schema):
    id: int
    numero: str
    data: date
    importo: Decimal
    metodo: MetodoPagamento
    metodo_nome: str
    versato_da: str
    note: str
    righe: list[RigaOut]
    # It pays fees of others too, which this user may not see: `importo` is then the sum of
    # the lines shown, and the receipt itself is not theirs to open.
    altre_quote: bool = False
    registrato_da: str | None
    ricevuta_inviata_il: datetime | None
    annullato: bool
    motivo_annullamento: str = ""
    puo_annullare: bool = False
    puo_restituire: bool = False
    # Paid with PayPal inside the app: it may be given back there (DEC-533).
    dall_app: bool = False
    # What the family paid on top for PayPal, on the receipt too (DEC-540).
    costi_paypal: Decimal = Decimal("0")


def _pagamento_out(pagamento: Pagamento, user=None) -> dict:
    registrato = pagamento.registrato_da
    persona = getattr(registrato, "persona", None) if registrato else None
    tutte = list(
        pagamento.righe.select_related("quota__tipo", "quota__persona").prefetch_related(
            "rimborsi_paypal"
        )
    )
    visibili = {
        p.pk
        for p in {r.quota.persona for r in tutte}
        if user is None or policy.puo_vedere_quote(user, p)
    }
    righe = [r for r in tutte if r.quota.persona_id in visibili]
    altre = len(righe) < len(tutte)
    return {
        "id": pagamento.pk,
        "numero": pagamento.numero,
        "data": pagamento.data,
        "importo": (sum((r.importo for r in righe), Decimal("0")) if altre else pagamento.importo),
        "metodo": pagamento.metodo,
        "metodo_nome": pagamento.get_metodo_display(),
        "versato_da": pagamento.versato_da,
        # Written about the whole receipt: it may name the others.
        "note": "" if altre else pagamento.note,
        "altre_quote": altre,
        "righe": [
            {
                "quota_id": r.quota_id,
                "persona": f"{r.quota.persona.nome} {r.quota.persona.cognome}",
                "descrizione": r.quota.descrizione,
                "importo": r.importo,
                "restituito": r.importo - r.restituibile,
                "in_restituzione": sum(
                    (x.importo for x in r.rimborsi_paypal.all() if x.stato in RIMBORSI_IN_ATTESA),
                    Decimal("0"),
                ),
            }
            for r in righe
        ],
        "registrato_da": f"{persona.nome} {persona.cognome}" if persona else None,
        "ricevuta_inviata_il": pagamento.ricevuta_inviata_il,
        "annullato": pagamento.annullato_il is not None,
        "motivo_annullamento": "" if altre else pagamento.motivo_annullamento,
        "puo_annullare": (
            user is not None
            and pagamento.annullato_il is None
            and policy.puo_annullare_pagamento(user, pagamento)
            and not pagamento.righe.filter(restituzioni__isnull=False).exists()
        ),
        "puo_restituire": (
            user is not None
            and pagamento.annullato_il is None
            and not pagamento.evento_id
            and policy.puo_restituire_quota(user, pagamento)
        ),
        "dall_app": hasattr(pagamento, "ordine_paypal"),
        "costi_paypal": (
            ricevute.costi_paypal(pagamento)
            if pagamento.metodo == MetodoPagamento.PAYPAL and not altre
            else Decimal("0")
        ),
    }


@router.post("/pagamenti", response={201: PagamentoOut})
def registra_pagamento(request, dati: PagamentoIn):
    """Recorded also offline (queued with an Idempotency-Key, DEC-96): the receipt
    number is given here, when the record reaches the server."""
    utente = request.auth
    quote = {
        q.pk: q
        for q in Quota.objects.select_related("tipo", "persona", "agevolazione").filter(
            pk__in=[r.quota_id for r in dati.righe]
        )
    }
    if len(quote) != len({r.quota_id for r in dati.righe}):
        raise HttpError(404, "Quota non trovata.")
    for quota in quote.values():
        if not policy.puo_registrare_pagamenti(utente, quota.persona):
            # Never the name of who an id belongs to (DEC-587).
            raise HttpError(403, "Non puoi registrare pagamenti per una delle persone scelte.")
    cassa = None
    if dati.cassa_id is not None:
        from apps.cassa.models import Cassa

        cassa = get_object_or_404(Cassa, pk=dati.cassa_id)
        if not policy.puo_registrare_in_cassa(utente, cassa):
            raise HttpError(403, "Non puoi registrare incassi in quella cassa.")
    paypal = dati.metodo == MetodoPagamento.PAYPAL
    if any(v is not None and v < 0 for v in (dati.quota_paypal, dati.accreditato)):
        raise HttpError(400, "Quota PayPal e importo accreditato non possono essere negativi.")
    try:
        with transaction.atomic():
            pagamento = servizi.registra_pagamento(
                data=dati.data,
                metodo=dati.metodo,
                versato_da=dati.versato_da,
                note=dati.note,
                righe=[servizi.Riga(quote[r.quota_id], r.importo) for r in dati.righe],
                utente=utente,
                cassa=cassa,
            )
            if paypal and (dati.quota_paypal or dati.accreditato is not None):
                from .segnalazioni import movimenti_paypal

                movimenti_paypal(
                    pagamento, dati.quota_paypal or Decimal("0"), dati.accreditato, utente
                )
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    transaction.on_commit(lambda: servizi.invia_ricevuta(pagamento))
    return Status(201, _pagamento_out(pagamento, utente))


def _pagamento_visibile(request, pagamento_id: int) -> Pagamento:
    pagamento = get_object_or_404(Pagamento, pk=pagamento_id)
    if not policy.puo_vedere_pagamento(request.auth, pagamento):
        raise HttpError(404, "Pagamento non trovato.")
    return pagamento


class StimaPaypalOut(Schema):
    quota_paypal: Decimal
    totale: Decimal
    commissione: Decimal
    accreditato: Decimal


@router.get("/quote/stima-paypal", response=StimaPaypalOut)
def stima_paypal(request, importo: Decimal):
    """For a PayPal payment of `importo` in fees (DEC-459): the extra by the group's rule,
    the total the family pays, PayPal's fee and what it credits; an estimate to confirm."""
    if not policy.e_capo(request.auth):
        raise HttpError(403, "La stima la vedono i capi che registrano i pagamenti.")
    gruppo = Gruppo.objects.first()
    if gruppo is None or importo < 0:
        raise HttpError(400, "Importo non valido.")
    return modi_pagamento.stima_paypal(gruppo, importo)


@router.get("/persone/{persona_id}/pagamenti", response=list[PagamentoOut])
def pagamenti_persona(request, persona_id: int, anno: int | None = None):
    persona = _persona_quote(request, persona_id)
    pagamenti = Pagamento.objects.filter(
        righe__quota__persona=persona, anno_ricevuta=_anno(anno)
    ).distinct()
    return [_pagamento_out(p, request.auth) for p in pagamenti]


class QuotaEsternaIn(Schema):
    nome: str
    importo: Decimal
    data: date
    metodo: MetodoPagamento
    # The cash box the money goes to; default as for the members' payments.
    cassa_id: int | None = None


class QuoteEsterneOut(Schema):
    quote: list[PagamentoOut]
    puo_gestire: bool


def _evento_quote_esterne(request, evento_id: int):
    from apps.eventi.models import Evento

    if not policy.puo_gestire_quote_esterne(request.auth):
        raise HttpError(
            403, "Le quote di chi non è in anagrafica le gestiscono tesorieri e capigruppo."
        )
    return get_object_or_404(Evento, pk=evento_id)


@router.get("/eventi/{evento_id}/quote-esterne", response=QuoteEsterneOut)
def quote_esterne(request, evento_id: int):
    """The fees of people not in the registry, cancelled ones too (DEC-461). Online only."""
    evento = _evento_quote_esterne(request, evento_id)
    pagamenti = evento.quote_esterne.order_by("data", "numero_ricevuta")
    return {"quote": [_pagamento_out(p, request.auth) for p in pagamenti], "puo_gestire": True}


@router.post("/eventi/{evento_id}/quote-esterne", response={201: PagamentoOut})
def aggiungi_quota_esterna(request, evento_id: int, dati: QuotaEsternaIn):
    evento = _evento_quote_esterne(request, evento_id)
    cassa = None
    if dati.cassa_id is not None:
        from apps.cassa.models import Cassa

        cassa = get_object_or_404(Cassa, pk=dati.cassa_id)
        if not policy.puo_registrare_in_cassa(request.auth, cassa):
            raise HttpError(403, "Non puoi registrare incassi in quella cassa.")
    try:
        pagamento = servizi.registra_quota_esterna(
            evento=evento,
            nome=dati.nome,
            importo=dati.importo,
            data=dati.data,
            metodo=dati.metodo,
            utente=request.auth,
            cassa=cassa,
        )
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return Status(201, _pagamento_out(pagamento, request.auth))


@router.get("/pagamenti/{pagamento_id}", response=PagamentoOut)
def pagamento(request, pagamento_id: int):
    """One receipt in detail, e.g. from the cash book (DEC-462): who sees its fees."""
    return _pagamento_out(_pagamento_visibile(request, pagamento_id), request.auth)


@router.get("/pagamenti/{pagamento_id}/ricevuta.pdf")
def ricevuta(request, pagamento_id: int):
    pagamento = _pagamento_visibile(request, pagamento_id)
    risposta = HttpResponse(pdf(pagamento), content_type="application/pdf")
    nome = f"ricevuta-{pagamento.numero.replace('/', '-')}.pdf"
    risposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    return risposta


@router.post("/pagamenti/{pagamento_id}/invia", response=PagamentoOut)
def reinvia_ricevuta(request, pagamento_id: int):
    pagamento = _pagamento_visibile(request, pagamento_id)
    if pagamento.evento_id:
        # Not in the registry: no address; whoever recorded it forwards it (DEC-461).
        raise HttpError(400, "Questa ricevuta la scarichi e la inoltri tu.")
    persone = servizi.persone_del_pagamento(pagamento)
    if not all(policy.puo_registrare_pagamenti(request.auth, p) for p in persone):
        raise HttpError(403, "Non puoi inviare questa ricevuta.")
    if not servizi.invia_ricevuta(pagamento):
        raise HttpError(400, "Nessun indirizzo email a cui inviarla.")
    return _pagamento_out(pagamento, request.auth)


@router.post("/pagamenti/{pagamento_id}/annulla", response=PagamentoOut)
def annulla_pagamento(request, pagamento_id: int, dati: Motivo):
    pagamento = get_object_or_404(Pagamento, pk=pagamento_id)
    if not policy.puo_annullare_pagamento(request.auth, pagamento):
        raise HttpError(
            403,
            "I pagamenti li annullano i capigruppo e il tesoriere di gruppo; chi li ha "
            "registrati, finché può registrarli per tutte le persone della ricevuta e la cassa "
            "non è stata verificata.",
        )
    try:
        servizi.annulla_pagamento(pagamento, request.auth, dati.motivo)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return _pagamento_out(pagamento, request.auth)


class RestituzioneIn(Schema):
    quota_id: int
    importo: Decimal
    data: date
    motivo: str
    # The box the money leaves; default the one the payment went into.
    cassa_id: int | None = None
    # Back to who paid, on PayPal, today (DEC-533): `cassa_id` and `data` do not count.
    su_paypal: bool = False


@router.post("/pagamenti/{pagamento_id}/restituzioni", response={201: PagamentoOut})
def restituisci(request, pagamento_id: int, dati: RestituzioneIn):
    """Give money of a paid fee back to the family (DEC-472). Online only."""
    pagamento = _pagamento_visibile(request, pagamento_id)
    if not policy.puo_restituire_quota(request.auth, pagamento):
        raise HttpError(403, "Le quote le restituiscono i capigruppo e il tesoriere di gruppo.")
    riga = get_object_or_404(pagamento.righe, quota_id=dati.quota_id)
    if dati.su_paypal:
        _o_errore(
            pagamenti_paypal.rimborsa,
            riga,
            importo=dati.importo,
            motivo=dati.motivo,
            utente=request.auth,
        )
        return Status(201, _pagamento_out(pagamento, request.auth))
    cassa = None
    if dati.cassa_id is not None:
        from apps.cassa.models import Cassa

        cassa = get_object_or_404(Cassa, pk=dati.cassa_id, attiva=True)
    try:
        servizi.restituisci(
            riga,
            importo=dati.importo,
            data=dati.data,
            motivo=dati.motivo,
            utente=request.auth,
            cassa=cassa,
        )
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return Status(201, _pagamento_out(pagamento, request.auth))


# --- Who no longer takes part, and the credits (DEC-553) ------------------------------------


class RinunciaIn(Schema):
    persona_id: int
    evento_id: int
    rimborso: Decimal = Decimal("0")
    credito: Decimal = Decimal("0")
    motivo: str
    # Of the refund: the day, the box it leaves (default the payment's), or PayPal.
    data: date | None = None
    cassa_id: int | None = None
    su_paypal: bool = False


class Fatto(Schema):
    ok: bool = True


def _cassa_attiva(cassa_id: int | None):
    from apps.cassa.models import Cassa

    return None if cassa_id is None else get_object_or_404(Cassa, pk=cassa_id, attiva=True)


@router.post("/quote/rinunce", response={201: Fatto})
def rinuncia(request, dati: RinunciaIn):
    """The member no longer takes part in an event already paid: how much is given back, how
    much stays as a credit; the group keeps the rest. Online only."""
    persona = _persona_quote(request, dati.persona_id)
    evento = get_object_or_404(policy.eventi_visibili(request.auth), pk=dati.evento_id)
    if not policy.puo_lasciare_credito(request.auth, evento):
        raise HttpError(
            403,
            "Lo decidono i capigruppo e il tesoriere di gruppo; per un evento di unità anche il "
            "suo staff.",
        )
    if dati.rimborso and not policy.puo_rimborsare_credito(request.auth):
        raise HttpError(
            403,
            "I rimborsi li fanno i capigruppo e il tesoriere di gruppo: tu puoi lasciare la somma "
            "a credito.",
        )
    _o_errore(
        crediti.rinuncia,
        evento,
        persona,
        rimborso=dati.rimborso,
        credito=dati.credito,
        motivo=dati.motivo,
        data=dati.data or timezone.localdate(),
        utente=request.auth,
        cassa=_cassa_attiva(dati.cassa_id),
        su_paypal=dati.su_paypal,
    )
    return Status(201, {"ok": True})


@router.get("/crediti", response=list[CreditoOut])
def crediti_aperti(request):
    """Every open credit, for who keeps the group's fees."""
    if not policy.puo_rimborsare_credito(request.auth):
        raise HttpError(403, "I crediti li vedono i capigruppo e il tesoriere di gruppo.")
    aperti = Credito.objects.aperti().select_related(
        "persona", "cassa", "restituzione__riga__pagamento", "restituzione__riga__quota__tipo"
    )
    return [_credito_out(request.auth, c) for c in aperti]


class RimborsoCreditoIn(Schema):
    importo: Decimal
    data: date
    motivo: str
    # The box the money leaves; default the one the credit is in.
    cassa_id: int | None = None


@router.post("/crediti/{credito_id}/rimborsi", response={201: CreditoOut})
def rimborsa_credito(request, credito_id: int, dati: RimborsoCreditoIn):
    if not policy.puo_rimborsare_credito(request.auth):
        raise HttpError(403, "I crediti li rimborsano i capigruppo e il tesoriere di gruppo.")
    credito = get_object_or_404(Credito, pk=credito_id)
    _o_errore(
        crediti.rimborsa,
        credito,
        importo=dati.importo,
        data=dati.data,
        motivo=dati.motivo,
        utente=request.auth,
        cassa=_cassa_attiva(dati.cassa_id),
    )
    return Status(201, _credito_out(request.auth, credito))


# --- The family's page (DEC-16, DEC-92) ----------------------------------------------------


class BonificoOut(Schema):
    iban: str
    intestatario: str
    banca: str = ""
    bic: str = ""


class FasciaPaypal(Schema):
    fino_a: Decimal | None = None
    quota: Decimal


class PaypalQuotaOut(Schema):
    quota_id: int
    maggiorazione: Decimal
    totale: Decimal
    link: str


class PaypalOut(Schema):
    # Paid inside the app (DEC-533): no link; on top of what is chosen PayPal's exact fee
    # (`esatta`, from percentuale and fissa) or the group's rule (tipo, valore, fasce; DEC-539).
    dentro_l_app: bool = False
    esatta: bool = False
    percentuale: Decimal | None = None
    fissa: Decimal | None = None
    tipo: str = ""
    valore: Decimal | None = None
    fasce: list[FasciaPaypal] = []
    # With the amount in it (paypal.me): for everything due.
    link: str = ""
    # The rule in words, what to add to the whole amount due, and the total.
    regola: str = ""
    maggiorazione: Decimal
    totale: Decimal
    per_quota: list[PaypalQuotaOut] = []


class ModiPagamentoOut(Schema):
    """How to pay, only the ways the group enabled (DEC-253)."""

    contanti: bool = False
    carte: bool = False
    bonifico: BonificoOut | None = None
    paypal: PaypalOut | None = None


class MieQuoteOut(Schema):
    crediti: list[CreditoOut] = []
    quote: list[QuotaOut]
    pagamenti: list[PagamentoOut] = []
    modi_pagamento: ModiPagamentoOut = ModiPagamentoOut()
    segnalazioni: list[SegnalazioneOut] = []


def _persone_della_famiglia(utente) -> list[Persona]:
    """The user and the children whose fees they see (an adult child's while still
    linked, DEC-26)."""
    persone = [p for p in policy.tutelati(utente) if policy.puo_vedere_quote(utente, p)]
    propria = policy.persona_di(utente)
    if propria is not None:
        persone.insert(0, propria)
    return persone


@router.get("/mie-quote", response=MieQuoteOut)
def mie_quote(request, anno: int | None = None):
    """The user's own fees and those of their children (of an adult child while still
    linked, DEC-26), with the payments, the ways to pay (DEC-253) and the payments
    reported and waiting for the check (DEC-255)."""
    utente = request.auth
    persone = _persone_della_famiglia(utente)
    anno = _anno(anno)
    pagamenti = Pagamento.objects.filter(
        righe__quota__persona__in=persone, anno_ricevuta=anno
    ).distinct()
    quote = [q for q in _quote(persone, anno) if not q.annullata_il]
    da_verificare = segnalazioni.in_verifica(quote)
    sospese = SegnalazionePagamento.objects.filter(
        quote__in=quote, stato=StatoSegnalazione.IN_VERIFICA
    ).distinct()
    return {
        "crediti": _crediti_visibili(utente, persone),
        "quote": [{**_quota_out(utente, q), "in_verifica": q.pk in da_verificare} for q in quote],
        "segnalazioni": [_segnalazione_out(s, utente) for s in sospese],
        "pagamenti": [_pagamento_out(p, request.auth) for p in pagamenti],
        # What is reported and waiting is not offered again (DEC-255).
        "modi_pagamento": modi_pagamento.per_la_famiglia(
            Gruppo.objects.first(), [q for q in quote if q.pk not in da_verificare]
        ),
    }


# --- Spouses for the family discount (DEC-81) ----------------------------------------------


class ConiugiIn(Schema):
    persona_id: int
    coniuge_id: int


class ConiugiOut(Schema):
    id: int
    persona: str
    coniuge: str


def _coniugi_out(legame: LegameConiugale) -> dict:
    return {
        "id": legame.pk,
        "persona": f"{legame.persona.nome} {legame.persona.cognome}",
        "coniuge": f"{legame.coniuge.nome} {legame.coniuge.cognome}",
    }


@router.get("/quote/coniugi", response=list[ConiugiOut])
def coniugi(request):
    _gestore(request)
    return [_coniugi_out(c) for c in LegameConiugale.objects.select_related("persona", "coniuge")]


@router.post("/quote/coniugi", response={201: ConiugiOut})
def aggiungi_coniugi(request, dati: ConiugiIn):
    _gestore(request)
    if dati.persona_id == dati.coniuge_id:
        raise HttpError(400, "Scegli due persone diverse.")
    a, b = sorted((dati.persona_id, dati.coniuge_id))
    persona, coniuge = get_object_or_404(Persona, pk=a), get_object_or_404(Persona, pk=b)
    legame, _ = LegameConiugale.objects.get_or_create(persona=persona, coniuge=coniuge)
    return Status(201, _coniugi_out(legame))


@router.delete("/quote/coniugi/{legame_id}", response={204: None})
def togli_coniugi(request, legame_id: int):
    _gestore(request)
    get_object_or_404(LegameConiugale, pk=legame_id).delete()
    return Status(204, None)


# --- Settings ------------------------------------------------------------------------------


class ImpostazioniQuote(Schema):
    """The payment section of the settings (DEC-253)."""

    contanti_attivo: bool = True
    carte_attivo: bool = False
    bonifico_attivo: bool = False
    iban: str = ""
    intestatario_conto: str = ""
    banca: str = ""
    bic: str = ""
    paypal_attivo: bool = False
    link_pagamento: str = ""
    paypal_maggiorazione: str = "NESSUNA"
    paypal_valore: Decimal | None = None
    paypal_fasce: list[FasciaPaypal] = []
    # PayPal's own fee, to estimate it on a payment recorded by hand (DEC-459).
    paypal_commissione_percentuale: Decimal = Decimal("3.40")
    paypal_commissione_fissa: Decimal = Decimal("0.35")
    # Inside the app: PayPal's exact fee on top, or the rule above (DEC-539).
    paypal_commissione_esatta: bool = False


CAMPI_PAGAMENTO = list(ImpostazioniQuote.model_fields)


class ImpostazioniQuoteOut(ImpostazioniQuote):
    # Set when enabling PayPal created the PayPal account of the cash book (DEC-254).
    conto_paypal_creato: bool = False
    # The group's account is linked (DEC-533): the link is not used.
    paypal_collegato: bool = False


def _impostazioni_out(gruppo: Gruppo | None) -> dict:
    if gruppo is None:
        return {}
    return {
        **{c: getattr(gruppo, c) for c in CAMPI_PAGAMENTO},
        "paypal_collegato": pagamenti_paypal.collegamento() is not None,
    }


@router.get("/quote/impostazioni", response=ImpostazioniQuoteOut)
def impostazioni(request):
    _gestore(request)
    return _impostazioni_out(Gruppo.objects.first())


@router.put("/quote/impostazioni", response=ImpostazioniQuoteOut)
def salva_impostazioni(request, dati: ImpostazioniQuote):
    _gestore(request)
    gruppo = Gruppo.objects.first()
    if gruppo is None:
        raise HttpError(400, "Importa prima i dati del gruppo da BuonaStrada.")
    prima = avvisi_capigruppo.fotografia(gruppo, avvisi_capigruppo.CAMPI_PAGAMENTO)
    for campo in CAMPI_PAGAMENTO:
        setattr(gruppo, campo, getattr(dati, campo))
    gruppo.iban = modi_pagamento.normalizza_iban(dati.iban)
    gruppo.intestatario_conto = dati.intestatario_conto.strip()
    gruppo.banca = dati.banca.strip()
    gruppo.bic = "".join(dati.bic.split()).upper()
    gruppo.link_pagamento = dati.link_pagamento.strip()
    gruppo.paypal_fasce = [
        {"fino_a": None if f.fino_a is None else str(f.fino_a), "quota": str(f.quota)}
        for f in dati.paypal_fasce
    ]
    errori = modi_pagamento.problemi(gruppo, collegato=pagamenti_paypal.collegamento() is not None)
    if errori:
        raise HttpError(400, " ".join(errori))
    _valida(gruppo)
    with transaction.atomic():
        gruppo.save(update_fields=[*CAMPI_PAGAMENTO, "aggiornato_il"])
        creato = gruppo.paypal_attivo and modi_pagamento.crea_conto_paypal()
    cambiate = avvisi_capigruppo.differenze(prima, gruppo, avvisi_capigruppo.CAMPI_PAGAMENTO)
    if cambiate:
        avvisi_capigruppo.avvisa("il modo in cui le famiglie pagano", cambiate, request.auth)
    return {**_impostazioni_out(gruppo), "conto_paypal_creato": creato}


# --- Payments the family reports (DEC-255) -------------------------------------------------


class SegnalazioneIn(Schema):
    metodo: MetodoPagamento
    quote: list[int]
    data: date | None = None


class RicevutaRegistrata(Schema):
    id: int
    numero: str
    data: date
    metodo: str
    metodo_nome: str
    importo: Decimal


class SegnalazioneOut(Schema):
    id: int
    metodo: MetodoPagamento
    metodo_nome: str
    quote: list[QuotaOut]
    importo: Decimal
    maggiorazione: Decimal
    data: date
    segnalata_da: str
    ricevuta: bool
    creata_il: datetime
    # The family may add the proof and cancel; the capo may confirm or refuse.
    puo_modificare: bool
    puo_verificare: bool
    # For who checks it (DEC-464): what is still to pay on its fees and the receipts a capo
    # recorded on them after the report, to link it to.
    da_pagare: Decimal | None = None
    ricevute_registrate: list[RicevutaRegistrata] = []


def _segnalazione_out(segnalazione: SegnalazionePagamento, utente) -> dict:
    puo_verificare = policy.puo_verificare_segnalazione(utente, segnalazione)
    verifica = {}
    if puo_verificare and segnalazione.stato == StatoSegnalazione.IN_VERIFICA:
        verifica = {
            "da_pagare": sum(
                (q.residuo for q in segnalazione.quote.all() if q.annullata_il is None),
                Decimal("0.00"),
            ),
            "ricevute_registrate": [
                {
                    "id": p.pk,
                    "numero": p.numero,
                    "data": p.data,
                    "metodo": p.metodo,
                    "metodo_nome": p.get_metodo_display(),
                    "importo": p.importo,
                }
                for p in segnalazioni.ricevute_registrate(segnalazione)
            ],
        }
    return {
        **verifica,
        "id": segnalazione.pk,
        "metodo": segnalazione.metodo,
        "metodo_nome": segnalazione.get_metodo_display(),
        "quote": [_quota_out(utente, q) for q in segnalazione.quote.all()],
        "importo": segnalazione.importo,
        "maggiorazione": segnalazione.maggiorazione,
        "data": segnalazione.data,
        "segnalata_da": segnalazioni._nome(segnalazione.segnalata_da),
        "ricevuta": bool(segnalazione.ricevuta),
        "creata_il": segnalazione.creato_il,
        "puo_modificare": _della_famiglia(utente, segnalazione),
        "puo_verificare": puo_verificare,
    }


def _della_famiglia(utente, segnalazione: SegnalazionePagamento) -> bool:
    persone = {p.pk for p in _persone_della_famiglia(utente)}
    return all(q.persona_id in persone for q in segnalazione.quote.all())


def _segnalazione(request, segnalazione_id: int) -> SegnalazionePagamento:
    """Visible to its family and to who may check it; 404 to anyone else."""
    segnalazione = get_object_or_404(
        SegnalazionePagamento.objects.prefetch_related("quote__persona", "quote__tipo"),
        pk=segnalazione_id,
    )
    utente = request.auth
    if not (
        _della_famiglia(utente, segnalazione)
        or policy.puo_verificare_segnalazione(utente, segnalazione)
    ):
        raise HttpError(404, "Pagamento non trovato.")
    return segnalazione


def _o_errore(funzione, *argomenti, **opzioni):
    try:
        return funzione(*argomenti, **opzioni)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore


@router.post("/mie-quote/segnalazioni", response={201: SegnalazioneOut})
def segnala_pagamento(request, dati: SegnalazioneIn):
    """The family paid with PayPal or a bank transfer: the fees go "in verifica"."""
    utente = request.auth
    persone = {p.pk for p in _persone_della_famiglia(utente)}
    quote = list(
        Quota.objects.select_related("tipo", "persona", "agevolazione").filter(
            pk__in=dati.quote, persona_id__in=persone
        )
    )
    if not quote or len(quote) != len(set(dati.quote)):
        raise HttpError(404, "Quota non trovata.")
    segnalazione = _o_errore(
        segnalazioni.segnala, utente, dati.metodo, quote, dati.data or timezone.localdate()
    )
    return Status(201, _segnalazione_out(segnalazione, utente))


@router.post("/segnalazioni/{segnalazione_id}/ricevuta", response=SegnalazioneOut)
def carica_ricevuta_segnalazione(request, segnalazione_id: int, file: File[UploadedFile]):
    """The proof of the payment (PDF, JPEG, PNG, at most 10 MB), also later."""
    from apps.iscrizioni.models import DIMENSIONE_MASSIMA, tipo_file

    segnalazione = _segnalazione(request, segnalazione_id)
    if not _della_famiglia(request.auth, segnalazione):
        raise HttpError(403, "La ricevuta la carica chi ha pagato.")
    if file.size > DIMENSIONE_MASSIMA:
        raise HttpError(400, "Il file è troppo grande: al massimo 10 MB.")
    contenuto = file.read()
    tipo = tipo_file(contenuto[:8])
    if tipo is None:
        raise HttpError(400, "Carica un PDF o un'immagine JPEG o PNG.")
    _o_errore(segnalazioni.carica_ricevuta, segnalazione, contenuto, tipo)
    return _segnalazione_out(segnalazione, request.auth)


@router.get("/segnalazioni/{segnalazione_id}/ricevuta")
def scarica_ricevuta_segnalazione(request, segnalazione_id: int):
    segnalazione = _segnalazione(request, segnalazione_id)
    if not segnalazione.ricevuta:
        raise HttpError(404, "Nessuna ricevuta caricata.")
    return FileResponse(segnalazione.ricevuta.open("rb"), content_type=segnalazione.ricevuta_tipo)


@router.delete("/segnalazioni/{segnalazione_id}", response={204: None})
def annulla_segnalazione(request, segnalazione_id: int):
    segnalazione = _segnalazione(request, segnalazione_id)
    if not _della_famiglia(request.auth, segnalazione):
        raise HttpError(403, "La segnalazione la annulla chi l'ha fatta.")
    _o_errore(segnalazioni.annulla, segnalazione)
    return Status(204, None)


@router.get("/segnalazioni", response=list[SegnalazioneOut])
def segnalazioni_da_verificare(request):
    """The payments reported and waiting, those this user may check."""
    utente = request.auth
    in_attesa = SegnalazionePagamento.objects.filter(
        stato=StatoSegnalazione.IN_VERIFICA
    ).prefetch_related("quote__persona", "quote__tipo")
    return [
        _segnalazione_out(s, utente)
        for s in in_attesa
        if policy.puo_verificare_segnalazione(utente, s)
    ]


class ConfermaIn(Schema):
    data: date | None = None
    # What PayPal actually credited: the difference becomes "Trattenuta PayPal".
    accreditato: Decimal | None = None


@router.post("/segnalazioni/{segnalazione_id}/conferma", response=PagamentoOut)
def conferma_segnalazione(request, segnalazione_id: int, dati: ConfermaIn):
    segnalazione = _segnalazione(request, segnalazione_id)
    if not policy.puo_verificare_segnalazione(request.auth, segnalazione):
        raise HttpError(403, "Il pagamento lo verifica chi registra i pagamenti.")
    pagamento = _o_errore(
        segnalazioni.conferma,
        segnalazione,
        request.auth,
        data=dati.data,
        accreditato=dati.accreditato,
    )
    return _pagamento_out(pagamento, request.auth)


class CollegaIn(Schema):
    correggi_modo: bool = False
    accreditato: Decimal | None = None


@router.post("/segnalazioni/{segnalazione_id}/collega", response=SegnalazioneOut)
def collega_segnalazione(request, segnalazione_id: int, dati: CollegaIn):
    """Fees a capo had already recorded by hand: the report is linked to those receipts
    (DEC-464), with no new payment and no email."""
    segnalazione = _segnalazione(request, segnalazione_id)
    if not policy.puo_verificare_segnalazione(request.auth, segnalazione):
        raise HttpError(403, "Il pagamento lo verifica chi registra i pagamenti.")
    _o_errore(
        segnalazioni.collega,
        segnalazione,
        request.auth,
        correggi_modo=dati.correggi_modo,
        accreditato=dati.accreditato,
    )
    return _segnalazione_out(segnalazione, request.auth)


@router.post("/segnalazioni/{segnalazione_id}/rifiuta", response=SegnalazioneOut)
def rifiuta_segnalazione(request, segnalazione_id: int, dati: Motivo):
    segnalazione = _segnalazione(request, segnalazione_id)
    if not policy.puo_verificare_segnalazione(request.auth, segnalazione):
        raise HttpError(403, "Il pagamento lo verifica chi registra i pagamenti.")
    _o_errore(segnalazioni.rifiuta, segnalazione, request.auth, dati.motivo)
    return _segnalazione_out(segnalazione, request.auth)


MieQuoteOut.model_rebuild()
