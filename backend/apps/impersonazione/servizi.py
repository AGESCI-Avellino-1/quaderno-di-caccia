"""Start and end the use of the app as another user (see models)."""

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.anagrafica.models import Persona
from apps.permessi import policy

from .middleware import CHIAVE_SESSIONE, CHIAVE_VISIONE
from .models import DURATA, Impersonazione, Visione


def nome(utente) -> str:
    persona = Persona.objects.filter(utente=utente).first()
    return f"{persona.nome} {persona.cognome}" if persona else utente.email


def inizia(request, bersaglio, motivo: str) -> Impersonazione:
    if getattr(request, "impersonatore", None) is not None:
        raise ValidationError("Torna prima a te.")
    if not motivo.strip():
        raise ValidationError("Scrivi perché: la persona lo leggerà.")
    if not policy.puo_impersonare(request.auth, bersaglio):
        raise PermissionError
    impersonazione = Impersonazione.objects.create(
        impersonatore=request.auth,
        nome_impersonatore=nome(request.auth),
        impersonato=bersaglio,
        motivo=motivo.strip()[:300],
        scade_il=timezone.now() + DURATA,
    )
    request.session[CHIAVE_SESSIONE] = impersonazione.pk
    return impersonazione


def termina(request) -> None:
    """ "Torna a te": ends an impersonation or a view-only look (DEC-528)."""
    impersonazione = getattr(request, "impersonazione", None)
    if impersonazione is not None:
        impersonazione.termina()
    visione = getattr(request, "visione", None)
    if visione is not None:
        visione.termina()
    request.session.pop(CHIAVE_SESSIONE, None)
    request.session.pop(CHIAVE_VISIONE, None)


# --- Looking at the app as someone else, view only (DEC-528) -------------------------------


def nome_persona(persona: Persona) -> str:
    return f"{persona.nome} {persona.cognome}"


def utente_per(persona: Persona):
    """The account the app reads as: the person's own, or for a person without one the
    stand-in account, which carries the person for `policy.persona_di`."""
    from apps.accounts.models import User

    if persona.utente_id is not None and persona.utente.is_active:
        return persona.utente
    sostituto = User.objects.filter(email=policy.EMAIL_VISIONE).first()
    if sostituto is None:
        sostituto = User.objects.create_user(email=policy.EMAIL_VISIONE, password=None)
    sostituto.persona_vista = persona
    return sostituto


def inizia_visione(request, persona: Persona, ruolo: str = "") -> Visione:
    if getattr(request, "impersonatore", None) is not None:
        raise ValidationError("Torna prima a te.")
    if not policy.puo_vedere_come(request.auth, persona):
        raise PermissionError
    request.session.pop(CHIAVE_SESSIONE, None)
    visione = Visione.objects.create(
        capogruppo=request.auth,
        nome_capogruppo=nome(request.auth),
        persona=persona,
        nome_persona=nome_persona(persona),
        ruolo=ruolo[:100],
        scade_il=timezone.now() + DURATA,
    )
    request.session[CHIAVE_VISIONE] = visione.pk
    return visione


def _ragazzi_di(*tipi) -> models.QuerySet:
    from apps.anagrafica.models import Appartenenza, RuoloAppartenenza

    return Persona.objects.filter(
        pk__in=Appartenenza.objects.attive()
        .filter(ruolo=RuoloAppartenenza.RAGAZZO, unita__tipo__in=tipi)
        .values("persona_id")
    )


def _con_incarico(*ruoli) -> models.QuerySet:
    from apps.organizzazione.models import Incarico

    return Persona.objects.filter(
        pk__in=Incarico.objects.attivi().filter(ruolo__in=ruoli).values("persona_id")
    )


def _genitori() -> models.QuerySet:
    from apps.anagrafica.models import Appartenenza, RelazioneTutela, RuoloAppartenenza

    attivi = Appartenenza.objects.attive().filter(ruolo=RuoloAppartenenza.RAGAZZO)
    return Persona.objects.filter(
        pk__in=RelazioneTutela.objects.filter(minore__in=attivi.values("persona_id")).values(
            "tutore_id"
        )
    )


def ruoli() -> list[tuple[str, str, models.QuerySet]]:
    """The roles offered with an example person each (DEC-528): who has them today."""
    from apps.organizzazione.models import RuoloIncarico, TipoUnita

    return [
        ("genitore", "Genitore di un ragazzo/a", _genitori()),
        (
            "lc",
            "Lupetto o coccinella",
            _ragazzi_di(TipoUnita.BRANCO, TipoUnita.CERCHIO, TipoUnita.BRANCO_CERCHIO),
        ),
        ("eg", "Esploratore o guida", _ragazzi_di(TipoUnita.REPARTO)),
        ("csq", "Capo squadriglia", _con_incarico(RuoloIncarico.CSQ)),
        ("rs", "Rover o scolta", _ragazzi_di(TipoUnita.NOVIZIATO, TipoUnita.CLAN_FUOCO)),
        (
            "staff",
            "Capo in servizio in un'unità",
            _con_incarico(RuoloIncarico.STAFF, RuoloIncarico.CAPO_UNITA),
        ),
        ("tesoriere_unita", "Tesoriere di un'unità", _con_incarico(RuoloIncarico.TESORIERE_UNITA)),
        (
            "tesoriere_gruppo",
            "Tesoriere del gruppo",
            _con_incarico(RuoloIncarico.TESORIERE_GRUPPO),
        ),
    ]
