"""Registration requests: creation, approval, rejection (DEC-120…DEC-122)."""

import uuid
from dataclasses import dataclass
from datetime import date, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.accounts.servizi import email_nella_scheda
from apps.anagrafica.models import (
    ETICHETTE_CAMPI,
    Appartenenza,
    Persona,
    RelazioneTutela,
    RuoloAppartenenza,
    TipoTutela,
)
from apps.anagrafica.servizi import codice_fiscale_valido, nuovo_codice_provvisorio
from apps.core.anno import eta_in_data
from apps.core.models import FonteDato
from apps.core.nomi import controlla_nomi
from apps.impostazioni.email import invia
from apps.organizzazione.models import TipoUnita, Unita

from .models import (
    CAMPI_CONTATTO_OBBLIGATORI,
    CAMPI_SOCIO,
    CAMPI_SOCIO_OBBLIGATORI,
    DA_COMPLETARE,
    DIMENSIONE_MASSIMA,
    NON_RECEPITE,
    AllegatoIscrizione,
    CodiceIscrizione,
    RichiestaIscrizione,
    StatoIscrizione,
    tipo_file,
)

# The request of someone without an account yet waits here until sign-up.
CHIAVE_SESSIONE_ISCRIZIONE = "qdc_iscrizione"


@dataclass
class DatiIscrizione:
    nome: str
    cognome: str
    data_nascita: date
    codice_fiscale: str
    email: str = ""
    genitore_nome: str = ""
    genitore_cognome: str = ""
    genitore_codice_fiscale: str = ""
    # Since DEC-264, asked at once.
    sesso: str = ""
    luogo_nascita: str = ""
    responsabilita: str = ""
    genitore_cellulare: str = ""
    altro_nome: str = ""
    altro_cognome: str = ""
    altro_codice_fiscale: str = ""
    altro_cellulare: str = ""
    altro_email: str = ""

    def pulisci(self) -> DatiIscrizione:
        return DatiIscrizione(
            nome=self.nome.strip(),
            cognome=self.cognome.strip(),
            data_nascita=self.data_nascita,
            codice_fiscale=self.codice_fiscale.strip().upper(),
            email=self.email.strip().lower(),
            genitore_nome=self.genitore_nome.strip(),
            genitore_cognome=self.genitore_cognome.strip(),
            genitore_codice_fiscale=self.genitore_codice_fiscale.strip().upper(),
            sesso=self.sesso.strip().upper(),
            luogo_nascita=self.luogo_nascita.strip(),
            responsabilita=self.responsabilita.strip(),
            genitore_cellulare=self.genitore_cellulare.strip(),
            altro_nome=self.altro_nome.strip(),
            altro_cognome=self.altro_cognome.strip(),
            altro_codice_fiscale=self.altro_codice_fiscale.strip().upper(),
            altro_cellulare=self.altro_cellulare.strip(),
            altro_email=self.altro_email.strip().lower(),
        )


def _stessa_persona(codice: CodiceIscrizione, dati: DatiIscrizione) -> None:
    """A personal link from the waiting list is for one person only (DEC-261): the
    capi chose who joins."""
    proposti = codice.dati_proposti
    if not proposti:
        return
    # A parent's link to join the Co.Ca. (DEC-282, replaced by DEC-307): the ones sent
    # before still work until they expire.
    if proposti.get("codice_fiscale"):
        if dati.codice_fiscale.strip().upper() == proposti["codice_fiscale"]:
            return
        raise ValidationError(
            f"Questo link è per l'iscrizione di {proposti.get('nome')} {proposti.get('cognome')}: "
            "non si può usare per un'altra persona."
        )
    uguali = (
        dati.nome.strip().casefold() == proposti.get("nome", "").casefold()
        and dati.cognome.strip().casefold() == proposti.get("cognome", "").casefold()
        and dati.data_nascita.isoformat() == proposti.get("data_nascita")
    )
    if not uguali:
        raise ValidationError(
            f"Questo link è per l'iscrizione di {proposti.get('nome')} {proposti.get('cognome')}: "
            "non si può usare per un'altra persona."
        )


def prepara(codice: CodiceIscrizione, dati: DatiIscrizione) -> RichiestaIscrizione:
    """A validated, unsaved request (ValidationError otherwise)."""
    if not codice.valido:
        raise ValidationError("Il codice di iscrizione non è più valido.")
    _stessa_persona(codice, dati)
    controlla_nomi(
        dati.nome,
        dati.cognome,
        dati.genitore_nome,
        dati.genitore_cognome,
        dati.altro_nome,
        dati.altro_cognome,
    )
    richiesta = RichiestaIscrizione(codice=codice, unita=codice.unita, **vars(dati.pulisci()))
    richiesta.full_clean(exclude=["utente", "persona"])
    gia = Appartenenza.objects.attive().filter(
        unita=codice.unita, persona__codice_fiscale=richiesta.codice_fiscale
    )
    if gia.exists():
        raise ValidationError("Questa persona fa già parte dell'unità.")
    return richiesta


@transaction.atomic
def crea_richiesta(codice: CodiceIscrizione, dati: DatiIscrizione, utente) -> RichiestaIscrizione:
    codice = CodiceIscrizione.objects.select_for_update().get(pk=codice.pk)
    # An adult joins with their own account: its address is theirs. A child never gets
    # the parent's address (every account has its own email).
    minore = eta_in_data(dati.data_nascita, timezone.localdate()) < 18
    if not minore:
        dati = DatiIscrizione(**{**vars(dati), "email": utente.email})
    richiesta = prepara(codice, dati)
    richiesta.utente = utente
    richiesta.save()
    CodiceIscrizione.objects.filter(pk=codice.pk).update(usi=F("usi") + 1)
    return richiesta


def _persona(
    nome: str, cognome: str, codice_fiscale: str, account, **altri
) -> tuple[Persona, bool]:
    """The card with this codice fiscale, or a new one, and whether it is someone else's as
    far as the app knows: already there and not of `account`. Whoever writes a codice
    fiscale proves nothing: such a card gets no account, no data and no children from a
    registration (DEC-573)."""
    persona = Persona.objects.filter(codice_fiscale=codice_fiscale).first()
    if persona is None:
        persona = Persona.objects.create(
            nome=nome, cognome=cognome, codice_fiscale=codice_fiscale, **altri
        )
        return persona, False
    return persona, account is None or persona.utente_id != account.pk


@dataclass
class PersonaTrovata:
    """Someone named in a request whom the app already has, for who decides (DEC-573)."""

    ruolo: str  # SOCIO, GENITORE, ALTRO
    persona: Persona
    dati_diversi: bool
    # As a parent: linked to the member; can be linked, once accepted.
    collegata: bool = False
    collegabile: bool = False


def _diversi(persona: Persona, nome: str, cognome: str, data_nascita=None) -> bool:
    def pulito(testo: str) -> str:
        return " ".join(testo.casefold().split())

    return (
        pulito(persona.nome) != pulito(nome)
        or pulito(persona.cognome) != pulito(cognome)
        or bool(data_nascita and persona.data_nascita and persona.data_nascita != data_nascita)
    )


def persone_trovate(richiesta: RichiestaIscrizione) -> list[PersonaTrovata]:
    """Who in the request the app already knew, apart from the account that asked."""
    r = richiesta
    decisa = r.persona is not None
    scritte = [("SOCIO", r.codice_fiscale, r.persona, r.gia_socio, r.nome, r.cognome)]
    if r.per_minore:
        scritte += [
            (
                "GENITORE",
                r.genitore_codice_fiscale,
                r.persona_genitore,
                r.gia_genitore,
                r.genitore_nome,
                r.genitore_cognome,
            ),
            (
                "ALTRO",
                r.altro_codice_fiscale,
                r.persona_altro,
                r.gia_altro,
                r.altro_nome,
                r.altro_cognome,
            ),
        ]
    trovate = []
    for ruolo, codice_fiscale, scheda, gia, nome, cognome in scritte:
        if decisa:
            persona = scheda if gia or (ruolo != "SOCIO" and r.gia_socio) else None
        else:
            persona = (
                Persona.objects.filter(codice_fiscale=codice_fiscale)
                .exclude(utente__isnull=False, utente=r.utente)
                .first()
                if codice_fiscale
                else None
            )
        if persona is None:
            continue
        collegata = decisa and ruolo != "SOCIO" and _collegato(persona, r.persona)
        trovate.append(
            PersonaTrovata(
                ruolo=ruolo,
                persona=persona,
                dati_diversi=_diversi(
                    persona, nome, cognome, r.data_nascita if ruolo == "SOCIO" else None
                ),
                collegata=collegata,
                collegabile=decisa and ruolo != "SOCIO" and not collegata,
            )
        )
    return trovate


def _collegato(genitore: Persona, minore: Persona) -> bool:
    return RelazioneTutela.objects.filter(tutore=genitore, minore=minore).exists()


@transaction.atomic
def collega_genitore(richiesta: RichiestaIscrizione, ruolo: str) -> None:
    """A capo who checked confirms the parent named in the request (DEC-573): only now that
    card, whose account and data stay as they are, has the member among its children."""
    trovata = next((t for t in persone_trovate(richiesta) if t.ruolo == ruolo), None)
    if trovata is None or not trovata.collegabile:
        raise ValidationError("Non c'è nessun genitore da collegare.")
    tipo = {"UNICO_GENITORE": TipoTutela.UNICO_GENITORE, "TUTORE": TipoTutela.TUTORE}.get(
        richiesta.responsabilita, TipoTutela.GENITORE
    )
    RelazioneTutela.objects.create(tutore=trovata.persona, minore=richiesta.persona, tipo=tipo)
    aggiorna_stato(richiesta)


@transaction.atomic
def _completa(persona: Persona, valori: dict) -> None:
    """Fill in what the card does not have yet; never overwrite."""
    cambiati = [c for c, v in valori.items() if v and not getattr(persona, c)]
    for campo in cambiati:
        setattr(persona, campo, valori[campo])
    if cambiati:
        persona.save(update_fields=[*cambiati, "aggiornato_il"])


def _da_lista_attesa(socio: Persona, proposti: dict, *, sua_email: bool) -> None:
    """The data given on the waiting list (DEC-261) into the new member's card."""
    if not proposti:
        return
    valori = {c: proposti.get(c, "") for c in ("sesso", "luogo_nascita", "indirizzo", "comune")}
    valori |= {"provincia": proposti.get("provincia", ""), "cap": proposti.get("cap", "")}
    if proposti.get("da_se") and sua_email:
        valori["cellulare"] = proposti.get("telefono", "")
    _completa(socio, valori)


def riunioni_coca():
    """The meetings of the Co.Ca., where admissions are decided (DEC-480)."""
    from apps.eventi.models import Cerchia, Evento, Livello, TipoEvento

    return (
        Evento.objects.filter(
            tipo=TipoEvento.RIUNIONE,
            livello=Livello.UNITA,
            cerchia=Cerchia.TUTTI,
            unita__tipo=TipoUnita.COMUNITA_CAPI,
            annullato_il__isnull=True,
        )
        .distinct()
        .order_by("-inizio")
    )


def _delibera(richiesta: RichiestaIscrizione, delibera) -> None:
    if delibera is None:
        return
    if not riunioni_coca().filter(pk=delibera.pk).exists():
        raise ValidationError("Scegli una riunione della Co.Ca.")
    if delibera.inizio > timezone.now():
        raise ValidationError("La riunione della Co.Ca. deve essere già avvenuta.")
    richiesta.delibera = delibera


def metti_in_ordine_del_giorno(richiesta: RichiestaIscrizione, riunione) -> None:
    """A waiting request on the agenda of a Co.Ca. meeting (DEC-480): one line at the end."""
    from html import escape

    from apps.verbali.servizi import scrivi_ordine_del_giorno

    if richiesta.stato != StatoIscrizione.IN_ATTESA:
        raise ValidationError("Questa richiesta è già stata decisa.")
    if not riunioni_coca().filter(pk=riunione.pk).exists():
        raise ValidationError("Scegli una riunione della Co.Ca.")
    riga = f"Iscrizione di {richiesta.nome} {richiesta.cognome} a {richiesta.unita}"
    if riga in riunione.ordine_del_giorno:
        return
    scrivi_ordine_del_giorno(riunione, f"{riunione.ordine_del_giorno}<p>{escape(riga)}</p>")


def _quote_da_pagare(socio: Persona) -> str:
    """The fees of the year to pay, with amount and due date (DEC-481), in words."""
    from apps.core.euro import euro
    from apps.quote.models import Quota
    from apps.quote.servizi import emetti_tutte

    emetti_tutte()  # idempotent: the new member's fees of the year, as the daily run does
    righe = [
        f"{q.descrizione}: {euro(q.residuo)} entro il {q.scadenza.strftime('%d/%m/%Y')}"
        for q in Quota.objects.valide().filter(persona=socio).select_related("tipo")
        if q.residuo > 0
    ]
    return "; ".join(righe) or "nessuna per ora"


@transaction.atomic
def approva(richiesta: RichiestaIscrizione, utente, scadenza: date, delibera=None) -> Persona:
    """The member enters the unit with a provisional codice socio; the family completes
    the data and the forms by `scadenza`. `delibera`: the Co.Ca. meeting that decided it.
    All of it or nothing."""
    # One decision at a time: who comes second finds it already decided.
    richiesta.refresh_from_db(from_queryset=RichiestaIscrizione.objects.select_for_update())
    _delibera(richiesta, delibera)
    if richiesta.stato != StatoIscrizione.IN_ATTESA:
        raise ValidationError("Questa richiesta è già stata decisa.")
    if scadenza < date.today():
        raise ValidationError("La scadenza per completare non può essere nel passato.")
    account = richiesta.utente
    socio, richiesta.gia_socio = _persona(
        richiesta.nome,
        richiesta.cognome,
        richiesta.codice_fiscale,
        account,
        data_nascita=richiesta.data_nascita,
        email=richiesta.email,
    )
    if not socio.codice_socio:
        socio.codice_socio = nuovo_codice_provvisorio()
        socio.save(update_fields=["codice_socio", "aggiornato_il"])
    proposti = richiesta.codice.dati_proposti if richiesta.codice else {}
    if not richiesta.gia_socio:
        _completa(socio, {"sesso": richiesta.sesso, "luogo_nascita": richiesta.luogo_nascita})
        _da_lista_attesa(socio, proposti, sua_email=not richiesta.per_minore)
    if richiesta.per_minore:
        genitore, richiesta.gia_genitore = _persona(
            richiesta.genitore_nome,
            richiesta.genitore_cognome,
            richiesta.genitore_codice_fiscale,
            account,
            email=account.email if account else "",
        )
        richiesta.persona_genitore = genitore
        # Two people the app did not know, or the parent with their own account: linked. In
        # any other case a capo does it (collega_genitore).
        if not (richiesta.gia_genitore or richiesta.gia_socio):
            RelazioneTutela.objects.get_or_create(
                tutore=genitore, minore=socio, defaults={"tipo": TipoTutela.GENITORE}
            )
        if not richiesta.gia_genitore:
            _completa(genitore, {"cellulare": richiesta.genitore_cellulare})
            if proposti and not proposti.get("da_se"):
                _completa(genitore, {"cellulare": proposti.get("telefono", "")})
        titolare, noto = genitore, richiesta.gia_genitore
    else:
        titolare, noto = socio, richiesta.gia_socio
    libero = account is not None and not Persona.objects.filter(utente=account).exists()
    if libero and not noto and titolare.utente_id is None:
        titolare.utente = account
        titolare.save(update_fields=["utente", "aggiornato_il"])
        email_nella_scheda(titolare, account)
    unita = richiesta.unita
    ruolo = (
        RuoloAppartenenza.CAPO
        if unita.tipo == TipoUnita.COMUNITA_CAPI
        else RuoloAppartenenza.RAGAZZO
    )
    if not Appartenenza.objects.attive().filter(persona=socio, unita=unita).exists():
        Appartenenza.objects.create(
            persona=socio,
            unita=unita,
            ruolo=ruolo,
            data_inizio=timezone.localdate(),
            fonte=FonteDato.APP,
        )
    richiesta.stato = StatoIscrizione.APPROVATA
    richiesta.persona = socio
    richiesta.decisa_il = timezone.now()
    richiesta.decisa_da = utente
    richiesta.scadenza_completamento = scadenza
    richiesta.save()
    if richiesta.per_minore and richiesta.responsabilita:
        _responsabilita_dalla_richiesta(richiesta)
    if proposti:  # in the card now: the copy on the code goes (DEC-263)
        richiesta.codice.dati_proposti = {}
        richiesta.codice.save(update_fields=["dati_proposti", "aggiornato_il"])
    aggiorna_stato(richiesta)  # someone already known to the app may need nothing more
    _scrivi(
        richiesta,
        "iscrizione_accolta",
        {
            "Nome": richiesta.nome,
            "Unità": str(unita),
            "Scadenza": scadenza.strftime("%d/%m/%Y"),
            "Link": f"{settings.FRONTEND_URL}/mia-iscrizione",
            # Never the fees of someone the app already knew to who only wrote their code.
            "Quote": "chiedi ai capi" if richiesta.gia_socio else _quote_da_pagare(socio),
            "Link quote": f"{settings.FRONTEND_URL}/mie-quote",
        },
    )
    return socio


def giorni_per_decidere(richiesta: RichiestaIscrizione, oggi: date | None = None) -> int:
    """Days left to answer, counted from the request (DEC-359); negative past the term."""
    from apps.documenti.criteri import GIORNI_PER_DECIDERE

    giorno = timezone.localtime(richiesta.creato_il).date()
    return (giorno + timedelta(days=GIORNI_PER_DECIDERE) - (oggi or timezone.localdate())).days


@transaction.atomic
def rifiuta(richiesta: RichiestaIscrizione, utente, motivo: str, delibera=None) -> None:
    # One decision at a time: who comes second finds it already decided.
    richiesta.refresh_from_db(from_queryset=RichiestaIscrizione.objects.select_for_update())
    _delibera(richiesta, delibera)
    if richiesta.stato != StatoIscrizione.IN_ATTESA:
        raise ValidationError("Questa richiesta è già stata decisa.")
    if not motivo.strip():
        raise ValidationError("Scrivi il motivo: lo legge chi ha chiesto l'iscrizione.")
    richiesta.stato = StatoIscrizione.RIFIUTATA
    richiesta.motivo_rifiuto = motivo.strip()
    richiesta.decisa_il = timezone.now()
    richiesta.decisa_da = utente
    richiesta.save()
    _scrivi(
        richiesta,
        "iscrizione_rifiutata",
        {"Nome": richiesta.nome, "Unità": str(richiesta.unita), "Motivo": richiesta.motivo_rifiuto},
    )


def _scrivi(richiesta: RichiestaIscrizione, modello: str, valori: dict[str, str]) -> None:
    """Once what it says is saved."""
    if richiesta.utente is None or not richiesta.utente.email:
        return
    indirizzo = richiesta.utente.email
    transaction.on_commit(lambda: invia(modello, valori, [indirizzo]))


def in_sessione(request) -> tuple[CodiceIscrizione, DatiIscrizione] | None:
    """The code and data kept in this browser session, if still valid."""
    salvata = request.session.get(CHIAVE_SESSIONE_ISCRIZIONE) if request else None
    if not salvata:
        return None
    codice = CodiceIscrizione.objects.filter(codice=salvata["codice"]).first()
    if codice is None or not codice.valido:
        return None
    dati = dict(salvata["dati"], data_nascita=date.fromisoformat(salvata["dati"]["data_nascita"]))
    return codice, DatiIscrizione(**dati)


def richiesta_da_sessione(request, utente) -> RichiestaIscrizione | None:
    """Sign-up through a registration code: the waiting request becomes real."""
    salvata = in_sessione(request)
    if salvata is None:
        return None
    request.session.pop(CHIAVE_SESSIONE_ISCRIZIONE, None)
    try:
        return crea_richiesta(*salvata, utente)
    except ValidationError:
        return None  # e.g. the code was used meanwhile: the account stays, without request


# --- Completion (DEC-124, DEC-125) ----------------------------------------------------


def genitore(richiesta: RichiestaIscrizione) -> Persona | None:
    """The parent who asked for a minor."""
    return richiesta.persona_genitore if richiesta.per_minore else None


def altro_genitore(richiesta: RichiestaIscrizione) -> Persona | None:
    """The other parent or guardian of a minor, when the family declared both."""
    return richiesta.persona_altro if richiesta.per_minore else None


def _dati_mancanti(persona: Persona, campi: dict[str, str]) -> list[str]:
    return [etichetta for campo, etichetta in campi.items() if not getattr(persona, campo)]


def mancanti(richiesta: RichiestaIscrizione) -> list[str]:
    """What is still missing to complete the registration, in words."""
    socio = richiesta.persona
    if socio is None:
        return []
    voci = []
    if not richiesta.gia_socio:  # else the card is the capi's to keep, as for every member
        obbligatori = [*CAMPI_SOCIO_OBBLIGATORI]
        if richiesta.contatti_obbligatori:
            obbligatori += CAMPI_CONTATTO_OBBLIGATORI
        voci = [ETICHETTE_CAMPI[c] for c in obbligatori if not getattr(socio, c)]
    padre_o_madre = genitore(richiesta)
    if padre_o_madre is not None and not _collegato(padre_o_madre, socio):
        voci.append("Conferma del genitore da parte dei capi")
    if padre_o_madre is not None and not richiesta.gia_socio:
        if not richiesta.gia_genitore:
            voci += [
                f"{v} del genitore"
                for v in _dati_mancanti(padre_o_madre, {"cellulare": "Cellulare", "email": "Email"})
            ]
        if richiesta.genitore_unico is None:
            voci.append("Genitore singolo o entrambi i genitori")
        elif not richiesta.genitore_unico:
            altro = altro_genitore(richiesta)
            if altro is None:
                voci.append("Dati dell'altro genitore")
            elif richiesta.gia_altro:
                if not _collegato(altro, socio):
                    voci.append("Conferma dell'altro genitore da parte dei capi")
            else:
                voci += [
                    f"{v} dell'altro genitore"
                    for v in _dati_mancanti(
                        altro,
                        {
                            "codice_fiscale": "Codice fiscale",
                            "cellulare": "Cellulare",
                            "email": "Email",
                        },
                    )
                ]
    if not richiesta.allegati.exists():
        voci.append("Moduli firmati da caricare")
    elif richiesta.moduli_verificati_il is None:
        voci.append("Verifica dei moduli da parte dei capi")
    # The privacy is AGESCI's form, filled in by the app (DEC-447).
    from apps.privacy.servizi import stato as stato_privacy

    privacy = stato_privacy(socio).stato
    if privacy == "MANCANTE":
        voci.append("Modulo privacy firmato da caricare")
    elif privacy == "DA_VERIFICARE":
        voci.append("Verifica del modulo privacy da parte dei capi")
    return voci


def aggiorna_stato(richiesta: RichiestaIscrizione) -> None:
    """Complete when nothing is missing; a suspended account is active again."""
    if richiesta.stato in DA_COMPLETARE and not mancanti(richiesta):
        richiesta.stato = StatoIscrizione.COMPLETATA
        richiesta.completata_il = timezone.now()
        richiesta.save(update_fields=["stato", "completata_il", "aggiornato_il"])


@transaction.atomic
def completa(richiesta: RichiestaIscrizione, dati: dict) -> None:
    """Write the remaining BuonaStrada data. They are not corrections: BuonaStrada has
    no record of this member yet."""
    if richiesta.stato not in DA_COMPLETARE:
        raise ValidationError("Questa iscrizione non è da completare.")
    if richiesta.gia_socio:
        raise ValidationError("I dati di questa iscrizione li completano i capi dell'unità.")
    socio = richiesta.persona
    for campo in CAMPI_SOCIO:
        if campo in dati:
            setattr(socio, campo, (dati[campo] or "").strip())
    socio.provincia = socio.provincia.upper()
    socio.email = socio.email.lower()
    padre_o_madre = genitore(richiesta)
    # The address of a card not theirs is not confirmed nor denied: the account's is enough.
    sua = (richiesta.utente.email if richiesta.utente else "") if richiesta.gia_genitore else None
    if sua is None and padre_o_madre is not None:
        sua = padre_o_madre.email
    if socio.email and sua and socio.email == sua.lower():
        raise ValidationError("L'email del socio deve essere sua, non quella del genitore.")
    if socio.cap and not (socio.cap.isdigit() and len(socio.cap) == 5):
        raise ValidationError("Il CAP ha 5 cifre.")
    if socio.provincia and not (socio.provincia.isalpha() and len(socio.provincia) == 2):
        raise ValidationError("La provincia è la sigla di 2 lettere (es. AV).")
    altri = [f.name for f in Persona._meta.fields if f.name not in CAMPI_SOCIO]
    socio.full_clean(exclude=altri)
    socio.save()
    if padre_o_madre is not None:
        if "cellulare_genitore" in dati and not richiesta.gia_genitore:
            padre_o_madre.cellulare = (dati["cellulare_genitore"] or "").strip()
            padre_o_madre.save(update_fields=["cellulare", "aggiornato_il"])
        if dati.get("genitore_unico") is not None:
            _genitori(
                richiesta, padre_o_madre, bool(dati["genitore_unico"]), dati.get("altro_genitore")
            )
    aggiorna_stato(richiesta)


def _genitori(richiesta, chi_iscrive: Persona, unico: bool, altro: dict | None) -> None:
    """One parent with exclusive custody, or both: as BuonaStrada records them."""
    socio = richiesta.persona
    richiesta.genitore_unico = unico
    richiesta.save(update_fields=["genitore_unico", "aggiornato_il"])
    RelazioneTutela.objects.filter(tutore=chi_iscrive, minore=socio).update(
        tipo=TipoTutela.UNICO_GENITORE if unico else TipoTutela.GENITORE
    )
    if unico or not altro:
        return
    codice_fiscale = (altro.get("codice_fiscale") or "").strip().upper()
    if not codice_fiscale_valido(codice_fiscale):
        raise ValidationError("Il codice fiscale dell'altro genitore non è valido.")
    if codice_fiscale in {chi_iscrive.codice_fiscale, socio.codice_fiscale}:
        raise ValidationError("Il codice fiscale dell'altro genitore è già usato qui.")
    nome, cognome = (altro.get("nome") or "").strip(), (altro.get("cognome") or "").strip()
    if not (nome and cognome):
        raise ValidationError("Scrivi nome e cognome dell'altro genitore.")
    # What the family wrote stays on the request: it is all it reads back about someone the
    # app already knew.
    contatti = {c: (altro.get(c) or "").strip() for c in ("cellulare", "email")}
    contatti["email"] = contatti["email"].lower()
    richiesta.altro_nome, richiesta.altro_cognome = nome, cognome
    richiesta.altro_codice_fiscale = codice_fiscale
    richiesta.altro_cellulare, richiesta.altro_email = contatti["cellulare"], contatti["email"]
    precedente, gia_precedente = richiesta.persona_altro, richiesta.gia_altro
    if precedente is not None and precedente.codice_fiscale == codice_fiscale:
        persona, noto = precedente, gia_precedente
    else:
        persona, noto = _persona(nome, cognome, codice_fiscale, richiesta.utente)
        # Only a link this registration made may go: never one that was there, or that a
        # capo confirmed.
        if precedente is not None and not gia_precedente:
            RelazioneTutela.objects.filter(tutore=precedente, minore=socio).delete()
    richiesta.persona_altro, richiesta.gia_altro = persona, noto
    richiesta.save()
    if noto:
        return
    # Contacts as given by the family, unless BuonaStrada's are there already.
    for campo, valore in contatti.items():
        if valore and not getattr(persona, campo):
            setattr(persona, campo, valore)
    persona.full_clean(exclude=[f.name for f in Persona._meta.fields if f.name not in ("email",)])
    persona.save()
    RelazioneTutela.objects.get_or_create(
        tutore=persona, minore=socio, defaults={"tipo": TipoTutela.GENITORE}
    )


def _responsabilita_dalla_richiesta(richiesta: RichiestaIscrizione) -> None:
    """At the approval, who holds the parental responsibility as the family said at the
    request (DEC-264): the other parent, or one parent, or a guardian."""
    chi_iscrive = genitore(richiesta)
    if chi_iscrive is None or richiesta.gia_socio:
        return  # who holds it for a member already known is not for this request to say
    if richiesta.responsabilita == "TUTORE":
        richiesta.genitore_unico = True
        richiesta.save(update_fields=["genitore_unico", "aggiornato_il"])
        RelazioneTutela.objects.filter(tutore=chi_iscrive, minore=richiesta.persona).update(
            tipo=TipoTutela.TUTORE
        )
        return
    altro = None
    if richiesta.responsabilita == "GENITORI":
        altro = {
            "nome": richiesta.altro_nome,
            "cognome": richiesta.altro_cognome,
            "codice_fiscale": richiesta.altro_codice_fiscale,
            "cellulare": richiesta.altro_cellulare,
            "email": richiesta.altro_email,
        }
    _genitori(richiesta, chi_iscrive, richiesta.responsabilita == "UNICO_GENITORE", altro)


def persone_sospese(utente) -> set[int]:
    """Members whose registration from this account passed its deadline incomplete:
    the family no longer sees them until it completes (DEC-125)."""
    return set(
        RichiestaIscrizione.objects.filter(
            utente=utente, stato=StatoIscrizione.SOSPESA, persona__isnull=False
        ).values_list("persona_id", flat=True)
    )


# --- Signed forms --------------------------------------------------------------------

CONSENSI = ("consenso_iscrizione", "consenso_foto", "consenso_commerciale", "consenso_riviste")


def carica_allegato(richiesta: RichiestaIscrizione, file, utente) -> AllegatoIscrizione:
    """A scan of a signed form: PDF, JPEG or PNG up to 10 MB, checked on its first bytes.
    Stored under a random name: the original name may contain the person's."""
    if richiesta.stato not in DA_COMPLETARE:
        raise ValidationError("I moduli si caricano finché l'iscrizione è da completare.")
    if file.size > DIMENSIONE_MASSIMA:
        raise ValidationError("Il file è troppo grande: al massimo 10 MB.")
    tipo = tipo_file(file.read(8))
    file.seek(0)
    if tipo is None:
        raise ValidationError("Carica un PDF o una foto (JPEG o PNG).")
    estensione = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png"}[tipo]
    nome_originale = (file.name or "modulo")[-200:]
    file.name = f"{uuid.uuid4().hex}{estensione}"
    allegato = AllegatoIscrizione.objects.create(
        richiesta=richiesta,
        file=file,
        nome_file=nome_originale,
        tipo_contenuto=tipo,
        caricato_da=utente,
    )
    if richiesta.moduli_verificati_il is not None:  # a new form needs a new check
        richiesta.moduli_verificati_il = None
        richiesta.moduli_verificati_da = None
        richiesta.save(update_fields=["moduli_verificati_il", "moduli_verificati_da"])
    return allegato


def togli_allegato(allegato: AllegatoIscrizione) -> None:
    richiesta = allegato.richiesta
    if richiesta.stato not in DA_COMPLETARE or richiesta.moduli_verificati_il is not None:
        raise ValidationError("I moduli già verificati non si tolgono.")
    allegato.file.delete(save=False)
    allegato.delete()


@transaction.atomic
def verifica_moduli(richiesta: RichiestaIscrizione, utente, consensi: dict[str, bool]) -> None:
    """A capo checked the signed forms: the consents go on the member (BuonaStrada has
    no record of them yet); only then the forms count as done."""
    if richiesta.stato not in DA_COMPLETARE:
        raise ValidationError("Questa iscrizione non è da completare.")
    if not richiesta.allegati.exists():
        raise ValidationError("Non ci sono moduli caricati da verificare.")
    socio = richiesta.persona
    for campo in CONSENSI:
        setattr(socio, campo, bool(consensi.get(campo, False)))
    socio.save(update_fields=[*CONSENSI, "aggiornato_il"])
    richiesta.moduli_verificati_il = timezone.now()
    richiesta.moduli_verificati_da = utente
    richiesta.save(update_fields=["moduli_verificati_il", "moduli_verificati_da", "aggiornato_il"])
    aggiorna_stato(richiesta)


# --- Into BuonaStrada ------------------------------------------------------------------


def segna_inserita(richiesta: RichiestaIscrizione, utente) -> None:
    """A capogruppo entered the member in BuonaStrada (by hand, on its portal)."""
    if richiesta.stato != StatoIscrizione.COMPLETATA:
        raise ValidationError("Si segnano come inserite solo le iscrizioni complete.")
    richiesta.stato = StatoIscrizione.INSERITA
    richiesta.inserita_il = timezone.now()
    richiesta.inserita_da = utente
    richiesta.save(update_fields=["stato", "inserita_il", "inserita_da", "aggiornato_il"])


def recepisci(persona: Persona) -> list[RichiestaIscrizione]:
    """The import found the member in BuonaStrada (by codice fiscale): BuonaStrada wins,
    the registration is closed whatever its state, a suspended account is active again."""
    richieste = list(RichiestaIscrizione.objects.filter(persona=persona, stato__in=NON_RECEPITE))
    for richiesta in richieste:
        richiesta.stato = StatoIscrizione.RECEPITA
        richiesta.recepita_il = timezone.now()
        richiesta.save(update_fields=["stato", "recepita_il", "aggiornato_il"])
    return richieste


COLONNE = (
    "Codice provvisorio",
    "Cognome",
    "Nome",
    "Sesso",
    "Data di nascita",
    "Luogo di nascita",
    "Codice fiscale",
    "Indirizzo",
    "Comune",
    "Provincia",
    "CAP",
    "Email",
    "Cellulare",
    "Unità",
    "Consensi 2A/2B/2C/riviste",
    "Genitore",
    "Codice fiscale del genitore",
    "Email del genitore",
    "Cellulare del genitore",
    "Stato",
)


def _si_no(valore) -> str:
    return {True: "sì", False: "no"}.get(valore, "—")


def riga_per_buonastrada(richiesta: RichiestaIscrizione) -> list[str]:
    """The data to copy into BuonaStrada, in plain text."""
    s = richiesta.persona
    g = genitore(richiesta)
    consensi = "/".join(_si_no(getattr(s, c)) for c in CONSENSI)
    return [
        s.codice_socio or "",
        s.cognome,
        s.nome,
        s.sesso,
        s.data_nascita.strftime("%d/%m/%Y") if s.data_nascita else "",
        s.luogo_nascita,
        s.codice_fiscale or "",
        f"{s.indirizzo} {s.civico}".strip(),
        s.comune,
        s.provincia,
        s.cap,
        s.email,
        s.cellulare,
        str(richiesta.unita),
        consensi,
        f"{g.nome} {g.cognome}" if g else "",
        (g.codice_fiscale or "") if g else "",
        g.email if g else "",
        g.cellulare if g else "",
        richiesta.get_stato_display(),
    ]


# --- A parent who becomes a capo (DEC-307) -----------------------------------------------------


def passaggio_annullabile(persona: Persona):
    """The parent's passage into the Co.Ca. that may still be undone: the codice socio is
    still the provisional one it gave and the Co.Ca. period is still open."""
    from apps.anagrafica.servizi import e_codice_provvisorio

    from .models import PassaggioInCoca

    passaggio = (
        PassaggioInCoca.objects.filter(persona=persona, annullato_il__isnull=True)
        .select_related("appartenenza")
        .order_by("-creato_il")
        .first()
    )
    if passaggio is None or passaggio.appartenenza is None:
        return None
    if passaggio.appartenenza.data_fine is not None:
        return None
    if not e_codice_provvisorio(persona.codice_socio):
        return None
    return passaggio


@transaction.atomic
def porta_in_coca(genitore: Persona, utente):
    """Step 1: the parent enters the Co.Ca. with the data the app has and, without a codice
    socio, a provisional one: a capo in attesa, who sees no sensitive data, still a parent
    of the children. Step 2 is the ordinary invitation, if they have no account yet."""
    from .models import PassaggioInCoca

    if not RelazioneTutela.objects.filter(tutore=genitore).exists():
        raise ValidationError("Questa persona non è genitore di un socio.")
    if (
        Appartenenza.objects.attive()
        .filter(persona=genitore, ruolo=RuoloAppartenenza.CAPO)
        .exists()
    ):
        raise ValidationError(f"{genitore} è già in Comunità capi.")
    coca = Unita.objects.filter(tipo=TipoUnita.COMUNITA_CAPI, attiva=True).first()
    if coca is None:
        raise ValidationError("Il gruppo non ha una Comunità capi attiva.")
    precedente = genitore.codice_socio or ""
    if not precedente:
        genitore.codice_socio = nuovo_codice_provvisorio()
        genitore.save(update_fields=["codice_socio", "aggiornato_il"])
    appartenenza = Appartenenza.objects.create(
        persona=genitore,
        unita=coca,
        ruolo=RuoloAppartenenza.CAPO,
        data_inizio=timezone.localdate(),
        fonte=FonteDato.APP,
    )
    return PassaggioInCoca.objects.create(
        persona=genitore,
        appartenenza=appartenenza,
        codice_precedente=precedente,
        creato_da=utente,
    )


@transaction.atomic
def annulla_passaggio_in_coca(genitore: Persona) -> None:
    """Back to a parent only: the Co.Ca. period goes (the audit log keeps it), the roles
    given meanwhile close, the codice socio returns as it was."""
    from apps.organizzazione.models import Incarico

    passaggio = passaggio_annullabile(genitore)
    if passaggio is None:
        raise ValidationError(
            "Il passaggio in Comunità capi non si può più annullare: è già in BuonaStrada."
        )
    oggi = timezone.localdate()
    for incarico in Incarico.objects.attivi().filter(persona=genitore):
        if incarico.data_inizio >= oggi:
            incarico.delete()
        else:
            incarico.data_fine = oggi
            incarico.save(update_fields=["data_fine", "aggiornato_il"])
    appartenenza = passaggio.appartenenza
    passaggio.appartenenza = None
    passaggio.annullato_il = timezone.now()
    passaggio.save(update_fields=["appartenenza", "annullato_il", "aggiornato_il"])
    appartenenza.delete()
    genitore.codice_socio = passaggio.codice_precedente or None
    genitore.abilitato_come_censito_il = None
    genitore.abilitato_come_censito_da = None
    genitore.save(
        update_fields=[
            "codice_socio",
            "abilitato_come_censito_il",
            "abilitato_come_censito_da",
            "aggiornato_il",
        ]
    )
