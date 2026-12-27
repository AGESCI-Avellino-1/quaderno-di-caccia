"""The badges to hand over (DEC-556), generated from the Progressione: tappe, specialità,
brevetti and the Promessa conquered and without a delivery; and the barretta of who is CSQ or
VCSQ now (DEC-560), asked by the appointment itself.

- `da_comunicare`: decided by the staff, the ragazzo does not know (see `visibilita`);
- told but not received, or received only symbolically because the badge was not there.

A real delivery takes the piece from the unit's stock first, then from the group's, without a
fee nor a cash movement: it was paid when it was bought. The staff may also have it outside the
count, or have handed it over in the past: then the stock is not touched. Symbolic only when no
stock has it. Both dates stay; a delivery recorded by mistake is undone and the piece goes back."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, QuerySet, TextChoices

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.core.date_parziali import DataParziale, PrecisioneData
from apps.impostazioni import funzioni
from apps.organizzazione.models import Branca, Incarico, RuoloIncarico, Unita
from apps.scoutshop import deposito
from apps.scoutshop.models import ArticoloShop, MovimentoScorta

from . import distintivi
from .models import (
    Barretta,
    ConsegnaDistintivo,
    DistintivoPP,
    Fase,
    PercorsoCompetenza,
    Promessa,
    StatoCompetenza,
    Tappa,
    TipoCompetenza,
)

Oggetto = Tappa | PercorsoCompetenza | Promessa | Barretta
# The roles with a barretta: also the `tipo` of their badges, whose id is the person's.
BARRETTE = (RuoloIncarico.CSQ.value, RuoloIncarico.VCSQ.value)
CON_DISTINTIVO = (
    TipoCompetenza.SPECIALITA,
    TipoCompetenza.BREVETTO,
    TipoCompetenza.SPECIALITA_LC,
)


class Modo(TextChoices):
    DEPOSITO = "DEPOSITO", "Dal deposito"
    # The staff has it though no stock counts it, or it was handed over in the past.
    A_MANO = "A_MANO", "Senza toccare il deposito"
    SIMBOLICA = "SIMBOLICA", "Simbolica"


@dataclass
class Voce:
    """One badge of one person."""

    tipo: str  # TAPPA, COMPETENZA, PROMESSA or one of BARRETTE
    oggetto: Oggetto
    persona: Persona
    gruppo: str
    nome: str
    chiave: str
    conquistato: tuple | None
    consegnato: tuple | None

    @property
    def id(self) -> int:
        return self.persona.pk if isinstance(self.oggetto, Barretta) else self.oggetto.pk

    @property
    def simbolica(self) -> tuple | None:
        o = self.oggetto
        return (o.simbolica_il, o.precisione_simbolica) if o.simbolica_il else None


# --- From the Progressione --------------------------------------------------------------------


def _voce_tappa(t: Tappa, ambiente: str | None) -> Voce:
    lc = t.periodo.branca == Branca.LC
    chiave = distintivi.chiave_tappa(t.periodo.branca, t.fase, ambiente)
    nomi = {c.chiave: c.nome for c in distintivi.ALTRE}
    consegna = getattr(t, "distintivo", None)
    return Voce(
        "TAPPA",
        t,
        t.periodo.persona,
        "Momento" if lc else "Tappa",
        nomi.get(chiave) or t.get_fase_display(),
        chiave,
        (
            (t.completata_il, t.precisione_completata)
            if lc
            else (t.data_inizio, t.precisione_inizio)
        ),
        (consegna.data, consegna.precisione) if consegna else None,
    )


def _voce_competenza(c: PercorsoCompetenza) -> Voce:
    return Voce(
        "COMPETENZA",
        c,
        c.periodo.persona,
        c.get_tipo_display(),
        c.nome,
        distintivi.chiave_competenza(c.tipo, c.codice),
        (c.riconosciuto_il, c.precisione_riconosciuto) if c.riconosciuto_il else None,
        (c.distintivo_il, c.precisione_distintivo) if c.distintivo_il else None,
    )


def _voce_promessa(p: Promessa, ambiente: str | None) -> Voce:
    return Voce(
        "PROMESSA",
        p,
        p.periodo.persona,
        "Promessa",
        "Promessa",
        distintivi.chiave_promessa(p.periodo.branca, ambiente),
        (p.data, p.precisione),
        (p.distintivo_il, p.precisione_distintivo) if p.distintivo_il else None,
    )


def _incarichi(persone) -> QuerySet:
    return Incarico.objects.attivi().filter(persona_id__in=persone, ruolo__in=BARRETTE)


def _voci_barrette(persone: list[int]) -> list[Voce]:
    """Handed over: kept for good. To hand over: only while the role lasts."""
    barrette = {
        (b.persona_id, b.ruolo): b
        for b in Barretta.objects.filter(persona_id__in=persone).select_related("persona")
    }
    for i in _incarichi(persone).select_related("persona").order_by("data_inizio"):
        b = barrette.setdefault(
            (i.persona_id, i.ruolo), Barretta(persona=i.persona, ruolo=i.ruolo, dal=i.data_inizio)
        )
        if not b.distintivo_il:
            b.dal = i.data_inizio
            b.in_carica = True
    return [
        Voce(
            b.ruolo,
            b,
            b.persona,
            "Incarico di squadriglia",
            RuoloIncarico(b.ruolo).label,
            f"INCARICO:{b.ruolo}",
            (b.dal, PrecisioneData.GIORNO),
            (b.distintivo_il, b.precisione_distintivo) if b.distintivo_il else None,
        )
        for b in barrette.values()
        if b.distintivo_il or getattr(b, "in_carica", False)
    ]


def _con_distintivo(persone) -> tuple[QuerySet, QuerySet, QuerySet]:
    """What gives a badge to these people: tappe (an L/C momento once completed), specialità and
    brevetti, Promesse."""
    di_chi = {"periodo__persona_id__in": persone}
    return (
        Tappa.objects.filter(
            Q(periodo__branca=Branca.EG)
            | Q(periodo__branca=Branca.LC, completata_il__isnull=False),
            **di_chi,
        ),
        PercorsoCompetenza.objects.filter(
            stato=StatoCompetenza.RICONOSCIUTO,
            da_confermare=False,
            tipo__in=CON_DISTINTIVO,
            **di_chi,
        ),
        Promessa.objects.filter(distintivo_pregresso=False, **di_chi),
    )


def quanti(unita: Iterable[Unita]) -> int:
    """How many badges are still to hand over in these units, for the menu (DEC-559)."""
    persone = (
        Appartenenza.objects.attive()
        .filter(unita__in=unita, ruolo=RuoloAppartenenza.RAGAZZO)
        .values("persona_id")
    )
    tappe, competenze, promesse = _con_distintivo(persone)
    consegnate = set(
        Barretta.objects.filter(persona__in=persone, distintivo_il__isnull=False).values_list(
            "persona_id", "ruolo"
        )
    )
    return (
        len(set(_incarichi(persone).values_list("persona_id", "ruolo")) - consegnate)
        + tappe.filter(distintivo__isnull=True).count()
        + competenze.filter(distintivo_il__isnull=True).count()
        + promesse.filter(distintivo_il__isnull=True).count()
    )


def voci_di(persone: Iterable[int]) -> list[Voce]:
    """Every badge conquered by these people, handed over or not, the oldest first. Not the
    R/S passi nor the patrols' specialità, which have none; not the Promesse registered before
    the badges were followed, which count as handed over."""
    ids = list(persone)
    ambienti: dict[int, str | None] = {}

    def ambiente(o: Tappa | Promessa) -> str | None:
        if o.periodo.branca != Branca.LC:
            return None
        persona = o.periodo.persona
        if persona.pk not in ambienti:
            ambienti[persona.pk] = distintivi.ambiente_lc(persona)
        return ambienti[persona.pk]

    tappe, competenze, promesse = _con_distintivo(ids)
    tappe = tappe.select_related("periodo__persona", "distintivo")
    competenze = competenze.select_related("periodo__persona")
    promesse = promesse.select_related("periodo__persona")
    voci = [
        *(_voce_promessa(p, ambiente(p)) for p in promesse),
        *(_voce_tappa(t, ambiente(t)) for t in tappe),
        *(_voce_competenza(c) for c in competenze),
        *_voci_barrette(ids),
    ]
    return sorted(voci, key=lambda v: (v.conquistato is None, v.conquistato and v.conquistato[0]))


def trova(tipo: str, oggetto_id: int) -> Voce | None:
    """The badge of that object, if it has one; of that person, for a barretta."""
    if tipo in BARRETTE:
        return next((v for v in _voci_barrette([oggetto_id]) if v.tipo == tipo), None)
    modello = {"TAPPA": Tappa, "COMPETENZA": PercorsoCompetenza, "PROMESSA": Promessa}.get(tipo)
    if modello is None:
        return None
    oggetto = modello.objects.filter(pk=oggetto_id).select_related("periodo").first()
    if oggetto is None or oggetto.periodo_id is None:
        return None
    return next(
        (v for v in voci_di([oggetto.periodo.persona_id]) if v.oggetto == oggetto),
        None,
    )


# --- The stocks ---------------------------------------------------------------------------------


def unita_di(persona: Persona) -> Unita | None:
    """The unit the ragazzo is in: its stock comes first."""
    appartenenza = (
        Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO)
        .select_related("unita__collegata_a")
        .first()
    )
    return appartenenza.unita if appartenenza else None


@dataclass
class Disponibili:
    unita: int = 0
    gruppo: int = 0

    @property
    def totale(self) -> int:
        return self.unita + self.gruppo


@dataclass
class Depositi:
    """The free pieces of each badge, booked ones left out; nothing when the ScoutShop orders
    are switched off. The item is found by its code on the site (`DistintivoPP`), by its name
    until the images have been loaded."""

    chiavi: Iterable[str]
    attivi: bool = field(init=False)
    articoli: dict[str, ArticoloShop] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        self.attivi = funzioni.SCOUTSHOP in funzioni.attive()
        chiavi = {c for c in self.chiavi if c}
        if not self.attivi or not chiavi:
            return
        codici = dict(
            DistintivoPP.objects.filter(chiave__in=chiavi, codice_sito__isnull=False).values_list(
                "chiave", "codice_sito"
            )
        )
        articoli = list(ArticoloShop.objects.all())
        per_codice = {a.codice_sito: a for a in articoli if a.codice_sito}
        for chiave in chiavi:
            if (codice := codici.get(chiave)) and (articolo := per_codice.get(codice)):
                self.articoli[chiave] = articolo
        senza = chiavi - codici.keys()
        if senza:
            per_nome = distintivi.per_nome({"nome": a.nome, "articolo": a} for a in articoli)
            for c in distintivi.chiavi():
                if c.chiave in senza and (trovato := distintivi.trovato(c, per_nome)):
                    self.articoli[c.chiave] = trovato["articolo"]
        self.rileggi()

    def rileggi(self) -> None:
        self.conti = deposito.Conti([a.pk for a in self.articoli.values()])

    def _taglie(self, articolo: ArticoloShop) -> list[str]:
        return sorted(
            {t for a, t, _ in self.conti.pezzi if a == articolo.pk}, key=lambda t: (t != "", t)
        )

    def _in(self, articolo: ArticoloShop, unita: Unita | None) -> int:
        return sum(self.conti.disponibili(articolo.pk, t, unita) for t in self._taglie(articolo))

    def disponibili(self, chiave: str, unita: Unita | None) -> Disponibili:
        articolo = self.articoli.get(chiave)
        if articolo is None:
            return Disponibili()
        della_unita = deposito.deposito_di(unita)
        return Disponibili(
            unita=self._in(articolo, della_unita) if della_unita else 0,
            gruppo=self._in(articolo, None),
        )

    def prendi(self, chiave: str, unita: Unita | None, utente) -> MovimentoScorta | None:
        """One piece out, the unit's stock first; None if there is no free one."""
        articolo = self.articoli.get(chiave)
        if articolo is None:
            return None
        deposito.blocca([articolo.pk])
        self.rileggi()
        della_unita = deposito.deposito_di(unita)
        for da in ([della_unita] if della_unita else []) + [None]:
            for taglia in self._taglie(articolo):
                if self.conti.disponibili(articolo.pk, taglia, da):
                    return MovimentoScorta.objects.create(
                        articolo=articolo,
                        taglia=taglia,
                        unita=da,
                        quantita=-1,
                        motivo="Consegna di un distintivo",
                        registrato_da=utente,
                    )
        return None


# --- Delivering ---------------------------------------------------------------------------------


def _bloccato(voce: Voce) -> Voce:
    """The same badge as it is now, locked: two capi never hand it over twice."""
    if isinstance(voce.oggetto, Barretta):  # maybe without a row yet
        Persona.objects.select_for_update().get(pk=voce.persona.pk)
    else:
        type(voce.oggetto).objects.select_for_update().get(pk=voce.oggetto.pk)
    attuale = trova(voce.tipo, voce.id)
    if attuale is None:
        raise ValidationError("Questo distintivo non c'è più: ricarica la pagina.")
    return attuale


def _prima_di(quando: DataParziale, giorno: date) -> bool:
    """Certainly before that day, whatever the precision."""
    if quando.precisione == PrecisioneData.ANNO:
        giorno = giorno.replace(month=1, day=1)
    elif quando.precisione == PrecisioneData.MESE:
        giorno = giorno.replace(day=1)
    return quando.valore < giorno


@transaction.atomic
def consegna(voce: Voce, modo: str, quando: DataParziale, utente) -> None:
    voce = _bloccato(voce)
    if voce.consegnato:
        raise ValidationError("Il distintivo è già consegnato.")
    if quando.valore is None:
        raise ValidationError("Indica almeno l'anno della consegna.")
    oggetto = voce.oggetto
    if isinstance(oggetto, Barretta) and _prima_di(quando, oggetto.dal):
        raise ValidationError(
            f"La consegna non può essere prima dell'inizio dell'incarico ({oggetto.dal:%d/%m/%Y})."
        )
    movimento = None
    if modo != Modo.A_MANO:
        depositi = Depositi([voce.chiave])
        unita = unita_di(voce.persona)
        if modo == Modo.DEPOSITO:
            movimento = depositi.prendi(voce.chiave, unita, utente)
            if movimento is None:
                raise ValidationError(
                    "In deposito non ce ne sono più di liberi: ricarica la pagina e scegli di nuovo."
                )
        elif oggetto.simbolica_il:
            raise ValidationError("La consegna simbolica è già registrata.")
        elif depositi.disponibili(voce.chiave, unita).totale:
            raise ValidationError(
                "Il distintivo è in deposito: la consegna simbolica serve solo quando non c'è."
            )
    if not oggetto.simbolica_il:
        oggetto.era_da_comunicare = oggetto.da_comunicare
    oggetto.da_comunicare = False
    if modo == Modo.SIMBOLICA:
        oggetto.simbolica_il, oggetto.precisione_simbolica = quando.valore, quando.precisione
        oggetto.save()
        return
    oggetto.movimento_distintivo = movimento
    if isinstance(oggetto, Tappa):
        ConsegnaDistintivo.objects.create(
            tappa=oggetto,
            data=quando.valore,
            precisione=quando.precisione,
            registrata_da=utente,
        )
    else:
        oggetto.distintivo_il = quando.valore
        oggetto.precisione_distintivo = quando.precisione
    oggetto.save()


@transaction.atomic
def annulla(voce: Voce, utente) -> None:
    """The last delivery, recorded by mistake: the real one first, the piece back in the stock
    it came from; then the symbolic one. The ragazzo knows what they knew before."""
    voce = _bloccato(voce)
    oggetto = voce.oggetto
    if voce.consegnato:
        movimento = oggetto.movimento_distintivo
        if movimento is not None:
            deposito.blocca([movimento.articolo_id])
            MovimentoScorta.objects.create(
                articolo=movimento.articolo,
                taglia=movimento.taglia,
                unita=movimento.unita,
                quantita=-movimento.quantita,
                motivo="Consegna di un distintivo annullata",
                registrato_da=utente,
            )
            oggetto.movimento_distintivo = None
        if isinstance(oggetto, Tappa):
            oggetto.distintivo.delete()
        else:
            oggetto.distintivo_il = None
    elif oggetto.simbolica_il:
        oggetto.simbolica_il = None
    else:
        raise ValidationError("Non c'è nessuna consegna da annullare.")
    if not oggetto.simbolica_il:
        oggetto.da_comunicare = oggetto.era_da_comunicare
        oggetto.era_da_comunicare = False
    oggetto.save()


@transaction.atomic
def comunica(voce: Voce, saputo: bool) -> None:
    """The ragazzo has been told, or that was marked by mistake."""
    voce = _bloccato(voce)
    if voce.consegnato or voce.simbolica:
        raise ValidationError("È già stato consegnato: il ragazzo/a lo sa.")
    if isinstance(voce.oggetto, Barretta):
        raise ValidationError(
            "L'incarico si vede già in squadriglia: non c'è niente da comunicare."
        )
    if not saputo and voce.tipo == "TAPPA" and prima_tappa(voce.oggetto):
        raise ValidationError("La prima tappa del sentiero si vede da subito.")
    voce.oggetto.da_comunicare = not saputo
    voce.oggetto.save()


def prima_tappa(tappa: Tappa) -> bool:
    """The one the sentiero E/G opens with: there is nothing before it to show instead."""
    return tappa.periodo.branca == Branca.EG and tappa.fase == Fase.SCOPERTA
