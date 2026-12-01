"""«La mia tribù» and the totem names (DEC-416, DEC-418). Online only: nothing is kept on the
devices. Who sees what is decided in `policy`."""

from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from ninja import File, Router, Schema
from ninja.errors import HttpError
from ninja.files import UploadedFile

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.impostazioni.models import Impostazioni
from apps.organizzazione.models import BRANCA_DEL_TIPO, Branca
from apps.permessi import policy

from . import servizi, testi
from .models import Totem

router = Router(tags=["tribu"])

NON_TROVATO = "Nome di totem non trovato."


def _o_errore(funzione, *argomenti):
    try:
        return funzione(*argomenti)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore


class Proprietario(Schema):
    id: int
    nome: str
    # Empty when the group shows the ragazzi the name only (DEC-454).
    cognome: str


class TotemOut(Schema):
    id: int
    nome: str
    # Whose it is, only for who may know (DEC-416).
    persona: Proprietario | None = None
    immagine: bool
    # For the owner and the capi: an image waiting for a capo.
    in_attesa: bool = False
    # Changes when an image changes: the PWA asks for it again.
    versione: str
    # The holder's branch, for the card's colour (DEC-454): lc, eg, rs, capi; None outside units.
    branca: str | None = None


class TribuOut(Schema):
    descrizione: str
    # The totem ceremony in the book of ceremonies (DEC-437), for who reads it there.
    cerimonia: int | None
    mio: TotemOut | None
    totem: list[TotemOut]
    # The capi: images uploaded by ragazzi, waiting for one of them.
    da_approvare: list[TotemOut]
    # Who may write their own totem name and has none yet: the tribe stays empty until
    # they write it (DEC-418).
    scrivi_il_tuo: bool = False


# The theme's names of the branches (`data-branca` in the PWA).
TEMA_DELLA_BRANCA = {Branca.LC: "lc", Branca.EG: "eg", Branca.RS: "rs", Branca.COCA: "capi"}


def branche(persone: list[int]) -> dict[int, str]:
    """Each holder's branch today (DEC-454): a capo's is the Co.Ca., a ragazzo's that of the
    unit they are in."""
    risultato: dict[int, str] = {}
    for a in Appartenenza.objects.attive().filter(persona_id__in=persone).select_related("unita"):
        if a.ruolo == RuoloAppartenenza.CAPO:
            risultato[a.persona_id] = "capi"
        else:
            branca = BRANCA_DEL_TIPO.get(a.unita.tipo)
            if branca and risultato.get(a.persona_id) != "capi":
                risultato[a.persona_id] = TEMA_DELLA_BRANCA[branca]
    return risultato


def _proprietario(user, persona: Persona, nome_in_tribu: str) -> dict | None:
    """Whose it is (DEC-416), and how much of the name the ragazzi read (DEC-454)."""
    if not policy.vede_di_chi_e_totem(user, persona):
        return None
    if policy.e_capo(user) or nome_in_tribu == "NOME_COGNOME":
        return {"id": persona.pk, "nome": persona.nome, "cognome": persona.cognome}
    if nome_in_tribu == "NOME":
        return {"id": persona.pk, "nome": persona.nome, "cognome": ""}
    return None


def _totem_out(
    user,
    totem: Totem,
    *,
    attesa: bool = False,
    nome_in_tribu: str | None = None,
    branca: str | None = None,
) -> dict:
    persona = totem.persona
    if nome_in_tribu is None:
        nome_in_tribu = Impostazioni.carica().nome_in_tribu
    return {
        "id": totem.pk,
        "nome": totem.nome,
        "branca": branca,
        "persona": _proprietario(user, persona, nome_in_tribu),
        "immagine": bool(totem.immagine),
        "in_attesa": attesa and bool(totem.immagine_in_attesa),
        "versione": f"{totem.aggiornato_il:%Y%m%d%H%M%S%f}",
    }


@router.get("/tribu", response=TribuOut)
def tribu(request):
    utente = request.auth
    if not policy.vede_tribu(utente):
        raise HttpError(404, "Pagina non trovata.")
    if not policy.vede_totem_altrui(utente):
        return {
            "descrizione": "",
            "cerimonia": None,
            "mio": None,
            "totem": [],
            "da_approvare": [],
            "scrivi_il_tuo": True,
        }
    capo = policy.puo_moderare_immagini_totem(utente)
    propria = policy.persona_di(utente)
    tutti = list(
        Totem.objects.filter(persona__in=policy.nella_tribu())
        .select_related("persona")
        .order_by("nome", "pk")
    )
    mio = next((t for t in tutti if propria is not None and t.persona_id == propria.pk), None)
    imp = Impostazioni.carica()
    colori = branche([t.persona_id for t in tutti])

    def uscita(t: Totem, attesa: bool) -> dict:
        return _totem_out(
            utente,
            t,
            attesa=attesa,
            nome_in_tribu=imp.nome_in_tribu,
            branca=colori.get(t.persona_id),
        )

    return {
        "descrizione": testi.descrizione(imp),
        "cerimonia": _cerimonia_del_totem(utente),
        "mio": uscita(mio, True) if mio else None,
        "totem": [uscita(t, capo) for t in tutti if t is not mio],
        "da_approvare": ([uscita(t, True) for t in tutti if t.immagine_in_attesa] if capo else []),
    }


@router.get("/tribu/{totem_id}/immagine")
def immagine(request, totem_id: int, in_attesa: bool = False):
    """The image; the one waiting only for its owner and the capi."""
    totem = get_object_or_404(Totem, pk=totem_id)
    utente = request.auth
    if not policy.vede_totem_altrui(utente) or not policy.puo_avere_totem(totem.persona):
        raise HttpError(404, NON_TROVATO)
    if in_attesa:
        propria = policy.persona_di(utente)
        if not (
            policy.puo_moderare_immagini_totem(utente)
            or (propria is not None and propria.pk == totem.persona_id)
        ):
            raise HttpError(404, NON_TROVATO)
    file = totem.immagine_in_attesa if in_attesa else totem.immagine
    if not file:
        raise HttpError(404, "Nessuna immagine.")
    with file.open("rb") as aperto:
        risposta = HttpResponse(aperto.read(), content_type="image/jpeg")
    risposta["Cache-Control"] = "private, no-store"
    return risposta


def _da_moderare(request, totem_id: int) -> Totem:
    totem = get_object_or_404(Totem, pk=totem_id)
    if not policy.puo_moderare_immagini_totem(request.auth):
        raise HttpError(403, "Le immagini dei totem le approvano i capi.")
    return totem


class MotivoIn(Schema):
    motivo: str


@router.post("/tribu/{totem_id}/immagine/approva", response=TotemOut)
def approva(request, totem_id: int):
    totem = _o_errore(servizi.approva, _da_moderare(request, totem_id))
    return _totem_out(request.auth, totem, attesa=True)


@router.post("/tribu/{totem_id}/immagine/rifiuta", response=TotemOut)
def rifiuta(request, totem_id: int, dati: MotivoIn):
    totem = _o_errore(servizi.rifiuta, _da_moderare(request, totem_id), dati.motivo)
    return _totem_out(request.auth, totem, attesa=True)


@router.post("/tribu/{totem_id}/immagine/togli", response=TotemOut)
def togli(request, totem_id: int, dati: MotivoIn):
    totem = _o_errore(servizi.togli, _da_moderare(request, totem_id), dati.motivo)
    return _totem_out(request.auth, totem, attesa=True)


def _cerimonia_del_totem(utente) -> int | None:
    """The entry of the book «La mia tribù» links to (DEC-437): none while the book is off."""
    from apps.impostazioni import funzioni

    if not funzioni.attiva(funzioni.CERIMONIE):
        return None
    voce = policy.voci_visibili(utente).filter(cerimonia_del_totem=True).first()
    return voce.pk if voce else None


# --- On the person's page ------------------------------------------------------------


class TotemPersonaOut(Schema):
    id: int | None
    nome: str
    immagine: bool
    in_attesa: bool
    # Why a capo refused or took away the image.
    avviso: str
    versione: str
    puo_assegnare: bool
    # One's own totem name, once, while «Modifica totem» is on (DEC-418).
    puo_scrivere: bool
    # The switch, only for who may turn it on or off.
    puo_attivare_modifica: bool
    modifica_attiva: bool
    puo_caricare: bool
    # A new image waits for a capo.
    da_approvare: bool
    puo_moderare: bool


def _persona_totem(request, persona_id: int) -> Persona:
    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.vede_totem_persona(request.auth, persona):
        raise HttpError(404, NON_TROVATO)
    return persona


def _totem_persona(request, persona: Persona) -> dict:
    utente = request.auth
    totem = Totem.objects.filter(persona=persona).first()
    attivare = policy.puo_attivare_modifica_totem(utente, persona)
    return {
        "id": totem.pk if totem else None,
        "nome": totem.nome if totem else "",
        "immagine": bool(totem and totem.immagine),
        "in_attesa": bool(totem and totem.immagine_in_attesa),
        "avviso": totem.avviso_immagine if totem else "",
        "versione": f"{totem.aggiornato_il:%Y%m%d%H%M%S%f}" if totem else "",
        "puo_assegnare": policy.puo_assegnare_totem(utente, persona),
        "puo_scrivere": policy.puo_scrivere_proprio_totem(utente, persona),
        "puo_attivare_modifica": attivare,
        "modifica_attiva": attivare and policy.modifica_totem_attiva(persona),
        "puo_caricare": policy.puo_caricare_immagine_totem(utente, persona),
        "da_approvare": policy.immagine_totem_da_approvare(utente),
        "puo_moderare": policy.puo_moderare_immagini_totem(utente),
    }


@router.get("/persone/{persona_id}/totem", response=TotemPersonaOut)
def totem_persona(request, persona_id: int):
    return _totem_persona(request, _persona_totem(request, persona_id))


class NomeIn(Schema):
    # Empty: the totem name is taken away.
    nome: str = ""


@router.put("/persone/{persona_id}/totem", response=TotemPersonaOut)
def assegna(request, persona_id: int, dati: NomeIn):
    persona = _persona_totem(request, persona_id)
    utente = request.auth
    if not policy.puo_assegnare_totem(utente, persona):
        if not policy.puo_scrivere_proprio_totem(utente, persona):
            raise HttpError(
                403,
                "Il nome di totem lo assegnano lo staff dell'unità e i capigruppo; "
                "il tuo puoi scriverlo quando un capo te lo permette.",
            )
        if not dati.nome.strip():
            raise HttpError(400, "Scrivi il tuo nome di totem.")
    _o_errore(servizi.assegna, persona, dati.nome)
    return _totem_persona(request, persona)


class ModificaIn(Schema):
    attiva: bool


@router.put("/persone/{persona_id}/totem/modifica", response=TotemPersonaOut)
def modifica(request, persona_id: int, dati: ModificaIn):
    """«Modifica totem» (DEC-418): the person may write their own totem name once."""
    persona = _persona_totem(request, persona_id)
    if not policy.puo_attivare_modifica_totem(request.auth, persona):
        raise HttpError(
            403,
            "Il permesso di scrivere il nome di totem lo dà un capo che ha già il suo.",
        )
    servizi.attiva_modifica(persona, dati.attiva)
    return _totem_persona(request, persona)


@router.post("/persone/{persona_id}/totem/immagine", response=TotemPersonaOut)
def carica_immagine(request, persona_id: int, file: File[UploadedFile]):
    persona = _persona_totem(request, persona_id)
    if not policy.puo_caricare_immagine_totem(request.auth, persona):
        raise HttpError(403, "L'immagine la carica chi ha il totem, o chi lo assegna.")
    totem = Totem.objects.get(persona=persona)
    _o_errore(
        servizi.carica_immagine,
        totem,
        file,
        policy.immagine_totem_da_approvare(request.auth),
    )
    return _totem_persona(request, persona)
