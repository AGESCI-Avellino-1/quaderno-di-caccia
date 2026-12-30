"""Who should be in each mailing list, and with which address (DEC-558): always computed from the
units, the roles and the families of today. The app decides, nobody is added by hand."""

from dataclasses import dataclass, field

from apps.accounts.senza_email import e_interno
from apps.anagrafica.models import Appartenenza, Persona, RelazioneTutela, RuoloAppartenenza
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy

from .models import (
    PER_CHI_LEGGE,
    Ambito,
    Configurazione,
    Lista,
    RuoloGoogle,
    SceltaPersona,
    TipoLista,
    Uscita,
)

CAPIGRUPPO = (RuoloIncarico.CAPOGRUPPO, RuoloIncarico.AE_GRUPPO)


@dataclass
class Posto:
    """One person in one list."""

    persona: Persona
    ruolo: str = RuoloGoogle.MEMBER
    # As a parent or an R/S: the part they may leave.
    legge: bool = False
    # Receives the emails: not a capogruppo who is there only to be able to write.
    riceve: bool = True


@dataclass
class Atteso:
    """One address in one list: two parents may share theirs."""

    indirizzo: str
    ruolo: str
    riceve: bool
    posti: list[Posto] = field(default_factory=list)


@dataclass
class Previsti:
    attesi: dict[str, Atteso]
    senza_indirizzo: list[Persona]
    usciti: list[Persona]


def casella(indirizzo: str) -> str:
    """The same for two spellings of one Gmail mailbox, whose dots do not count (DEC-571). Only
    to compare: Google gets the address as it was written."""
    nome, _, dominio = indirizzo.strip().lower().rpartition("@")
    if dominio in ("gmail.com", "googlemail.com"):
        return f"{nome.replace('.', '')}@gmail.com"
    return f"{nome}@{dominio}"


def unita_di(lista: Lista) -> list[int]:
    p = lista.prefisso
    return [u for u in (p.unita_id, p.altra_unita_id) if u]


def coppia_sciolta(lista: Lista) -> bool:
    p = lista.prefisso
    return p.ambito == Ambito.COPPIA and p.unita.collegata_a_id != p.altra_unita_id


def _con_incarico(ruoli, **filtri) -> list[Incarico]:
    """Only the roles that count (DEC-574): a capo who waits for BuonaStrada manages nothing."""
    return [
        i
        for i in Incarico.objects.attivi()
        .filter(ruolo__in=ruoli, **filtri)
        .select_related("persona__utente")
        if policy.incarichi_validi_di(i.persona).filter(pk=i.pk).exists()
    ]


def _ragazzi(unita_ids: list[int] | None) -> list[Persona]:
    attive = Appartenenza.objects.attive().filter(ruolo=RuoloAppartenenza.RAGAZZO)
    if unita_ids is not None:
        attive = attive.filter(unita_id__in=unita_ids)
    return list(
        {a.persona_id: a.persona for a in attive.select_related("persona__utente")}.values()
    )


def _genitori(ragazzi: list[Persona]) -> list[Persona]:
    """The parents with parental responsibility; an adult's as long as they let them see their
    activities (DEC-26), as for the notice board."""
    di_chi = [r.pk for r in ragazzi if policy.genitori_vedono(r, "scheda")]
    tutele = RelazioneTutela.objects.filter(
        minore_id__in=di_chi, responsabilita_genitoriale=True
    ).select_related("tutore__utente")
    return list({t.tutore_id: t.tutore for t in tutele}.values())


def posti(lista: Lista) -> list[Posto]:
    trovati: dict[int, Posto] = {}

    def metti(persona: Persona, ruolo: str = RuoloGoogle.MEMBER, legge=False, riceve=True):
        posto = trovati.setdefault(persona.pk, Posto(persona, RuoloGoogle.MEMBER, riceve=False))
        if ruolo == RuoloGoogle.MANAGER:
            posto.ruolo = RuoloGoogle.MANAGER
        posto.legge |= legge
        posto.riceve |= riceve

    unita = unita_di(lista)
    if lista.tipo == TipoLista.STAFF:
        for i in _con_incarico(policy.STAFF_DI_UNITA, unita_id__in=unita):
            # Who approves what arrives from outside.
            guida = i.ruolo == RuoloIncarico.CAPO_UNITA
            metti(i.persona, RuoloGoogle.MANAGER if guida else RuoloGoogle.MEMBER)
        return list(trovati.values())
    if lista.tipo == TipoLista.COCA:
        capi = Appartenenza.objects.attive().filter(ruolo=RuoloAppartenenza.CAPO)
        for a in capi.select_related("persona__utente"):
            metti(a.persona)
        for i in _con_incarico(CAPIGRUPPO):
            metti(i.persona, RuoloGoogle.MANAGER)
        return list(trovati.values())
    tutti = lista.tipo == TipoLista.TUTTI_GENITORI
    ragazzi = _ragazzi(None if tutti else unita)
    for persona in ragazzi if lista.tipo == TipoLista.SOCI else _genitori(ragazzi):
        metti(persona, legge=True)
    if not tutti:
        # The staffs of two linked units are one for every permission (DEC-279).
        for i in _con_incarico(policy.STAFF_DI_UNITA, unita_id__in=policy._con_collegate(unita)):
            metti(i.persona, RuoloGoogle.MANAGER)
    for i in _con_incarico(CAPIGRUPPO):
        metti(i.persona, RuoloGoogle.MANAGER, riceve=tutti)
    return list(trovati.values())


def indirizzo_dell_app(persona: Persona, dominio: str, capo: bool) -> str:
    """The email in the app; for a capo the mailbox of the group's domain, if one of the two
    is."""
    possibili = [persona.email, persona.utente.email if persona.utente_id else ""]
    possibili = [e.strip().lower() for e in possibili if e and not e_interno(e)]
    if capo and dominio:
        possibili.sort(key=lambda e: not e.endswith(f"@{dominio}"))
    return possibili[0] if possibili else ""


def capi_attivi() -> set[int]:
    return set(
        Appartenenza.objects.attive()
        .filter(ruolo=RuoloAppartenenza.CAPO)
        .values_list("persona_id", flat=True)
    )


def previsti(lista: Lista) -> Previsti:
    conf = Configurazione.carica()
    tutti = posti(lista)
    scelte = {
        s.persona_id: s
        for s in SceltaPersona.objects.filter(persona__in=[p.persona for p in tutti])
    }
    fuori = set(Uscita.objects.filter(lista=lista).values_list("persona_id", flat=True))
    capi = capi_attivi()
    esito = Previsti({}, [], [])
    per_casella: dict[str, Atteso] = {}
    for posto in tutti:
        persona = posto.persona
        riceve = posto.riceve
        if lista.tipo in PER_CHI_LEGGE and persona.pk in fuori:
            esito.usciti.append(persona)
            if posto.ruolo != RuoloGoogle.MANAGER:
                continue
            riceve = False  # still able to write, as a capo
        scelta = scelte.get(persona.pk)
        indirizzo = (scelta.indirizzo.lower() if scelta else "") or indirizzo_dell_app(
            persona, conf.dominio, persona.pk in capi
        )
        if not indirizzo:
            esito.senza_indirizzo.append(persona)
            continue
        if indirizzo == conf.proprietario.lower():
            continue  # there already, as the owner
        if scelta and lista.tipo in PER_CHI_LEGGE:
            riceve = riceve and scelta.riceve
        atteso = per_casella.get(casella(indirizzo))
        if atteso is None:
            atteso = Atteso(indirizzo, posto.ruolo, riceve, [posto])
            esito.attesi[indirizzo] = per_casella[casella(indirizzo)] = atteso
            continue
        atteso.posti.append(posto)
        atteso.riceve |= riceve
        if posto.ruolo == RuoloGoogle.MANAGER:
            atteso.ruolo = RuoloGoogle.MANAGER
    return esito
