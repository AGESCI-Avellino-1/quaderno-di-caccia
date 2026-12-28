"""Emails about BuonaCaccia registrations. They carry deadlines the family and the staff
must meet for a registration already made, so they are always sent, like the
registration from the app (not an optional kind of DEC-157, DEC-168).

- to the family: the registration as soon as the staff records it, the release form to
  sign, reminders before its deadline (DEC-160);
- to the whole staff of the member's unit (the capigruppo when it has none): reminders
  before the 9-day deadline and the last day to cancel without losing the fee (DEC-158).

Reminders go 2 days before and on the day (DEC-168), each once.

BuonaCaccia's registration window (DEC-521): on the day it opens, 2 days before it closes and
on that morning, to who may still register. For a minor the staff of their unit; a capo or an
adult member directly, and for an adult R/S also the staff of their unit. An event with people
to register (DEC-565) reminds only of them, with an email of its own that never waits in the
queue: to the capi chosen for the event, the capo unità of each one, the adult to register.
"""

from collections import defaultdict
from datetime import date, timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.eventi.models import Evento, Livello
from apps.impostazioni.email import invia
from apps.notifiche.servizi import notifica
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy

from . import da_iscrivere, servizi
from .models import ATTIVE, DaIscrivere, EventoBuonaCaccia, IscrizioneBuonaCaccia, ModoLiberatoria

PREAVVISO = 2


def _email(persona: Persona) -> str:
    return persona.email or (persona.utente.email if persona.utente_id else "")


def famiglia(persona: Persona) -> list[Persona]:
    """The parents with parental responsibility, and the member when they have an
    account of their own (they answer the event form, DEC-161)."""
    chi = [
        t.tutore
        for t in persona.tutori.select_related("tutore__utente").filter(
            responsabilita_genitoriale=True
        )
    ]
    if persona.utente_id:
        chi.append(persona)
    return chi


def indirizzi_famiglia(persona: Persona) -> list[str]:
    indirizzi: list[str] = []
    for p in famiglia(persona):
        email = _email(p)
        if email and email not in indirizzi:
            indirizzi.append(email)
    return indirizzi


def persone_staff(persona: Persona) -> list[Persona]:
    """The staff of the member's unit; the capigruppo when nobody there may act (DEC-385)."""

    def possono(incarichi) -> list[Persona]:
        return policy.chi_puo(
            (i.persona for i in incarichi.select_related("persona__utente")),
            lambda u: policy.puo_gestire_iscrizione_buonacaccia(u, persona),
        )

    unita = Appartenenza.objects.attive().filter(persona=persona).values("unita_id")
    staff = possono(
        Incarico.objects.attivi().filter(
            ruolo__in={RuoloIncarico.STAFF, RuoloIncarico.CAPO_UNITA}, unita_id__in=unita
        )
    )
    return staff or possono(Incarico.objects.attivi().filter(ruolo=RuoloIncarico.CAPOGRUPPO))


def indirizzi_staff(persona: Persona) -> list[str]:
    indirizzi: list[str] = []
    for chi in persone_staff(persona):
        email = _email(chi)
        if email and email not in indirizzi:
            indirizzi.append(email)
    return indirizzi


def _link(iscrizione: IscrizioneBuonaCaccia) -> str:
    return f"{settings.FRONTEND_URL}/eventi/{iscrizione.partecipazione.evento_id}"


def _invia(indirizzi: list[str], modello: str, valori: dict[str, str]) -> int:
    return invia(modello, valori, indirizzi)


def _cosa_serve(iscrizione: IscrizioneBuonaCaccia) -> list[str]:
    """What the family still has to do."""
    righe = []
    if servizi.liberatoria_mancante(iscrizione):
        if iscrizione.modo_liberatoria == ModoLiberatoria.APP:
            righe.append(
                "la liberatoria firmata dai genitori, da caricare nell'app entro il "
                f"{iscrizione.scadenza_della_liberatoria:%d/%m/%Y}"
            )
        else:
            righe.append(
                "la liberatoria firmata dai genitori, da consegnare allo staff entro il "
                f"{iscrizione.scadenza_della_liberatoria:%d/%m/%Y}"
            )
    if servizi.dettagli(iscrizione.partecipazione.evento).scheda and (
        servizi.risposte_mancanti(iscrizione) or not iscrizione.risposte_il
    ):
        righe.append("le risposte alla scheda dell'evento, nell'app")
    return righe


def iscritto(iscrizione: IscrizioneBuonaCaccia) -> int:
    persona = iscrizione.partecipazione.persona
    evento = iscrizione.partecipazione.evento
    righe = []
    serve = _cosa_serve(iscrizione)
    if serve:
        righe.append("Ci serve:\n" + "\n".join(f"- {r}" for r in serve))
    if iscrizione.quota_id:
        righe.append("Trovi nell'app anche la quota da versare al gruppo.")
    return _invia(
        indirizzi_famiglia(persona),
        "buonacaccia_iscrizione",
        {
            "Nome": persona.nome,
            "Evento": evento.titolo,
            "Data": f"{timezone.localtime(evento.inizio):%d/%m/%Y}",
            "Stato": iscrizione.get_stato_display().lower(),
            "Cosa serve": "\n\n".join(righe),
            "Link": _link(iscrizione),
        },
    )


def liberatoria_da_firmare(iscrizione: IscrizioneBuonaCaccia) -> int:
    persona = iscrizione.partecipazione.persona
    evento = iscrizione.partecipazione.evento
    return _invia(
        indirizzi_famiglia(persona),
        "liberatoria_da_firmare",
        {
            "Nome": persona.nome,
            "Evento": evento.titolo,
            "Scadenza": f"{iscrizione.scadenza_della_liberatoria:%d/%m/%Y}",
            "Link": _link(iscrizione),
        },
    )


def liberatoria_rigettata(iscrizione: IscrizioneBuonaCaccia) -> int:
    persona = iscrizione.partecipazione.persona
    evento = iscrizione.partecipazione.evento
    return _invia(
        indirizzi_famiglia(persona),
        "liberatoria_rigettata",
        {
            "Nome": persona.nome,
            "Evento": evento.titolo,
            "Motivo": iscrizione.motivo_rigetto,
            "Link": _link(iscrizione),
        },
    )


# --- Daily reminders ----------------------------------------------------------------------


def _passo(scadenza: date, oggi: date) -> str | None:
    """Which reminder is due: "2" in the two days before, "0" on the day."""
    if oggi == scadenza:
        return "0"
    if scadenza - timedelta(days=PREAVVISO) <= oggi < scadenza:
        return str(PREAVVISO)
    return None


AZIONI_STAFF = {
    "liberatoria": "caricare la liberatoria",
    "scheda": "compilare la scheda",
    "pagamento": "pagare la quota",
}


def _manca_allo_staff(iscrizione: IscrizioneBuonaCaccia) -> list[str]:
    return [AZIONI_STAFF[m] for m in servizi.mancanti(iscrizione)]


def promemoria(oggi: date) -> int:
    """One email per address, listing every registration with a deadline near."""
    allo_staff: dict[str, list[str]] = defaultdict(list)
    alla_famiglia: dict[str, list[str]] = defaultdict(list)
    inviati: list[tuple[IscrizioneBuonaCaccia, list[str]]] = []
    staff_da_notificare: dict[int, Persona] = {}
    famiglie_da_notificare: dict[int, Persona] = {}
    iscrizioni = IscrizioneBuonaCaccia.objects.filter(
        Q(stato__in=ATTIVE),
        partecipazione__evento__annullato_il__isnull=True,
        partecipazione__evento__inizio__date__gte=oggi,
    ).select_related("partecipazione__persona__utente", "partecipazione__evento")
    for iscrizione in iscrizioni:
        persona = iscrizione.partecipazione.persona
        evento = iscrizione.partecipazione.evento
        chi = f"{persona.cognome} {persona.nome}, {evento.titolo}"
        chiavi = []
        passo = _passo(iscrizione.scadenza, oggi)
        manca = _manca_allo_staff(iscrizione)
        if passo and manca and f"staff-scadenza-{passo}" not in iscrizione.promemoria:
            chiavi.append(f"staff-scadenza-{passo}")
            staff_da_notificare |= {p.pk: p for p in persone_staff(persona)}
            for indirizzo in indirizzi_staff(persona):
                allo_staff[indirizzo].append(
                    f"- {chi}: entro il {iscrizione.scadenza:%d/%m/%Y} su BuonaCaccia "
                    f"resta da {', '.join(manca)}"
                )
        passo = _passo(iscrizione.limite_cancellazione, oggi)
        if passo and f"staff-cancella-{passo}" not in iscrizione.promemoria:
            chiavi.append(f"staff-cancella-{passo}")
            staff_da_notificare |= {p.pk: p for p in persone_staff(persona)}
            for indirizzo in indirizzi_staff(persona):
                allo_staff[indirizzo].append(
                    f"- {chi}: il {iscrizione.limite_cancellazione:%d/%m/%Y} è l'ultimo "
                    "giorno per cancellare l'iscrizione senza perdere la quota"
                )
        passo = _passo(iscrizione.scadenza_della_liberatoria, oggi)
        serve = _cosa_serve(iscrizione)
        if (
            passo
            and servizi.liberatoria_mancante(iscrizione)
            and f"famiglia-{passo}" not in iscrizione.promemoria
        ):
            chiavi.append(f"famiglia-{passo}")
            famiglie_da_notificare |= {p.pk: p for p in famiglia(persona)}
            for indirizzo in indirizzi_famiglia(persona):
                alla_famiglia[indirizzo].append(
                    f"Per {persona.nome} ({evento.titolo}, {_link(iscrizione)}) ci serve:\n"
                    + "\n".join(f"- {r}" for r in serve)
                )
        if chiavi:
            inviati.append((iscrizione, chiavi))
    # No names: they show on a locked phone (DEC-345).
    notifica(
        "promemoria_quote",
        staff_da_notificare.values(),
        "Scadenze su BuonaCaccia",
        "/buonacaccia",
    )
    notifica(
        "promemoria_quote",
        famiglie_da_notificare.values(),
        "Iscrizione BuonaCaccia: manca qualcosa",
        "/",
    )
    quanti = 0
    for indirizzo, righe in allo_staff.items():
        quanti += _invia(
            [indirizzo],
            "buonacaccia_scadenze",
            {"Elenco": "\n".join(righe), "Link": f"{settings.FRONTEND_URL}/buonacaccia"},
        )
    for indirizzo, blocchi in alla_famiglia.items():
        quanti += _invia([indirizzo], "promemoria_liberatoria", {"Elenco": "\n\n".join(blocchi)})
    for iscrizione, chiavi in inviati:
        iscrizione.promemoria = {**iscrizione.promemoria, **{c: oggi.isoformat() for c in chiavi}}
        iscrizione.save(update_fields=["promemoria", "aggiornato_il"])
    return quanti


# --- BuonaCaccia's registration window (DEC-521) ------------------------------------------


def _frase_iscrizioni(d: EventoBuonaCaccia, oggi: date) -> tuple[str, list[str]]:
    """What is due today about the window, and the keys of the reminders it sends."""
    parti, chiavi = [], []
    if d.apertura_iscrizioni == oggi and f"apertura-{oggi}" not in d.promemoria:
        parti.append("si aprono oggi alle 09:00")
        chiavi.append(f"apertura-{oggi}")
    if d.chiusura_iscrizioni:
        passo = _passo(d.chiusura_iscrizioni, oggi)
        chiave = f"chiusura-{passo}-{d.chiusura_iscrizioni}"
        if passo and chiave not in d.promemoria:
            parti.append(
                "si chiudono oggi alle 09:00"
                if passo == "0"
                else f"si chiudono il {d.chiusura_iscrizioni:%d/%m/%Y} alle 09:00"
            )
            chiavi.append(chiave)
    return " e ".join(parti), chiavi


def _e_ragazzo(persona: Persona) -> bool:
    return (
        Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO)
        .exists()
    )


def _a_chi_da_iscrivere(
    d: EventoBuonaCaccia, voci: list[DaIscrivere], oggi: date
) -> list[tuple[Persona, list[DaIscrivere], bool]]:
    """Who is reminded of whom, and whether they may open the page «Da iscrivere». The
    families are not told: nobody is registered yet (DEC-565)."""

    def possono(persone) -> list[Persona]:
        return policy.chi_puo(persone, policy.puo_gestire_da_iscrivere)

    capi = da_iscrivere.capi_tra([v.persona for v in voci])
    scelti = possono(d.destinatari_promemoria.select_related("utente"))
    uscita = [(capo, voci, True) for capo in scelti]
    for v in voci:
        if v.persona_id not in capi:
            indicato = possono([v.capo_unita]) if v.capo_unita else []
            uscita += [(capo, [v], True) for capo in indicato or persone_staff(v.persona)]
        if v.persona_id in capi or not v.persona.e_minorenne(oggi):
            uscita.append((v.persona, [v], bool(possono([v.persona]))))
    return uscita


class _DaIscrivere:
    """The reminders about who is to be registered, gathered event by event: one email per
    address, each name once."""

    PAGINA = "/buonacaccia/da-iscrivere"

    def __init__(self) -> None:
        self.indirizzi: dict[str, str] = {}
        self.righe: dict[str, list[str]] = defaultdict(list)
        self.gestori: dict[int, Persona] = {}
        self.altri: dict[int, Persona] = {}
        self.con_pagina: set[str] = set()

    def aggiungi(self, d: EventoBuonaCaccia, voci: list[DaIscrivere], oggi: date, testa: str):
        nomi: dict[str, set[int]] = defaultdict(set)
        for persona, sue, gestisce in _a_chi_da_iscrivere(d, voci, oggi):
            (self.gestori if gestisce else self.altri)[persona.pk] = persona
            if not (email := _email(persona)):
                continue
            chiave = email.lower()
            self.indirizzi.setdefault(chiave, email)
            nomi[chiave].update(v.pk for v in sue)
            if gestisce:
                self.con_pagina.add(chiave)
        for chiave, pk in nomi.items():
            elenco = ", ".join(da_iscrivere.nome(v.persona) for v in voci if v.pk in pk)
            self.righe[chiave].append(
                f"{testa}. Da iscrivere: {elenco}. {settings.FRONTEND_URL}/eventi/{d.evento_id}"
            )

    def invia(self) -> int:
        # No names: they show on a locked phone (DEC-345).
        titolo = "Da iscrivere su BuonaCaccia"
        notifica("eventi", self.gestori.values(), titolo, self.PAGINA)
        altri = [p for pk, p in self.altri.items() if pk not in self.gestori]
        notifica("eventi", altri, titolo, "/buonacaccia")
        return sum(
            _invia(
                [self.indirizzi[chiave]],
                "buonacaccia_da_iscrivere",
                {
                    "Elenco": "\n".join(righe),
                    "Link": settings.FRONTEND_URL
                    + (self.PAGINA if chiave in self.con_pagina else "/buonacaccia"),
                },
            )
            for chiave, righe in self.righe.items()
        )


def promemoria_iscrizioni(oggi: date) -> int:
    """One email per address, listing every event whose window opens or closes; the events
    with people to register in an email of their own (DEC-565)."""
    preparati = _DaIscrivere()
    righe: dict[str, list[str]] = defaultdict(list)
    da_notificare: dict[int, Persona] = {}
    inviati: list[tuple[EventoBuonaCaccia, list[str]]] = []
    eventi = Evento.objects.filter(
        livello=Livello.ESTERNO,
        annullato_il__isnull=True,
        inizio__date__gte=oggi,
        buonacaccia__isnull=False,
        buonacaccia__archiviato_il__isnull=True,
    ).filter(
        Q(buonacaccia__apertura_iscrizioni=oggi)
        | Q(
            buonacaccia__chiusura_iscrizioni__gte=oggi,
            buonacaccia__chiusura_iscrizioni__lte=oggi + timedelta(days=PREAVVISO),
        )
    )
    for evento in eventi.select_related("buonacaccia"):
        d = evento.buonacaccia
        frase, chiavi = _frase_iscrizioni(d, oggi)
        if not chiavi:
            continue
        voci = list(
            evento.da_iscrivere.select_related("persona__utente", "capo_unita__utente").order_by(
                "persona__cognome", "persona__nome", "pk"
            )
        )
        aperte = [v for v in voci if v.aperta]
        if voci and not aperte:
            # All done. Not marked as sent: someone may still be added before the closing.
            continue
        inviati.append((d, chiavi))
        testa = (
            f"- {evento.titolo} (dal {timezone.localtime(evento.inizio):%d/%m/%Y}): "
            f"le iscrizioni su BuonaCaccia {frase}"
        )
        if aperte:
            preparati.aggiungi(d, aperte, oggi, testa)
            continue
        link = f"{settings.FRONTEND_URL}/eventi/{evento.pk}"
        per_staff: dict[int, list[str]] = defaultdict(list)
        staff: dict[int, Persona] = {}
        for persona in servizi.possono_iscriversi(evento):
            if persona.e_minorenne(oggi) or _e_ragazzo(persona):
                for capo in persone_staff(persona):
                    staff[capo.pk] = capo
                    per_staff[capo.pk].append(f"{persona.cognome} {persona.nome}")
            if not persona.e_minorenne(oggi):
                da_notificare[persona.pk] = persona
                email = _email(persona)
                if email:
                    righe[email].append(f"{testa}. Puoi iscriverti anche tu: {link}")
        for pk, capo in staff.items():
            da_notificare[pk] = capo
            email = _email(capo)
            if email:
                righe[email].append(
                    f"{testa}. Possono iscriversi: {', '.join(per_staff[pk])}. {link}"
                )
    # No names: they show on a locked phone (DEC-345).
    notifica("eventi", da_notificare.values(), "Iscrizioni su BuonaCaccia", "/buonacaccia")
    quanti = 0
    for indirizzo, elenco in righe.items():
        quanti += _invia(
            [indirizzo],
            "buonacaccia_iscrizioni",
            {"Elenco": "\n".join(elenco), "Link": f"{settings.FRONTEND_URL}/buonacaccia"},
        )
    # Last: they go out at once, and a mail server that is down must not stop the others,
    # which wait in the queue.
    quanti += preparati.invia()
    for d, chiavi in inviati:
        d.promemoria = {**d.promemoria, **{c: oggi.isoformat() for c in chiavi}}
        d.save(update_fields=["promemoria", "aggiornato_il"])
    return quanti
