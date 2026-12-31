"""Events on BuonaCaccia (see models): registrations, release forms, event forms, the
photo, the family's fee, adults and capi training."""

import io
import uuid
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.anagrafica.servizi import livello_formazione
from apps.core.anno import AnnoAssociativo
from apps.core.blocchi import blocca
from apps.core.chiusura import controlla_anno_aperto
from apps.core.immagini import apri
from apps.eventi.models import Evento, Livello, Partecipazione, StatoPartecipazione
from apps.iscrizioni.models import DIMENSIONE_MASSIMA, tipo_file
from apps.organizzazione.models import BRANCA_DEL_TIPO, Branca, Unita

from . import archivio
from .models import (
    ATTIVE,
    BRANCA_DELLA_CATEGORIA,
    DIMENSIONE_FOTO,
    CategoriaBuonaCaccia,
    DaIscrivere,
    EsitoIscrizione,
    EsitoLiberatoria,
    EventoBuonaCaccia,
    IscrizioneBuonaCaccia,
    ModelloScheda,
    ModoLiberatoria,
    QuotaFormazione,
    StatoIscrizione,
    TipoCampoFormazione,
    TipoDomanda,
    TipologiaBuonaCaccia,
    VersioneScheda,
    tipologia_altro,
)

MOTIVI = {
    StatoIscrizione.CANCELLATA: "Iscrizione cancellata su BuonaCaccia",
    StatoIscrizione.NON_AMMESSO: "Non ammesso all'evento",
}


def oggi() -> date:
    return timezone.localdate()


# --- Events ----------------------------------------------------------------------------------


@transaction.atomic
@transaction.atomic
def salva_evento(
    evento: Evento, dettagli: EventoBuonaCaccia, utente, soci: list[Persona] | None = None
) -> Evento:
    """Create or change an external event and what BuonaCaccia adds to it. `soci`: who
    alone may register, instead of the branches (DEC-520); None leaves them as they are."""
    prima = Evento.objects.filter(pk=evento.pk).values_list("inizio", flat=True).first()
    controlla_anno_aperto(prima, evento.inizio)
    evento.livello = Livello.ESTERNO
    if evento.pk is None:
        evento.creato_da = utente
    if dettagli.tipologia_id is None:
        dettagli.tipologia = tipologia_altro()
    ci_sono = soci if soci is not None else (dettagli.pk and dettagli.soci.exists())
    if ci_sono and dettagli.branche:
        raise ValidationError("Scegli chi può iscriversi per branca oppure per nome, non insieme.")
    evento.full_clean()
    dettagli.full_clean(exclude=["evento"])
    evento.save()
    dettagli.evento = evento
    dettagli.save()
    if soci is not None:
        # Who is already registered and taken off the list stays registered (DEC-520).
        dettagli.soci.set(soci)
    return evento


def cerca_eventi(testo: str = "") -> QuerySet[Evento]:
    """External events not yet over (a month of grace), to join one already there:
    two members at the same event are one event in the app (DEC-158)."""
    elenco = Evento.objects.filter(
        livello=Livello.ESTERNO,
        annullato_il__isnull=True,
        fine__date__gte=oggi().replace(day=1),
    )
    for parola in testo.split():
        elenco = elenco.filter(Q(titolo__icontains=parola) | Q(luogo__icontains=parola))
    return elenco.select_related("buonacaccia").order_by("inizio")


def dettagli(evento: Evento) -> EventoBuonaCaccia:
    trovati = EventoBuonaCaccia.objects.filter(evento=evento).first()
    if trovati is None:
        trovati = EventoBuonaCaccia.objects.create(evento=evento, tipologia=tipologia_altro())
    return trovati


# --- Types and constraints (DEC-398) ---------------------------------------------------------

PICCOLE_ORME = "1010101"
# BuonaCaccia's capi camps and the Zona's types of camp (DEC-170); the modules are «MF».
CAMPI_FORMAZIONE = {
    "4000101": TipoCampoFormazione.CFT,
    "4000201": TipoCampoFormazione.CFM,
    "4000202": TipoCampoFormazione.CFM,
    "4000203": TipoCampoFormazione.CFM,
    "4000301": TipoCampoFormazione.CFA,
    "4000401": TipoCampoFormazione.CCG,
}


def applica_tipologia(dettagli_: EventoBuonaCaccia, tipologia: TipologiaBuonaCaccia) -> None:
    """The flags that follow from the type: Piccole Orme, a capi camp and its kind for the
    Zona. Recomputed only when the type changes, so an event converted from the old flags
    keeps them until someone chooses its type."""
    if dettagli_.pk is not None and dettagli_.tipologia_id == tipologia.pk:
        return
    dettagli_.tipologia = tipologia
    dettagli_.piccole_orme = tipologia.codice == PICCOLE_ORME
    dettagli_.formazione_capi = tipologia.categoria == CategoriaBuonaCaccia.FORMAZIONE_CAPI
    if not dettagli_.formazione_capi:
        dettagli_.tipo_campo, dettagli_.specifica = "", ""
    elif tipologia.codice in CAMPI_FORMAZIONE:
        dettagli_.tipo_campo, dettagli_.specifica = CAMPI_FORMAZIONE[tipologia.codice], ""
    elif tipologia.nome.startswith("MF"):
        dettagli_.tipo_campo, dettagli_.specifica = TipoCampoFormazione.MODULO, tipologia.nome
    else:
        dettagli_.tipo_campo, dettagli_.specifica = TipoCampoFormazione.ALTRO, tipologia.nome


def branche_del_gruppo() -> set[str]:
    return {
        BRANCA_DEL_TIPO[tipo]
        for tipo in Unita.objects.filter(attiva=True).values_list("tipo", flat=True).distinct()
    }


def tipologie_proponibili() -> QuerySet[TipologiaBuonaCaccia]:
    """The active types of the branches the group has: no Piccole Orme without L/C."""
    mancanti = [
        categoria
        for categoria, branca in BRANCA_DELLA_CATEGORIA.items()
        if branca not in branche_del_gruppo()
    ]
    return TipologiaBuonaCaccia.objects.filter(attiva=True).exclude(categoria__in=mancanti)


def carica_tipologie() -> None:
    """The catalog's types missing from the list, and «Altro»: the data migration does it
    at installation; for test data, after a flush."""
    import json
    from pathlib import Path

    catalogo = Path(__file__).resolve().parents[2] / "data/cataloghi/tipologie_buonacaccia.json"
    for voce in json.loads(catalogo.read_text(encoding="utf-8"))["voci"]:
        TipologiaBuonaCaccia.objects.get_or_create(codice=voce["codice"], defaults=voce)
    TipologiaBuonaCaccia.objects.get_or_create(
        nome="Altro formazione capi",
        defaults={"categoria": CategoriaBuonaCaccia.FORMAZIONE_CAPI, "branche": [Branca.COCA]},
    )
    tipologia_altro()


def salva_tipologia(tipologia: TipologiaBuonaCaccia) -> None:
    tipologia.full_clean()
    tipologia.save()


def elimina_tipologia(tipologia: TipologiaBuonaCaccia) -> None:
    if tipologia.altro:
        raise ValidationError("«Altro» serve per gli eventi senza un tipo: non si toglie.")
    if tipologia.eventi.exists():
        raise ValidationError("Ci sono eventi di questo tipo: disattivalo invece di toglierlo.")
    tipologia.delete()


def branche_di(persona: Persona) -> set[str]:
    """A capo is in the Co.Ca.; a ragazzo in the branch of their unit."""
    return {
        Branca.COCA if a.ruolo == RuoloAppartenenza.CAPO else BRANCA_DEL_TIPO[a.unita.tipo]
        for a in Appartenenza.objects.attive().filter(persona=persona).select_related("unita")
    }


def _giorno(evento: Evento) -> date:
    return timezone.localdate(evento.inizio)


def motivo_esclusione(evento: Evento, persona: Persona) -> str | None:
    """Why the person may not take part, by branch or the members chosen (DEC-520), age on
    the first day or training level (DEC-398); None when they may. A level missing from BuonaStrada only warns.
    """
    d = dettagli(evento)
    if d.soci.exists() and not d.soci.filter(pk=persona.pk).exists():
        return "l'evento è solo per alcuni soci scelti."
    if d.branche and not branche_di(persona) & set(d.branche):
        nomi = ", ".join(Branca(b).label for b in d.branche)
        return f"l'evento è per {nomi}."
    if d.eta_minima is not None or d.eta_massima is not None:
        eta = persona.eta(_giorno(evento))
        if eta is None:
            return "manca la data di nascita, che serve per il limite di età."
        if d.eta_minima is not None and eta < d.eta_minima:
            return f"alla partenza ha {eta} anni, il minimo è {d.eta_minima}."
        if d.eta_massima is not None and eta > d.eta_massima:
            return f"alla partenza ha {eta} anni, il massimo è {d.eta_massima}."
    if d.livello_minimo is not None:
        livello = livello_formazione(persona)
        if livello is not None and livello < d.livello_minimo:
            return f"ha il livello di formazione {livello}, il minimo è {d.livello_minimo}."
    return None


def controlla_vincoli(evento: Evento, persona: Persona) -> None:
    motivo = motivo_esclusione(evento, persona)
    if motivo:
        raise ValidationError(f"Non può partecipare: {motivo}")


def fuori_dalle_iscrizioni(evento: Evento, giorno: date) -> str | None:
    """A registration on a day outside BuonaCaccia's window: only a warning, since on
    BuonaCaccia it may already be done (DEC-521)."""
    d = dettagli(evento)
    if d.apertura_iscrizioni and giorno < d.apertura_iscrizioni:
        return (
            "Su BuonaCaccia le iscrizioni si aprono il "
            f"{d.apertura_iscrizioni:%d/%m/%Y} alle 09:00."
        )
    if d.chiusura_iscrizioni and giorno > d.chiusura_iscrizioni:
        return (
            "Su BuonaCaccia le iscrizioni si sono chiuse il "
            f"{d.chiusura_iscrizioni:%d/%m/%Y} alle 09:00: controlla che sia già iscritto."
        )
    return None


def soci_del_gruppo() -> QuerySet[Persona]:
    """Every member of the group today: who may be chosen for an event (DEC-520)."""
    return Persona.objects.filter(
        pk__in=Appartenenza.objects.attive().values("persona_id")
    ).distinct()


def possono_iscriversi(evento: Evento) -> list[Persona]:
    """Who in the group may still register: active members within the constraints, not
    already registered or taking part (the reminders of the window, DEC-521)."""
    gia = Partecipazione.objects.filter(evento=evento, stato=StatoPartecipazione.INVITATO).values(
        "persona_id"
    )
    attive = IscrizioneBuonaCaccia.objects.filter(
        partecipazione__evento=evento, stato__in=ATTIVE
    ).values("partecipazione__persona_id")
    persone = (
        soci_del_gruppo()
        .exclude(pk__in=gia)
        .exclude(pk__in=attive)
        .select_related("utente")
        .order_by("cognome", "nome")
    )
    return [p for p in persone if motivo_esclusione(evento, p) is None]


def avvisi_persona(evento: Evento, persona: Persona) -> list[str]:
    d = dettagli(evento)
    if d.livello_minimo is not None and livello_formazione(persona) is None:
        return [
            "Il livello di formazione non è in BuonaStrada: controlla che sia almeno "
            f"{d.livello_minimo}."
        ]
    return []


def _unita_di(persona: Persona) -> Unita | None:
    """The unit a participant counts in: their unit, the Co.Ca. for a capo."""
    attive = Appartenenza.objects.attive().filter(persona=persona).select_related("unita")
    ragazzo = next((a.unita for a in attive if a.ruolo != RuoloAppartenenza.CAPO), None)
    return ragazzo or next((a.unita for a in attive), None)


def partecipanti(evento: Evento) -> list[Persona]:
    """Who takes part: the active registrations of minors, the adults who said yes."""
    con_iscrizione = IscrizioneBuonaCaccia.objects.filter(partecipazione__evento=evento)
    attive = con_iscrizione.filter(stato__in=ATTIVE).values("partecipazione__persona_id")
    adulti = (
        evento.partecipazioni.filter(stato=StatoPartecipazione.INVITATO)
        .exclude(pk__in=con_iscrizione.values("partecipazione_id"))
        .values("persona_id")
    )
    return list(Persona.objects.filter(Q(pk__in=attive) | Q(pk__in=adulti)))


def avvisi_massimi(evento: Evento) -> list[str]:
    """Past the maximums for a unit (linked units each on its own) or for the group: a
    warning, never a refusal (DEC-398)."""
    d = dettagli(evento)
    if d.massimo_per_unita is None and d.massimo_per_gruppo is None:
        return []
    chi = partecipanti(evento)
    avvisi = []
    if d.massimo_per_gruppo is not None and len(chi) > d.massimo_per_gruppo:
        avvisi.append(f"Iscritti del gruppo: {len(chi)}, il massimo è {d.massimo_per_gruppo}.")
    if d.massimo_per_unita is not None:
        per_unita: dict[Unita, int] = {}
        for persona in chi:
            unita = _unita_di(persona)
            if unita is not None:
                per_unita[unita] = per_unita.get(unita, 0) + 1
        for unita, quanti in sorted(per_unita.items(), key=lambda x: str(x[0])):
            if quanti > d.massimo_per_unita:
                avvisi.append(
                    f"Iscritti di {unita}: {quanti}, il massimo per unità è {d.massimo_per_unita}."
                )
    return avvisi


def _partecipazione(evento: Evento, persona: Persona, utente) -> Partecipazione:
    partecipazione, _ = Partecipazione.objects.get_or_create(evento=evento, persona=persona)
    partecipazione.stato = StatoPartecipazione.INVITATO
    partecipazione.motivo = ""
    partecipazione.cambiato_da = utente
    partecipazione.save()
    return partecipazione


def blocca_voce(evento: Evento, persona: Persona) -> DaIscrivere | None:
    """The person's entry among who is to be registered (DEC-565), locked until the end of
    the transaction, so that two capi do not record the same registration twice."""
    return DaIscrivere.objects.select_for_update().filter(evento=evento, persona=persona).first()


def scrivi_esito(voce: DaIscrivere | None, esito: str, il: date, utente) -> None:
    """The outcome on the entry, if there is one, also when the registration is recorded
    without passing from it (DEC-565)."""
    if voce is None or voce.esito == esito:
        return
    voce.esito, voce.esito_il, voce.esito_di, voce.nota = esito, il, utente, ""
    voce.save()


# --- Registrations of minors (DEC-158) --------------------------------------------------------


@transaction.atomic
def iscrivi(
    evento: Evento,
    persona: Persona,
    utente,
    *,
    iscritto_il: date,
    stato: str,
    link_gestione: str = "",
    modo_liberatoria: str = ModoLiberatoria.APP,
    scadenza_liberatoria: date | None = None,
    importo: Decimal | None = None,
    scadenza_quota: date | None = None,
) -> IscrizioneBuonaCaccia:
    if evento.livello != Livello.ESTERNO:
        raise ValidationError("Le iscrizioni si registrano sugli eventi di BuonaCaccia.")
    if evento.annullato_il:
        raise ValidationError("L'evento è annullato.")
    controlla_anno_aperto(evento.inizio)
    if not persona.e_minorenne(iscritto_il):
        raise ValidationError(
            "I maggiorenni si iscrivono da soli su BuonaCaccia: segna solo la partecipazione."
        )
    if stato not in ATTIVE:
        raise ValidationError("Un'iscrizione nuova è ammessa o in lista d'attesa.")
    if iscritto_il > oggi():
        raise ValidationError("La data dell'iscrizione non può essere nel futuro.")
    voce = blocca_voce(evento, persona)
    gia = IscrizioneBuonaCaccia.objects.filter(
        partecipazione__evento=evento, partecipazione__persona=persona
    ).first()
    if gia is not None and gia.attiva:
        raise ValidationError("È già iscritto a questo evento.")
    controlla_vincoli(evento, persona)
    if gia is not None:
        elimina(gia)  # registered again after a cancellation: a new record
    iscrizione = IscrizioneBuonaCaccia(
        partecipazione=_partecipazione(evento, persona, utente),
        iscritto_il=iscritto_il,
        stato=stato,
        link_gestione=link_gestione.strip(),
        modo_liberatoria=modo_liberatoria,
        scadenza_liberatoria=scadenza_liberatoria,
        registrata_da=utente,
    )
    iscrizione.full_clean()
    iscrizione.save()
    if importo:
        imposta_quota(iscrizione, importo, scadenza_quota, utente)
    scrivi_esito(voce, stato, iscritto_il, utente)
    archivio.aggiorna(evento)
    return iscrizione


def elimina(iscrizione: IscrizioneBuonaCaccia) -> None:
    for file in (
        iscrizione.liberatoria_da_firmare,
        iscrizione.liberatoria_firmata,
        iscrizione.foto,
        iscrizione.scheda_pdf,
    ):
        if file:
            file.delete(save=False)
    iscrizione.delete()


def aggiorna(iscrizione: IscrizioneBuonaCaccia, **campi) -> None:
    """Date, admitted / waiting list, link, how the release form travels and its
    deadline, while the registration is active."""
    if not iscrizione.attiva:
        raise ValidationError("L'iscrizione non è più attiva.")
    controlla_anno_aperto(iscrizione.partecipazione.evento.inizio)
    if campi.get("stato") not in (None, *ATTIVE):
        raise ValidationError("Per cancellare l'iscrizione usa «Cancella».")
    for campo, valore in campi.items():
        if valore is not None:
            setattr(iscrizione, campo, valore.strip() if isinstance(valore, str) else valore)
    if iscrizione.iscritto_il > oggi():
        raise ValidationError("La data dell'iscrizione non può essere nel futuro.")
    iscrizione.full_clean()
    iscrizione.save()


@transaction.atomic
def chiudi(iscrizione: IscrizioneBuonaCaccia, stato: str, il: date, utente) -> None:
    """Cancelled on BuonaCaccia, or not admitted: the member no longer takes part. The
    fee stays: the staff withdraws it when it may (DEC-163)."""
    if stato not in MOTIVI:
        raise ValidationError("Scegli se l'iscrizione è cancellata o non ammessa.")
    if not iscrizione.attiva:
        raise ValidationError("L'iscrizione non è più attiva.")
    controlla_anno_aperto(iscrizione.partecipazione.evento.inizio)
    iscrizione.stato = stato
    iscrizione.cancellata_il = il
    iscrizione.save()
    partecipazione = iscrizione.partecipazione
    partecipazione.stato = StatoPartecipazione.NON_PARTECIPA
    partecipazione.motivo = MOTIVI[stato]
    partecipazione.cambiato_da = utente
    partecipazione.save()
    archivio.aggiorna(partecipazione.evento)


def puo_togliere_quota(iscrizione: IscrizioneBuonaCaccia) -> bool:
    """Not admitted, or cancelled by the limit of 7 days before the event; after that
    the fee is still owed (DEC-163)."""
    if iscrizione.quota is None or iscrizione.quota.annullata_il:
        return False
    if iscrizione.stato == StatoIscrizione.NON_AMMESSO:
        return True
    return (
        iscrizione.stato == StatoIscrizione.CANCELLATA
        and iscrizione.cancellata_il is not None
        and iscrizione.cancellata_il <= iscrizione.limite_cancellazione
    )


def togli_quota(iscrizione: IscrizioneBuonaCaccia, utente) -> None:
    from apps.quote.servizi import annulla_quota

    if not puo_togliere_quota(iscrizione):
        raise ValidationError(
            "La quota si toglie solo se non è stato ammesso o se l'iscrizione è stata "
            "cancellata entro 7 giorni prima dell'evento."
        )
    annulla_quota(iscrizione.quota, utente, MOTIVI[iscrizione.stato])


# --- The family's fee (DEC-163) ---------------------------------------------------------------


def _tipo_quota(evento: Evento, importo: Decimal):
    from apps.quote.models import CategoriaQuota, Destinatari, TipoQuota

    giorno = timezone.localdate(evento.inizio)
    tipo = getattr(evento, "quota", None)
    if tipo is not None:
        if tipo.categoria != CategoriaQuota.BUONACACCIA:
            raise ValidationError("L'evento ha già una quota di altro tipo.")
        return tipo
    tipo = TipoQuota(
        nome=f"Quota {evento.titolo}"[:120],
        categoria=CategoriaQuota.BUONACACCIA,
        anno=AnnoAssociativo.da_data(giorno).anno_fine,
        importo=importo,
        destinatari=Destinatari.TUTTI,
        evento=evento,
    )
    tipo.full_clean()
    tipo.save()
    return tipo


@transaction.atomic
def imposta_quota(
    iscrizione: IscrizioneBuonaCaccia, importo: Decimal, scadenza: date | None, utente
) -> None:
    """The amount who registered the member indicates, also on the waiting list; the
    due date is theirs to set, not a strict one (DEC-169). No family
    discount."""
    from apps.quote.models import Quota
    from apps.quote.servizi import imposta_importo

    blocca(iscrizione)
    if importo is None or importo <= 0:
        raise ValidationError("Indica l'importo della quota.")
    if scadenza is None:
        raise ValidationError("Indica entro quando la famiglia deve pagare.")
    controlla_anno_aperto(iscrizione.partecipazione.evento.inizio)
    quota = iscrizione.quota
    if quota is not None and not quota.annullata_il:
        imposta_importo(quota, importo)
        quota.scadenza = scadenza
        quota.save(update_fields=["scadenza", "aggiornato_il"])
        return
    persona = iscrizione.partecipazione.persona
    tipo = _tipo_quota(iscrizione.partecipazione.evento, importo)
    quota = Quota.objects.filter(tipo=tipo, persona=persona).first()
    if quota is not None:
        if quota.pagato:
            raise ValidationError("C'è già una quota pagata per questo evento.")
        quota.annullata_il = None
        quota.annullata_da = None
        quota.motivo_annullamento = ""
        quota.importo = importo
        quota.sconto = Decimal("0")
        quota.scadenza = scadenza
        quota.save()
    else:
        quota = Quota.objects.create(
            tipo=tipo,
            persona=persona,
            periodo=timezone.localdate(tipo.evento.inizio),
            scadenza=scadenza,
            importo=importo,
        )
    iscrizione.quota = quota
    iscrizione.save(update_fields=["quota", "aggiornato_il"])


# --- Release form (DEC-160) ----------------------------------------------------------------


def _file_con_nome_casuale(file, tipi: dict[str, str], errore: str):
    """Checked on its first bytes, stored under a random name (the original may contain
    the person's)."""
    if file.size > DIMENSIONE_MASSIMA:
        raise ValidationError("Il file è troppo grande: al massimo 10 MB.")
    tipo = tipo_file(file.read(8))
    file.seek(0)
    if tipo not in tipi:
        raise ValidationError(errore)
    file.name = f"{uuid.uuid4().hex}{tipi[tipo]}"
    return file, tipo


def _deve_passare_dall_app(iscrizione: IscrizioneBuonaCaccia) -> None:
    if not iscrizione.attiva:
        raise ValidationError("L'iscrizione non è più attiva.")
    if iscrizione.modo_liberatoria != ModoLiberatoria.APP:
        raise ValidationError("Per questa iscrizione la liberatoria arriva per altri canali.")


def carica_da_firmare(iscrizione: IscrizioneBuonaCaccia, file) -> None:
    """The PDF BuonaCaccia sent the staff, partly filled in."""
    _deve_passare_dall_app(iscrizione)
    file, _ = _file_con_nome_casuale(
        file, {"application/pdf": ".pdf"}, "Carica il PDF ricevuto da BuonaCaccia."
    )
    if iscrizione.liberatoria_da_firmare:
        iscrizione.liberatoria_da_firmare.delete(save=False)
    iscrizione.liberatoria_da_firmare = file
    iscrizione.save()


def carica_firmata(iscrizione: IscrizioneBuonaCaccia, file) -> None:
    """The family sends it back completed and signed. A new one after a rejection must
    be loaded on BuonaCaccia again."""
    _deve_passare_dall_app(iscrizione)
    if (
        iscrizione.liberatoria_caricata_il
        and iscrizione.esito_liberatoria != EsitoLiberatoria.RIGETTATA
    ):
        raise ValidationError("La liberatoria è già stata caricata su BuonaCaccia.")
    file, tipo = _file_con_nome_casuale(
        file,
        {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png"},
        "Carica un PDF o una foto (JPEG o PNG).",
    )
    if iscrizione.liberatoria_firmata:
        iscrizione.liberatoria_firmata.delete(save=False)
    iscrizione.liberatoria_firmata = file
    iscrizione.tipo_firmata = tipo
    _ricevuta(iscrizione, oggi())
    iscrizione.save()


def _ricevuta(iscrizione: IscrizioneBuonaCaccia, il: date | None) -> None:
    if il is not None and iscrizione.esito_liberatoria == EsitoLiberatoria.RIGETTATA:
        iscrizione.esito_liberatoria = ""
        iscrizione.liberatoria_caricata_il = None
    iscrizione.liberatoria_ricevuta_il = il


def mancanti(iscrizione: IscrizioneBuonaCaccia) -> list[str]:
    """What is still to do on BuonaCaccia, the one count for the pages and the reminders. The
    event form only if the event has one (DEC-161); the payment only if the family has a fee,
    the app does not know what BuonaCaccia asks (DEC-394)."""
    manca = []
    if not iscrizione.liberatoria_caricata_il or iscrizione.esito_liberatoria == "RIGETTATA":
        manca.append("liberatoria")
    if dettagli(iscrizione.partecipazione.evento).scheda and not iscrizione.scheda_inviata_il:
        manca.append("scheda")
    quota = iscrizione.quota
    serve_il_pagamento = quota is not None and quota.annullata_il is None and quota.importo > 0
    if serve_il_pagamento and not iscrizione.pagata_il:
        manca.append("pagamento")
    return manca


@transaction.atomic
def segna_passi(iscrizione: IscrizioneBuonaCaccia, utente=None, cassa=None, **date_) -> None:
    """What the staff ticks: release form received (the way "other channels"), loaded
    on BuonaCaccia, event form filled in on BuonaCaccia, paid on BuonaCaccia. Each with its
    real date, never in the future; None takes it away (DEC-392, DEC-394). Paid on
    BuonaCaccia is the group's money going out: an outflow from `cassa` (DEC-473)."""
    blocca(iscrizione)
    if any(valore is not None and valore > oggi() for valore in date_.values()):
        raise ValidationError("La data non può essere nel futuro.")
    if "pagata_il" in date_:
        _anticipo(iscrizione, date_["pagata_il"], utente, cassa)
    if "liberatoria_ricevuta_il" in date_:
        _ricevuta(iscrizione, date_.pop("liberatoria_ricevuta_il"))
    for campo, valore in date_.items():
        setattr(iscrizione, campo, valore)
    if iscrizione.liberatoria_caricata_il and not iscrizione.liberatoria_ricevuta_il:
        raise ValidationError("Prima segna che la liberatoria è arrivata.")
    if iscrizione.esito_liberatoria and not iscrizione.liberatoria_caricata_il:
        iscrizione.esito_liberatoria = ""
    if iscrizione.scheda_pdf and not iscrizione.scheda_inviata_il:
        raise ValidationError("Prima togli il PDF della scheda compilata.")
    iscrizione.save()
    if iscrizione.scheda_inviata_il:
        togli_foto(iscrizione)


@transaction.atomic
def carica_scheda_pdf(iscrizione: IscrizioneBuonaCaccia, file) -> None:
    """The form filled in, as BuonaCaccia gives it back (DEC-597): it stays in the personal
    file in place of the answers, which go with the photo. The presentation stays."""
    if dettagli(iscrizione.partecipazione.evento).scheda is None:
        raise ValidationError("L'evento non ha una scheda.")
    file, _ = _file_con_nome_casuale(
        file, {"application/pdf": ".pdf"}, "Carica il PDF della scheda ricevuto da BuonaCaccia."
    )
    _togli_file(iscrizione.scheda_pdf)
    iscrizione.scheda_pdf = file
    iscrizione.scheda_inviata_il = iscrizione.scheda_inviata_il or oggi()
    iscrizione.risposte = {}
    iscrizione.save()
    togli_foto(iscrizione)


@transaction.atomic
def togli_scheda_pdf(iscrizione: IscrizioneBuonaCaccia) -> None:
    """Uploaded by mistake (another person's, for example)."""
    _togli_file(iscrizione.scheda_pdf)
    iscrizione.scheda_pdf = ""
    iscrizione.save(update_fields=["scheda_pdf", "aggiornato_il"])


def _togli_file(file) -> None:
    """From the disk only once the change is saved for good."""
    nome, deposito = file.name, file.storage
    if nome:
        transaction.on_commit(lambda: deposito.delete(nome))


def togli_foto(iscrizione: IscrizioneBuonaCaccia) -> None:
    """The photo is only to be uploaded on BuonaCaccia: once the form is filled in there it
    goes; answers and presentation stay in the personal file (DEC-584)."""
    if not iscrizione.foto:
        return
    _togli_file(iscrizione.foto)
    iscrizione.foto = ""
    iscrizione.save(update_fields=["foto", "aggiornato_il"])


def _anticipo(iscrizione: IscrizioneBuonaCaccia, pagata_il, utente, cassa) -> None:
    """The outflow follows the tick: a new date reverses the old one and records it again;
    without a fee amount there is nothing to record (DEC-473)."""
    from apps.cassa import servizi as cassa_servizi
    from apps.cassa.catalogo import voce_attivita

    vecchio = iscrizione.anticipo
    if vecchio is not None and (pagata_il is None or pagata_il != vecchio.data):
        cassa_servizi.storna(vecchio, utente, "Pagamento su BuonaCaccia cambiato o tolto")
        iscrizione.anticipo = None
    quota = iscrizione.quota
    if pagata_il is None or iscrizione.anticipo is not None or quota is None or quota.importo <= 0:
        return
    partecipazione = iscrizione.partecipazione
    iscrizione.anticipo = cassa_servizi.uscita_automatica(
        data=pagata_il,
        importo=quota.importo,
        descrizione=f"Iscrizione su BuonaCaccia: {partecipazione.evento.titolo}",
        voce=voce_attivita(pagata_il),
        utente=utente,
        cassa=cassa,
        unita=cassa_servizi.unita_del_socio(partecipazione.persona),
        evento=partecipazione.evento,
    )


def esito_liberatoria(iscrizione: IscrizioneBuonaCaccia, esito: str, motivo: str = "") -> None:
    """Validated or rejected by the secretariat, with the reason; a rejected one is
    asked again of the family."""
    if not iscrizione.liberatoria_caricata_il:
        raise ValidationError("Prima segna che l'hai caricata su BuonaCaccia.")
    if esito == EsitoLiberatoria.RIGETTATA and not motivo.strip():
        raise ValidationError("Indica il motivo del rigetto: la famiglia lo leggerà.")
    iscrizione.esito_liberatoria = esito
    iscrizione.motivo_rigetto = motivo.strip() if esito == EsitoLiberatoria.RIGETTATA else ""
    if esito == EsitoLiberatoria.RIGETTATA:
        iscrizione.liberatoria_ricevuta_il = None
    iscrizione.save()
    togli_file_liberatoria(iscrizione)


def togli_file_liberatoria(iscrizione: IscrizioneBuonaCaccia) -> None:
    """Kept only as long as needed (DEC-200): once the secretariat decides, the signed
    file goes, validated or rejected (BuonaCaccia keeps its own copy); the blank form
    goes once validated, and stays after a rejection, to be signed again. Dates and
    outcome stay."""
    campi = []
    if iscrizione.esito_liberatoria and iscrizione.liberatoria_firmata:
        iscrizione.liberatoria_firmata.delete(save=False)
        campi.append("liberatoria_firmata")
    if (
        iscrizione.esito_liberatoria == EsitoLiberatoria.VALIDATA
        and iscrizione.liberatoria_da_firmare
    ):
        iscrizione.liberatoria_da_firmare.delete(save=False)
        campi.append("liberatoria_da_firmare")
    if campi:
        iscrizione.save(update_fields=[*campi, "aggiornato_il"])


def liberatoria_mancante(iscrizione: IscrizioneBuonaCaccia) -> bool:
    return iscrizione.liberatoria_ricevuta_il is None


# --- Event forms (DEC-161) -------------------------------------------------------------------


def _domande_pulite(domande: list[dict]) -> list[dict]:
    pulite = []
    for d in domande:
        tipo = d.get("tipo")
        scelta = tipo in (TipoDomanda.SCELTA_SINGOLA, TipoDomanda.SCELTA_MULTIPLA)
        pulite.append(
            {
                "id": str(d.get("id") or uuid.uuid4().hex[:8]),
                "tipo": tipo,
                "testo": str(d.get("testo", "")).strip(),
                "opzioni": (
                    [str(o).strip() for o in d.get("opzioni") or [] if str(o).strip()]
                    if scelta
                    else []
                ),
                "obbligatoria": bool(d.get("obbligatoria")),
            }
        )
    return pulite


@transaction.atomic
def salva_scheda(modello: ModelloScheda, domande: list[dict], utente) -> VersioneScheda:
    """A new form, or a new version of one: registrations keep the version they had."""
    modello.nome = modello.nome.strip()
    if not modello.nome:
        raise ValidationError("Dai un nome alla scheda.")
    if modello.pk is None:
        modello.creato_da = utente
    modello.save()
    ultima = modello.ultima()
    versione = VersioneScheda(
        modello=modello,
        numero=(ultima.numero + 1) if ultima else 1,
        domande=_domande_pulite(domande),
        creata_da=utente,
    )
    versione.full_clean()
    if ultima is not None and ultima.domande == versione.domande:
        return ultima  # nothing changed
    versione.save()
    return versione


def _risposta_valida(domanda: dict, valore) -> bool:
    tipo = domanda["tipo"]
    if tipo == TipoDomanda.SCELTA_SINGOLA:
        return valore in domanda["opzioni"]
    if tipo == TipoDomanda.SCELTA_MULTIPLA:
        return isinstance(valore, list) and all(v in domanda["opzioni"] for v in valore)
    if tipo == TipoDomanda.SI_NO:
        return isinstance(valore, bool)
    if tipo == TipoDomanda.BREVE:
        return isinstance(valore, str) and len(valore) <= 300
    if tipo == TipoDomanda.LUNGA:
        return isinstance(valore, str) and len(valore) <= 5000
    return False  # the photo is uploaded on its own


def _vuota(valore) -> bool:
    return valore is None or valore == "" or valore == []


def rispondi(iscrizione: IscrizioneBuonaCaccia, risposte: dict, utente) -> None:
    """Saved also when incomplete: the family may come back. Closed once the staff
    filled in the form on BuonaCaccia."""
    scheda = dettagli(iscrizione.partecipazione.evento).scheda
    if scheda is None:
        raise ValidationError("L'evento non ha ancora una scheda.")
    if not iscrizione.attiva:
        raise ValidationError("L'iscrizione non è più attiva.")
    if iscrizione.scheda_inviata_il:
        raise ValidationError("Lo staff ha già compilato la scheda su BuonaCaccia.")
    domande = {d["id"]: d for d in scheda.domande if d["tipo"] != TipoDomanda.FOTO}
    pulite = {}
    for chiave, valore in risposte.items():
        if chiave not in domande:
            raise ValidationError("Una risposta non corrisponde alle domande della scheda.")
        if isinstance(valore, str):
            valore = valore.strip()
        if _vuota(valore):
            continue
        if not _risposta_valida(domande[chiave], valore):
            raise ValidationError(f"Risposta non valida a «{domande[chiave]['testo']}».")
        pulite[chiave] = valore
    iscrizione.risposte = pulite
    iscrizione.risposte_di = utente
    iscrizione.risposte_il = timezone.now()
    iscrizione.save()


def risposte_mancanti(iscrizione: IscrizioneBuonaCaccia) -> list[str]:
    """The required questions still without an answer (the photo included)."""
    scheda = dettagli(iscrizione.partecipazione.evento).scheda
    if scheda is None or iscrizione.scheda_pdf:
        return []
    mancanti = []
    for d in scheda.domande:
        if not d.get("obbligatoria"):
            continue
        data = (
            bool(iscrizione.foto or iscrizione.scheda_inviata_il)  # it goes once used
            if d["tipo"] == TipoDomanda.FOTO
            else not _vuota(iscrizione.risposte.get(d["id"]))
        )
        if not data:
            mancanti.append(d["testo"])
    return mancanti


def prepara_foto(file) -> bytes:
    """Any photo → a JPEG of at most 1 MB, ready for BuonaCaccia (DEC-162). Turned the
    right way up; the metadata (place, phone) are dropped."""
    if file.size > 3 * DIMENSIONE_MASSIMA:
        raise ValidationError("La foto è troppo grande: al massimo 30 MB.")
    immagine = apri(file, "Carica una foto (JPEG, PNG o WebP).", lato=2048).convert("RGB")
    for lato in (2048, 1600, 1280, 1024, 800):
        copia = immagine.copy()
        copia.thumbnail((lato, lato))
        for qualita in (90, 82, 75, 65):
            buffer = io.BytesIO()
            copia.save(buffer, "JPEG", quality=qualita, optimize=True)
            if buffer.tell() <= DIMENSIONE_FOTO:
                return buffer.getvalue()
    raise ValidationError("Non riesco a ridurre questa foto sotto 1 MB: provane un'altra.")


def carica_foto(iscrizione: IscrizioneBuonaCaccia, file, utente) -> None:
    scheda = dettagli(iscrizione.partecipazione.evento).scheda
    if scheda is None or not scheda.chiede_foto:
        raise ValidationError("Questo evento non chiede una foto.")
    if not iscrizione.attiva:
        raise ValidationError("L'iscrizione non è più attiva.")
    if iscrizione.scheda_inviata_il:
        raise ValidationError("Lo staff ha già compilato la scheda su BuonaCaccia.")
    jpeg = prepara_foto(file)
    if iscrizione.foto:
        iscrizione.foto.delete(save=False)
    iscrizione.foto.save(f"{uuid.uuid4().hex}.jpg", ContentFile(jpeg), save=False)
    iscrizione.risposte_di = utente
    iscrizione.risposte_il = timezone.now()
    iscrizione.save()


def testo_risposta(domanda: dict, valore) -> str:
    if _vuota(valore):
        return ""
    if domanda["tipo"] == TipoDomanda.SI_NO:
        return "Sì" if valore else "No"
    if domanda["tipo"] == TipoDomanda.SCELTA_MULTIPLA:
        return ", ".join(valore)
    return str(valore)


def riepilogo(iscrizione: IscrizioneBuonaCaccia) -> list[dict]:
    """Questions and answers in the form's order, to copy on BuonaCaccia in one go."""
    scheda = dettagli(iscrizione.partecipazione.evento).scheda
    if scheda is None:
        return []
    righe = []
    for d in scheda.domande:
        if d["tipo"] == TipoDomanda.FOTO:
            usata = "Già usata su BuonaCaccia" if iscrizione.scheda_inviata_il else ""
            risposta = "Foto pronta" if iscrizione.foto else usata
        else:
            risposta = testo_risposta(d, iscrizione.risposte.get(d["id"]))
        righe.append({"domanda": d["testo"], "tipo": d["tipo"], "risposta": risposta})
    return righe


# --- Adults and capi training (DEC-164) -----------------------------------------------------


@transaction.atomic
def segna_partecipazione(
    evento: Evento,
    persona: Persona,
    utente,
    quota_versata: Decimal | None = None,
    pagata_dal_gruppo: bool | None = None,
    cassa=None,
) -> Partecipazione:
    if evento.livello != Livello.ESTERNO:
        raise ValidationError("Vale solo per gli eventi su BuonaCaccia.")
    if persona.e_minorenne():
        raise ValidationError("Per un minorenne lo staff registra l'iscrizione.")
    controlla_anno_aperto(evento.inizio)
    voce = blocca_voce(evento, persona)
    gia = evento.partecipazioni.filter(persona=persona, stato=StatoPartecipazione.INVITATO)
    if not gia.exists():  # the fee of one already there may change whatever the constraints
        controlla_vincoli(evento, persona)
    partecipazione = _partecipazione(evento, persona, utente)
    imposta_quota_versata(partecipazione, quota_versata, pagata_dal_gruppo, cassa, utente)
    scrivi_esito(voce, EsitoIscrizione.AMMESSO, oggi(), utente)
    archivio.aggiorna(evento)
    return partecipazione


@transaction.atomic
def togli_partecipazione(evento: Evento, persona: Persona) -> None:
    """An adult no longer takes part: the entry that admitted them goes too (DEC-565)."""
    controlla_anno_aperto(evento.inizio)
    voce = blocca_voce(evento, persona)
    tolte, _ = Partecipazione.objects.filter(
        evento=evento, persona=persona, iscrizione_buonacaccia__isnull=True
    ).delete()
    if tolte and voce is not None and voce.esito == EsitoIscrizione.AMMESSO:
        voce.delete()
    archivio.aggiorna(evento)


def segui_partecipazione(partecipazione: Partecipazione, utente) -> None:
    """An adult says from the event's page that they do not take part, or that they will
    after all: the entry among who is to be registered follows (DEC-565). With a minor's
    registration that one tells how it went."""
    if IscrizioneBuonaCaccia.objects.filter(partecipazione=partecipazione).exists():
        archivio.aggiorna(partecipazione.evento)
        return
    voce = blocca_voce(partecipazione.evento, partecipazione.persona)
    if partecipazione.stato == StatoPartecipazione.INVITATO:
        scrivi_esito(voce, EsitoIscrizione.AMMESSO, oggi(), utente)
    elif voce is not None and voce.esito == EsitoIscrizione.AMMESSO:
        voce.delete()
    archivio.aggiorna(partecipazione.evento)


@transaction.atomic
def imposta_quota_versata(
    partecipazione: Partecipazione,
    importo: Decimal | None,
    pagata_dal_gruppo: bool | None = None,
    cassa=None,
    utente=None,
) -> None:
    """Only for capi training camps: the fee paid to BuonaCaccia, by the capo or by the
    group (an outflow, DEC-474). `pagata_dal_gruppo` None leaves it as it is."""
    from apps.cassa import servizi as cassa_servizi
    from apps.cassa.catalogo import voce_formazione

    blocca(partecipazione)
    esistente = QuotaFormazione.objects.filter(partecipazione=partecipazione).first()
    dal_gruppo = (
        pagata_dal_gruppo
        if pagata_dal_gruppo is not None
        else bool(esistente and esistente.uscita_id)
    )
    if (
        esistente is not None
        and esistente.uscita is not None
        and (importo is None or not dal_gruppo or importo != esistente.importo)
    ):
        cassa_servizi.storna(esistente.uscita, utente, "Quota di formazione cambiata o tolta")
        esistente.uscita = None
        esistente.save(update_fields=["uscita", "aggiornato_il"])
    if importo is None:
        QuotaFormazione.objects.filter(partecipazione=partecipazione).delete()
        return
    if not dettagli(partecipazione.evento).formazione_capi:
        raise ValidationError("La quota versata si segna per i campi di formazione capi.")
    if importo < 0:
        raise ValidationError("L'importo non può essere negativo.")
    quota, _ = QuotaFormazione.objects.update_or_create(
        partecipazione=partecipazione, defaults={"importo": importo}
    )
    if dal_gruppo and quota.uscita is None and importo > 0:
        giorno = oggi()
        persona = partecipazione.persona
        quota.uscita = cassa_servizi.uscita_automatica(
            data=giorno,
            importo=importo,
            descrizione=(
                f"Quota di formazione di {persona.nome} {persona.cognome}: "
                f"{partecipazione.evento.titolo}"
            ),
            voce=voce_formazione(giorno),
            utente=utente,
            cassa=cassa,
            evento=partecipazione.evento,
        )
        quota.save(update_fields=["uscita", "aggiornato_il"])


def formazione_capi(anno: int) -> list[dict]:
    """The training camps of the associative year for the Zona: date, place, type of
    camp, fee paid (DEC-164)."""
    periodo = AnnoAssociativo(anno)
    partecipazioni = (
        Partecipazione.objects.filter(
            evento__livello=Livello.ESTERNO,
            evento__buonacaccia__formazione_capi=True,
            evento__annullato_il__isnull=True,
            evento__inizio__date__gte=periodo.inizio,
            evento__inizio__date__lte=periodo.fine,
            stato=StatoPartecipazione.INVITATO,
        )
        .select_related("persona", "evento__buonacaccia", "quota_formazione")
        .order_by("evento__inizio", "persona__cognome", "persona__nome")
    )
    return [
        {
            "persona_id": p.persona_id,
            "persona": f"{p.persona.cognome} {p.persona.nome}",
            "evento_id": p.evento_id,
            "evento": p.evento.titolo,
            "dal": timezone.localdate(p.evento.inizio),
            "al": timezone.localdate(p.evento.fine),
            "luogo": p.evento.luogo,
            "tipo_campo": p.evento.buonacaccia.tipo_campo_testo,
            "quota_versata": getattr(getattr(p, "quota_formazione", None), "importo", None),
        }
        for p in partecipazioni
    ]


def avvisi_piccole_orme(iscrizione: IscrizioneBuonaCaccia) -> list[str]:
    """Piccole Orme are lived once only, by who is in Responsabilità, for at least three
    days (L/C art. 43, V11). The app points out what does not fit and never refuses:
    the history may be incomplete (DEC-184)."""
    from apps.progressione.models import Fase, Tappa

    evento = iscrizione.partecipazione.evento
    dettagli = getattr(evento, "buonacaccia", None)
    if dettagli is None or not dettagli.piccole_orme:
        return []
    persona = iscrizione.partecipazione.persona
    avvisi = []
    prima = (
        IscrizioneBuonaCaccia.objects.filter(
            partecipazione__persona=persona,
            partecipazione__evento__buonacaccia__piccole_orme=True,
            stato__in=ATTIVE,
        )
        .exclude(pk=iscrizione.pk)
        .select_related("partecipazione__evento")
    )
    for altra in prima:
        altro = altra.partecipazione.evento
        avvisi.append(
            f"Risulta già iscritto alle Piccole Orme «{altro.titolo}» del "
            f"{timezone.localtime(altro.inizio):%d/%m/%Y}: si vivono una sola volta."
        )
    tappa = Tappa.objects.filter(
        periodo__persona=persona, periodo__data_fine__isnull=True, data_fine__isnull=True
    ).first()
    if tappa is not None and tappa.fase != Fase.RESPONSABILITA:
        avvisi.append(
            f"Nella pista è in {tappa.get_fase_display()}: le Piccole Orme sono per chi "
            "vive la Responsabilità."
        )
    giorni = (timezone.localdate(evento.fine) - timezone.localdate(evento.inizio)).days + 1
    if giorni < 3:
        avvisi.append("L'evento dura meno di tre giorni: le Piccole Orme durano almeno tre.")
    return avvisi
