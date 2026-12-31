"""Cash book: recording, reversal, cash checks, refunds, fee payments (see models)."""

import base64
import binascii
import uuid
from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Case, When
from django.utils import timezone

from apps.anagrafica.models import Appartenenza
from apps.core.anno import AnnoAssociativo
from apps.core.blocchi import blocca
from apps.core.chiusura import controlla_anno_aperto
from apps.core.euro import euro
from apps.impostazioni.email import invia
from apps.iscrizioni.models import DIMENSIONE_MASSIMA, tipo_file
from apps.notifiche.servizi import notifica
from apps.permessi import policy

from .catalogo import (
    AMMANCO,
    ECCEDENZA,
    ENTRATA,
    USCITA,
    catalogo,
    catalogo_del_giorno,
    voce_quota,
    voce_rimborsi,
)
from .models import (
    CASSE_DI_GRUPPO,
    ZERO,
    AssegnazioneConto,
    Cassa,
    Movimento,
    SpesaAnticipata,
    TipoCassa,
    TipoMovimento,
    VerificaCassa,
)

ESTENSIONI = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png"}


def giustificativo_da_testo(contenuto: str) -> ContentFile | None:
    """A receipt photo sent as base64 inside the JSON body (so it can wait, encrypted,
    in the offline queue). PDF, JPEG or PNG up to 10 MB, checked on its first bytes;
    stored under a random name."""
    if not contenuto:
        return None
    if contenuto.startswith("data:"):
        contenuto = contenuto.split(",", 1)[-1]
    try:
        dati = base64.b64decode(contenuto, validate=True)
    except (binascii.Error, ValueError) as errore:
        raise ValidationError("Il giustificativo non è leggibile.") from errore
    if len(dati) > DIMENSIONE_MASSIMA:
        raise ValidationError("Il giustificativo è troppo grande: al massimo 10 MB.")
    tipo = tipo_file(dati[:8])
    if tipo is None:
        raise ValidationError("Il giustificativo deve essere una foto (JPEG o PNG) o un PDF.")
    return ContentFile(dati, name=f"{uuid.uuid4().hex}{ESTENSIONI[tipo]}")


def _controlla_data(giorno: date) -> None:
    if giorno > date.today():
        raise ValidationError("La data non può essere nel futuro.")
    controlla_anno_aperto(giorno)  # DEC-45


def registra(
    *,
    cassa: Cassa,
    tipo: TipoMovimento,
    data: date,
    importo: Decimal,
    descrizione: str,
    utente,
    voce_id: str = "",
    unita=None,
    cassa_destinazione: Cassa | None = None,
    giustificativo: ContentFile | None = None,
    pagamento=None,
    evento=None,
    restituzione=None,
    credito=None,
    rimborso_fornitore: bool = False,
) -> Movimento:
    _controlla_data(data)
    if not cassa.attiva:
        raise ValidationError("La cassa non è più attiva.")
    if data < cassa.data_saldo_iniziale:
        raise ValidationError("La data è precedente al saldo iniziale della cassa.")
    if tipo == TipoMovimento.GIROCONTO and cassa_destinazione is not None:
        if not cassa_destinazione.attiva:
            raise ValidationError("La cassa che riceve il giroconto non è più attiva.")
        if data < cassa_destinazione.data_saldo_iniziale:
            raise ValidationError(
                "La data è precedente al saldo iniziale della cassa che riceve il giroconto."
            )
    voce = None
    if tipo in (TipoMovimento.ENTRATA, TipoMovimento.USCITA):
        # The catalog of the movement's balance year (DEC-467).
        voce = catalogo_del_giorno(data).voce(voce_id)
        lato = ENTRATA if tipo == TipoMovimento.ENTRATA else USCITA
        if voce is None or voce.lato != lato:
            raise ValidationError("Scegli una voce del Modello D adatta al movimento.")
    elif tipo == TipoMovimento.RETTIFICA:
        # A cash check's difference: a shortfall is an outflow, a surplus an income (DEC-469).
        voce = catalogo_del_giorno(data).voce(AMMANCO if importo < 0 else ECCEDENZA)
    if cassa.tipo == TipoCassa.CONTANTI:
        unita = cassa.unita  # cash belongs to its unit
    movimento = Movimento(
        cassa=cassa,
        tipo=tipo,
        data=data,
        importo=importo,
        descrizione=descrizione.strip(),
        voce_id=voce.id if voce else "",
        voce_riga=voce.riga if voce else "",
        voce_nome=voce.nome if voce else "",
        unita=unita,
        cassa_destinazione=cassa_destinazione if tipo == TipoMovimento.GIROCONTO else None,
        pagamento=pagamento,
        evento=evento,
        restituzione=restituzione,
        credito=credito,
        rimborso_fornitore=rimborso_fornitore,
        registrato_da=utente,
    )
    if giustificativo is not None:
        movimento.giustificativo = giustificativo
    movimento.full_clean()
    movimento.save()
    return movimento


def _cassa_dello_storno(cassa: Cassa | None) -> Cassa | None:
    """Once two units united their cash (DEC-288) the money of the closed box is in the one
    they share: its reversals too, or the closed box would have a balance again."""
    if cassa is None or cassa.attiva or cassa.tipo != TipoCassa.CONTANTI:
        return cassa
    if len(coppia(cassa.unita_id)) < 2:
        return cassa
    return _cassa_in_uso(cassa) or cassa


@transaction.atomic
def storna(movimento: Movimento, utente, motivo: str) -> Movimento:
    """The opposite movement, same box, category and unit, on the original's date: it
    corrects a mistake (money that never came or went), so both stay in the same balance
    year; not in a closed year. Money really given back to a family is another movement,
    with its own date. The original stays."""
    blocca(movimento)
    if not motivo.strip():
        raise ValidationError("Indica il motivo dello storno.")
    if movimento.storno_di_id is not None:
        raise ValidationError("Uno storno non si storna: registra di nuovo il movimento giusto.")
    if movimento.tipo == TipoMovimento.RETTIFICA:
        raise ValidationError("Una rettifica si corregge con una nuova verifica di cassa.")
    if movimento.restituzione_id is not None:
        raise ValidationError("Una quota restituita non si storna: i soldi sono usciti davvero.")
    if movimento.credito_id is not None and movimento.pagamento_id is None:
        raise ValidationError("Il credito di una famiglia non si storna: si usa o si rimborsa.")
    if hasattr(movimento, "storno"):
        raise ValidationError("Il movimento è già stornato.")
    cassa = _cassa_dello_storno(movimento.cassa)
    destinazione = _cassa_dello_storno(movimento.cassa_destinazione)
    if destinazione == cassa:
        raise ValidationError(
            "Il giroconto è tra due casse che ora sono una sola: non c'è niente da stornare."
        )
    giorno = movimento.data
    for usata, prima in ((cassa, movimento.cassa), (destinazione, movimento.cassa_destinazione)):
        if usata != prima:  # before its initial balance it would not count
            giorno = max(giorno, usata.data_saldo_iniziale)
    controlla_anno_aperto(movimento.data, giorno)  # DEC-45, DEC-466
    storno = Movimento(
        cassa=cassa,
        tipo=movimento.tipo,
        data=giorno,
        importo=-movimento.importo,
        descrizione=f"Storno: {movimento.descrizione}"[:300],
        voce_id=movimento.voce_id,
        voce_riga=movimento.voce_riga,
        voce_nome=movimento.voce_nome,
        unita=movimento.unita,
        cassa_destinazione=destinazione,
        pagamento=movimento.pagamento,
        evento=movimento.evento,
        credito=movimento.credito,
        storno_di=movimento,
        motivo_storno=motivo.strip(),
        registrato_da=utente,
    )
    storno.full_clean()
    storno.save()
    return storno


@transaction.atomic
def verifica(
    cassa: Cassa, *, data: date, saldo_contato: Decimal, motivo: str, utente
) -> VerificaCassa:
    """The counted balance has the last word (DEC-11): a difference is recorded."""
    blocca(cassa)
    _controlla_data(data)
    saldo_app = cassa.saldo(al_giorno=data)
    differenza = saldo_contato - saldo_app
    if differenza and not motivo.strip():
        raise ValidationError(
            f"Il contato differisce di {euro(differenza)} dal saldo dell'app: indica il motivo."
        )
    rettifica = None
    if differenza:
        rettifica = registra(
            cassa=cassa,
            tipo=TipoMovimento.RETTIFICA,
            data=data,
            importo=differenza,
            descrizione=f"Rettifica dopo verifica: {motivo.strip()}"[:300],
            utente=utente,
            unita=cassa.unita,
        )
    return VerificaCassa.objects.create(
        cassa=cassa,
        data=data,
        saldo_contato=saldo_contato,
        saldo_app=saldo_app,
        motivo=motivo.strip(),
        rettifica=rettifica,
        registrata_da=utente,
    )


def verifica_superata(cassa: Cassa) -> VerificaCassa | None:
    """The last cash check when its count no longer holds: something dated before it was
    recorded or reversed afterwards (never a block), until a new check is made. What is
    recorded later on the same day as the check does not count: it may well come after it."""
    ultima = cassa.verifiche.first() if cassa.attiva else None
    if ultima is None:
        return None
    dopo = Movimento.objects.filter(data=ultima.data, creato_il__gt=ultima.creato_il).exclude(
        storno_di__creato_il__lte=ultima.creato_il  # it corrects something already counted
    )
    seguenti = sum(dopo.filter(cassa=cassa).values_list("effetto", flat=True), ZERO) + sum(
        dopo.filter(cassa_destinazione=cassa).values_list("importo", flat=True), ZERO
    )
    if cassa.saldo(al_giorno=ultima.data) - seguenti == ultima.saldo_contato:
        return None
    return ultima


def avviso_verifica(movimenti) -> str | None:
    """After recording or reversing: the boxes whose last cash check no longer holds."""
    casse = {
        cassa.pk: cassa
        for m in movimenti
        for cassa in (m.cassa, m.cassa_destinazione)
        if cassa is not None
    }
    avvisi = []
    for cassa in casse.values():
        ultima = verifica_superata(cassa)
        if ultima is not None and any(m.data <= ultima.data for m in movimenti):
            avvisi.append(
                f"Il saldo di «{cassa.nome}» non corrisponde più ai soldi contati nella verifica "
                f"del {ultima.data:%d/%m/%Y}: conta i soldi e fai una nuova verifica di cassa."
            )
    return " ".join(avvisi) or None


def avvisi(movimenti) -> str | None:
    """What who records should know, in words; the movements are recorded all the same."""
    movimenti = list(movimenti)
    return (
        " ".join(filter(None, (avviso_sotto_zero(movimenti), avviso_verifica(movimenti)))) or None
    )


# --- Expenses paid by a capo (DEC-86) ----------------------------------------------------


@transaction.atomic
def rimborsa(spesa: SpesaAnticipata, cassa: Cassa, utente, data: date | None = None) -> Movimento:
    blocca(spesa)
    if spesa.rimborso_id or spesa.respinta_il:
        raise ValidationError("La spesa è già stata rimborsata o respinta.")
    data = data or date.today()
    voce = voce_rimborsi(data)
    movimento = registra(
        cassa=cassa,
        tipo=TipoMovimento.USCITA,
        data=data,
        importo=spesa.importo,
        descrizione=f"Rimborso a {spesa.capo.nome} {spesa.capo.cognome}: {spesa.descrizione}"[:300],
        voce_id=voce.id,
        unita=spesa.unita,
        evento=spesa.evento,  # in the event's accounts (DEC-471)
        utente=utente,
    )
    if spesa.giustificativo:
        movimento.giustificativo = spesa.giustificativo.name  # the same file
        movimento.save(update_fields=["giustificativo"])
    spesa.rimborso = movimento
    spesa.save(update_fields=["rimborso", "aggiornato_il"])
    return movimento


def avvisa_spesa_da_rimborsare(spesa: SpesaAnticipata) -> None:
    """An email that always goes, and a notification, to who must refund it (DEC-379). The
    notification says only what it is: it is read on a locked phone (DEC-345)."""
    persone = policy.da_avvisare_per_spesa(spesa.unita_id)
    notifica("riepiloghi", persone, "Spesa da rimborsare", "/spese-da-rimborsare")
    invia(
        "spesa_da_rimborsare",
        {
            "Capo": f"{spesa.capo.nome} {spesa.capo.cognome}",
            "Descrizione": spesa.descrizione,
            "Importo": euro(spesa.importo),
            "Link": f"{settings.FRONTEND_URL}/spese-da-rimborsare",
        },
        [p.utente.email for p in persone],
    )


@transaction.atomic
def respingi(spesa: SpesaAnticipata, motivo: str) -> None:
    blocca(spesa)
    if spesa.rimborso_id or spesa.respinta_il:
        raise ValidationError("La spesa è già stata rimborsata o respinta.")
    if not motivo.strip():
        raise ValidationError("Indica il motivo.")
    spesa.respinta_il = timezone.now()
    spesa.motivo_rifiuto = motivo.strip()
    spesa.save(update_fields=["respinta_il", "motivo_rifiuto", "aggiornato_il"])


# --- Fee payments (DEC-83, DEC-84) ---------------------------------------------------------


def unita_del_socio(persona):
    appartenenza = Appartenenza.objects.attive().filter(persona=persona).first()
    return appartenenza.unita if appartenenza else None


def _unita_dell_evento(evento):
    """The unit an event's income goes to: its only unit; none (the group) otherwise. An
    event of people chosen has the one chosen when it was created (DEC-531)."""
    if evento.di_scelti:
        return evento.unita_cassa
    unita = list(evento.unita.all()[:2])
    return unita[0] if len(unita) == 1 else None


def _di_gruppo(evento) -> bool:
    from apps.eventi.models import Livello

    if evento is not None and evento.di_scelti:
        return evento.unita_cassa_id is None  # the group's cash chosen (DEC-531)
    return evento is not None and evento.livello == Livello.GRUPPO


def _unita_della_quota(evento, persona):
    """The unit a fee's income is recorded for: none for the group's money, the chosen one for
    an event of people chosen (DEC-531), otherwise the member's."""
    if _di_gruppo(evento):
        return None
    if evento is not None and evento.di_scelti:
        return evento.unita_cassa
    return unita_del_socio(persona)


def _cassa_contanti_del_gruppo() -> Cassa | None:
    return (
        Cassa.objects.filter(attiva=True, tipo=TipoCassa.CONTANTI, unita__isnull=True)
        .order_by("pk")
        .first()
    )


def cassa_per_pagamento(pagamento, righe) -> Cassa | None:
    """Cash goes to the cash box of the first member's unit (for someone not in the registry,
    of the event's unit), PayPal to the PayPal account, everything else (transfers, cards,
    DEC-462) to the bank account; None when the group has not set them up yet. The cash of
    a group event goes to the group's cash box, when there is one (DEC-462)."""
    if pagamento.metodo == "CONTANTI":
        eventi = [pagamento.evento] if pagamento.evento_id else [r.quota.tipo.evento for r in righe]
        if eventi and all(_di_gruppo(e) for e in eventi):
            cassa = _cassa_contanti_del_gruppo()
            if cassa:
                return cassa
        evento_riga = righe[0].quota.tipo.evento if righe else None
        unita = (
            _unita_dell_evento(pagamento.evento)
            if pagamento.evento_id
            # The unit chosen for an event of people chosen (DEC-531).
            else (
                evento_riga.unita_cassa
                if evento_riga is not None and evento_riga.di_scelti and evento_riga.unita_cassa_id
                else unita_del_socio(righe[0].quota.persona)
            )
        )
        # The shared box of two linked units (DEC-288) is of one of them.
        cassa = (
            Cassa.objects.filter(
                attiva=True,
                tipo=TipoCassa.CONTANTI,
                unita_id__in=coppia(unita.pk if unita else None),
            )
            .order_by(Case(When(unita=unita, then=0), default=1), "pk")
            .first()
        )
        if cassa:
            return cassa
    if pagamento.metodo == "PAYPAL":
        # The PayPal account (DEC-254); without one the payment waits outside the cash book.
        return Cassa.objects.filter(attiva=True, tipo=TipoCassa.PAYPAL).first()
    return Cassa.objects.filter(attiva=True, tipo=TipoCassa.BANCA).first()


def registra_pagamento(pagamento, righe, utente, cassa: Cassa | None = None) -> list[Movimento]:
    """One income per category, unit and event: the national fee, the group fee and
    the monthly fee go to different lines of the Modello D; an event's fees to the
    event (its budget, DEC-91)."""
    cassa = cassa or cassa_per_pagamento(pagamento, righe)
    if cassa is None:
        _resta_fuori(pagamento)
        return []
    gruppi: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    for riga in righe:
        voce = voce_quota(riga.quota.tipo.categoria, pagamento.data)
        evento = riga.quota.tipo.evento
        # A group event's fees are the group's money, not the member's unit (DEC-462).
        unita = _unita_della_quota(evento, riga.quota.persona)
        chiave = (voce.id, unita, evento)
        gruppi[chiave] += riga.importo
    return [
        registra(
            cassa=cassa,
            tipo=TipoMovimento.ENTRATA,
            data=pagamento.data,
            importo=importo,
            descrizione=f"Quote, ricevuta n. {pagamento.numero}",
            voce_id=voce_id,
            unita=unita,
            pagamento=pagamento,
            evento=evento,
            utente=utente,
        )
        for (voce_id, unita, evento), importo in gruppi.items()
    ]


def registra_quota_esterna(pagamento, utente, cassa: Cassa | None = None) -> list[Movimento]:
    """The fee of someone not in the registry (DEC-461): one income for the event, in the
    line of the event fees, like the members' ones."""
    cassa = cassa or cassa_per_pagamento(pagamento, [])
    if cassa is None:
        _resta_fuori(pagamento)
        return []
    return [
        registra(
            cassa=cassa,
            tipo=TipoMovimento.ENTRATA,
            data=pagamento.data,
            importo=pagamento.importo,
            descrizione=f"Quote, ricevuta n. {pagamento.numero}",
            voce_id=voce_quota("EVENTO", pagamento.data).id,
            unita=_unita_dell_evento(pagamento.evento),
            pagamento=pagamento,
            evento=pagamento.evento,
            utente=utente,
        )
    ]


def _resta_fuori(pagamento) -> None:
    """A payment with no box for it (PayPal without its account, DEC-468): who keeps the
    group's cash is told once the payment is saved. Not while the group has no box at all:
    then every payment waits, and the Casse page says so."""
    if Cassa.objects.filter(attiva=True).exists():
        transaction.on_commit(lambda: avvisa_fuori_prima_nota(pagamento))


def avvisa_fuori_prima_nota(pagamento) -> None:
    """An email that always goes, and a notification, to the group's treasurers or else the
    capigruppo, as for an expense of the group (DEC-379, DEC-385)."""
    persone = policy.da_avvisare_per_spesa(None)
    notifica("riepiloghi", persone, "Pagamento fuori dalla prima nota", "/cassa")
    invia(
        "pagamento_fuori_prima_nota",
        {
            "Ricevuta": f"n. {pagamento.numero}",
            "Importo": euro(pagamento.importo),
            "Modo": pagamento.get_metodo_display(),
            "Link": f"{settings.FRONTEND_URL}/cassa",
        },
        [p.utente.email for p in persone],
    )


def pagamenti_fuori_prima_nota():
    """Fee payments with no movement: recorded before the cash boxes were set up, or with
    no box for them (DEC-468)."""
    from apps.quote.models import Pagamento

    return Pagamento.objects.filter(annullato_il__isnull=True, movimenti__isnull=True).distinct()


@transaction.atomic
def riporta_in_prima_nota(utente, cassa: Cassa | None = None) -> int:
    """Each one into `cassa`, or the default box for its method, with its own date
    (DEC-152). A payment dated before a box's initial balance cannot
    go into that box."""
    riportati = 0
    for pagamento in pagamenti_fuori_prima_nota().order_by("pk"):
        blocca(pagamento)
        if pagamento.annullato_il or pagamento.movimenti.exists():
            continue  # somebody else just did
        if pagamento.evento_id:
            if registra_quota_esterna(pagamento, utente, cassa):
                riportati += 1
            continue
        righe = list(pagamento.righe.select_related("quota__tipo", "quota__persona"))
        if registra_pagamento(pagamento, righe, utente, cassa):
            riportati += 1
    return riportati


# --- Deleting a movement made by mistake (DEC-492) -----------------------------------------


def coppia_stornata(movimento: Movimento) -> tuple[Movimento, Movimento] | None:
    """The original and its reversal, from either of them; None if not reversed."""
    originale = movimento.storno_di if movimento.storno_di_id else movimento
    storno = getattr(originale, "storno", None)
    return (originale, storno) if storno is not None else None


def problemi_cancellazione(movimento: Movimento) -> list[str]:
    coppia = coppia_stornata(movimento)
    if coppia is None:
        return ["Si cancella solo un movimento già stornato, insieme al suo storno."]
    problemi = []
    if coppia[0].cassa_id != coppia[1].cassa_id or (
        coppia[0].cassa_destinazione_id != coppia[1].cassa_destinazione_id
    ):
        # Deleting them would change both balances.
        problemi.append("Il movimento è in una cassa chiusa e il suo storno in un'altra: restano.")
    for m in coppia:
        if m.righe_banca.exists():
            problemi.append("È collegato a una riga dell'estratto conto: scollega prima la riga.")
        try:
            controlla_anno_aperto(m.data)
        except ValidationError as errore:
            problemi += errore.messages
    return list(dict.fromkeys(problemi))


@transaction.atomic
def cancella(movimento: Movimento, motivo: str, utente) -> None:
    """A movement made by mistake and its reversal go together (DEC-492): the balances do
    not change, the pair leaves the cash book; the reason stays in the audit log with the
    deletion. A refund of an expense deleted this way makes the expense to refund again."""
    if not motivo.strip():
        raise ValidationError("Indica il motivo della cancellazione.")
    blocca(movimento)
    if movimento.storno_di_id is not None:
        blocca(movimento.storno_di)
    problemi = problemi_cancellazione(movimento)
    if problemi:
        raise ValidationError(problemi)
    originale, storno = coppia_stornata(movimento)
    SpesaAnticipata.objects.filter(rimborso__in=[originale, storno]).update(rimborso=None)
    for m in (storno, originale):
        # The reason in the audit log, then the deletion (logged too).
        m.motivo_spostamento = f"Cancellato perché creato per errore: {motivo.strip()}"[:300]
        m.save(update_fields=["motivo_spostamento", "aggiornato_il"])
    storno.delete()
    originale.delete()


# --- Changing what does not touch the accounts (DEC-493) -----------------------------------


def _di_un_credito(movimento: Movimento) -> bool:
    """One of the two lines, which cancel each other out, of a family's credit (DEC-553): they
    stay together, in the box where the money is."""
    if movimento.credito_id is not None:
        return True
    if movimento.pagamento_id is not None:
        return movimento.pagamento.metodo == "CREDITO"
    return movimento.restituzione_id is not None and hasattr(movimento.restituzione, "credito")


def modificabile(movimento: Movimento) -> bool:
    """Incomes, outflows and transfers; not adjustments, reversals or reversed ones (those
    are deleted, DEC-492), nor a family's credit (DEC-553)."""
    return (
        movimento.tipo != TipoMovimento.RETTIFICA
        and not _di_un_credito(movimento)
        and movimento.storno_di_id is None
        and not hasattr(movimento, "storno")
    )


@transaction.atomic
def modifica(
    movimento: Movimento,
    *,
    motivo: str,
    data: date,
    descrizione: str,
    voce_id: str,
    unita,
    evento,
    cassa: Cassa | None = None,
) -> Movimento:
    """Amount and type never change; the rest does, with a reason kept in the audit log
    (DEC-493). `cassa`: the box too, checked as when it is moved (DEC-555); None leaves it. The date stays in its associative year, not in a closed one, not across a
    cash check of its boxes; not for a fee payment's income (the receipt's date) nor for a
    movement on a line of the bank statement (the bank's date)."""
    blocca(movimento)
    if not modificabile(movimento):
        raise ValidationError(
            "Rettifiche, storni, movimenti stornati e crediti delle famiglie non si modificano: "
            "un movimento stornato per errore si cancella."
        )
    if not motivo.strip():
        raise ValidationError("Indica il motivo della modifica.")
    if not descrizione.strip():
        raise ValidationError("Scrivi la descrizione.")
    controlla_anno_aperto(movimento.data)
    cambia_cassa = cassa is not None and cassa.pk != movimento.cassa_id
    if cambia_cassa:
        _controlla_cambio_cassa(movimento, cassa, unita, data)
    casse = [c for c in (movimento.cassa, movimento.cassa_destinazione) if c is not None]
    if cambia_cassa:
        casse = []  # both boxes just checked, each on its own day
    if data != movimento.data:
        if movimento.pagamento_id:
            raise ValidationError("La data di un incasso di quote è quella della ricevuta.")
        if movimento.righe_banca.exists():
            raise ValidationError(
                "La data di un movimento dell'estratto conto è quella della banca."
            )
        if data > date.today():
            raise ValidationError("La data non può essere nel futuro.")
        if AnnoAssociativo.da_data(data) != AnnoAssociativo.da_data(movimento.data):
            raise ValidationError("La data resta nello stesso anno associativo.")
        controlla_anno_aperto(data)
        prima, dopo = sorted((data, movimento.data))
        for cassa in casse:
            if data < cassa.data_saldo_iniziale:
                raise ValidationError(f"La data è precedente al saldo iniziale di «{cassa.nome}».")
            if cassa.verifiche.filter(data__gte=prima, data__lt=dopo).exists():
                raise ValidationError(
                    f"Tra le due date c'è una verifica di cassa di «{cassa.nome}»: la data non "
                    "si cambia."
                )
    voce = None
    if movimento.tipo in (TipoMovimento.ENTRATA, TipoMovimento.USCITA):
        voce = catalogo_del_giorno(data).voce(voce_id)
        lato = ENTRATA if movimento.tipo == TipoMovimento.ENTRATA else USCITA
        if voce is None or voce.lato != lato:
            raise ValidationError("Scegli una voce del Modello D adatta al movimento.")
    if cambia_cassa:
        movimento.cassa = cassa
    if movimento.cassa.tipo == TipoCassa.CONTANTI:
        unita = movimento.cassa.unita  # cash belongs to its unit
    movimento.data = data
    movimento.descrizione = descrizione.strip()[:300]
    if voce is not None and voce.id != movimento.voce_id:
        movimento.voce_id, movimento.voce_riga, movimento.voce_nome = voce.id, voce.riga, voce.nome
    movimento.unita = unita
    movimento.evento = evento
    movimento.motivo_spostamento = f"Modificato: {motivo.strip()}"[:300]
    movimento.full_clean()
    movimento.save()
    return movimento


def _controlla_cambio_cassa(movimento: Movimento, cassa: Cassa, unita, data: date) -> None:
    """The box changed from the edit form (DEC-555): the same checks as moving it, the box it
    leaves on the old day and the one it reaches on the new one."""
    if movimento.tipo == TipoMovimento.GIROCONTO:
        raise ValidationError(
            "La cassa di un giroconto non si cambia: stornalo e registralo di nuovo."
        )
    if movimento.pagamento_id:
        # The payment's movements go together, and so may the way it was paid.
        raise ValidationError(
            "La cassa dell'incasso di una quota si cambia con «Sposta in…», insieme a tutto il "
            "pagamento."
        )
    if not cassa.attiva:
        raise ValidationError("La cassa non è più attiva.")
    problemi = _problemi_spostamento(movimento, cassa, unita, arrivo=data)
    if problemi:
        raise ValidationError(problemi)


# --- Moving to the right cash box or unit (DEC-462) ----------------------------------------

SPOSTABILI = (TipoMovimento.ENTRATA, TipoMovimento.USCITA)


def spostabile(movimento: Movimento) -> bool:
    """Incomes and outflows, also recorded by hand; never transfers, adjustments,
    reversals or reversed movements, nor a family's credit (DEC-553)."""
    return (
        movimento.tipo in SPOSTABILI
        and not _di_un_credito(movimento)
        and movimento.storno_di_id is None
        and not hasattr(movimento, "storno")
    )


def unita_proposta(movimento: Movimento):
    """The unit proposed in the bank or PayPal account: the linked event's (the group for
    a group event or an event of several units), otherwise the one it had."""
    if movimento.evento_id:
        return None if _di_gruppo(movimento.evento) else _unita_dell_evento(movimento.evento)
    return movimento.unita


def _insieme_al_pagamento(movimenti: list[Movimento]) -> list[Movimento]:
    """The movements of the same fee payment go together (also "Quota PayPal" and
    "Trattenuta PayPal", DEC-254): the ones not chosen are added."""
    scelti = {m.pk: m for m in movimenti}
    pagamenti = {m.pagamento_id for m in movimenti if m.pagamento_id}
    if pagamenti:
        for altro in Movimento.objects.filter(
            pagamento_id__in=pagamenti, storno_di__isnull=True, storno__isnull=True
        ).exclude(pk__in=scelti):
            scelti[altro.pk] = altro
    return sorted(scelti.values(), key=lambda m: (m.data, m.pk))


def _blocca_pagamenti(movimenti: list[Movimento]) -> None:
    from apps.quote.models import Pagamento

    blocca(*Pagamento.objects.filter(pk__in={m.pagamento_id for m in movimenti if m.pagamento_id}))


def _problemi_spostamento(
    movimento: Movimento, cassa: Cassa, unita, arrivo: date | None = None
) -> list[str]:
    """`arrivo`: the day it will have in the new box, when the date changes too (DEC-555)."""
    arrivo = arrivo or movimento.data
    nome = f"«{movimento.descrizione}» del {movimento.data.strftime('%d/%m/%Y')}"
    if not spostabile(movimento):
        return [
            f"{nome}: si spostano solo entrate e uscite, non giroconti, rettifiche, storni, "
            "movimenti stornati o crediti delle famiglie."
        ]
    if movimento.cassa_id == cassa.pk and (
        cassa.tipo == TipoCassa.CONTANTI or movimento.unita_id == getattr(unita, "pk", None)
    ):
        return [f"{nome} è già in «{cassa.nome}»."]
    if (
        movimento.pagamento_id
        and movimento.pagamento.righe.filter(restituzioni__credito__isnull=False).exists()
    ):
        # The credit's lines stay with its money (DEC-553).
        return [f"{nome}: una parte è un credito della famiglia, resta nella sua cassa."]
    problemi = []
    if arrivo < cassa.data_saldo_iniziale:
        problemi.append(
            f"{nome} è precedente al saldo iniziale di «{cassa.nome}» "
            f"({cassa.data_saldo_iniziale.strftime('%d/%m/%Y')})."
        )
    # The same box when only the unit changes: one check, on the movement's day.
    giorni = {cassa: arrivo, movimento.cassa: movimento.data}
    for verificata, giorno in giorni.items():
        dopo = verificata.verifiche.filter(data__gte=giorno).order_by("data").first()
        if dopo is not None:
            problemi.append(
                f"{nome}: «{verificata.nome}» ha una verifica di cassa del "
                f"{dopo.data.strftime('%d/%m/%Y')}, che lo comprende già."
            )
    if movimento.cassa_id != cassa.pk and movimento.righe_banca.exists():
        # A line of the bank statement says it is there (DEC-462).
        problemi.append(
            f"{nome} è collegato a una riga dell'estratto conto: è davvero in «{movimento.cassa.nome}»."
        )
    try:
        controlla_anno_aperto(movimento.data)
    except ValidationError as errore:
        problemi.append(f"{nome}: {' '.join(errore.messages)}")
    return problemi


PROPOSTA = object()  # each movement gets `unita_proposta`


@transaction.atomic
def sposta(
    movimenti: list[Movimento],
    cassa: Cassa,
    motivo: str,
    *,
    unita=PROPOSTA,
    metodo: str | None = None,
) -> list[Movimento]:
    """Only the cash box (and the unit) change, all of them or none (DEC-462): a mistake of
    destination, the payment stays as it is. In a cash box the movement is the box's unit;
    in the bank or PayPal account `unita`, by default the proposed one. `metodo` corrects
    the way the fees were paid; the receipt shows it, number, date and amount stay. The
    change and its reason are in the audit log."""
    if not motivo.strip():
        raise ValidationError("Indica il motivo dello spostamento.")
    if not movimenti:
        raise ValidationError("Scegli almeno un movimento.")
    if not cassa.attiva:
        raise ValidationError("La cassa non è più attiva.")
    if metodo == "CREDITO":
        raise ValidationError("Il credito di una famiglia non si sceglie come modo di pagamento.")
    movimenti = _insieme_al_pagamento(movimenti)
    _blocca_pagamenti(movimenti)
    blocca(*movimenti)
    nuove = {}
    problemi = []
    for movimento in movimenti:
        if cassa.tipo == TipoCassa.CONTANTI:
            nuove[movimento.pk] = cassa.unita
        elif unita is PROPOSTA:
            nuove[movimento.pk] = unita_proposta(movimento)
        else:
            nuove[movimento.pk] = unita
        problemi += _problemi_spostamento(movimento, cassa, nuove[movimento.pk])
    if problemi:
        raise ValidationError(problemi)
    for movimento in movimenti:
        movimento.cassa = cassa
        movimento.unita = nuove[movimento.pk]
        movimento.motivo_spostamento = motivo.strip()[:300]
        movimento.save(update_fields=["cassa", "unita", "motivo_spostamento", "aggiornato_il"])
    if metodo:
        from apps.quote.models import Pagamento

        for pagamento in Pagamento.objects.filter(
            pk__in={m.pagamento_id for m in movimenti if m.pagamento_id}
        ).exclude(metodo=metodo):
            pagamento.metodo = metodo
            pagamento.save(update_fields=["metodo", "aggiornato_il"])
    return movimenti


def registra_restituzione(
    restituzione, cassa: Cassa, utente, *, a_credito: bool = False
) -> Movimento:
    """The money given back (DEC-472): a negative amount in the income category of the fee,
    on the day it goes out, with the unit and the event of the fee's income."""
    quota = restituzione.riga.quota
    evento = quota.tipo.evento
    persona = quota.persona
    cosa = "Quota lasciata a credito" if a_credito else "Quota restituita"
    return registra(
        cassa=cassa,
        tipo=TipoMovimento.ENTRATA,
        data=restituzione.data,
        importo=-restituzione.importo,
        descrizione=(
            f"{cosa}, ricevuta n. {restituzione.riga.pagamento.numero}: " f"{restituzione.motivo}"
        )[:300],
        voce_id=voce_quota(quota.tipo.categoria, restituzione.data).id,
        unita=_unita_della_quota(evento, persona),
        evento=evento,
        restituzione=restituzione,
        utente=utente,
    )


# --- A family's credit (DEC-553) ------------------------------------------------------------
# The money stays where it is: when the credit is born and when it is used two lines cancel each
# other out, so no balance changes and each event keeps only the fees that are its own.


def _riga_credito(credito, importo: Decimal, *, cassa, data, descrizione, utente, pagamento=None):
    quota = credito.restituzione.riga.quota
    return registra(
        cassa=cassa,
        tipo=TipoMovimento.ENTRATA,
        data=data,
        importo=importo,
        descrizione=descrizione[:300],
        voce_id=voce_quota(quota.tipo.categoria, data).id,
        # The same part of the group's accounts the fee was in (DEC-463).
        unita=credito.restituzione.movimento.unita,
        pagamento=pagamento,
        credito=credito,
        utente=utente,
    )


def _ricevuta_di(credito) -> str:
    return f"ricevuta n. {credito.restituzione.riga.pagamento.numero}"


def registra_credito(credito, utente) -> Movimento:
    """The other half of the money taken off the fee."""
    return _riga_credito(
        credito,
        credito.importo,
        cassa=credito.cassa,
        data=credito.restituzione.data,
        descrizione=f"Credito di una famiglia, {_ricevuta_di(credito)}",
        utente=utente,
    )


def registra_uso_credito(credito, pagamento, cassa: Cassa, utente) -> Movimento:
    """The other half of the income of the fees it paid."""
    return _riga_credito(
        credito,
        -pagamento.importo,
        cassa=cassa,
        data=pagamento.data,
        descrizione=f"Credito usato, {_ricevuta_di(credito)}",
        utente=utente,
        pagamento=pagamento,
    )


def registra_rimborso_credito(rimborso, cassa: Cassa, utente) -> Movimento:
    """Here the money really goes out, from any box."""
    return _riga_credito(
        rimborso.credito,
        -rimborso.importo,
        cassa=cassa,
        data=rimborso.data,
        descrizione=f"Credito rimborsato, {_ricevuta_di(rimborso.credito)}: {rimborso.motivo}",
        utente=utente,
    )


def cassa_del_credito(credito) -> Cassa | None:
    """Where its money lies today."""
    return _cassa_in_uso(credito.cassa)


def _cassa_in_uso(cassa: Cassa) -> Cassa | None:
    """The box itself or, once two units united their cash and that one closed, the box they
    share (DEC-288)."""
    if cassa.attiva:
        return cassa
    if cassa.tipo != TipoCassa.CONTANTI:
        return None
    return Cassa.objects.filter(
        attiva=True, tipo=TipoCassa.CONTANTI, unita_id__in=coppia(cassa.unita_id)
    ).first()


def crediti_per_cassa() -> dict[int, Decimal]:
    """The families' money in each box, counted in its balance and still theirs."""
    from apps.quote.models import Credito

    totali: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for credito in Credito.objects.aperti().select_related("cassa"):
        totali[(cassa_del_credito(credito) or credito.cassa).pk] += credito.residuo
    return totali


def cassa_della_restituzione(pagamento) -> Cassa | None:
    """Proposed: the box the payment went into."""
    movimento = pagamento.movimenti.filter(storno_di__isnull=True).select_related("cassa").first()
    return movimento.cassa if movimento and movimento.cassa.attiva else None


# --- Outflows the app records by itself (DEC-473, DEC-474) ---------------------------------


def conto_per_pagamenti_esterni() -> Cassa | None:
    """Where money paid to BuonaCaccia leaves by default: PayPal, else the bank account."""
    return (
        Cassa.objects.filter(attiva=True, tipo=TipoCassa.PAYPAL).first()
        or Cassa.objects.filter(attiva=True, tipo=TipoCassa.BANCA).first()
    )


def uscita_automatica(
    *,
    data: date,
    importo: Decimal,
    descrizione: str,
    voce,
    utente,
    cassa: Cassa | None = None,
    unita=None,
    evento=None,
) -> Movimento | None:
    """An outflow born from something done elsewhere in the app; None when the group has no
    box for it (it does not keep its cash book in the app)."""
    cassa = cassa or conto_per_pagamenti_esterni()
    if cassa is None:
        return None
    return registra(
        cassa=cassa,
        tipo=TipoMovimento.USCITA,
        data=data,
        importo=importo,
        descrizione=descrizione[:300],
        voce_id=voce.id,
        unita=unita,
        evento=evento,
        utente=utente,
    )


# --- Fees sent to the national, Zona and regional levels (DEC-475) --------------------------

LIVELLI_CENSIMENTO = {"nazionale": "nazionale", "zona": "di Zona", "regione": "regionale"}


def censimenti(anno: AnnoAssociativo) -> dict:
    """What came in this year on the national fees (payments less what was given back) and
    what was sent to each level, reversals included: the national proposal is the
    difference."""
    from django.db.models import Sum

    from apps.quote.models import CategoriaQuota, Restituzione, RipartizionePagamento

    del_anno = {
        "quota__tipo__categoria": CategoriaQuota.CENSIMENTO,
        "quota__tipo__anno": anno.anno_fine,
    }
    incassato = (
        RipartizionePagamento.objects.filter(
            pagamento__annullato_il__isnull=True, **del_anno
        ).aggregate(t=Sum("importo"))["t"]
        or ZERO
    )
    restituito = (
        Restituzione.objects.filter(
            riga__pagamento__annullato_il__isnull=True,
            **{f"riga__{k}": v for k, v in del_anno.items()},
        ).aggregate(t=Sum("importo"))["t"]
        or ZERO
    )
    movimenti = Movimento.objects.filter(
        tipo=TipoMovimento.USCITA, data__gte=anno.inizio, data__lte=anno.fine
    )
    versati = {}
    for chiave, livello in LIVELLI_CENSIMENTO.items():
        voci = {catalogo(anno).cerca(USCITA, "A.5", f"Censimenti inviati al livello {livello}").id}
        versati[chiave] = (
            movimenti.filter(voce_id__in=voci).aggregate(t=Sum("importo"))["t"] or ZERO
        )
    incassato -= restituito
    return {
        "incassato": incassato,
        "versati": versati,
        "proposta": max(incassato - versati["nazionale"], ZERO),
    }


def versa_censimenti(
    *, livello: str, importo: Decimal, data: date, cassa: Cassa, utente
) -> Movimento:
    """The fees sent to a level of the association: an outflow in A.5 (DEC-475)."""
    from .catalogo import voce_censimenti

    if livello not in LIVELLI_CENSIMENTO:
        raise ValidationError("Scegli a quale livello vanno i censimenti.")
    if importo is None or importo <= 0:
        raise ValidationError("L'importo deve essere positivo.")
    nome = LIVELLI_CENSIMENTO[livello]
    return registra(
        cassa=cassa,
        tipo=TipoMovimento.USCITA,
        data=data,
        importo=importo,
        descrizione=f"Censimenti versati al livello {nome}",
        voce_id=voce_censimenti(data, nome).id,
        utente=utente,
    )


def storna_pagamento(pagamento, utente) -> None:
    for movimento in pagamento.movimenti.filter(storno_di__isnull=True):
        if not hasattr(movimento, "storno"):
            storna(movimento, utente, f"Pagamento annullato: {pagamento.motivo_annullamento}")


# --- Totals in the order of the Modello D (DEC-87) -----------------------------------------


def modello_d(anno: AnnoAssociativo, movimenti=None) -> dict:
    """Income and outflow totals per line of the Modello D for an associative year.
    Transfers are not income or outflow (DEC-88). A cash check's difference counts too: a
    shortfall in the outflows A.5, a surplus in the incomes A.10, so the balances add up
    (DEC-469); `rettifiche` is their sum, for who wants to see it."""
    movimenti = (movimenti if movimenti is not None else Movimento.objects).filter(
        data__gte=anno.inizio, data__lte=anno.fine
    )
    totali: dict[tuple[str, str], Decimal] = defaultdict(lambda: ZERO)
    for tipo, riga, importo in movimenti.filter(
        tipo__in=[TipoMovimento.ENTRATA, TipoMovimento.USCITA]
    ).values_list("tipo", "voce_riga", "importo"):
        lato = ENTRATA if tipo == TipoMovimento.ENTRATA else USCITA
        totali[(lato, riga)] += importo
    for importo in movimenti.filter(tipo=TipoMovimento.RETTIFICA).values_list("importo", flat=True):
        if importo < 0:
            totali[(USCITA, "A.5")] -= importo
        else:
            totali[(ENTRATA, "A.10")] += importo
    righe = [
        {"lato": lato, "riga": riga, "titolo": titolo, "totale": totali.get((lato, riga), ZERO)}
        for lato, riga, titolo in catalogo(anno).righe
    ]
    rettifiche = sum(
        movimenti.filter(tipo=TipoMovimento.RETTIFICA).values_list("importo", flat=True), ZERO
    )
    return {
        "anno_bilancio": catalogo(anno).anno_bilancio,
        "righe": righe,
        "entrate": sum((r["totale"] for r in righe if r["lato"] == ENTRATA), ZERO),
        "uscite": sum((r["totale"] for r in righe if r["lato"] == USCITA), ZERO),
        "rettifiche": rettifiche,
    }


# --- Shared cash of two linked units (DEC-288) ---------------------------------------------


def coppia(unita_id: int | None) -> set[int]:
    """The unit and, when their cash is shared, its linked one."""
    from apps.organizzazione.models import Unita

    if unita_id is None:
        return set()
    unita = Unita.objects.filter(pk=unita_id).only("collegata_a_id", "cassa_comune_dal").first()
    if unita is None:
        return set()
    if unita.cassa_comune_dal and unita.collegata_a_id:
        return {unita_id, unita.collegata_a_id}
    return {unita_id}


def unisci_casse(unita, utente, oggi: date | None = None) -> Cassa | None:
    """One cash box for two linked units from today: the other active cash boxes of
    the two pour their balance into it with a transfer and are closed. Returns the box
    kept (None when neither unit has one yet)."""
    oggi = oggi or date.today()
    altra = unita.collegata_a
    if altra is None or altra.collegata_a_id != unita.pk:
        raise ValidationError("Si uniscono solo le casse di due unità collegate.")
    with transaction.atomic():
        blocca(unita, altra)
        if unita.cassa_comune_dal:
            raise ValidationError("Le casse di queste unità sono già unite.")
        casse = list(
            Cassa.objects.filter(
                attiva=True, tipo=TipoCassa.CONTANTI, unita_id__in=(unita.pk, altra.pk)
            ).order_by(
                # The box of the unit asking first, the oldest.
                Case(When(unita_id=unita.pk, then=0), default=1),
                "pk",
            )
        )
        tenuta = casse[0] if casse else None
        for cassa in casse[1:]:
            saldo = cassa.saldo()
            if saldo:
                da, a = (cassa, tenuta) if saldo > 0 else (tenuta, cassa)
                registra(
                    cassa=da,
                    tipo=TipoMovimento.GIROCONTO,
                    data=oggi,
                    importo=abs(saldo),
                    descrizione=f"Casse unite: saldo di «{cassa.nome}» in «{tenuta.nome}»",
                    cassa_destinazione=a,
                    utente=utente,
                )
            cassa.attiva = False
            cassa.save(update_fields=["attiva", "aggiornato_il"])
        for u in (unita, altra):
            u.cassa_comune_dal = oggi
            u.save(update_fields=["cassa_comune_dal", "aggiornato_il"])
    return tenuta


def puo_dividere(unita, oggi: date | None = None) -> bool:
    """Only at the start of an associative year, before any movement of the pair in it."""
    if not unita.cassa_comune_dal:
        return False
    anno = AnnoAssociativo.da_data(oggi or date.today())
    return not Movimento.objects.filter(
        unita_id__in=coppia(unita.pk), data__gte=anno.inizio
    ).exists()


def dividi_casse(unita, oggi: date | None = None) -> None:
    """Each unit with its own cash box again: the closed box of the other unit opens
    again (with the balance it had at the union, zero, the money stays where it is)."""
    altra = unita.collegata_a
    with transaction.atomic():
        blocca(*(u for u in (unita, altra) if u is not None))
        if not unita.cassa_comune_dal:
            raise ValidationError("Le casse di queste unità non sono unite.")
        if not puo_dividere(unita, oggi):
            raise ValidationError(
                "Le casse si dividono solo all'inizio di un anno associativo, prima di ogni "
                "movimento dell'anno."
            )
        for u in (unita, altra):
            if u is None:
                continue
            u.cassa_comune_dal = None
            u.save(update_fields=["cassa_comune_dal", "aggiornato_il"])
            if not Cassa.objects.filter(attiva=True, tipo=TipoCassa.CONTANTI, unita=u).exists():
                chiusa = (
                    Cassa.objects.filter(attiva=False, tipo=TipoCassa.CONTANTI, unita=u)
                    .order_by("-pk")
                    .first()
                )
                if chiusa is not None:
                    chiusa.attiva = True
                    chiusa.save(update_fields=["attiva", "aggiornato_il"])


# --- Each unit's money (DEC-463) -----------------------------------------------------------

# In the group's accounts (bank, PayPal) each unit's part counts from this day, from zero;
# what was there before is the group's; then it carries on, year after year.
INIZIO_PER_UNITA = date(2026, 10, 1)


def _parti_nei_conti() -> dict[tuple[str, int | None], Decimal]:
    """Per (type of account, unit) in the group's accounts (bank, PayPal): what was there the
    day before `INIZIO_PER_UNITA` (initial balance included) is the group's, the units start
    from zero; then the movements of each unit, transfers included with their sign (a
    transfer into an account is of the unit of the movement). As in `Cassa.saldo`, so the
    rows add up to the balance of every box."""
    from datetime import timedelta

    from django.db.models import Sum

    parti: dict[tuple[str, int | None], Decimal] = defaultdict(lambda: ZERO)
    for conto in Cassa.objects.filter(tipo__in=CASSE_DI_GRUPPO):
        inizio = max(INIZIO_PER_UNITA, conto.data_saldo_iniziale)
        parti[(conto.tipo, None)] += conto.saldo(al_giorno=inizio - timedelta(days=1))
        movimenti = Movimento.objects.filter(data__gte=inizio)
        for unita_id, totale in (
            movimenti.filter(cassa=conto).values_list("unita_id").annotate(t=Sum("effetto"))
        ):
            parti[(conto.tipo, unita_id)] += totale or ZERO
        for unita_id, totale in (
            movimenti.filter(cassa_destinazione=conto)
            .values_list("unita_id")
            .annotate(t=Sum("importo"))
        ):
            parti[(conto.tipo, unita_id)] += totale or ZERO
        # Parts given to a unit or back to the group: only whose the money is.
        for assegnazione in conto.assegnazioni.filter(data__gte=inizio):
            segno = 1 if assegnazione.al_unita else -1
            parti[(conto.tipo, assegnazione.unita_id)] += segno * assegnazione.importo
            parti[(conto.tipo, None)] -= segno * assegnazione.importo
    return parti


def soldi_per_unita() -> list[dict]:
    """One row per unit (two linked units with their cash united are one row, DEC-288) and
    one for the group: their part of the bank and PayPal accounts, their cash box, the
    total. Units archived or inactive with nothing in them are left out."""
    from apps.organizzazione.models import TipoUnita, Unita

    parti = _parti_nei_conti()
    casse: dict[int | None, Decimal] = defaultdict(lambda: ZERO)
    for cassa in Cassa.objects.filter(tipo=TipoCassa.CONTANTI):
        casse[cassa.unita_id] += cassa.saldo()
    righe: list[dict] = []
    viste: set[int] = set()
    for unita in Unita.objects.all():
        if unita.pk in viste:
            continue
        insieme = sorted(coppia(unita.pk))
        viste.update(insieme)
        # The Co.Ca. only when it has money of its own (as on the bank statement page).
        attiva = unita.attiva and not unita.archiviata_il and unita.tipo != TipoUnita.COMUNITA_CAPI
        righe.append(_riga(insieme, parti, casse, attiva=attiva))
    righe.append(_riga([], parti, casse, attiva=True))
    return [r for r in righe if r.pop("attiva") or any(r[k] for k in ("conto", "paypal", "cassa"))]


def _riga(unita_ids: list[int], parti, casse, *, attiva: bool) -> dict:
    chiavi = unita_ids or [None]
    conto = sum((parti[(TipoCassa.BANCA, u)] for u in chiavi), ZERO)
    paypal = sum((parti[(TipoCassa.PAYPAL, u)] for u in chiavi), ZERO)
    cassa = sum((casse[u] for u in chiavi), ZERO)
    totale = conto + paypal + cassa
    return {
        "unita_ids": unita_ids,
        "conto": conto,
        "paypal": paypal,
        "cassa": cassa,
        "totale": totale,
        "sotto_zero": totale < 0,
        "attiva": attiva,
    }


def soldi_dell_unita(unita_id: int | None) -> dict:
    """The row of a unit (with its linked one, when their cash is united) or of the group."""
    insieme = sorted(coppia(unita_id)) if unita_id else []
    for riga in soldi_per_unita():
        if riga["unita_ids"] == insieme:
            return riga
    return _riga(insieme, _parti_nei_conti(), defaultdict(lambda: ZERO), attiva=True)


def avviso_sotto_zero(movimenti) -> str | None:
    """Never a block (DEC-463): after an outflow, whether its unit (or the group) is now
    below zero, in words."""
    avvisi = []
    for unita_id in {m.unita_id for m in movimenti if m.tipo == TipoMovimento.USCITA}:
        riga = soldi_dell_unita(unita_id)
        if not riga["sotto_zero"]:
            continue
        avvisi.append(
            f"Con questa uscita {_nomi(riga)} spende più di quanto ha: ora è a {euro(riga['totale'])} "
            "(conto, PayPal e cassa contanti). L'uscita è registrata lo stesso."
        )
    return " ".join(avvisi) or None


def _nomi(riga: dict) -> str:
    from apps.organizzazione.models import Unita

    if not riga["unita_ids"]:
        return "il gruppo"
    return " e ".join(str(u) for u in Unita.objects.filter(pk__in=riga["unita_ids"]))


@transaction.atomic
def assegna(
    *,
    conto: Cassa,
    unita,
    importo: Decimal,
    data: date,
    al_unita: bool,
    motivo: str,
    utente,
) -> tuple[AssegnazioneConto, str | None]:
    """A part of the bank or PayPal account given to a unit or back to the group (DEC-463).
    Returns it with a warning when who gives is now below zero (never a block)."""
    if conto.tipo not in CASSE_DI_GRUPPO:
        raise ValidationError("Si assegnano solo parti del conto bancario o di PayPal.")
    if importo is None or importo <= 0:
        raise ValidationError("L'importo deve essere positivo.")
    if not motivo.strip():
        raise ValidationError("Indica il motivo.")
    _controlla_data(data)
    inizio = max(INIZIO_PER_UNITA, conto.data_saldo_iniziale)
    if data < inizio:
        raise ValidationError(
            f"La data deve essere dal {inizio.strftime('%d/%m/%Y')}: prima i soldi del conto "
            "sono tutti del gruppo."
        )
    assegnazione = AssegnazioneConto.objects.create(
        conto=conto,
        unita=unita,
        importo=importo,
        data=data,
        al_unita=al_unita,
        motivo=motivo.strip()[:300],
        registrata_da=utente,
    )
    riga = soldi_dell_unita(None if al_unita else unita.pk)
    avviso = None
    if riga["sotto_zero"]:
        avviso = (
            f"Con questa assegnazione {_nomi(riga)} va sotto zero: ora è a "
            f"{euro(riga['totale'])}. L'assegnazione è registrata lo stesso."
        )
    return assegnazione, avviso
