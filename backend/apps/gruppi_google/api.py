"""The mailing lists (DEC-558): their management (capigruppo and technical administrator), each
one's own choices, the addresses for the unit's staff. Online only."""

from datetime import datetime

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Router, Schema, Status
from ninja.errors import HttpError
from ninja.throttling import AnonRateThrottle, AuthRateThrottle

from apps.accounts.senza_email import e_interno
from apps.anagrafica.models import Persona
from apps.impostazioni import funzioni
from apps.organizzazione.models import BRANCA_DEL_TIPO, Branca, TipoUnita, Unita
from apps.permessi import policy

from . import membri, nuovo_indirizzo, servizi
from .google import ErroreGoogle, Google, configurato
from .models import (
    PER_CHI_LEGGE,
    Ambito,
    Configurazione,
    Lista,
    Prefisso,
    SceltaPersona,
    TipoLista,
    Uscita,
)

router = Router(tags=["gruppi Google"])


class _Conferme(AuthRateThrottle):
    """Each new address receives an email: not many from the same account."""

    scope = "mailing_list_conferme"


class _Assistenza(AuthRateThrottle):
    scope = "mailing_list_assistenza"


class _Aperture(AnonRateThrottle):
    scope = "mailing_list_aperture"


def _richiedi_gestione(user) -> None:
    funzioni.richiedi(funzioni.GRUPPI_GOOGLE)
    if not policy.puo_gestire_gruppi_google(user):
        raise HttpError(403, "Le mailing list le gestiscono i capigruppo.")


def _errore(errore: Exception) -> HttpError:
    if isinstance(errore, ValidationError):
        return HttpError(422, " ".join(errore.messages))
    return HttpError(422, str(errore))


def _nome(persona: Persona) -> str:
    return f"{persona.nome} {persona.cognome}"


# --- The lists --------------------------------------------------------------------------------


class ListaOut(Schema):
    # None: never chosen.
    id: int | None
    tipo: str
    nome: str
    scelta: bool = False
    indirizzo: str = ""
    collegata: bool = False
    aggiornata_il: datetime | None = None
    problema: str = ""
    da_riconfermare: bool = False
    membri: int = 0
    senza_indirizzo: int = 0
    rifiutati: int = 0


class PrefissoOut(Schema):
    id: int | None
    ambito: str
    unita_id: int | None
    nome: str
    prefisso: str
    # The unit was archived, or the two are no longer linked: only to be removed.
    superato: bool = False
    liste: list[ListaOut]


class GruppiOut(Schema):
    configurato: bool
    dominio: str
    proprietario: str
    in_corso: bool
    prefissi: list[PrefissoOut]


def _lista_out(tipo: TipoLista, lista: Lista | None) -> dict:
    if lista is None:
        return {"id": None, "tipo": tipo, "nome": tipo.label}
    dati = {
        "id": lista.pk,
        "tipo": tipo,
        "nome": tipo.label,
        "scelta": lista.scelta,
        "indirizzo": lista.indirizzo,
        "collegata": lista.collegata_il is not None,
        "aggiornata_il": lista.aggiornata_il,
        "problema": lista.problema,
        "da_riconfermare": lista.da_riconfermare,
    }
    if lista.scelta:
        righe = list(lista.membri.all())
        dati["membri"] = sum(not r.rifiutato for r in righe)
        dati["rifiutati"] = sum(r.rifiutato for r in righe)
        dati["senza_indirizzo"] = len(membri.previsti(lista).senza_indirizzo)
    return dati


def _prefisso_out(ambito: str, unita: Unita | None, voce: Prefisso | None, nome: str) -> dict:
    liste = {x.tipo: x for x in voce.liste.all()} if voce else {}
    return {
        "id": voce.pk if voce else None,
        "ambito": ambito,
        "unita_id": unita.pk if unita else None,
        "nome": nome,
        "prefisso": voce.prefisso if voce else "",
        "liste": [_lista_out(t, liste.get(t)) for t in servizi.tipi_possibili(ambito, unita)],
    }


def _gruppi() -> dict:
    conf = Configurazione.carica()
    prefissi = [
        _prefisso_out(a, None, servizi.trova_prefisso(a), a.label)
        for a in (Ambito.COCA, Ambito.GENITORI)
    ]
    unita = list(
        Unita.objects.filter(attiva=True, archiviata_il__isnull=True)
        .exclude(tipo=TipoUnita.COMUNITA_CAPI)
        .select_related("collegata_a")
        .order_by("pk")
    )
    for u in unita:
        if u.collegata_a_id and u.pk < u.collegata_a_id:
            voce = servizi.trova_prefisso(Ambito.COPPIA, u)
            prefissi.append(_prefisso_out(Ambito.COPPIA, u, voce, f"{u} e {u.collegata_a}"))
        voce = servizi.trova_prefisso(Ambito.UNITA, u)
        prefissi.append(_prefisso_out(Ambito.UNITA, u, voce, str(u)))
    mostrati = [p["id"] for p in prefissi if p["id"]]
    for voce in Prefisso.objects.exclude(pk__in=mostrati).filter(liste__scelta=True).distinct():
        prefissi.append(
            _prefisso_out(voce.ambito, voce.unita, voce, voce.nome) | {"superato": True}
        )
    return {
        "configurato": configurato(),
        "dominio": conf.dominio,
        "proprietario": conf.proprietario,
        "in_corso": servizi.in_corso(),
        "prefissi": prefissi,
    }


@router.get("/gruppi-google", response=GruppiOut)
def gruppi(request):
    _richiedi_gestione(request.auth)
    return _gruppi()


class ConfigurazioneIn(Schema):
    dominio: str
    proprietario: str


@router.put("/gruppi-google/configurazione", response=GruppiOut)
def configura(request, dati: ConfigurazioneIn):
    _richiedi_gestione(request.auth)
    try:
        with transaction.atomic():
            servizi.configura(dati.dominio, dati.proprietario)
    except ValidationError as errore:
        raise _errore(errore) from errore
    servizi.in_sottofondo(servizi.aggiorna_tutte)
    return _gruppi()


class EsitoOut(Schema):
    ok: bool
    messaggio: str


@router.post("/gruppi-google/controlla", response=EsitoOut)
def controlla(request):
    _richiedi_gestione(request.auth)
    ok, messaggio = servizi.controlla()
    return {"ok": ok, "messaggio": messaggio}


class PrefissoIn(Schema):
    ambito: Ambito
    unita_id: int | None = None
    prefisso: str
    liste: list[TipoLista]


@router.put("/gruppi-google/prefissi", response=GruppiOut)
def imposta_prefisso(request, dati: PrefissoIn):
    _richiedi_gestione(request.auth)
    unita = get_object_or_404(Unita, pk=dati.unita_id) if dati.unita_id else None
    try:
        servizi.imposta(dati.ambito, unita, dati.prefisso, dati.liste)
    except ValidationError as errore:
        raise _errore(errore) from errore
    return _gruppi()


@router.delete("/gruppi-google/prefissi/{prefisso_id}", response=GruppiOut)
def togli_prefisso(request, prefisso_id: int):
    """The groups stay on Google: the app only stops following them."""
    _richiedi_gestione(request.auth)
    get_object_or_404(Prefisso, pk=prefisso_id).delete()
    return _gruppi()


class ChiOut(Schema):
    nomi: list[str]
    indirizzo: str = ""
    gestore: bool = False


class EsceOut(Schema):
    indirizzo: str
    nomi: list[str]
    # Another group inside this one.
    gruppo: bool


class AnteprimaOut(Schema):
    indirizzo: str
    nome: str
    # False: it will be created.
    esiste: bool
    entrano: list[ChiOut]
    escono: list[EsceOut]
    restano: list[ChiOut]
    senza_indirizzo: list[str]
    usciti: list[str]


def _scelta(lista_id: int) -> Lista:
    return get_object_or_404(
        Lista.objects.select_related("prefisso__unita", "prefisso__altra_unita"),
        pk=lista_id,
        scelta=True,
    )


@router.get("/gruppi-google/liste/{lista_id}/anteprima", response=AnteprimaOut)
def anteprima(request, lista_id: int):
    _richiedi_gestione(request.auth)
    lista = _scelta(lista_id)
    try:
        c = servizi.confronta(lista, Google())
    except ErroreGoogle as errore:
        raise _errore(errore) from errore

    def chi(atteso: membri.Atteso) -> dict:
        return {
            "nomi": [_nome(p.persona) for p in atteso.posti],
            "indirizzo": atteso.indirizzo,
            "gestore": atteso.ruolo == "MANAGER",
        }

    indirizzi = [m.email for m in c.escono if m.email]
    nomi: dict[str, list[str]] = {}
    for p in Persona.objects.filter(email__in=indirizzi):
        nomi.setdefault(p.email.lower(), []).append(_nome(p))
    return {
        "indirizzo": lista.indirizzo,
        "nome": lista.nome,
        "esiste": c.esiste,
        "entrano": [chi(a) for a in c.entrano],
        "escono": [
            {
                "indirizzo": m.email or m.id,
                "nomi": nomi.get(m.email, []),
                "gruppo": m.tipo == "GROUP",
            }
            for m in c.escono
        ],
        "restano": [chi(c.previsti.attesi[i]) for i in c.presenti],
        "senza_indirizzo": [_nome(p) for p in c.previsti.senza_indirizzo],
        "usciti": [_nome(p) for p in c.previsti.usciti],
    }


class ConfermaIn(Schema):
    # The addresses the preview showed as leaving.
    escono: list[str]


@router.post("/gruppi-google/liste/{lista_id}/conferma", response=GruppiOut)
def conferma(request, lista_id: int, dati: ConfermaIn):
    _richiedi_gestione(request.auth)
    try:
        servizi.collega(_scelta(lista_id), dati.escono)
    except (ValidationError, ErroreGoogle) as errore:
        raise _errore(errore) from errore
    return _gruppi()


# --- Everyone's address -----------------------------------------------------------------------


class NellaLista(Schema):
    id: int
    nome: str
    indirizzo: str
    # DA_CONFERMARE (the list itself), DENTRO, IN_ARRIVO, USCITO, RIFIUTATO, SENZA_INDIRIZZO
    stato: str
    da_google: bool = False
    # As a parent or an R/S: they may leave it.
    puo_uscire: bool = False


class PersonaListe(Schema):
    persona_id: int
    nome: str
    chi: list[str]
    indirizzo: str
    # APP, PERSONA, ASSISTENZA; empty with no address.
    origine: str
    indirizzo_app: str
    riceve: bool
    # A new one, not used until its mailbox confirms it.
    in_attesa: str = ""
    modificata_da: str = ""
    modificata_il: datetime | None = None
    liste: list[NellaLista]


class _Elenco:
    """The lists chosen and who is in each, read once."""

    def __init__(self) -> None:
        self.dominio = Configurazione.carica().dominio
        self.capi = membri.capi_attivi()
        self.liste = [
            x
            for x in Lista.objects.filter(scelta=True).select_related(
                "prefisso__unita", "prefisso__altra_unita"
            )
            if not membri.coppia_sciolta(x)
        ]
        self.posti = {x.pk: {p.persona.pk: p for p in membri.posti(x)} for x in self.liste}
        self.scelte = {
            s.persona_id: s for s in SceltaPersona.objects.select_related("modificata_da")
        }
        self.uscite = {(u.lista_id, u.persona_id): u for u in Uscita.objects.all()}
        self.righe = {x.pk: {r.indirizzo: r for r in x.membri.all()} for x in self.liste}

    def di(self, persona: Persona, chi: list[str]) -> dict:
        scelta = self.scelte.get(persona.pk)
        dell_app = membri.indirizzo_dell_app(persona, self.dominio, persona.pk in self.capi)
        proprio = scelta.indirizzo if scelta else ""
        indirizzo = proprio or dell_app
        origine = ("ASSISTENZA" if scelta.per_assistenza else "PERSONA") if proprio else ""
        dati = {
            "persona_id": persona.pk,
            "nome": _nome(persona),
            "chi": chi,
            "indirizzo": indirizzo,
            "origine": origine or ("APP" if dell_app else ""),
            "indirizzo_app": dell_app,
            "riceve": scelta.riceve if scelta else True,
            "in_attesa": nuovo_indirizzo.in_attesa(scelta),
            "liste": [
                self._stato(x, persona, indirizzo)
                for x in self.liste
                if persona.pk in self.posti[x.pk]
            ],
        }
        if scelta and scelta.per_assistenza and scelta.modificata_da:
            chi_e = policy.persona_di(scelta.modificata_da)
            dati["modificata_da"] = _nome(chi_e) if chi_e else scelta.modificata_da.email
            dati["modificata_il"] = scelta.aggiornato_il
        return dati

    def _stato(self, lista: Lista, persona: Persona, indirizzo: str) -> dict:
        uscita = self.uscite.get((lista.pk, persona.pk))
        riga = self.righe[lista.pk].get(indirizzo.lower())
        legge = self.posti[lista.pk][persona.pk].legge
        if uscita is not None and lista.tipo in PER_CHI_LEGGE:
            stato = "USCITO"
        elif lista.collegata_il is None:
            stato = "DA_CONFERMARE"
        elif not indirizzo:
            stato = "SENZA_INDIRIZZO"
        elif riga is None:
            stato = "IN_ARRIVO"
        else:
            stato = "RIFIUTATO" if riga.rifiutato else "DENTRO"
        return {
            "id": lista.pk,
            "nome": lista.nome,
            "indirizzo": lista.indirizzo,
            "stato": stato,
            "da_google": bool(uscita and uscita.da_google),
            "puo_uscire": legge and lista.tipo in PER_CHI_LEGGE,
        }


def _persone(solo: Persona | None = None) -> list[dict]:
    elenco = _Elenco()
    ragazzi = membri._ragazzi(None)
    unita_rs = [t for t, b in BRANCA_DEL_TIPO.items() if b == Branca.RS]
    rs = membri._ragazzi(list(Unita.objects.filter(tipo__in=unita_rs).values_list("pk", flat=True)))
    persone: dict[int, tuple[Persona, list[str]]] = {}

    def metti(quali, chi: str) -> None:
        for p in quali:
            persone.setdefault(p.pk, (p, []))[1].append(chi)

    metti(Persona.objects.filter(pk__in=elenco.capi).select_related("utente"), "capo")
    metti(membri._genitori(ragazzi), "genitore")
    metti(rs, "socio")
    for trovati in elenco.posti.values():
        for pk, posto in trovati.items():
            persone.setdefault(pk, (posto.persona, []))
    if solo is not None:
        persone = {solo.pk: persone[solo.pk]} if solo.pk in persone else {}
    ordinate = sorted(persone.values(), key=lambda v: (v[0].cognome.lower(), v[0].nome.lower()))
    return [elenco.di(p, chi) for p, chi in ordinate]


def _una_persona(persona: Persona) -> dict:
    trovate = _persone(persona)
    if not trovate:
        raise HttpError(404, "Questa persona non è tra capi, genitori e R/S del gruppo.")
    return trovate[0]


@router.get("/gruppi-google/persone", response=list[PersonaListe])
def persone(request):
    _richiedi_gestione(request.auth)
    return _persone()


def _indirizzo_valido(testo: str) -> str:
    indirizzo = testo.strip().lower()
    if not indirizzo:
        return ""
    try:
        validate_email(indirizzo)
    except ValidationError as errore:
        raise HttpError(422, "Controlla l'indirizzo: non è un'email valida.") from errore
    if e_interno(indirizzo):
        raise HttpError(422, "Scrivi un'email vera.")
    if (
        indirizzo == Configurazione.carica().proprietario.lower()
        or Lista.objects.filter(indirizzo__iexact=indirizzo).exists()
    ):
        raise HttpError(422, "Questo è un indirizzo del gruppo: scrivi quello della persona.")
    return indirizzo


def _salva_scelta(persona: Persona, user, per_assistenza: bool, indirizzo: str, **valori) -> None:
    """The app's address, or the one in use, counts at once; a new one after its confirmation."""
    scelta = SceltaPersona.objects.filter(persona=persona).first() or SceltaPersona(persona=persona)
    for campo, valore in valori.items():
        setattr(scelta, campo, valore)
    dell_app = membri.indirizzo_dell_app(
        persona, Configurazione.carica().dominio, persona.pk in membri.capi_attivi()
    )
    if indirizzo and indirizzo not in (scelta.indirizzo.lower(), dell_app):
        nuovo_indirizzo.chiedi(scelta, indirizzo, user, per_assistenza)
    else:
        if indirizzo != scelta.indirizzo.lower():
            # Whose the address is: a choice about the emails does not change it.
            scelta.per_assistenza = per_assistenza and bool(indirizzo)
            scelta.modificata_da = user
            scelta.indirizzo = indirizzo
            nuovo_indirizzo.annulla(scelta)
        scelta.save()
    servizi.in_sottofondo(servizi.aggiorna_tutte)


def _togli_attesa(persona: Persona) -> None:
    for scelta in SceltaPersona.objects.filter(persona=persona):
        nuovo_indirizzo.annulla(scelta)
        scelta.save()


class SegretoIn(Schema):
    segreto: str


@router.post(
    "/gruppi-google/indirizzo/conferma",
    response={204: None},
    auth=None,
    throttle=[_Aperture("60/h")],
)
def conferma_indirizzo(request, dati: SegretoIn):
    """From the page of the link, with its button: who opens it may have no account."""
    funzioni.richiedi(funzioni.GRUPPI_GOOGLE)
    if not nuovo_indirizzo.conferma(dati.segreto):
        raise HttpError(
            422,
            "Questo link non vale più: è scaduto, è già stato usato o è stato chiesto un altro "
            "indirizzo. Per averne uno nuovo scrivi di nuovo l'email nelle mailing list dell'app.",
        )
    servizi.in_sottofondo(servizi.aggiorna_tutte)
    return Status(204, None)


class IndirizzoIn(Schema):
    # Empty: back to the app's.
    indirizzo: str


@router.put(
    "/gruppi-google/persone/{persona_id}", response=PersonaListe, throttle=[_Assistenza("100/h")]
)
def scrivi_indirizzo(request, persona_id: int, dati: IndirizzoIn):
    """In the person's place, for assistance: only the register keeps it. A new address
    receives the link to confirm it, as when the person writes it."""
    _richiedi_gestione(request.auth)
    persona = get_object_or_404(Persona, pk=persona_id)
    _una_persona(persona)
    _salva_scelta(persona, request.auth, True, indirizzo=_indirizzo_valido(dati.indirizzo))
    return _una_persona(persona)


class RimettiIn(Schema):
    # The person asked for it, also in words.
    richiesto: bool


@router.delete("/gruppi-google/persone/{persona_id}/in-attesa", response=PersonaListe)
def lascia_perdere(request, persona_id: int):
    _richiedi_gestione(request.auth)
    persona = get_object_or_404(Persona, pk=persona_id)
    _una_persona(persona)
    _togli_attesa(persona)
    return _una_persona(persona)


@router.post("/gruppi-google/persone/{persona_id}/liste/{lista_id}/rimetti", response=PersonaListe)
def rimetti(request, persona_id: int, lista_id: int, dati: RimettiIn):
    _richiedi_gestione(request.auth)
    if not dati.richiesto:
        raise HttpError(422, "Chi è uscito rientra solo se lo chiede: conferma la richiesta.")
    uscita = get_object_or_404(Uscita, lista_id=lista_id, persona_id=persona_id)
    persona = uscita.persona
    uscita.delete()
    servizi.in_sottofondo(servizi.aggiorna_tutte)
    return _una_persona(persona)


# --- One's own --------------------------------------------------------------------------------


class MieListe(PersonaListe):
    # Whether they may ask BuonaStrada to take this address.
    puo_buonastrada: bool


def _mia(request) -> Persona:
    funzioni.richiedi(funzioni.GRUPPI_GOOGLE)
    persona = policy.persona_di(request.auth)
    if persona is None:
        raise HttpError(404, "Il tuo account non è ancora collegato a una persona del gruppo.")
    return persona


def _mie(request, persona: Persona) -> dict:
    dati = _Elenco().di(persona, [])
    # A list nobody confirmed yet does not exist for its members.
    dati["liste"] = [x for x in dati["liste"] if x["stato"] != "DA_CONFERMARE"]
    diverso = dati["indirizzo"].lower() != (persona.email or "").lower()
    dati["puo_buonastrada"] = (
        dati["origine"] in ("PERSONA", "ASSISTENZA")
        and diverso
        and "email" in policy.campi_correggibili(request.auth, persona)
    )
    return dati


@router.get("/io/gruppi-google", response=MieListe)
def mie(request):
    return _mie(request, _mia(request))


class SceltaIn(Schema):
    indirizzo: str
    riceve: bool


@router.put("/io/gruppi-google", response=MieListe, throttle=[_Conferme("30/h")])
def scegli(request, dati: SceltaIn):
    persona = _mia(request)
    _salva_scelta(
        persona,
        request.auth,
        False,
        indirizzo=_indirizzo_valido(dati.indirizzo),
        riceve=dati.riceve,
    )
    return _mie(request, persona)


@router.delete("/io/gruppi-google/in-attesa", response=MieListe)
def rinuncia(request):
    persona = _mia(request)
    _togli_attesa(persona)
    return _mie(request, persona)


@router.post("/io/gruppi-google/buonastrada", response=MieListe)
def in_buonastrada(request):
    """Only when asked: the address also becomes the app's email, as a correction to forward."""
    from apps.anagrafica.servizi import EMAIL_NON_USABILE, EmailGiaUsata, correggi_campo

    persona = _mia(request)
    if not _mie(request, persona)["puo_buonastrada"]:
        raise HttpError(422, "Non c'è un indirizzo da mandare a BuonaStrada.")
    try:
        with transaction.atomic():
            correggi_campo(
                persona, "email", persona.scelta_gruppi_google.indirizzo, richiesta_da=request.auth
            )
    except ValidationError as errore:
        if isinstance(errore, EmailGiaUsata) and not policy.e_capo_censito(request.auth):
            errore = ValidationError(EMAIL_NON_USABILE)
        raise _errore(errore) from None
    persona.refresh_from_db()
    return _mie(request, persona)


@router.post("/io/gruppi-google/{lista_id}/{azione}", response=MieListe)
def esci_o_rientra(request, lista_id: int, azione: str):
    persona = _mia(request)
    lista = get_object_or_404(Lista, pk=lista_id, scelta=True, tipo__in=PER_CHI_LEGGE)
    if not any(p.persona.pk == persona.pk and p.legge for p in membri.posti(lista)):
        raise HttpError(404, "Non sei in questa mailing list.")
    if azione == "esci":
        Uscita.objects.get_or_create(lista=lista, persona=persona)
    elif azione == "rientra":
        for uscita in Uscita.objects.filter(lista=lista, persona=persona):
            uscita.delete()
    else:
        raise HttpError(404, "Pagina non trovata.")
    servizi.in_sottofondo(servizi.aggiorna_tutte)
    return _mie(request, persona)


# --- For the staff ----------------------------------------------------------------------------


class ListaUnita(Schema):
    nome: str
    indirizzo: str
    attiva: bool
    # Whom the emails do not reach.
    senza_indirizzo: list[str]
    rifiutati: list[str]


@router.get("/unita/{unita_id}/gruppi-google", response=list[ListaUnita])
def dell_unita(request, unita_id: int):
    funzioni.richiedi(funzioni.GRUPPI_GOOGLE)
    unita = get_object_or_404(Unita, pk=unita_id)
    if not policy.puo_vedere_gruppi_google(request.auth, unita):
        raise HttpError(403, "Le mailing list dell'unità le vede il suo staff.")
    liste = Lista.objects.filter(scelta=True).select_related(
        "prefisso__unita", "prefisso__altra_unita"
    )
    return [
        {
            "nome": lista.nome,
            "indirizzo": lista.indirizzo,
            "attiva": lista.aggiornata_il is not None,
            "senza_indirizzo": [_nome(p) for p in membri.previsti(lista).senza_indirizzo],
            "rifiutati": [
                _nome(r.persona)
                for r in lista.membri.filter(rifiutato=True).select_related("persona")
                if r.persona
            ],
        }
        for lista in liste
        if unita.pk in membri.unita_di(lista) and not membri.coppia_sciolta(lista)
    ]
