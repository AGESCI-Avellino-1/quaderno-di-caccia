"""The mailing lists on Google follow the app (DEC-558).

`anteprima` shows who enters and who leaves; `collega` starts it, after the confirmation; from
then on `aggiorna_tutte` (every quarter of an hour, and wholly at night) keeps them in step. It
stops by itself, and asks again, when too many would leave at once: whoever leaves also loses the
Drive folders shared with the group."""

import logging
import threading
from dataclasses import dataclass, field
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import close_old_connections, transaction
from django.db.models import Q
from django.utils import timezone

from apps.impostazioni import funzioni
from apps.organizzazione.models import BRANCA_DEL_TIPO, Branca, TipoUnita, Unita

from .google import ErroreGoogle, Google, IndirizzoRifiutato, Membro
from .membri import Atteso, Previsti, casella, coppia_sciolta, previsti
from .models import (
    PER_CHI_LEGGE,
    SUFFISSO,
    Ambito,
    Configurazione,
    Lista,
    MembroLista,
    Prefisso,
    RuoloGoogle,
    TipoLista,
    Uscita,
)

log = logging.getLogger(__name__)
ABBANDONATO_DOPO = timedelta(minutes=30)
# More than this many, and more than half: the app asks before going on.
POCHI = 3
# Tests work synchronously.
SINCRONO = False

TROPPE_USCITE = (
    "Uscirebbero {n} indirizzi su {su}: l'app si è fermata. Controlla l'anteprima e conferma di "
    "nuovo."
)
TUTTI_FUORI = (
    "Uscirebbero tutti i {n} membri di prima, tranne chi gestisce la lista: l'app si è fermata. "
    "Controlla l'anteprima e conferma di nuovo."
)
SPARITI = (
    "Su Google mancano {n} indirizzi su {su} messi dall'app: l'app si è fermata. Controlla il "
    "gruppo, poi conferma di nuovo per rimetterli."
)
NON_PIU_COLLEGATE = "Le due unità non sono più collegate: l'app non aggiorna più questo gruppo."

_CHIUSO = {
    "whoCanJoin": "INVITED_CAN_JOIN",
    "allowExternalMembers": "true",
    "whoCanLeaveGroup": "ALL_MEMBERS_CAN_LEAVE",
    "whoCanModerateMembers": "OWNERS_ONLY",
    "whoCanDiscoverGroup": "ALL_MEMBERS_CAN_DISCOVER",
    "whoCanViewGroup": "ALL_MEMBERS_CAN_VIEW",
}
# Families and R/S: only who manages the group writes and sees who is in it.
PER_FAMIGLIE = _CHIUSO | {
    "whoCanPostMessage": "ALL_MANAGERS_CAN_POST",
    "whoCanViewMembership": "ALL_MANAGERS_CAN_VIEW",
    "messageModerationLevel": "MODERATE_NONE",
    "replyTo": "REPLY_TO_SENDER",
}
# The capi's: the members write, what comes from outside waits for an approval.
PER_CAPI = _CHIUSO | {
    "whoCanPostMessage": "ANYONE_CAN_POST",
    "whoCanViewMembership": "ALL_MEMBERS_CAN_VIEW",
    "messageModerationLevel": "MODERATE_NON_MEMBERS",
}


# --- Prefixes and lists -----------------------------------------------------------------------


def tipi_possibili(ambito: str, unita: Unita | None) -> list[TipoLista]:
    if ambito == Ambito.COCA:
        return [TipoLista.COCA]
    if ambito == Ambito.GENITORI:
        return [TipoLista.TUTTI_GENITORI]
    tipi = [TipoLista.STAFF, TipoLista.GENITORI]
    if BRANCA_DEL_TIPO.get(unita.tipo) == Branca.RS:
        tipi.append(TipoLista.SOCI)
    return tipi


def trova_prefisso(ambito: str, unita: Unita | None = None) -> Prefisso | None:
    """The one of the unit, or of the pair it is part of today."""
    if ambito == Ambito.COPPIA:
        if unita is None or unita.collegata_a_id is None:
            return None
        coppia = sorted([unita.pk, unita.collegata_a_id])
        return Prefisso.objects.filter(
            ambito=ambito, unita_id=coppia[0], altra_unita_id=coppia[1]
        ).first()
    return Prefisso.objects.filter(ambito=ambito, unita=unita).first()


def _controlla_ambito(ambito: str, unita: Unita | None) -> None:
    if ambito in (Ambito.COCA, Ambito.GENITORI):
        if unita is not None:
            raise ValidationError("Questa mailing list è di tutto il gruppo.")
        return
    if unita is None or unita.tipo == TipoUnita.COMUNITA_CAPI:
        raise ValidationError("Scegli un'unità.")
    if ambito == Ambito.COPPIA and unita.collegata_a_id is None:
        raise ValidationError("L'unità non è collegata a un'altra.")


@transaction.atomic
def imposta(ambito: str, unita: Unita | None, prefisso: str, scelte: list[str]) -> Prefisso:
    """The prefix and the lists wanted. A list already linked whose address changes starts
    again: the old group stays on Google as it is, the new one waits for the confirmation."""
    conf = Configurazione.carica()
    if not conf.dominio or not conf.proprietario:
        raise ValidationError("Prima scrivi il dominio e il proprietario dei gruppi.")
    _controlla_ambito(ambito, unita)
    possibili = tipi_possibili(ambito, unita)
    if any(s not in possibili for s in scelte):
        raise ValidationError("Questa mailing list non c'è per l'unità scelta.")
    voce = trova_prefisso(ambito, unita) or Prefisso(ambito=ambito, unita=unita)
    if ambito == Ambito.COPPIA:
        voce.unita_id, voce.altra_unita_id = sorted([unita.pk, unita.collegata_a_id])
    voce.prefisso = prefisso.strip().lower()
    voce.full_clean(validate_unique=False, validate_constraints=False)
    voce.save()
    for tipo in possibili:
        indirizzo = f"{voce.prefisso}{SUFFISSO.get(tipo, '')}@{conf.dominio}"
        lista = voce.liste.filter(tipo=tipo).first()
        scelta = tipo in scelte
        if lista is None and not scelta:
            continue
        lista = lista or Lista(prefisso=voce, tipo=tipo)
        if indirizzo == conf.proprietario.lower():
            raise ValidationError(f"{indirizzo} è il proprietario dei gruppi.")
        if Lista.objects.filter(indirizzo=indirizzo).exclude(pk=lista.pk).exists():
            raise ValidationError(
                f"{indirizzo} è già di un'altra mailing list: scegli un altro prefisso."
            )
        if lista.pk and (lista.indirizzo != indirizzo or not scelta):
            lista.collegata_il = lista.aggiornata_il = None
            lista.problema, lista.da_riconfermare = "", False
            lista.membri.all().delete()
        if lista.indirizzo != indirizzo:
            lista.da_impostare = False  # it was about the old group
        lista.indirizzo, lista.scelta = indirizzo, scelta
        lista.save()
    return voce


def configura(dominio: str, proprietario: str) -> Configurazione:
    conf = Configurazione.carica()
    dominio = dominio.strip().lower().removeprefix("@")
    if dominio != conf.dominio and Lista.objects.filter(collegata_il__isnull=False).exists():
        raise ValidationError(
            "Ci sono mailing list già collegate: prima di cambiare dominio toglile dalla scelta."
        )
    conf.dominio, conf.proprietario = dominio, proprietario.strip().lower()
    if not conf.proprietario.endswith(f"@{conf.dominio}"):
        raise ValidationError("Il proprietario deve essere un indirizzo del dominio scritto.")
    conf.full_clean()
    conf.save()
    # The new owner enters every group before the old one leaves, at the next update.
    Lista.objects.update(aggiornata_il=None)
    for lista in Lista.objects.filter(collegata_il__isnull=True).select_related("prefisso"):
        lista.indirizzo = f"{lista.prefisso.prefisso}{SUFFISSO.get(lista.tipo, '')}@{conf.dominio}"
        lista.da_impostare = False
        lista.save(update_fields=["indirizzo", "da_impostare", "aggiornato_il"])
    return conf


# --- What changes -----------------------------------------------------------------------------


@dataclass
class Confronto:
    esiste: bool
    previsti: Previsti
    # Expected address → who has it on Google already.
    presenti: dict[str, Membro] = field(default_factory=dict)
    entrano: list[Atteso] = field(default_factory=list)
    escono: list[Membro] = field(default_factory=list)
    proprietario: Membro | None = None


def confronta(lista: Lista, google: Google) -> Confronto:
    prev = previsti(lista)
    if google.gruppo(lista.indirizzo) is None:
        return Confronto(False, prev, entrano=list(prev.attesi.values()))
    membri = google.membri(lista.indirizzo)
    per_email = {m.email: m for m in membri if m.email}
    per_casella = {casella(m.email): m for m in membri if m.email}
    per_id = {m.id: m for m in membri}
    # Google may know an address by another name (an alias): the id says it is the same.
    ids = {r.indirizzo: r.google_id for r in lista.membri.exclude(google_id="")}
    esito = Confronto(True, prev)
    esito.proprietario = per_email.get(Configurazione.carica().proprietario.lower())
    restano = {esito.proprietario.id} if esito.proprietario else set()
    for indirizzo, atteso in prev.attesi.items():
        membro = (
            per_email.get(indirizzo)
            or per_id.get(ids.get(indirizzo, ""))
            or per_casella.get(casella(indirizzo))
        )
        if membro is None:
            esito.entrano.append(atteso)
        else:
            esito.presenti[indirizzo] = membro
            restano.add(membro.id)
    esito.escono = [m for m in membri if m.id not in restano]
    return esito


def collega(lista: Lista, visti: list[str]) -> None:
    """The confirmation: `visti` are the addresses the preview showed as leaving."""
    if not lista.scelta:
        raise ValidationError("Questa mailing list non è tra quelle scelte.")
    if coppia_sciolta(lista):
        raise ValidationError(NON_PIU_COLLEGATE)
    adesso = {m.email or m.id for m in confronta(lista, Google()).escono}
    if not adesso <= {v.lower() for v in visti}:
        raise ValidationError("Nel frattempo è cambiato chi esce: guarda di nuovo l'anteprima.")
    lista.collegata_il = lista.collegata_il or timezone.now()
    lista.problema, lista.da_riconfermare, lista.aggiornata_il = "", False, None
    if lista.tipo in PER_CHI_LEGGE:
        lista.da_impostare = True
    lista.save()
    in_sottofondo(aggiorna_confermata, lista.pk)


# --- The update -------------------------------------------------------------------------------


def _troppi(n: int, su: int) -> bool:
    return n > POCHI and n * 2 > su


def _si_svuota(c: Confronto) -> int:
    """How many plain members would leave, when none of those of before would stay: the rule
    above lets a small list become empty (DEC-571). One alone is an ordinary change."""
    if any(m.ruolo == "MEMBER" for m in c.presenti.values()):
        return 0
    n = sum(m.ruolo == "MEMBER" for m in c.escono)
    return n if n > 1 else 0


def _ferma(lista: Lista, problema: str, da_riconfermare: bool = False) -> None:
    lista.problema, lista.da_riconfermare = problema, da_riconfermare
    lista.save(update_fields=["problema", "da_riconfermare", "aggiornato_il"])


def _usciti_da_google(lista: Lista, c: Confronto) -> list[MembroLista]:
    """Put there by the app, still expected, no longer there."""
    return [
        r
        for r in lista.membri.filter(rifiutato=False)
        if r.indirizzo in c.previsti.attesi and r.indirizzo not in c.presenti
    ]


def aggiorna_lista(lista: Lista, google: Google, confermata: bool = False) -> None:
    if coppia_sciolta(lista):
        return _ferma(lista, NON_PIU_COLLEGATE)
    conf = Configurazione.carica()
    c = confronta(lista, google)
    if not c.esiste:
        if not confermata:
            return _ferma(
                lista, "Il gruppo su Google non c'è più: confermalo di nuovo per rifarlo.", True
            )
        # Written before the group exists: whoever goes on after an interruption finds it.
        lista.da_impostare = True
        lista.save(update_fields=["da_impostare", "aggiornato_il"])
        google.crea(lista.indirizzo, lista.nome[:73])
    if lista.da_impostare:
        # Closed before anybody enters: a new group lets anyone write.
        google.imposta(lista.indirizzo, PER_FAMIGLIE if lista.tipo in PER_CHI_LEGGE else PER_CAPI)
        lista.da_impostare = False
        lista.save(update_fields=["da_impostare", "aggiornato_il"])
    if not confermata:
        messi = lista.membri.filter(rifiutato=False).count()
        spariti = _usciti_da_google(lista, c)
        if _troppi(len(spariti), messi):
            return _ferma(lista, SPARITI.format(n=len(spariti), su=messi), True)
        su = len(c.presenti) + len(c.escono)
        if _troppi(len(c.escono), su):
            return _ferma(lista, TROPPE_USCITE.format(n=len(c.escono), su=su), True)
        if n := _si_svuota(c):
            return _ferma(lista, TUTTI_FUORI.format(n=n), True)
        _segna_uscite(lista, c, spariti)
    if c.proprietario is None or c.proprietario.ruolo != "OWNER":
        google.aggiungi(lista.indirizzo, conf.proprietario, "OWNER")
    righe = {casella(r.indirizzo): r for r in lista.membri.all()}
    # Google may answer that an address is somebody already there: they do not leave.
    entrati = {_metti(lista, google, atteso) for atteso in c.entrano}
    for indirizzo, membro in c.presenti.items():
        _tieni(lista, google, c.previsti.attesi[indirizzo], membro, righe.get(casella(indirizzo)))
    # Last: the old owner goes only once the new one is there.
    for membro in c.escono:
        if membro.id not in entrati:
            google.togli(lista.indirizzo, membro.id)
    lista.membri.exclude(indirizzo__in=c.previsti.attesi).delete()
    lista.aggiornata_il = timezone.now()
    lista.problema, lista.da_riconfermare = "", False
    lista.save(update_fields=["aggiornata_il", "problema", "da_riconfermare", "aggiornato_il"])


def _segna_uscite(lista: Lista, c: Confronto, spariti: list[MembroLista]) -> None:
    """Who left from Google's page chose so, as in the app: not put back. Only families and R/S:
    in the capi's lists the app decides."""
    if lista.tipo not in PER_CHI_LEGGE:
        return
    for riga in spariti:
        atteso = c.previsti.attesi[riga.indirizzo]
        lettori = [p for p in atteso.posti if p.legge]
        for posto in lettori:
            Uscita.objects.get_or_create(
                lista=lista, persona=posto.persona, defaults={"da_google": True}
            )
        if lettori and atteso.ruolo != RuoloGoogle.MANAGER:
            c.entrano = [a for a in c.entrano if a is not atteso]
            del c.previsti.attesi[riga.indirizzo]
        elif lettori:
            atteso.riceve = False  # back only to be able to write, as a capo


def _scrivi_riga(lista: Lista, atteso: Atteso, **valori) -> None:
    MembroLista.objects.update_or_create(
        lista=lista,
        indirizzo=atteso.indirizzo,
        defaults={
            "persona": atteso.posti[0].persona,
            "ruolo": atteso.ruolo,
            "riceve": atteso.riceve,
            "rifiutato": False,
            **valori,
        },
    )


def _metti(lista: Lista, google: Google, atteso: Atteso) -> str:
    """The member's id, empty when Google refuses the address."""
    try:
        google_id = google.aggiungi(lista.indirizzo, atteso.indirizzo, atteso.ruolo, atteso.riceve)
    except IndirizzoRifiutato:
        _scrivi_riga(lista, atteso, rifiutato=True, google_id="")
        return ""
    _scrivi_riga(lista, atteso, google_id=google_id)
    return google_id


def _tieni(
    lista: Lista, google: Google, atteso: Atteso, membro: Membro, riga: MembroLista | None
) -> None:
    # Somebody found there keeps the choice made on Google about the emails.
    riceve = riga.riceve if riga else True
    if membro.ruolo != atteso.ruolo or riceve != atteso.riceve:
        try:
            google.cambia(lista.indirizzo, membro.id, membro.email, atteso.ruolo, atteso.riceve)
        except IndirizzoRifiutato:
            _scrivi_riga(lista, atteso, rifiutato=True, google_id=membro.id)
            return
    _scrivi_riga(lista, atteso, google_id=membro.id)


def da_aggiornare(lista: Lista) -> bool:
    """Something changed in the app since the last update, without asking Google."""
    if lista.aggiornata_il is None:
        return True
    messi = {r.indirizzo: (r.ruolo, r.riceve) for r in lista.membri.all()}
    attesi = {i: (a.ruolo, a.riceve) for i, a in previsti(lista).attesi.items()}
    return messi != attesi


def _prenota() -> bool:
    adesso = timezone.now()
    Configurazione.carica()
    return bool(
        Configurazione.objects.filter(pk=1)
        .filter(Q(in_corso_dal__isnull=True) | Q(in_corso_dal__lt=adesso - ABBANDONATO_DOPO))
        .update(in_corso_dal=adesso)
    )


def _libera() -> None:
    Configurazione.objects.filter(pk=1).update(in_corso_dal=None)


def in_corso() -> bool:
    dal = Configurazione.carica().in_corso_dal
    return dal is not None and dal > timezone.now() - ABBANDONATO_DOPO


def _una(lista: Lista, google: Google, confermata: bool = False) -> bool:
    try:
        aggiorna_lista(lista, google, confermata)
    except ErroreGoogle as errore:
        _ferma(lista, str(errore)[:300], lista.da_riconfermare)
    except Exception:
        # No addresses in the log: only which list.
        log.exception("Aggiornamento della mailing list %s interrotto", lista.pk)
        _ferma(lista, "L'aggiornamento si è interrotto: l'app riprova da sola.")
    return not lista.problema


def _collegate():
    return (
        Lista.objects.filter(scelta=True, collegata_il__isnull=False)
        .select_related("prefisso__unita", "prefisso__altra_unita")
        .order_by("pk")
    )


def aggiorna_tutte(completo: bool = False) -> tuple[int, int]:
    """How many lists were brought up to date and how many stopped. `completo`: all of them,
    looking at Google too (at night); otherwise only where something changed in the app."""
    if not funzioni.attiva(funzioni.GRUPPI_GOOGLE):
        return 0, 0
    liste = [x for x in _collegate() if not x.da_riconfermare and (completo or da_aggiornare(x))]
    if not liste or not _prenota():
        return 0, 0
    try:
        try:
            google = Google()
        except ErroreGoogle as errore:
            for lista in liste:
                _ferma(lista, str(errore)[:300])
            return 0, len(liste)
        esiti = [_una(lista, google) for lista in liste]
        return sum(esiti), len(esiti) - sum(esiti)
    finally:
        _libera()


def aggiorna_confermata(lista_id: int) -> None:
    """Straight after the confirmation. If another update is under way, the next one within a
    quarter of an hour would treat it as unconfirmed: it says so instead."""
    lista = _collegate().get(pk=lista_id)
    if not _prenota():
        _ferma(lista, "Un altro aggiornamento è in corso: conferma di nuovo tra poco.", True)
        return
    try:
        _una(lista, Google(), confermata=True)
        if lista.problema and lista.aggiornata_il is None:
            # Never completed: nobody has seen it work, so it asks again.
            _ferma(lista, lista.problema, True)
    except ErroreGoogle as errore:
        _ferma(lista, str(errore)[:300], True)
    finally:
        _libera()


def in_sottofondo(funzione, *argomenti) -> None:
    """A hundred parents take a minute: the page does not wait."""

    def esegui():
        close_old_connections()
        try:
            funzione(*argomenti)
        except Exception:
            log.exception("Aggiornamento delle mailing list interrotto")
        finally:
            close_old_connections()

    if SINCRONO:
        funzione(*argomenti)
    else:
        transaction.on_commit(lambda: threading.Thread(target=esegui, daemon=True).start())


def controlla() -> tuple[bool, str]:
    """Whether Google lets the app manage the groups of the domain. Nothing is written."""
    conf = Configurazione.carica()
    if not conf.dominio:
        return False, "Prima scrivi il dominio e il proprietario dei gruppi."
    try:
        if Google().accede(conf.dominio):
            return True, "Google permette all'app di gestire i gruppi."
    except ErroreGoogle as errore:
        return False, str(errore)
    return False, (
        "Google non permette all'app di gestire i gruppi: controlla il ruolo «Groups Admin» "
        "dell'account di servizio e il dominio. Un ruolo appena dato può metterci qualche ora."
    )
