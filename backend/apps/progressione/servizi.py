"""Commands of the Progressione Personale (spec §17, §19.1). Each changes state and
history together; none advances anyone by itself (DEC-71, V08). A command already
applied is answered as done: offline replays and double sends change nothing (DEC-96,
PP-Q). A closed associative year never locks the Progressione: its history is
corrected and completed at any time, traced by the audit log (DEC-523)."""

from calendar import monthrange
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.anagrafica.models import Persona
from apps.core.date_parziali import DataParziale, PrecisioneData
from apps.core.models import FonteDato
from apps.organizzazione.models import Branca

from .models import (
    APERTI,
    ORDINE_FASI,
    CartaClan,
    Conclusione,
    ConsegnaDistintivo,
    Fase,
    FirmaCarta,
    Impegno,
    Obiettivo,
    Passaggio,
    PassaggioPersona,
    PercorsoCompetenza,
    PeriodoBranca,
    PostoAzione,
    Promessa,
    PuntoStrada,
    Revisione,
    SedeVerifica,
    Stagione,
    Stato,
    StatoCompetenza,
    StatoPassaggio,
    StatoStagione,
    Tappa,
    TipoCompetenza,
    TipoConclusione,
)

APERTI_COMPETENZA = (
    StatoCompetenza.PROPOSTO,
    StatoCompetenza.IN_CORSO,
    StatoCompetenza.DA_VERIFICARE,
)


def oggi() -> date:
    return timezone.localdate()


def data_parziale(valore: date | None, precisione: str) -> DataParziale:
    """Checked partial date (DEC-70); a future date is refused."""
    try:
        parziale = DataParziale(valore, PrecisioneData(precisione))
    except ValueError as errore:
        raise ValidationError(str(errore)) from errore
    if parziale.valore and parziale.valore > oggi():
        raise ValidationError("La data non può essere nel futuro.")
    return parziale


def periodo_attivo(persona: Persona) -> PeriodoBranca | None:
    return PeriodoBranca.objects.filter(persona=persona, data_fine__isnull=True).first()


# --- Sentiero, tappe, Promessa, badges ----------------------------------------------------


def branca_attuale(persona: Persona) -> str | None:
    """The branch of the unit the ragazzo belongs to today (reparto E/G, noviziato and
    clan R/S, branco and cerchio L/C)."""
    from apps.anagrafica.models import Appartenenza, RuoloAppartenenza

    appartenenza = (
        Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO)
        .select_related("unita")
        .first()
    )
    return appartenenza.unita.branca if appartenenza else None


@transaction.atomic
def apri_sentiero(persona: Persona, quando: DataParziale, utente) -> PeriodoBranca:
    """The staff registers the entry in the sentiero (DEC-171): the branch period and the
    Scoperta start together. A later entrant is placed after the Promessa (`colloca`)."""
    if periodo_attivo(persona):
        raise ValidationError("Il percorso in questa branca è già aperto.")
    if quando.valore is None:
        raise ValidationError("Indica almeno l'anno dell'ingresso.")
    branca = branca_attuale(persona)
    if branca is None:
        raise ValidationError("Il percorso si apre per chi è in un'unità come ragazzo/a.")
    if branca == Branca.RS:
        # Back in clan after an interruption or a transfer: a new period, the old one
        # stays in the history; never after the Partenza (DEC-189).
        if Conclusione.objects.filter(
            periodo__persona=persona, tipo=TipoConclusione.PARTENZA
        ).exists():
            raise ValidationError("Dopo la Partenza il percorso R/S non si riapre.")
        _non_prima_della_conclusione(persona, quando)
    return _apri_periodo(persona, branca, quando, utente)


def _non_prima_della_conclusione(persona: Persona, quando: DataParziale) -> None:
    ultima = Conclusione.objects.filter(periodo__persona=persona).order_by("-data").first()
    if ultima is not None:
        _non_prima(quando, ultima.data, "la conclusione del percorso precedente")


def _apri_periodo(persona: Persona, branca: str, quando: DataParziale, utente) -> PeriodoBranca:
    """A branch period with its Scoperta (tappa E/G, passi R/S)."""
    periodo = PeriodoBranca.objects.create(
        persona=persona,
        branca=branca,
        data_inizio=quando.valore,
        precisione_inizio=quando.precisione,
        registrato_da=utente,
    )
    Tappa.objects.create(
        periodo=periodo,
        fase=Fase.SCOPERTA,
        data_inizio=quando.valore,
        precisione_inizio=quando.precisione,
        registrata_da=utente,
    )
    return periodo


def _non_prima(quando: DataParziale, dopo: date, cosa: str) -> None:
    esatta = quando.valore is not None and quando.precisione == PrecisioneData.GIORNO
    if esatta and quando.valore < dopo:
        raise ValidationError(f"La data non può precedere {cosa}.")


def registra_promessa(periodo: PeriodoBranca, quando: DataParziale, utente) -> Promessa:
    esistente = Promessa.objects.filter(periodo=periodo).first()
    if esistente is not None:
        if (esistente.data, esistente.precisione) == (quando.valore, quando.precisione):
            return esistente  # the same command twice
        raise ValidationError("La Promessa è già registrata: correggi la data se è sbagliata.")
    if quando.valore is None:
        raise ValidationError("Indica almeno l'anno della Promessa.")
    _non_prima(quando, periodo.data_inizio, "l'ingresso nel sentiero")
    return Promessa.objects.create(
        periodo=periodo, data=quando.valore, precisione=quando.precisione, registrata_da=utente
    )


def _conquista_nel_momento(tappa: Tappa) -> bool:
    """A preda or a volo conquered during this momento (DEC-183, V05)."""
    conquiste = Impegno.objects.filter(periodo=tappa.periodo, stato=Stato.CONCLUSO)
    if tappa.precisione_inizio == PrecisioneData.GIORNO:
        conquiste = conquiste.filter(verificato_il__gte=tappa.data_inizio)
    return conquiste.exists()


@transaction.atomic
def riconosci_tappa(tappa: Tappa, quando: DataParziale, utente, *, storico: bool = False) -> Tappa:
    """The Consiglio della Legge recognises the tappa: the next one starts the same day;
    after Responsabilità the sentiero goes on until the passaggio (V16). L/C: the staff
    recognises the momento after at least one preda or volo conquered in it (DEC-183);
    `storico` records the history of who was already there without it (V05). Not for
    R/S: the passi move with the Carta di clan and the confronto on the Partenza. In an
    L/C unit of four years the last year goes on in Responsabilità (spec §13)."""
    branca = tappa.periodo.branca
    if branca == Branca.RS:
        raise ValidationError("I passi R/S non si riconoscono nel Consiglio della Legge.")
    if tappa.completata_il is not None:
        if (tappa.completata_il, tappa.precisione_completata) == (
            quando.valore,
            quando.precisione,
        ):
            return tappa.periodo.tappa_attuale() or tappa  # the same command twice
        raise ValidationError("La conclusione di questa tappa è già riconosciuta.")
    if tappa.data_fine is not None or tappa.periodo.data_fine is not None:
        raise ValidationError("Questa tappa non è più in corso.")
    if quando.valore is None:
        raise ValidationError("Indica almeno l'anno.")
    _non_prima(quando, tappa.data_inizio, "l'inizio della tappa")
    if branca == Branca.LC and not storico and not _conquista_nel_momento(tappa):
        raise ValidationError(
            "Il momento si riconosce dopo la conquista di almeno una preda o un volo."
        )
    tappa.completata_il = quando.valore
    tappa.precisione_completata = quando.precisione
    tappa.sede_completamento = SedeVerifica.CONSIGLIO_LEGGE if branca == Branca.EG else ""
    tappa.completata_da = utente
    indice = ORDINE_FASI.index(Fase(tappa.fase))
    if indice == len(ORDINE_FASI) - 1:
        tappa.save()
        return tappa
    tappa.data_fine = quando.valore
    tappa.save()
    return Tappa.objects.create(
        periodo=tappa.periodo,
        fase=ORDINE_FASI[indice + 1],
        data_inizio=quando.valore,
        precisione_inizio=quando.precisione,
        registrata_da=utente,
    )


@transaction.atomic
def colloca(tappa: Tappa, fase: str, quando: DataParziale, motivazione: str, utente) -> Tappa:
    """A later entrant, after the Scoperta and the Promessa, is placed in the tappa
    suited to them, without inventing the ones in between (spec §17.6; E/G art. 41)."""
    if tappa.fase != Fase.SCOPERTA or tappa.data_fine is not None:
        raise ValidationError("Il collocamento si fa dalla Scoperta in corso.")
    if tappa.periodo.branca == Branca.RS:
        raise ValidationError("In R/S i passi seguono la firma della Carta di clan.")
    if fase not in (Fase.COMPETENZA, Fase.RESPONSABILITA):
        raise ValidationError("Scegli la tappa in cui collocarlo.")
    if not Promessa.objects.filter(periodo=tappa.periodo).exists():
        raise ValidationError("Prima registra la Promessa.")
    if not motivazione.strip():
        raise ValidationError("Scrivi la motivazione del collocamento.")
    if quando.valore is None:
        raise ValidationError("Indica almeno l'anno.")
    _non_prima(quando, tappa.data_inizio, "l'inizio della Scoperta")
    tappa.data_fine = quando.valore
    tappa.save()
    return Tappa.objects.create(
        periodo=tappa.periodo,
        fase=fase,
        data_inizio=quando.valore,
        precisione_inizio=quando.precisione,
        collocamento=True,
        motivazione=motivazione.strip()[:300],
        registrata_da=utente,
    )


def consegna_distintivo(tappa: Tappa, quando: DataParziale, utente) -> ConsegnaDistintivo:
    """The badge, with its own date: E/G at the start of the tappa (V06); L/C right
    after the momento is recognised, never before (L/C art. 38, V05)."""
    if tappa.periodo.branca == Branca.LC and tappa.completata_il is None:
        raise ValidationError("In L/C il distintivo si consegna dopo il riconoscimento.")
    if tappa.periodo.branca == Branca.RS:
        raise ValidationError("In R/S i passi non hanno distintivo.")
    esistente = ConsegnaDistintivo.objects.filter(tappa=tappa).first()
    if esistente is not None:
        if (esistente.data, esistente.precisione) == (quando.valore, quando.precisione):
            return esistente
        raise ValidationError("Il distintivo di questa tappa è già consegnato.")
    if quando.valore is None:
        raise ValidationError("Indica almeno l'anno della consegna.")
    return ConsegnaDistintivo.objects.create(
        tappa=tappa, data=quando.valore, precisione=quando.precisione, registrata_da=utente
    )


def rettifica_data(oggetto, campo: str, quando: DataParziale, motivo: str) -> None:
    """A recording mistake (spec §18.4): a traced correction with its reason, never a
    revocation (V20). The audit log keeps the old value."""
    if not motivo.strip():
        raise ValidationError("Scrivi perché correggi la data.")
    if quando.valore is None:
        raise ValidationError("Indica almeno l'anno.")
    precisione = {"data": "precisione", "data_inizio": "precisione_inizio"}.get(
        campo, "precisione_completata"
    )
    setattr(oggetto, campo, quando.valore)
    setattr(oggetto, precisione, quando.precisione)
    oggetto.nota_rettifica = motivo.strip()[:300]
    oggetto.save()


# --- Impegni and mete (DEC-59…DEC-61) -----------------------------------------------------


def nuovo(
    modello,
    periodo: PeriodoBranca,
    utente,
    *,
    testo: str,
    dal_ragazzo: bool,
    termine: date | None = None,
    **campi,
):
    """A draft; the ragazzo's stays a draft until the staff agrees it (DEC-61)."""
    if periodo.data_fine is not None:
        raise ValidationError("Il percorso in questa branca è chiuso.")
    if periodo.branca == Branca.LC:
        if modello is not Impegno:
            raise ValidationError("In L/C si concordano prede e voli, non mete.")
        stagione = campi.get("stagione")
        if stagione is not None:
            _stagione_dell_unita(stagione, periodo.persona)
    if not testo.strip():
        raise ValidationError("Scrivi il testo.")
    oggetto = modello(
        periodo=periodo,
        testo=testo.strip(),
        termine=termine,
        creato_da=utente,
        proposto_dal_ragazzo=dal_ragazzo,
        **campi,
    )
    oggetto.full_clean()
    oggetto.save()
    return oggetto


def riformula(oggetto, utente, *, testo: str, termine: date | None, criterio: str | None = None):
    """A new wording keeps the old one (DEC-59). The last write wins on texts (DEC-96)."""
    if not oggetto.aperto:
        raise ValidationError("Un percorso chiuso non si riformula: aprine uno nuovo.")
    if not testo.strip():
        raise ValidationError("Scrivi il testo.")
    vecchio_criterio = getattr(oggetto, "criterio_verifica", "")
    if (oggetto.testo, oggetto.termine, vecchio_criterio) == (
        testo.strip(),
        termine,
        (criterio or "").strip() if criterio is not None else vecchio_criterio,
    ):
        return
    Revisione.objects.create(
        **{"impegno" if isinstance(oggetto, Impegno) else "meta": oggetto},
        testo=oggetto.testo,
        criterio_verifica=vecchio_criterio,
        termine=oggetto.termine,
        sostituita_da=utente,
    )
    oggetto.testo = testo.strip()
    oggetto.termine = termine
    if criterio is not None and isinstance(oggetto, Impegno):
        oggetto.criterio_verifica = criterio.strip()
    oggetto.save()


# Allowed steps (spec §17.2, DEC-59): origin states for each command.
DA = {
    "concorda": (Stato.BOZZA,),
    "avvia": (Stato.CONCORDATO,),
    "proponi_verifica": (Stato.IN_CORSO,),
    "prosegui": (Stato.DA_VERIFICARE,),
    "convalida": (Stato.DA_VERIFICARE,),
    "interrompi": APERTI,
}
A = {
    "concorda": Stato.CONCORDATO,
    "avvia": Stato.IN_CORSO,
    "proponi_verifica": Stato.DA_VERIFICARE,
    "prosegui": Stato.IN_CORSO,
    "convalida": Stato.CONCLUSO,
    "interrompi": Stato.INTERROTTO,
}


def esegui(
    oggetto,
    azione: str,
    utente,
    *,
    il: date | None = None,
    sede: str = "",
    sede_descrizione: str = "",
    motivo: str = "",
):
    """One step of an impegno or a meta. Already in the arrival state = done (a replay
    from the offline queue, DEC-96)."""
    if azione not in DA:
        raise ValidationError("Operazione sconosciuta.")
    if oggetto.stato == A[azione] and azione != "prosegui":
        return oggetto
    if oggetto.stato not in DA[azione]:
        raise ValidationError(f"Non si può: è «{oggetto.get_stato_display().lower()}».")
    il = il or oggi()
    if il > oggi():
        raise ValidationError("La data non può essere nel futuro.")
    if azione == "concorda":
        if isinstance(oggetto, Impegno) and oggetto.termine is None:
            if oggetto.periodo.branca == Branca.LC:
                # L/C: the stagione is the time reference (spec §16.4).
                if oggetto.stagione_id is None:
                    raise ValidationError("Indica la stagione o entro quando.")
            else:
                # E/G: an agreed impegno is limited in time (art. 32; spec §16.4).
                raise ValidationError("Indica entro quando: un impegno è limitato nel tempo.")
        oggetto.concordato_il = il
    elif azione == "avvia":
        oggetto.avviato_il = il
    elif azione == "proponi_verifica":
        oggetto.verifica_proposta_da = utente
        oggetto.verifica_proposta_il = timezone.now()
    elif azione == "convalida":
        if sede not in SedeVerifica.values:
            raise ValidationError("Indica dove si è fatta la verifica.")
        if sede == SedeVerifica.ALTRO and not sede_descrizione.strip():
            raise ValidationError("Scrivi dove si è fatta la verifica.")
        oggetto.verificato_il = il
        oggetto.sede = sede
        oggetto.sede_descrizione = sede_descrizione.strip() if sede == SedeVerifica.ALTRO else ""
        oggetto.verificato_da = utente
    elif azione == "interrompi":
        if not motivo.strip():
            raise ValidationError("Scrivi perché si interrompe.")
        oggetto.interrotto_il = il
        oggetto.motivo_interruzione = motivo.strip()[:300]
    oggetto.stato = A[azione]
    oggetto.save()
    return oggetto


def collega_mete(impegno: Impegno, mete: list[Obiettivo]) -> None:
    if any(m.periodo_id != impegno.periodo_id for m in mete):
        raise ValidationError("Le mete devono essere dello stesso sentiero.")
    impegno.mete.set(mete)


# --- Specialità, brevetti, specialità di squadriglia (DEC-62…DEC-64) -----------------------


def nuova_competenza(
    tipo: str,
    codice: str,
    utente,
    *,
    periodo: PeriodoBranca | None = None,
    squadriglia=None,
    carta: str = "",
    maestro: str = "",
    storico: DataParziale | None = None,
    da_confermare: bool = False,
) -> PercorsoCompetenza:
    """A path is started from a current catalog item. `storico`: a specialità or a
    brevetto already conquered in the past, recorded directly with the precision known
    (spec §18.4: importing does not walk through every state). `da_confermare`: inserted
    by the E/G or their CSQ, a specialità or a brevetto E/G only (DEC-524)."""
    from .catalogo import voce

    trovata = voce(tipo, codice)
    if trovata is None:
        raise ValidationError("Voce del catalogo sconosciuta.")
    if trovata.ritirata and storico is None:
        raise ValidationError("Questa voce è stata ritirata dal catalogo.")
    if (tipo == TipoCompetenza.SPECIALITA_SQ) != (squadriglia is not None):
        raise ValidationError("Le specialità di squadriglia sono della squadriglia.")
    if periodo is not None:
        branca = Branca.LC if tipo == TipoCompetenza.SPECIALITA_LC else Branca.EG
        if periodo.data_fine is not None or periodo.branca != branca:
            raise ValidationError(
                "Serve una pista o un sentiero L/C aperto."
                if branca == Branca.LC
                else "Serve un sentiero E/G aperto."
            )
        doppio = PercorsoCompetenza.objects.filter(
            periodo=periodo, codice=codice, stato__in=APERTI_COMPETENZA
        )
        if doppio.exists() and storico is None:
            raise ValidationError("C'è già un percorso aperto per questa voce.")
    percorso = PercorsoCompetenza(
        tipo=tipo,
        codice=trovata.codice,
        nome=trovata.nome,
        versione_catalogo=trovata.versione,
        periodo=periodo,
        squadriglia=squadriglia,
        carta=carta.strip(),
        maestro=maestro.strip(),
        creato_da=utente,
        da_confermare=da_confermare,
    )
    if da_confermare and tipo not in (TipoCompetenza.SPECIALITA, TipoCompetenza.BREVETTO):
        raise ValidationError("Si possono proporre solo specialità e brevetti E/G.")
    if storico is not None:
        if storico.valore is None:
            raise ValidationError("Indica almeno l'anno della conquista.")
        percorso.stato = StatoCompetenza.RICONOSCIUTO
        percorso.storico = True
        percorso.riconosciuto_il = storico.valore
        percorso.precisione_riconosciuto = storico.precisione
        percorso.riconosciuto_da = utente
    percorso.full_clean()
    percorso.save()
    return percorso


DA_COMPETENZA = {
    "avvia": (StatoCompetenza.PROPOSTO,),
    "proponi_verifica": (StatoCompetenza.IN_CORSO,),
    "prosegui": (StatoCompetenza.DA_VERIFICARE,),
    "riconosci": (StatoCompetenza.DA_VERIFICARE,),
    "interrompi": (
        StatoCompetenza.PROPOSTO,
        StatoCompetenza.IN_CORSO,
        StatoCompetenza.DA_VERIFICARE,
    ),
}
A_COMPETENZA = {
    "avvia": StatoCompetenza.IN_CORSO,
    "proponi_verifica": StatoCompetenza.DA_VERIFICARE,
    "prosegui": StatoCompetenza.IN_CORSO,
    "riconosci": StatoCompetenza.RICONOSCIUTO,
    "interrompi": StatoCompetenza.INTERROTTO,
}


def passo_competenza(
    percorso: PercorsoCompetenza,
    azione: str,
    utente,
    *,
    il: date | None = None,
    motivo: str = "",
) -> PercorsoCompetenza:
    """Spec §17.4. A personal specialità or brevetto E/G is recognised in the Consiglio
    della Legge (art. 36, art. 38; DEC-172); a specialità L/C after the tests agreed
    with the capi (L/C art. 41); never by itself. A step already applied is done."""
    if azione not in DA_COMPETENZA:
        raise ValidationError("Operazione sconosciuta.")
    _confermata(percorso)
    if percorso.stato == A_COMPETENZA[azione] and azione != "prosegui":
        return percorso
    if percorso.stato not in DA_COMPETENZA[azione]:
        raise ValidationError(f"Non si può: è «{percorso.get_stato_display().lower()}».")
    il = il or oggi()
    if il > oggi():
        raise ValidationError("La data non può essere nel futuro.")
    if azione == "avvia":
        percorso.avviato_il = il
    elif azione == "proponi_verifica":
        percorso.verifica_proposta_da = utente
        percorso.verifica_proposta_il = timezone.now()
    elif azione == "riconosci":
        percorso.riconosciuto_il = il
        percorso.precisione_riconosciuto = PrecisioneData.GIORNO
        percorso.riconosciuto_da = utente
        if percorso.periodo_id and percorso.tipo != TipoCompetenza.SPECIALITA_LC:
            percorso.sede = SedeVerifica.CONSIGLIO_LEGGE
    elif azione == "interrompi":
        if not motivo.strip():
            raise ValidationError("Scrivi perché si interrompe.")
        percorso.interrotto_il = il
        percorso.motivo_interruzione = motivo.strip()[:300]
    percorso.stato = A_COMPETENZA[azione]
    percorso.save()
    return percorso


def _confermata(percorso: PercorsoCompetenza) -> None:
    if percorso.da_confermare:
        raise ValidationError("Prima la deve confermare lo staff del reparto.")


def conferma_competenza(percorso: PercorsoCompetenza) -> PercorsoCompetenza:
    """The reparto staff confirms what the E/G or their CSQ inserted (DEC-524): from now
    on it counts like the ones the staff records. Already confirmed: done."""
    if percorso.da_confermare:
        percorso.da_confermare = False
        percorso.save()
    return percorso


def scarta_competenza(percorso: PercorsoCompetenza) -> None:
    """Discarded by the staff, or withdrawn by who proposed it, before the confirmation
    (DEC-524); the audit log keeps it."""
    _non_confermata(percorso)
    percorso.delete()


def _non_confermata(percorso: PercorsoCompetenza) -> None:
    if not percorso.da_confermare:
        raise ValidationError("È già confermata: lo staff la può interrompere.")


def consegna_distintivo_competenza(percorso: PercorsoCompetenza, quando: DataParziale) -> None:
    """The badge of a conquered specialità or brevetto, with its own date."""
    _confermata(percorso)
    if percorso.stato != StatoCompetenza.RICONOSCIUTO:
        raise ValidationError("Il distintivo si consegna dopo la conquista.")
    if quando.valore is None:
        raise ValidationError("Indica almeno l'anno della consegna.")
    percorso.distintivo_il = quando.valore
    percorso.precisione_distintivo = quando.precisione
    percorso.save()


def collega_competenze(percorso: PercorsoCompetenza, altri: list[PercorsoCompetenza]) -> None:
    """Brevetto: the person's own specialità; patrol: the members' specialità and
    brevetti born from its path (DEC-64)."""
    _confermata(percorso)
    if any(a.da_confermare for a in altri):
        raise ValidationError("Si collegano solo specialità e brevetti confermati dallo staff.")
    if percorso.tipo == TipoCompetenza.BREVETTO:
        if any(
            a.periodo_id != percorso.periodo_id or a.tipo != TipoCompetenza.SPECIALITA
            for a in altri
        ):
            raise ValidationError("A un brevetto si collegano specialità della stessa persona.")
    elif percorso.tipo == TipoCompetenza.SPECIALITA_SQ:
        if any(a.periodo_id is None for a in altri):
            raise ValidationError("Si collegano specialità e brevetti dei singoli.")
    else:
        raise ValidationError("Si collegano solo a brevetti e specialità di squadriglia.")
    percorso.collegati.set(altri)


# --- Imprese and posti d'azione (DEC-65) ----------------------------------------------------


def verifica_posto(
    posto: PostoAzione, utente, *, il: date, sede: str, sede_descrizione: str
) -> None:
    """Consiglio di squadriglia, Consiglio della Legge or Alta Squadriglia (E/G artt.
    42–43)."""
    if sede not in SedeVerifica.values:
        raise ValidationError("Indica dove si è fatta la verifica.")
    if sede == SedeVerifica.ALTRO and not sede_descrizione.strip():
        raise ValidationError("Scrivi dove si è fatta la verifica.")
    if il > oggi():
        raise ValidationError("La data non può essere nel futuro.")
    posto.verificato_il = il
    posto.sede = sede
    posto.sede_descrizione = sede_descrizione.strip() if sede == SedeVerifica.ALTRO else ""
    posto.verificato_da = utente
    posto.save()


# --- Passaggi tra branche (DEC-69, DEC-174…DEC-177) -----------------------------------------

# The branch that follows each one (Interbranca art. 31).
SUCCESSIVA = {Branca.LC: Branca.EG, Branca.EG: Branca.RS}


def ragazzi_di(unita, giorno: date | None = None):
    from apps.anagrafica.models import Appartenenza, RuoloAppartenenza

    return Persona.objects.filter(
        pk__in=Appartenenza.objects.attive(giorno)
        .filter(unita=unita, ruolo=RuoloAppartenenza.RAGAZZO)
        .values("persona_id")
    )


@transaction.atomic
def prepara_passaggio(
    passaggio: Passaggio, persone: list[tuple[Persona, str]], utente
) -> Passaggio:
    """Prepared for a unit: who, where, when, the summary for the new capi. Changed
    freely until executed."""
    if passaggio.stato != StatoPassaggio.PREPARATO:
        raise ValidationError("Il passaggio non si cambia più.")
    origine, destinazione = passaggio.unita_origine, passaggio.unita_destinazione
    if SUCCESSIVA.get(origine.branca) != destinazione.branca:
        raise ValidationError(
            "Il passaggio va alla branca successiva: dai lupetti e coccinelle al reparto, "
            "dal reparto al noviziato o al clan."
        )
    if not destinazione.attiva:
        raise ValidationError("L'unità di arrivo è chiusa.")
    if not persone:
        raise ValidationError("Scegli chi passa.")
    del_reparto = set(ragazzi_di(origine).values_list("pk", flat=True))
    if any(p.pk not in del_reparto for p, _ in persone):
        raise ValidationError(f"Passa solo chi è oggi in {origine}.")
    decisione, cerimonia = passaggio.data_decisione, passaggio.data_cerimonia
    if decisione and cerimonia and cerimonia < decisione:
        raise ValidationError("La cerimonia non può precedere la decisione della Co.Ca.")
    if passaggio.pk is None:
        passaggio.preparato_da = utente
    passaggio.save()
    PassaggioPersona.objects.filter(passaggio=passaggio).exclude(
        persona__in=[p for p, _ in persone]
    ).delete()
    for persona, sintesi in persone:
        PassaggioPersona.objects.update_or_create(
            passaggio=passaggio, persona=persona, defaults={"sintesi": sintesi.strip()}
        )
    return passaggio


@transaction.atomic
def esegui_passaggio(passaggio: Passaggio, utente) -> Passaggio:
    """All or nothing (spec §19.3: never an origin closed without a destination): for
    each ragazzo the period and its open phase end, the new period opens with its
    Scoperta (DEC-176), the unit changes as assigned in the app (DEC-175; BuonaStrada
    will confirm, DEC-130); leaving a reparto ends patrol and patrol roles. Executed
    twice = done."""
    from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
    from apps.core.models import FonteDato
    from apps.organizzazione.servizi import esci_dal_reparto

    passaggio = Passaggio.objects.select_for_update().get(pk=passaggio.pk)
    if passaggio.stato == StatoPassaggio.ESEGUITO:
        return passaggio
    if passaggio.stato != StatoPassaggio.PREPARATO:
        raise ValidationError("Il passaggio è annullato.")
    if passaggio.data > oggi():
        raise ValidationError(f"Si esegue dal {passaggio.data:%d/%m/%Y}.")
    giorno = passaggio.data
    branca = passaggio.unita_destinazione.branca
    for riga in passaggio.persone.select_related("persona"):
        persona = riga.persona
        chiusure: dict = {}
        vecchio = periodo_attivo(persona)
        if vecchio is not None:
            if vecchio.data_inizio > giorno:
                raise ValidationError(f"Il percorso di {persona} inizia dopo il passaggio.")
            aperta = vecchio.tappa_attuale()
            if aperta is not None:
                chiusure["tappa"] = aperta.pk
                aperta.data_fine = giorno
                aperta.save()
            vecchio.data_fine = giorno
            vecchio.motivo_fine = f"Passaggio in {passaggio.unita_destinazione}"
            vecchio.save()
        riga.periodo_origine = vecchio
        riga.periodo_destinazione = _apri_periodo(
            persona, branca, DataParziale.giorno(giorno), utente
        )
        chiusure.update(_squadriglia_di(persona, passaggio.unita_origine, giorno))
        chiusure["appartenenze"] = []
        for appartenenza in Appartenenza.objects.attive(giorno).filter(
            persona=persona, unita=passaggio.unita_origine, ruolo=RuoloAppartenenza.RAGAZZO
        ):
            chiusure["appartenenze"].append(appartenenza.pk)
            appartenenza.data_fine = giorno
            appartenenza.save(update_fields=["data_fine", "aggiornato_il"])
            esci_dal_reparto(persona, passaggio.unita_origine, giorno)
        chiusure["appartenenza_nuova"] = Appartenenza.objects.create(
            persona=persona,
            unita=passaggio.unita_destinazione,
            ruolo=RuoloAppartenenza.RAGAZZO,
            data_inizio=giorno,
            fonte=FonteDato.APP,
        ).pk
        riga.chiusure = chiusure
        riga.save()
    passaggio.stato = StatoPassaggio.ESEGUITO
    passaggio.eseguito_da = utente
    passaggio.eseguito_il = timezone.now()
    passaggio.save()
    return passaggio


def annulla_passaggio(passaggio: Passaggio, motivo: str) -> None:
    """Before execution only: nothing changes in periods or units (spec §17.9)."""
    if passaggio.stato == StatoPassaggio.ANNULLATO:
        return
    if passaggio.stato != StatoPassaggio.PREPARATO:
        raise ValidationError("Un passaggio eseguito non si annulla.")
    if not motivo.strip():
        raise ValidationError("Scrivi perché si annulla.")
    passaggio.stato = StatoPassaggio.ANNULLATO
    passaggio.annullato_il = timezone.now()
    passaggio.motivo_annullamento = motivo.strip()[:300]
    passaggio.save()


# --- Correcting an executed passage (spec §17.9, §18.4; DEC-178) ------------------------------


def _imposta(righe, **campi) -> None:
    """Save one by one, so the audit log traces every correction (spec §18.4)."""
    for riga in righe:
        for campo, valore in campi.items():
            setattr(riga, campo, valore)
        riga.save()


def _squadriglia_di(persona: Persona, unita, giorno: date) -> dict:
    """What leaving the reparto will close (organizzazione.servizi.esci_dal_reparto)."""
    from apps.anagrafica.models import AppartenenzaSquadriglia, DerogaSquadriglia
    from apps.organizzazione.models import RUOLI_DI_SQUADRIGLIA, Incarico, RuoloIncarico

    return {
        "squadriglie": list(
            AppartenenzaSquadriglia.objects.attive(giorno)
            .filter(persona=persona, squadriglia__unita=unita)
            .values_list("pk", flat=True)
        ),
        "incarichi": list(
            Incarico.objects.attivi(giorno)
            .filter(
                Q(ruolo__in=RUOLI_DI_SQUADRIGLIA, squadriglia__unita=unita)
                | Q(ruolo=RuoloIncarico.CONSIGLIO_ANZIANI, unita=unita),
                persona=persona,
            )
            .values_list("pk", flat=True)
        ),
        "deroghe": list(
            DerogaSquadriglia.objects.filter(
                persona=persona, reparto=unita, revocata_il__isnull=True
            ).values_list("pk", flat=True)
        ),
    }


def registrato_nel_periodo(periodo: PeriodoBranca) -> list[str]:
    """What the new staff has already recorded in the period opened by a passage: its
    first phase alone is the passage's own. Every kind of record counts, also those of
    later blocks, so nothing is lost without someone seeing it."""
    trovati = []
    for relazione in periodo._meta.related_objects:
        if relazione.related_model is PassaggioPersona:
            continue
        accessor = relazione.get_accessor_name()
        if relazione.one_to_one:
            if getattr(periodo, accessor, None) is not None and hasattr(periodo, accessor):
                trovati.append(str(relazione.related_model._meta.verbose_name))
            continue
        righe = getattr(periodo, accessor).all()
        if relazione.related_model is Tappa:
            iniziale = righe.order_by("data_inizio", "creato_il").first()
            altre = righe.exclude(pk=iniziale.pk) if iniziale else righe
            if altre.exists() or (
                iniziale is not None and (iniziale.completata_il or hasattr(iniziale, "distintivo"))
            ):
                trovati.append("tappe o passi successivi")
            continue
        if righe.exists():
            trovati.append(str(relazione.related_model._meta.verbose_name_plural))
    return trovati


def _controlla_rettificabile(passaggio: Passaggio, righe: list[PassaggioPersona]) -> None:
    from apps.importazione.models import ImportazioneBuonaStrada

    if passaggio.stato != StatoPassaggio.ESEGUITO:
        raise ValidationError("Si rettifica solo un passaggio eseguito.")
    if (
        passaggio.eseguito_il
        and ImportazioneBuonaStrada.objects.filter(applicata_il__gt=passaggio.eseguito_il).exists()
    ):
        raise ValidationError(
            "Dopo il passaggio è stata applicata un'importazione da BuonaStrada: le unità "
            "potrebbero essere già confermate lì. Correggi prima in BuonaStrada."
        )
    for riga in righe:
        if riga.rettificata_il:
            raise ValidationError(f"Per {riga.persona} il passaggio è già annullato.")
        if riga.periodo_destinazione_id:
            dati = registrato_nel_periodo(riga.periodo_destinazione)
            if dati:
                raise ValidationError(
                    f"Nel nuovo percorso di {riga.persona} è già registrato: "
                    f"{', '.join(dati)}. Va tolto prima da chi lo ha scritto."
                )


@transaction.atomic
def annulla_esecuzione(
    passaggio: Passaggio, motivo: str, utente, persone: list[Persona] | None = None
) -> Passaggio:
    """Undo an executed passage, for some ragazzi or all of them: the old period and its
    phase reopen, the new one goes, the ragazzo is back in the old unit, patrol and
    patrol roles closed by the passage reopen. Traced with the reason; the audit log
    keeps every record that went."""
    from apps.anagrafica.models import (
        Appartenenza,
        AppartenenzaSquadriglia,
        DerogaSquadriglia,
    )
    from apps.organizzazione.models import Incarico

    if not motivo.strip():
        raise ValidationError("Scrivi perché si annulla.")
    passaggio = Passaggio.objects.select_for_update().get(pk=passaggio.pk)
    righe = list(passaggio.persone.select_related("persona", "periodo_destinazione"))
    if persone is not None:
        scelte = {p.pk for p in persone}
        righe = [r for r in righe if r.persona_id in scelte]
        if not righe:
            raise ValidationError("Scegli per chi annullare.")
    _controlla_rettificabile(passaggio, righe)
    giorno = passaggio.data
    for riga in righe:
        c = riga.chiusure or {}
        if riga.periodo_destinazione_id:
            riga.periodo_destinazione.delete()
        if riga.periodo_origine_id:
            vecchio = riga.periodo_origine
            vecchio.data_fine = None
            vecchio.motivo_fine = ""
            vecchio.save()
            _imposta(Tappa.objects.filter(pk=c.get("tappa"), periodo=vecchio), data_fine=None)
        nuova = Appartenenza.objects.filter(pk=c.get("appartenenza_nuova")).first()
        if nuova is None:  # executed before the passage kept track of it
            nuova = Appartenenza.objects.filter(
                persona=riga.persona,
                unita=passaggio.unita_destinazione,
                data_inizio=giorno,
                fonte=FonteDato.APP,
            ).first()
        if nuova is not None:
            nuova.delete()
        vecchie = c.get("appartenenze") or list(
            Appartenenza.objects.filter(
                persona=riga.persona, unita=passaggio.unita_origine, data_fine=giorno
            ).values_list("pk", flat=True)
        )
        _imposta(Appartenenza.objects.filter(pk__in=vecchie), data_fine=None)
        _imposta(
            AppartenenzaSquadriglia.objects.filter(pk__in=c.get("squadriglie", [])), data_fine=None
        )
        _imposta(Incarico.objects.filter(pk__in=c.get("incarichi", [])), data_fine=None)
        _imposta(DerogaSquadriglia.objects.filter(pk__in=c.get("deroghe", [])), revocata_il=None)
        riga.periodo_destinazione = None
        riga.rettificata_il = timezone.now()
        riga.rettificata_da = utente
        riga.motivo_rettifica = motivo.strip()[:300]
        riga.save()
    if not passaggio.persone.filter(rettificata_il__isnull=True).exists():
        passaggio.stato = StatoPassaggio.RETTIFICATO
        passaggio.save()
    return passaggio


@transaction.atomic
def correggi_data(passaggio: Passaggio, nuova: date, motivo: str) -> Passaggio:
    """Right ragazzi, wrong day: the end of the old periods, the start of the new ones
    and the unit and patrol changes move together to the right day."""
    from apps.anagrafica.models import (
        Appartenenza,
        AppartenenzaSquadriglia,
        DerogaSquadriglia,
    )
    from apps.organizzazione.models import Incarico

    if not motivo.strip():
        raise ValidationError("Scrivi perché correggi la data.")
    if nuova > oggi():
        raise ValidationError("La data non può essere nel futuro.")
    passaggio = Passaggio.objects.select_for_update().get(pk=passaggio.pk)
    righe = list(passaggio.persone.select_related("persona", "periodo_destinazione"))
    _controlla_rettificabile(passaggio, [r for r in righe if not r.rettificata_il])
    vecchia = passaggio.data
    if nuova == vecchia:
        return passaggio
    for riga in righe:
        if riga.rettificata_il:
            continue
        c = riga.chiusure or {}
        if riga.periodo_origine_id:
            if riga.periodo_origine.data_inizio > nuova:
                raise ValidationError(f"Il percorso di {riga.persona} inizia dopo quella data.")
            _imposta(Tappa.objects.filter(pk=c.get("tappa")), data_fine=nuova)
            _imposta(PeriodoBranca.objects.filter(pk=riga.periodo_origine_id), data_fine=nuova)
        if riga.periodo_destinazione_id:
            _imposta(
                PeriodoBranca.objects.filter(pk=riga.periodo_destinazione_id), data_inizio=nuova
            )
            _imposta(
                Tappa.objects.filter(periodo_id=riga.periodo_destinazione_id), data_inizio=nuova
            )
        _imposta(Appartenenza.objects.filter(pk__in=c.get("appartenenze", [])), data_fine=nuova)
        _imposta(Appartenenza.objects.filter(pk=c.get("appartenenza_nuova")), data_inizio=nuova)
        _imposta(
            AppartenenzaSquadriglia.objects.filter(pk__in=c.get("squadriglie", [])), data_fine=nuova
        )
        _imposta(Incarico.objects.filter(pk__in=c.get("incarichi", [])), data_fine=nuova)
        _imposta(DerogaSquadriglia.objects.filter(pk__in=c.get("deroghe", [])), revocata_il=nuova)
    passaggio.data = nuova
    passaggio.nota_rettifica = motivo.strip()[:300]
    passaggio.save()
    return passaggio


# --- R/S: passi, Carta di clan, Punto della Strada, conclusione (DEC-67, DEC-179…DEC-181) ---


def _strada(periodo: PeriodoBranca) -> None:
    if periodo.branca != Branca.RS:
        raise ValidationError("Vale per il percorso R/S.")
    if periodo.data_fine is not None:
        raise ValidationError("Il percorso è concluso.")


def _passa(tappa: Tappa, fase: str, quando: DataParziale, utente) -> Tappa:
    tappa.completata_il = quando.valore
    tappa.precisione_completata = quando.precisione
    tappa.completata_da = utente
    tappa.data_fine = quando.valore
    tappa.save()
    return Tappa.objects.create(
        periodo=tappa.periodo,
        fase=fase,
        data_inizio=quando.valore,
        precisione_inizio=quando.precisione,
        registrata_da=utente,
    )


def clan_della_persona(persona, giorno):
    """The clan/fuoco the person was in on that day (or is in now)."""
    from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
    from apps.organizzazione.models import TipoUnita

    for quando in (giorno, None):
        appartenenza = (
            Appartenenza.objects.attive(quando)
            .filter(
                persona=persona, ruolo=RuoloAppartenenza.RAGAZZO, unita__tipo=TipoUnita.CLAN_FUOCO
            )
            .select_related("unita")
            .first()
        )
        if appartenenza is not None:
            return appartenenza.unita
    return None


def versione_in_vigore(unita, giorno) -> CartaClan | None:
    if unita is None or giorno is None:
        return None
    return (
        CartaClan.objects.filter(unita=unita, in_vigore_dal__lte=giorno)
        .order_by("-in_vigore_dal")
        .first()
    )


def _versione_firmata(periodo: PeriodoBranca, giorno) -> CartaClan | None:
    return versione_in_vigore(clan_della_persona(periodo.persona, giorno), giorno)


@transaction.atomic
def approva_carta(carta: CartaClan, dal, utente) -> CartaClan:
    """A version in force from `dal`; the signatures of that clan not yet linked to a
    version and made while it is in force refer to it (DEC-229). Signatures already
    linked never change."""
    if carta.in_vigore_dal is not None:
        raise ValidationError("Questa versione è già in vigore.")
    if dal > oggi():
        raise ValidationError("La data di entrata in vigore non può essere nel futuro.")
    if CartaClan.objects.filter(unita=carta.unita, in_vigore_dal=dal).exists():
        raise ValidationError("Un'altra versione entra in vigore lo stesso giorno.")
    carta.in_vigore_dal = dal
    carta.approvata_da = utente
    carta.save(update_fields=["in_vigore_dal", "approvata_da", "aggiornato_il"])
    for firma in FirmaCarta.objects.filter(versione__isnull=True, data__gte=dal).select_related(
        "periodo__persona"
    ):
        if _versione_firmata(firma.periodo, firma.data) == carta:
            firma.versione = carta
            firma.save(update_fields=["versione", "aggiornato_il"])
    return carta


@transaction.atomic
def firma_carta(periodo: PeriodoBranca, quando: DataParziale, utente) -> FirmaCarta:
    """The Carta di clan, signed: from the same day the passi di competenza (V12, spec
    §17.7), in one go. Entering the clan alone does not open them. Signed twice = once."""
    _strada(periodo)
    if quando.valore is None:
        raise ValidationError("Indica almeno l'anno della firma.")
    esistente = FirmaCarta.objects.filter(periodo=periodo).first()
    if esistente is not None:
        if (esistente.data, esistente.precisione) == (quando.valore, quando.precisione):
            return esistente
        raise ValidationError("La firma è già registrata: correggi la data se è sbagliata.")
    _non_prima(quando, periodo.data_inizio, "l'ingresso nella strada")
    firma = FirmaCarta.objects.create(
        periodo=periodo,
        data=quando.valore,
        precisione=quando.precisione,
        registrata_da=utente,
        versione=_versione_firmata(periodo, quando.valore),
    )
    tappa = periodo.tappa_attuale()
    if tappa is not None and tappa.fase == Fase.SCOPERTA:
        _passa(tappa, Fase.COMPETENZA, quando, utente)
    return firma


@transaction.atomic
def rettifica_firma(firma: FirmaCarta, quando: DataParziale, motivo: str) -> None:
    """The Carta was signed on another day: the passi di competenza it opened move with it."""
    vecchia = firma.data
    rettifica_data(firma, "data", quando, motivo)
    # A correction of the day, not a revision of the Carta: the version follows the day.
    firma.versione = _versione_firmata(firma.periodo, firma.data)
    firma.save(update_fields=["versione"])
    for tappa in firma.periodo.tappe.all():
        if tappa.fase == Fase.SCOPERTA and tappa.data_fine == vecchia:
            tappa.data_fine = tappa.completata_il = quando.valore
            tappa.precisione_completata = quando.precisione
            tappa.save()
        elif tappa.fase == Fase.COMPETENZA and tappa.data_inizio == vecchia:
            tappa.data_inizio = quando.valore
            tappa.precisione_inizio = quando.precisione
            tappa.nota_rettifica = firma.nota_rettifica
            tappa.save()


@transaction.atomic
def avvia_responsabilita(tappa: Tappa, quando: DataParziale, utente) -> Tappa:
    """The explicit confronto on the choices of the Partenza begins, shared with the
    clan: the passi di responsabilità (spec §17.7). Never a "Partenza" level."""
    _strada(tappa.periodo)
    if tappa.fase == Fase.RESPONSABILITA and tappa.data_fine is None:
        return tappa
    if tappa.fase != Fase.COMPETENZA or tappa.data_fine is not None:
        raise ValidationError("Si parte dai passi di competenza in corso.")
    if quando.valore is None:
        raise ValidationError("Indica almeno l'anno.")
    _non_prima(quando, tappa.data_inizio, "l'inizio della competenza")
    return _passa(tappa, Fase.RESPONSABILITA, quando, utente)


@transaction.atomic
def concludi(
    periodo: PeriodoBranca, tipo: str, quando: DataParziale, nota: str, utente
) -> Conclusione:
    """Partenza, saluto fraterno, interruzione or trasferimento, with the date
    (DEC-67): the R/S period closes; the clan membership is BuonaStrada's (DEC-181).
    Never automatic, never at an age (V14)."""
    esistente = Conclusione.objects.filter(periodo=periodo).first()
    if esistente is not None:
        if (esistente.tipo, esistente.data) == (tipo, quando.valore):
            return esistente
        raise ValidationError("Il percorso è già concluso.")
    _strada(periodo)
    if tipo not in TipoConclusione.values:
        raise ValidationError("Scegli come si conclude.")
    if quando.valore is None:
        raise ValidationError("Indica almeno l'anno.")
    _non_prima(quando, periodo.data_inizio, "l'ingresso nella strada")
    conclusione = Conclusione.objects.create(
        periodo=periodo,
        tipo=tipo,
        data=quando.valore,
        precisione=quando.precisione,
        nota=nota.strip()[:300],
        registrata_da=utente,
    )
    Tappa.objects.filter(periodo=periodo, data_fine__isnull=True).update(data_fine=quando.valore)
    periodo.data_fine = quando.valore
    periodo.motivo_fine = conclusione.get_tipo_display()
    periodo.save()
    return conclusione


def salva_punto_strada(
    punto: PuntoStrada,
    utente,
    *,
    data: date,
    sintesi: str,
    servizio: str,
    riservato: str | None,
    obiettivi: list[Obiettivo],
) -> PuntoStrada:
    """Simple and repeatable (DEC-67): no states, no four mandatory obiettivi (V13)."""
    _strada(punto.periodo)
    if data > oggi():
        raise ValidationError("La data non può essere nel futuro.")
    if any(o.periodo_id != punto.periodo_id for o in obiettivi):
        raise ValidationError("Gli obiettivi devono essere della stessa strada.")
    punto.data = data
    punto.sintesi = sintesi.strip()
    punto.servizio = servizio.strip()
    if riservato is not None:
        punto.riservato = riservato.strip()
    if punto.pk is None:
        punto.creato_da = utente
    punto.save()
    punto.obiettivi.set(obiettivi)
    return punto


# --- L/C: stagione di caccia o di volo (DEC-66, DEC-183; spec §4.2, §17.5) --------------------


def _stagione_dell_unita(stagione: Stagione, persona: Persona) -> None:
    if stagione.stato not in (StatoStagione.PREVISTA, StatoStagione.APERTA):
        raise ValidationError("La stagione è chiusa.")
    if not ragazzi_di(stagione.unita).filter(pk=persona.pk).exists():
        raise ValidationError("La stagione è di un altro branco o cerchio.")


def salva_stagione(
    stagione: Stagione, utente, *, nome: str, inizio_previsto: date, fine_prevista: date
) -> Stagione:
    if stagione.unita.branca != Branca.LC:
        raise ValidationError("Le stagioni sono dei branchi e dei cerchi.")
    if stagione.stato in (StatoStagione.CHIUSA, StatoStagione.ANNULLATA):
        raise ValidationError("La stagione è chiusa.")
    if not nome.strip():
        raise ValidationError("Dai un nome alla stagione.")
    if fine_prevista <= inizio_previsto:
        raise ValidationError("La fine prevista deve seguire l'inizio.")
    stagione.nome = nome.strip()[:120]
    stagione.inizio_previsto = inizio_previsto
    stagione.fine_prevista = fine_prevista
    if stagione.pk is None:
        stagione.creata_da = utente
    stagione.save()
    return stagione


@transaction.atomic
def lancia_stagione(stagione: Stagione, il: date) -> Stagione:
    """The festive launch opens it; one open season at a time in a unit."""
    if stagione.stato == StatoStagione.APERTA and stagione.lancio == il:
        return stagione
    if stagione.stato != StatoStagione.PREVISTA:
        raise ValidationError("Si lancia una stagione in programma.")
    if il > oggi():
        raise ValidationError("La data non può essere nel futuro.")
    if Stagione.objects.filter(unita=stagione.unita, stato=StatoStagione.APERTA).exists():
        raise ValidationError("C'è già una stagione aperta: chiudila prima.")
    stagione.stato = StatoStagione.APERTA
    stagione.lancio = il
    stagione.save()
    return stagione


def da_rileggere(stagione: Stagione):
    """Prede and voli still open: never conquered by the end of the season (V04)."""
    return stagione.prede.filter(stato__in=APERTI).select_related("periodo__persona")


@transaction.atomic
def chiudi_stagione(stagione: Stagione, il: date) -> Stagione:
    """It records the actual end; what is still open stays open, to look at again with
    the capi (spec §17.5)."""
    if stagione.stato == StatoStagione.CHIUSA and stagione.chiusa_il == il:
        return stagione
    if stagione.stato != StatoStagione.APERTA:
        raise ValidationError("Si chiude una stagione aperta.")
    if il > oggi():
        raise ValidationError("La data non può essere nel futuro.")
    if il < stagione.lancio:
        raise ValidationError("La chiusura non può precedere il lancio.")
    stagione.stato = StatoStagione.CHIUSA
    stagione.chiusa_il = il
    stagione.save()
    return stagione


def annulla_stagione(stagione: Stagione) -> Stagione:
    """Only before the launch (spec §17.5)."""
    if stagione.stato == StatoStagione.ANNULLATA:
        return stagione
    if stagione.stato != StatoStagione.PREVISTA:
        raise ValidationError("Si annulla solo una stagione non ancora lanciata.")
    if stagione.prede.exists():
        raise ValidationError("Ci sono già prede o voli in questa stagione.")
    stagione.stato = StatoStagione.ANNULLATA
    stagione.save()
    return stagione


def scrivi_voce(punto: PuntoStrada, testo: str) -> PuntoStrada:
    """The rover's or scolta's own reading (DEC-188); the last write wins (DEC-96)."""
    _strada(punto.periodo)
    punto.voce = testo.strip()
    punto.save(update_fields=["voce", "aggiornato_il"])
    return punto


def avvisi_stagione(stagione: Stagione) -> list[str]:
    """About three or four months (L/C art. 38, V04): outside two to five months the app
    says so, never blocks (DEC-190)."""

    def mesi_dopo(giorno: date, mesi: int) -> date:
        anno, mese = divmod(giorno.month - 1 + mesi, 12)
        anno, mese = giorno.year + anno, mese + 1
        return giorno.replace(year=anno, month=mese, day=min(giorno.day, monthrange(anno, mese)[1]))

    if stagione.stato in (StatoStagione.CHIUSA, StatoStagione.ANNULLATA):
        return []
    inizio, fine = stagione.inizio_previsto, stagione.fine_prevista
    if fine < mesi_dopo(inizio, 2):
        return ["Dura meno di due mesi: di solito una stagione ne dura tre o quattro."]
    if fine > mesi_dopo(inizio, 5):
        return [
            "Dura più di cinque mesi: di solito una stagione ne dura tre o quattro e "
            "si chiude prima delle vacanze."
        ]
    return []
