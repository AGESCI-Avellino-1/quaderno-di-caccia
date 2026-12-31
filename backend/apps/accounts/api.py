from datetime import date, datetime

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.errors import HttpError

from apps.anagrafica.models import Persona
from apps.core.limiti import limiti
from apps.dispositivi.models import protetto
from apps.iscrizioni.models import DA_COMPLETARE, RichiestaIscrizione, StatoIscrizione
from apps.permessi import policy
from apps.permessi.impronta import impronta_permessi
from apps.progressione.api import ambiente

from . import conferma, senza_email
from .adapters import CHIAVE_SESSIONE_INVITO, collega_invito
from .models import Invito, MetodoVerificaGenitore, User
from .servizi import (
    MOTIVO_MINORENNE,
    account_da_collegare,
    email_occupata,
    invia_invito,
    invita_molti,
    perche_non_invitabile,
)

router = Router(tags=["account"])


class PersonaBreve(Schema):
    id: int
    nome: str
    cognome: str


class UnitaBreve(Schema):
    id: int
    nome: str
    tipo: str
    branca: str


class ImpersonazioneInCorso(Schema):
    impersonato: str
    email: str
    scade_il: datetime
    # Looking only, nothing is saved (DEC-528).
    solo_visione: bool = False


def _impersonazione(request) -> dict | None:
    from apps.impersonazione.servizi import nome

    visione = getattr(request, "visione", None)
    if visione is not None:
        return {
            "impersonato": visione.nome_persona
            + (f" ({visione.ruolo.lower()})" if visione.ruolo else ""),
            "email": "",
            "scade_il": visione.scade_il,
            "solo_visione": True,
        }
    impersonazione = getattr(request, "impersonazione", None)
    if impersonazione is None:
        return None
    return {
        "impersonato": nome(impersonazione.impersonato),
        "email": impersonazione.impersonato.email,
        "scade_il": impersonazione.scade_il,
    }


class Profilo(Schema):
    email: str
    persona: PersonaBreve | None
    # The current profile photo of one's own person (DEC-201), for the avatar of the side
    # menu (DEC-297): its id changes with every new photo.
    foto_id: int | None = None
    # Theme key for <html data-branca> (django-agesci-campania-theme names).
    branca: str
    capo: bool
    capogruppo: bool
    tesoriere: bool
    amministratore_tecnico: bool
    # The census table and BuonaStrada (DEC-458): capigruppo and the census delegate.
    censimento: bool = False
    # A staff reads its units' rows of the census table (DEC-516).
    vede_censimento: bool = False
    delegato_censimenti: bool = False
    squadriglie_guidate: list[int]
    # Patrols the user is a member of (shows "La mia squadriglia").
    squadriglie: list[int]
    # Joining from the app: own requests, and requests this user decides (waiting).
    mie_iscrizioni: int
    iscrizioni_da_decidere: int
    # Accepted registrations with signed forms waiting for this user's check.
    iscrizioni_da_verificare: int
    # Capigruppo: completed registrations to enter in BuonaStrada.
    iscrizioni_da_inserire: int
    capo_in_attesa: bool
    tutelati: list[PersonaBreve]
    # Fees: the group sets them; units whose payment situation the user may see.
    gestisce_quote: bool
    unita_quote: list[int]
    # Cash book: who sees it, and who keeps cash (units, or the whole group).
    vede_cassa: bool
    # Patrols whose meetings the user may create as the CSQ's delegate.
    squadriglie_delegate: list[int]
    # Events on BuonaCaccia: who registers someone, who lists capi training (DEC-164).
    eventi_buonacaccia: bool
    # Every capo prepares who is to be registered on BuonaCaccia (DEC-565).
    da_iscrivere_buonacaccia: bool = False
    formazione_capi: bool
    # Using the app as another user: who may, and the one in progress (None if not).
    puo_impersonare: bool
    # Looking at the app as someone else, view only: the capigruppo (DEC-528).
    puo_vedere_come: bool = False
    # The page «Chi vede cosa»: capigruppo, administrators who are capi (DEC-596).
    vede_chi_vede_cosa: bool = False
    # An account without an email (DEC-530): one logs in with this codice socio; in R/S
    # the app asks for an email.
    senza_email: bool = False
    codice_socio: str = ""
    email_da_aggiungere: bool = False
    impersonazione: ImpersonazioneInCorso | None
    # A ragazzo who helps run imprese (CSQ, Consiglio d'impresa): their reparto (DEC-187).
    imprese_reparto: int | None
    # The settings page (DEC-248): capigruppo, technical administrator, group treasurer.
    vede_impostazioni: bool
    # Menu (DEC-242, DEC-243): units the capo serves, and the L/C setting of a child's
    # unit (GIUNGLA, BOSCO or None) that names their Progressione personale.
    unita_servizio: list[UnitaBreve]
    # The patrols' history of one's reparto (DEC-407): esploratori and guide.
    storia_squadriglie: bool = False
    # The future patrols the staff shows to their future CSQ and VCSQ (DEC-410).
    bozza_squadriglie: int | None = None
    ambiente: str | None
    # The units the capo does not serve, whose progression they read (DEC-381).
    altre_unita: list[UnitaBreve] = []
    # The list of the patrol animals, in the menu (DEC-350).
    vede_animali: bool = False
    # Payments families reported that this user may check (DEC-255).
    pagamenti_da_verificare: int = 0
    # Signed privacy forms and scans of the medical form this user may check (DEC-516).
    documenti_da_verificare: int = 0
    # Expenses of capi: who may refund them, and how many wait for this user (DEC-379).
    rimborsa_spese: bool = False
    spese_da_rimborsare: int = 0
    # The waiting list (DEC-259): every capo sees it.
    vede_lista_attesa: bool = False
    # «La mia tribù» (DEC-416): the capi and who has a totem; for the capi, the images
    # waiting for one of them.
    tribu: bool = False
    # Whose privacy form this user still has to fill in (DEC-447): oneself, a minor child.
    privacy_da_compilare: list[PersonaBreve] = []
    # By when, when the capigruppo set the year's deadline (DEC-455).
    scadenza_privacy: date | None = None
    immagini_totem_da_approvare: int = 0
    # The features switched on in the settings (DEC-421): their entries show only then.
    funzioni: list[str] = []
    # Babbo Natale segreto (DEC-422): who organises, who takes part (or whose child does).
    babbo_natale: bool = False
    # ScoutShop orders (DEC-483): who may ask (for themself or a minor child), who handles them.
    scoutshop: bool = False
    scoutshop_gestisce: bool = False
    # The requests waiting for this capo's confirmation (DEC-544).
    scoutshop_da_confermare: int = 0
    scoutshop_catalogo_da_vedere: int = 0
    # The stocks of its items (DEC-543): every capo.
    scoutshop_deposito: bool = False
    # Badges to hand over in the units served (DEC-559); None: serves none.
    distintivi_da_consegnare: int | None = None
    # The images of the barrette, if loaded: in place of the stars by the names (DEC-560).
    barrette: dict[str, str] = {}
    # The mailing lists as Google Groups (DEC-558): who manages them.
    gruppi_google: bool = False
    # The book of ceremonies (DEC-437): who reads some entry or writes them.
    cerimonie: bool = False
    # The «Verbali» page (DEC-460): who reads at least one set of minutes.
    verbali: bool = False
    # The buttons next to phone numbers (DEC-301): "chiama", "whatsapp", "sms".
    pulsanti_telefono: list[str] = ["chiama", "whatsapp"]
    # Changes with roles, units served and children: the PWA then empties its copies (DEC-594).
    impronta_permessi: str
    # The session is bound to a device with a PIN: the app compares it with its own state.
    dispositivo_protetto: bool


@router.get("/io", response=Profilo)
def profilo(request):
    """Who am I and which roles do I hold: drives the PWA navigation."""
    user = request.auth
    persona = policy.persona_di(user)
    foto = persona.foto_profilo.first() if persona is not None else None
    return {
        "email": user.email,
        "persona": persona,
        "foto_id": foto.pk if foto else None,
        "branca": policy.tema_branca(user),
        "capo": policy.e_capo(user),
        "capogruppo": policy.e_capogruppo(user),
        "tesoriere": policy.e_tesoriere(user),
        "amministratore_tecnico": policy.e_amministratore(user),
        "censimento": policy.puo_gestire_censimento(user),
        "vede_censimento": policy.unita_censimento(user) != set(),
        "delegato_censimenti": policy.e_delegato_censimenti(user),
        "squadriglie_guidate": list(policy.squadriglie_guidate(user).values_list("id", flat=True)),
        "squadriglie": list(policy.squadriglie_di(user).values_list("id", flat=True)),
        "storia_squadriglie": bool(policy.reparti_storia_squadriglie(user)),
        "bozza_squadriglie": policy.bozze_dei_capi_squadriglia(user)
        .values_list("pk", flat=True)
        .first(),
        "vede_animali": policy.puo_vedere_animali(user),
        "mie_iscrizioni": RichiestaIscrizione.objects.filter(utente=user).count(),
        "iscrizioni_da_decidere": RichiestaIscrizione.objects.filter(
            unita__in=policy.unita_da_approvare(user), stato=StatoIscrizione.IN_ATTESA
        ).count(),
        "iscrizioni_da_verificare": RichiestaIscrizione.objects.filter(
            unita__in=policy.unita_da_approvare(user),
            stato__in=DA_COMPLETARE,
            moduli_verificati_il__isnull=True,
            allegati__isnull=False,
        )
        .distinct()
        .count(),
        "iscrizioni_da_inserire": (
            RichiestaIscrizione.objects.filter(stato=StatoIscrizione.COMPLETATA).count()
            if policy.puo_gestire_iscrizioni_buonastrada(user)
            else 0
        ),
        "capo_in_attesa": policy.e_capo_in_attesa(user),
        "tutelati": list(policy.tutelati(user)),
        "gestisce_quote": policy.puo_gestire_quote(user),
        "unita_quote": policy.unita_situazione_quote(user),
        "vede_cassa": policy.puo_vedere_cassa(user),
        "squadriglie_delegate": policy.squadriglie_delegate(user),
        "eventi_buonacaccia": policy.puo_creare_evento_buonacaccia(user),
        "da_iscrivere_buonacaccia": policy.puo_gestire_da_iscrivere(user),
        "formazione_capi": policy.puo_vedere_formazione_capi(user),
        "puo_impersonare": policy.puo_impersonare_qualcuno(
            getattr(request, "impersonatore", None) or user
        ),
        "impersonazione": _impersonazione(request),
        "puo_vedere_come": policy.puo_vedere_come(getattr(request, "impersonatore", None) or user),
        "vede_chi_vede_cosa": policy.puo_vedere_chi_vede_cosa(user),
        "senza_email": senza_email.e_interno(user.email),
        "codice_socio": (
            (persona.codice_socio or "")
            if persona is not None and senza_email.e_interno(user.email)
            else ""
        ),
        "email_da_aggiungere": senza_email.da_aggiungere(persona),
        "imprese_reparto": policy.reparto_imprese(user),
        "vede_impostazioni": policy.vede_impostazioni(user),
        "unita_servizio": [
            {"id": u.id, "nome": str(u), "tipo": u.tipo, "branca": u.branca.value}
            for u in policy.unita_progressione(user)
        ],
        "altre_unita": [
            {"id": u.id, "nome": str(u), "tipo": u.tipo, "branca": u.branca.value}
            for u in policy.altre_unita_progressione(user)
        ],
        "distintivi_da_consegnare": _distintivi_da_consegnare(user),
        "barrette": _barrette(),
        "ambiente": ambiente(persona) if persona is not None else None,
        "pagamenti_da_verificare": _pagamenti_da_verificare(user),
        "documenti_da_verificare": _documenti_da_verificare(user),
        "rimborsa_spese": policy.puo_rimborsare_spese(user),
        "spese_da_rimborsare": _spese_da_rimborsare(user),
        "vede_lista_attesa": policy.vede_lista_attesa(user),
        "pulsanti_telefono": _pulsanti_telefono(user),
        "tribu": policy.vede_tribu(user),
        "verbali": policy.vede_verbali(user),
        "immagini_totem_da_approvare": _immagini_totem_da_approvare(user),
        "impronta_permessi": impronta_permessi(user),
        "dispositivo_protetto": protetto(request) is not None,
        **_privacy(user, persona),
        **_funzioni(user),
    }


def _privacy(user, persona) -> dict:
    """The forms to fill in and, for those the year's deadline applies to, its day."""
    from apps.privacy import servizi as privacy

    da_compilare = _privacy_da_compilare(user, persona)
    termine = privacy.scadenza() if da_compilare else None
    soggetti = termine is not None and any(
        not privacy.in_iscrizione(Persona.objects.get(pk=p["id"])) for p in da_compilare
    )
    return {
        "privacy_da_compilare": da_compilare,
        "scadenza_privacy": termine.data if soggetti else None,
    }


def _privacy_da_compilare(user, persona) -> list[dict]:
    """The members whose form is missing and who fills it in is this user (DEC-447): the
    adult member themself, the parents of a minor. Not while impersonating someone."""
    from apps.privacy import servizi as privacy

    candidati = list(policy.tutelati(user).filter(codice_socio__isnull=False))
    if persona is not None and persona.codice_socio and not persona.e_minorenne():
        candidati.append(persona)
    return [
        {"id": p.pk, "nome": p.nome, "cognome": p.cognome}
        for p in candidati
        if p.codice_socio
        and policy.compila_privacy(user, p)
        and privacy.stato(p).stato == "MANCANTE"
    ]


def _funzioni(user) -> dict:
    from apps.impostazioni import funzioni

    attive = funzioni.attive()
    return {
        "funzioni": sorted(attive),
        "babbo_natale": funzioni.BABBO_NATALE in attive and policy.vede_babbo_natale(user),
        "scoutshop": funzioni.SCOUTSHOP in attive and policy.chiede_allo_shop(user),
        "scoutshop_gestisce": funzioni.SCOUTSHOP in attive and policy.unita_shop(user) != set(),
        "scoutshop_da_confermare": (
            _scoutshop_da_confermare(user) if funzioni.SCOUTSHOP in attive else 0
        ),
        "scoutshop_catalogo_da_vedere": (
            _scoutshop_catalogo_da_vedere(user) if funzioni.SCOUTSHOP in attive else 0
        ),
        "scoutshop_deposito": funzioni.SCOUTSHOP in attive and policy.puo_usare_deposito_shop(user),
        "gruppi_google": funzioni.GRUPPI_GOOGLE in attive
        and policy.puo_gestire_gruppi_google(user),
        "cerimonie": funzioni.CERIMONIE in attive
        and (policy.puo_scrivere_voci(user) or policy.voci_visibili(user).exists()),
    }


def _immagini_totem_da_approvare(user) -> int:
    from apps.tribu.models import Totem

    if not policy.puo_moderare_immagini_totem(user):
        return 0
    return (
        Totem.objects.filter(persona__in=policy.nella_tribu())
        .exclude(immagine_in_attesa="")
        .count()
    )


def _pulsanti_telefono(user) -> list[str]:
    scelte = {"chiama": user.telefono_chiama, "whatsapp": user.telefono_whatsapp}
    scelte["sms"] = user.telefono_sms
    return [nome for nome, acceso in scelte.items() if acceso]


class PulsantiTelefono(Schema):
    chiama: bool
    whatsapp: bool
    sms: bool


@router.put("/io/telefono", response=PulsantiTelefono)
def scegli_pulsanti_telefono(request, dati: PulsantiTelefono):
    """Which buttons one sees next to phone numbers (DEC-301): one's own choice."""
    user = request.auth
    user.telefono_chiama = dati.chiama
    user.telefono_whatsapp = dati.whatsapp
    user.telefono_sms = dati.sms
    user.save(update_fields=["telefono_chiama", "telefono_whatsapp", "telefono_sms"])
    return dati


def _spese_da_rimborsare(user) -> int:
    from apps.cassa.models import SpesaAnticipata

    unita = policy.unita_dei_rimborsi(user)
    if unita is not None and not unita:
        return 0
    aperte = SpesaAnticipata.objects.filter(rimborso__isnull=True, respinta_il__isnull=True)
    return (aperte if unita is None else aperte.filter(unita_id__in=unita)).count()


def _documenti_da_verificare(user) -> int:
    from apps.privacy import documenti

    return documenti.conta(user) if policy.e_capo(user) else 0


def _pagamenti_da_verificare(user) -> int:
    from apps.quote.models import SegnalazionePagamento, StatoSegnalazione

    if not policy.e_capo(user) and not policy.e_tesoriere(user):
        return 0
    in_attesa = SegnalazionePagamento.objects.filter(
        stato=StatoSegnalazione.IN_VERIFICA
    ).prefetch_related("quote__persona")
    return sum(1 for s in in_attesa if policy.puo_verificare_segnalazione(user, s))


def _barrette() -> dict[str, str]:
    from apps.progressione import distintivi

    return distintivi.immagini_barrette()


def _distintivi_da_consegnare(user) -> int | None:
    from apps.progressione import consegne

    unita = policy.unita_distintivi_da_consegnare(user)
    return consegne.quanti(unita) if unita else None


def _scoutshop_da_confermare(user) -> int:
    from apps.scoutshop.models import RichiestaShop, StatoRichiesta

    unita = policy.unita_shop(user)
    richieste = RichiestaShop.objects.filter(stato=StatoRichiesta.INVIATA)
    if unita is not None:
        richieste = richieste.filter(unita_id__in=unita)
    return richieste.count()


def _scoutshop_catalogo_da_vedere(user) -> int:
    from apps.scoutshop import sito

    return sito.quante_da_vedere() if policy.puo_aggiornare_catalogo_shop(user) else 0


class NuovoInvito(Schema):
    persona_id: int
    email: str
    consenso_genitore_da_id: int | None = None
    consenso_genitore_metodo: MetodoVerificaGenitore | None = None


class InvitoCreato(Schema):
    id: int
    email: str
    scadenza: str


class PasskeyOut(Schema):
    id: int
    # base64url, as the browser gives it: the PWA matches it to the passkey that unlocks
    # the data on this device and asks the password manager to drop a removed one.
    id_credenziale: str


@router.get("/io/passkey", response=list[PasskeyOut])
def mie_passkey(request):
    """The credential ids of one's own login passkeys (DEC-295), which allauth does not
    list. Not secret, and only one's own."""
    from allauth.mfa.models import Authenticator

    return [
        {"id": a.pk, "id_credenziale": a.data.get("credential", {}).get("rawId", "")}
        for a in Authenticator.objects.filter(
            user=request.auth, type=Authenticator.Type.WEBAUTHN
        ).order_by("pk")
    ]


@router.post("/inviti", response={201: InvitoCreato})
def crea_invito(request, dati: NuovoInvito):
    persona = get_object_or_404(Persona, pk=dati.persona_id)
    if not policy.puo_invitare(request.auth, persona):
        raise HttpError(403, "Non puoi invitare questa persona.")
    # An invite is consumed only by an account without a Persona, new or already there
    # (DEC-575), linked to a Persona without one (adapters.collega_invito).
    if persona.utente_id is not None:
        raise HttpError(400, "Questa persona ha già un account.")
    if email_occupata(dati.email):
        raise HttpError(400, "Esiste già un account con questa email.")
    # One email per person: a child is not invited with a parent's address, which the
    # parent needs for their own account (DEC-116, refines DEC-25).
    if Persona.objects.exclude(pk=persona.pk).filter(email__iexact=dati.email).exists():
        raise HttpError(
            400,
            "Questa email è di un'altra persona (ad esempio un genitore): ogni account "
            "ha bisogno di un'email sua.",
        )
    invito = Invito(email=dati.email, persona=persona, creato_da=request.auth)
    if dati.consenso_genitore_da_id:
        invito.consenso_genitore_da_id = dati.consenso_genitore_da_id
        invito.consenso_genitore_il = timezone.now()
        invito.consenso_genitore_metodo = dati.consenso_genitore_metodo or ""
    try:
        invito.full_clean()
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    invito.save()
    invia_invito(invito)
    return Status(
        201,
        {
            "id": invito.pk,
            "email": invito.email,
            "scadenza": invito.scadenza.isoformat(),
        },
    )


class InvitoOut(Schema):
    id: int
    email: str
    creato_il: str
    scadenza: str
    usato_il: str | None
    valido: bool


class SchedaAccount(Schema):
    id: int
    nome: str
    cognome: str
    ha_account: bool
    puo_invitare: bool
    richiede_consenso_genitore: bool
    # The person's own address from the registry, proposed in the invitation form.
    email: str | None
    inviti: list[InvitoOut]
    # An account without an email (DEC-530), and in R/S without one yet.
    senza_email: bool = False
    email_da_aggiungere: bool = False
    # The email with the link for a new password (DEC-535).
    puo_mandare_password: bool = False


class Scelta(Schema):
    valore: str
    etichetta: str


class StatoAccount(Schema):
    persona: SchedaAccount
    # Parents with parental responsibility: the only ones who may have an account and
    # give consent (DEC-16, DEC-24).
    genitori: list[SchedaAccount]
    metodi_consenso: list[Scelta]


def _invito_out(invito: Invito) -> dict:
    return {
        "id": invito.pk,
        "email": invito.email,
        "creato_il": invito.creato_il.isoformat(),
        "scadenza": invito.scadenza.isoformat(),
        "usato_il": invito.usato_il.isoformat() if invito.usato_il else None,
        "valido": invito.valido,
    }


def _scheda_account(user, persona: Persona) -> dict:
    puo_invitare = policy.puo_invitare(user, persona)
    return {
        "id": persona.pk,
        "nome": persona.nome,
        "cognome": persona.cognome,
        "ha_account": persona.utente_id is not None,
        "puo_invitare": puo_invitare,
        "richiede_consenso_genitore": Invito(persona=persona).richiede_consenso_genitore(),
        # Only for who invites: the rest of the staff opens the panel for the passwords.
        "email": (persona.email or None) if puo_invitare else None,
        "inviti": (
            [_invito_out(i) for i in persona.inviti.order_by("-creato_il")] if puo_invitare else []
        ),
        "senza_email": senza_email.account_senza_email(persona),
        "email_da_aggiungere": senza_email.da_aggiungere(persona),
        "puo_mandare_password": policy.puo_mandare_nuova_password(user, persona),
    }


@router.get("/persone/{persona_id}/account", response=StatoAccount)
def stato_account(request, persona_id: int):
    """Who has an account and which invitations are open, for the person and their
    parents: the panel from which a capogruppo or capo unità invites (DEC-21) and the
    staff sends the link for a new password (DEC-535)."""
    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.puo_vedere_accesso_app(request.auth, persona):
        raise HttpError(404, "Persona non trovata.")
    genitori = list(
        Persona.objects.filter(
            tutele__minore=persona, tutele__responsabilita_genitoriale=True
        ).order_by("cognome", "nome")
    )
    return {
        "persona": _scheda_account(request.auth, persona),
        "genitori": [_scheda_account(request.auth, g) for g in genitori],
        "metodi_consenso": [
            {"valore": valore, "etichetta": etichetta}
            for valore, etichetta in MetodoVerificaGenitore.choices
        ],
    }


class EmailPasswordMandata(Schema):
    email: str


@router.post("/persone/{persona_id}/nuova-password", response=EmailPasswordMandata)
def manda_nuova_password(request, persona_id: int):
    """The email to choose a new password, to the account's address (DEC-535). The answer
    never carries the link."""
    from .gestione import AzioneNonPermessa
    from .nuova_password import manda_email

    persona = get_object_or_404(Persona.objects.select_related("utente"), pk=persona_id)
    if not policy.puo_mandare_nuova_password(request.auth, persona):
        raise HttpError(404, "Persona non trovata.")
    try:
        manda_email(persona.utente, da=request.auth)
    except AzioneNonPermessa as errore:
        raise HttpError(409, str(errore)) from errore
    return {"email": persona.utente.email}


@router.post("/inviti/{invito_id}/annulla", response=InvitoOut)
def annulla_invito(request, invito_id: int):
    """Withdraw an unused invitation, e.g. sent to a wrong address: the link stops
    working at once."""
    invito = get_object_or_404(Invito.objects.select_related("persona"), pk=invito_id)
    if not policy.puo_invitare(request.auth, invito.persona):
        raise HttpError(404, "Invito non trovato.")
    if invito.usato_il is not None:
        raise HttpError(409, "L'invito è già stato usato.")
    if invito.valido:
        invito.scadenza = timezone.now()
        invito.save(update_fields=["scadenza", "aggiornato_il"])
    return _invito_out(invito)


class AccettaInvito(Schema):
    token: str


class EsitoInvito(Schema):
    email: str
    persona: str
    # Without an email (DEC-530): one logs in with the codice socio, the address is internal.
    senza_email: bool = False
    codice_socio: str = ""
    # An account with this address is already there, without a person (DEC-575): one logs in
    # with it, and it is linked; `collegato`: they were already logged in, it is done.
    account_esistente: bool = False
    collegato: bool = False


@router.post("/inviti/accetta", response=EsitoInvito, auth=None)
def accetta_invito(request, dati: AccettaInvito):
    """Validate an invitation and open sign-up for this browser session (DEC-21).

    The PWA then completes sign-up through allauth headless with the same email. If an
    account with that email exists and has no person, it is linked instead: now if it is the
    one logged in, otherwise as soon as they log in (`adapters.collega_all_accesso`).
    """
    invito = Invito.objects.select_related("persona").filter(token=dati.token).first()
    if invito is None or not invito.valido:
        raise HttpError(404, "Invito non valido o scaduto.")
    if invito.persona.utente_id is not None:
        raise HttpError(409, "Questa persona ha già un account: entra con quello.")
    if email_occupata(invito.email):
        raise HttpError(
            409,
            "L'indirizzo di questo invito è già di un altro account: chiedi ai capi un invito a "
            "un altro indirizzo.",
        )
    request.session[CHIAVE_SESSIONE_INVITO] = invito.token
    esistente = account_da_collegare(invito.email) is not None
    collegato = (
        esistente and request.user.is_authenticated and collega_invito(request, request.user)
    )
    senza = senza_email.e_interno(invito.email)
    return {
        "email": invito.email,
        "persona": str(invito.persona),
        "senza_email": senza,
        "codice_socio": (invito.persona.codice_socio or "") if senza else "",
        "account_esistente": esistente,
        "collegato": collegato,
    }


# --- Every account, for the technical administrator (DEC-313) -----------------------------


class AccountPersona(Schema):
    id: int
    nome: str
    cognome: str


class AccountOut(Schema):
    id: int
    email: str
    attivo: bool
    persona: AccountPersona | None
    creato_il: datetime
    ultimo_accesso: datetime | None
    password: bool
    passkey: int
    secondo_fattore: bool
    accessi_esterni: list[str]
    dispositivi: int
    bloccato: bool
    amministratore_tecnico: bool


class AzioneAccountIn(Schema):
    tipo: str
    motivo: str
    email: str = ""


class AzioneAccountOut(Schema):
    creato_il: datetime
    email: str
    tipo: str
    tipo_nome: str
    motivo: str
    dettaglio: str
    fatta_da: str


def _gestione(request) -> None:
    if not policy.puo_gestire_account(request.auth):
        raise HttpError(403, "Gli account li gestisce l'amministratore tecnico.")


@router.get("/amministrazione/account", response=list[AccountOut])
def elenco_account(request, cerca: str = ""):
    from .gestione import elenco

    _gestione(request)
    return elenco(cerca)


@router.post("/amministrazione/account/{account_id}", response=list[AccountOut])
def azione_account(request, account_id: int, dati: AzioneAccountIn):
    from .gestione import AzioneNonPermessa, elenco, esegui
    from .models import AzioneAccount

    _gestione(request)
    utente = get_object_or_404(User, pk=account_id)
    # The new password from a personal link is only written down, by who opens it (DEC-576).
    if (
        dati.tipo not in AzioneAccount.Tipo.values
        or dati.tipo == AzioneAccount.Tipo.PASSWORD_DA_LINK
    ):
        raise HttpError(400, "Azione sconosciuta.")
    try:
        esegui(utente, dati.tipo, dati.motivo, da=request.auth, email=dati.email)
    except AzioneNonPermessa as errore:
        raise HttpError(400, str(errore)) from errore
    return elenco()


# --- Confirming who you are, for the administration panel -----------------------------------------


class ConfermaPannello(Schema):
    confermata: bool
    # allauth's ways, as in its own answers.
    flussi: list[dict] = []
    codice_via_email: bool = False


class CodiceConfermaIn(Schema):
    codice: str


def _pannello(request) -> None:
    if not policy.puo_aprire_pannello(request.auth):
        raise HttpError(403, "Il pannello di amministrazione lo apre l'amministratore tecnico.")


@router.get("/amministrazione/conferma", response=ConfermaPannello)
def conferma_pannello(request):
    _pannello(request)
    return {
        "confermata": conferma.pannello_aperto(request),
        "flussi": conferma.modi_di_conferma(request.auth),
        "codice_via_email": conferma.codice_via_email(request.auth),
    }


@router.post(
    "/amministrazione/conferma/codice",
    response={204: None},
    throttle=limiti("codice_conferma", "20/h", "10/h"),
)
def manda_codice_conferma(request):
    _pannello(request)
    if not conferma.codice_via_email(request.auth):
        raise HttpError(400, "Il tuo account si conferma con il codice dell'app di autenticazione.")
    conferma.manda_codice(request, request.auth)
    return Status(204, None)


@router.post("/amministrazione/conferma", response=ConfermaPannello)
def usa_codice_conferma(request, dati: CodiceConfermaIn):
    _pannello(request)
    try:
        conferma.usa_codice(request, request.auth, dati.codice)
    except conferma.CodiceNonValido as errore:
        raise HttpError(400, str(errore)) from errore
    return conferma_pannello(request)


class MotivoIn(Schema):
    motivo: str


class LinkPassword(Schema):
    link: str
    scadenza: datetime


@router.post("/amministrazione/account/{account_id}/link-password", response=LinkPassword)
def link_password(request, account_id: int, dati: MotivoIn):
    """The link for a new password, to send by another channel (DEC-535): shown once."""
    from .gestione import AzioneNonPermessa
    from .nuova_password import crea_link

    _gestione(request)
    utente = get_object_or_404(User, pk=account_id)
    try:
        link, scadenza = crea_link(utente, da=request.auth, motivo=dati.motivo)
    except AzioneNonPermessa as errore:
        raise HttpError(400, str(errore)) from errore
    return {"link": link, "scadenza": scadenza}


@router.get("/amministrazione/account-azioni", response=list[AzioneAccountOut])
def azioni_account(request):
    from .gestione import storico

    _gestione(request)
    return [
        {
            "creato_il": a.creato_il,
            "email": a.email,
            "tipo": a.tipo,
            "tipo_nome": a.get_tipo_display(),
            "motivo": a.motivo,
            "dettaglio": a.dettaglio,
            "fatta_da": a.fatta_da.email if a.fatta_da else "",
        }
        for a in storico()
    ]


# --- Several invitations at once (DEC-308) ---------------------------------------------------


class CandidatoInvito(Schema):
    id: int
    nome: str
    cognome: str
    email: str
    # A parent's active children, to tell them apart (DEC-448).
    figli: list[str] = []


class NuoviInviti(Schema):
    persone: list[int]


class Saltato(Schema):
    id: int
    nome: str
    cognome: str
    motivo: str


class EsitoInviti(Schema):
    invitati: int
    saltati: list[Saltato]


def _senza_account(request, unita: int | None, tipo: str | None, solo_attivi: bool):
    """Who of the list (the same as GET /persone) has no account. Parents: `solo_attivi`
    keeps those with a child in a unit today (DEC-448)."""
    from apps.anagrafica.api import persone_visibili_in
    from apps.anagrafica.models import Appartenenza

    persone = persone_visibili_in(request, unita=unita, tipo=tipo).filter(utente__isnull=True)
    if tipo == "genitori" and solo_attivi:
        persone = persone.filter(
            tutele__minore__in=Appartenenza.objects.attive().values("persona_id")
        ).distinct()
    return persone.prefetch_related("inviti")


@router.get("/inviti/candidati", response=list[CandidatoInvito])
def candidati_invito(
    request, unita: int | None = None, tipo: str | None = None, solo_attivi: bool = False
):
    """Who of the list may get an invitation now."""
    from apps.anagrafica.servizi import figli_attivi

    persone = _senza_account(request, unita, tipo, solo_attivi)
    scelte = [
        p
        for p in persone.exclude(email__isnull=True).exclude(email="")
        if perche_non_invitabile(request.auth, p) is None
    ]
    figli = figli_attivi(p.pk for p in scelte)
    return [
        {
            "id": p.pk,
            "nome": p.nome,
            "cognome": p.cognome,
            "email": p.email,
            "figli": figli.get(p.pk, []),
        }
        for p in scelte
    ]


class EsclusoInvito(Schema):
    id: int
    nome: str
    cognome: str
    figli: list[str] = []
    motivo: str


@router.get("/inviti/esclusi", response=list[EsclusoInvito])
def esclusi_invito(
    request, unita: int | None = None, tipo: str | None = None, solo_attivi: bool = False
):
    """Who of the same list cannot get an invitation now, with the reason, so the capo knows
    what to correct (DEC-451). Minors are left out: they get the personal link (DEC-309)."""
    from apps.anagrafica.servizi import figli_attivi

    esclusi = []
    for p in _senza_account(request, unita, tipo, solo_attivi).order_by("cognome", "nome"):
        motivo = perche_non_invitabile(request.auth, p)
        if motivo and motivo != MOTIVO_MINORENNE:
            esclusi.append((p, motivo))
    figli = figli_attivi(p.pk for p, _ in esclusi)
    return [
        {
            "id": p.pk,
            "nome": p.nome,
            "cognome": p.cognome,
            "figli": figli.get(p.pk, []),
            "motivo": motivo,
        }
        for p, motivo in esclusi
    ]


@router.post("/inviti/molti", response=EsitoInviti)
def crea_inviti(request, dati: NuoviInviti):
    if len(dati.persone) > 500:
        raise HttpError(400, "Al massimo 500 persone alla volta.")
    persone = Persona.objects.filter(pk__in=dati.persone).prefetch_related("inviti")
    persone = persone.order_by("cognome", "nome")
    invitati, saltati = invita_molti(request.auth, persone)
    return {
        "invitati": len(invitati),
        "saltati": [
            {"id": p.pk, "nome": p.nome, "cognome": p.cognome, "motivo": m} for p, m in saltati
        ],
    }


# --- A ragazzo's personal link (DEC-309) ---------------------------------------------------


class StatoLinkAttivazione(Schema):
    attivo_fino_al: datetime | None


class LinkGenerato(Schema):
    link: str
    scadenza: datetime


class LinkAperto(Schema):
    nome: str
    # The ragazzo/a may go on without an email (L/C and E/G, DEC-530).
    senza_email: bool = False
    # They already have an account without an email: the link gives a new password.
    nuova_password: bool = False


class UsoLink(Schema):
    codice_socio: str
    segreto: str
    data_nascita: date
    email: str = ""
    # «Non ho un'email» (DEC-530).
    senza_email: bool = False


class LinkUsato(Schema):
    email: str
    # Without an email: the invitation's link, to go on at once (DEC-530).
    link: str | None = None


class NuovaPasswordLink(Schema):
    codice_socio: str
    segreto: str
    data_nascita: date
    password: str


class CodiceAccesso(Schema):
    codice_socio: str


class IndirizzoAccesso(Schema):
    email: str


def _persona_per_link(request, persona_id: int) -> Persona:
    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.puo_generare_link_attivazione(request.auth, persona):
        raise HttpError(404, "Persona non trovata.")
    return persona


@router.get("/persone/{persona_id}/link-attivazione", response=StatoLinkAttivazione)
def stato_link_attivazione(request, persona_id: int):
    from . import attivazione

    voce = attivazione.attivo(_persona_per_link(request, persona_id))
    return {"attivo_fino_al": voce.scadenza if voce else None}


@router.post("/persone/{persona_id}/link-attivazione", response=LinkGenerato)
def genera_link_attivazione(request, persona_id: int):
    from . import attivazione

    persona = _persona_per_link(request, persona_id)
    try:
        link, voce = attivazione.genera(persona, da=request.auth)
    except attivazione.LinkNonValido as errore:
        raise HttpError(400, str(errore)) from errore
    return {"link": link, "scadenza": voce.scadenza}


@router.get("/attivazione/{codice_socio}/{segreto}", response=LinkAperto, auth=None)
def apri_link_attivazione(request, codice_socio: str, segreto: str):
    """Who opened the link sees only the first name it is for."""
    from . import attivazione

    try:
        voce = attivazione.controlla(codice_socio, segreto)
    except attivazione.LinkNonValido as errore:
        raise HttpError(400, str(errore)) from errore
    return {
        "nome": voce.persona.nome,
        "senza_email": attivazione.senza_email_possibile(voce),
        "nuova_password": attivazione.nuova_password(voce),
    }


@router.post("/attivazione", response=LinkUsato, auth=None)
def usa_link_attivazione(request, dati: UsoLink):
    from . import attivazione

    try:
        invito = attivazione.usa(
            dati.codice_socio, dati.segreto, dati.data_nascita, dati.email, dati.senza_email
        )
    except attivazione.LinkNonValido as errore:
        raise HttpError(400, str(errore)) from errore
    if dati.senza_email:
        from .servizi import link_invito

        return {"email": "", "link": link_invito(invito)}
    return {"email": invito.email}


@router.post("/attivazione/password", response=dict, auth=None)
def password_da_link(request, dati: NuovaPasswordLink):
    """A new password for an account without an email, from a new personal link (DEC-530)."""
    from . import attivazione

    try:
        attivazione.cambia_password(
            dati.codice_socio, dati.segreto, dati.data_nascita, dati.password
        )
    except attivazione.LinkNonValido as errore:
        raise HttpError(400, str(errore)) from errore
    return {"ok": True}


class EmailPropria(Schema):
    email: str


@router.post("/io/email-propria", response=dict)
def email_propria(request, dati: EmailPropria):
    """An account without an email gives its own (DEC-530): confirmed, it replaces the
    internal address."""
    from django.core.exceptions import ValidationError

    if not senza_email.e_interno(request.auth.email):
        raise HttpError(400, "Il tuo account ha già un'email.")
    try:
        senza_email.aggiungi_email(request, request.auth, dati.email)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return {"ok": True}


LIMITI_CODICE = limiti("codice_socio", "30/h", "60/h")


@router.post("/accesso/codice", response=IndirizzoAccesso, auth=None, throttle=LIMITI_CODICE)
def indirizzo_per_codice(request, dati: CodiceAccesso):
    """Logging in with the codice socio (DEC-530): the address allauth then logs in with.
    Every code gets one, so the answer tells nobody whether it exists; the password, django-
    axes and the second factor still decide."""
    return {"email": senza_email.indirizzo_per_codice(dati.codice_socio)}
