"""«A chi rivolgersi» (DEC-457, AGESCI policy «Crescere protetti» 2026, chapters 3 and 6): the
people to turn to about the protection of minors, from the roles in office, with their email
and mobile; the group's text for the next steps; the national address."""

from apps.anagrafica.models import Appartenenza, Persona
from apps.permessi import policy

from .models import Incarico, RuoloIncarico, TipoUnita

INDIRIZZO_NAZIONALE = "crescereprotetti@agesci.it"
TESTO_BASE = (
    "Se nel gruppo non trovi ascolto, o non te la senti di parlarne con loro, puoi rivolgerti ai "
    "Responsabili di Zona e all'Assistente ecclesiastico di Zona, e poi a quelli della Regione.\n\n"
    "Per le segnalazioni che non trovano spazio in questo percorso puoi scrivere a "
    "crescereprotetti@agesci.it: la legge soltanto il Presidente del Collegio nazionale di tutela."
)
MASSIMO_TESTO = 2000


def testo(imp) -> str:
    return imp.testo_tutela or TESTO_BASE


def _contatto(persona: Persona, ruolo: str, unita: str | None = None) -> dict:
    email = persona.email or (persona.utente.email if persona.utente_id else "")
    return {
        "persona_id": persona.pk,
        "nome": persona.nome,
        "cognome": persona.cognome,
        "ruolo": ruolo,
        "unita": unita,
        "email": email or None,
        "cellulare": persona.cellulare or None,
    }


def _unita_mie(user) -> set[int]:
    """The units of the user, of the children they still follow, and those a capo serves
    in; the units linked to them too (DEC-279)."""
    persone = list(policy.figli_visibili(user, "scheda"))
    propria = policy.persona_di(user)
    if propria is not None:
        persone.append(propria)
    unita = set(
        Appartenenza.objects.attive()
        .filter(persona__in=persone)
        .exclude(unita__tipo=TipoUnita.COMUNITA_CAPI)
        .values_list("unita_id", flat=True)
    )
    if propria is not None:
        unita |= set(
            Incarico.objects.attivi()
            .filter(persona=propria, unita__isnull=False)
            .exclude(unita__tipo=TipoUnita.COMUNITA_CAPI)
            .values_list("unita_id", flat=True)
        )
    return policy._con_collegate(unita)


def riferimenti(user) -> list[dict]:
    """The capi unità of one's own units, the capigruppo and the group's AE, in this order."""
    attivi = Incarico.objects.attivi().select_related("persona__utente", "unita")
    righe: list[dict] = []
    visti: set[tuple[int, str]] = set()

    def aggiungi(incarico: Incarico, ruolo: str, unita: str | None = None) -> None:
        chiave = (incarico.persona_id, ruolo)
        if chiave not in visti:
            visti.add(chiave)
            righe.append(_contatto(incarico.persona, ruolo, unita))

    for i in attivi.filter(ruolo=RuoloIncarico.CAPO_UNITA, unita__in=_unita_mie(user)).order_by(
        "unita__tipo", "persona__cognome"
    ):
        aggiungi(i, "Capo unità", str(i.unita))
    for i in attivi.filter(ruolo=RuoloIncarico.CAPOGRUPPO).order_by("persona__cognome"):
        aggiungi(i, "Capogruppo")
    for i in attivi.filter(ruolo=RuoloIncarico.AE_GRUPPO).order_by("persona__cognome"):
        aggiungi(i, "Assistente ecclesiastico di gruppo")
    return righe
