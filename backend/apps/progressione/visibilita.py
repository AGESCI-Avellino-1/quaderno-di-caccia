"""What the ragazzo, the parents and the CSQ read of a conquest not told yet (DEC-556).

A tappa, a specialità, a brevetto or a Promessa marked `da_comunicare` is known only to the
capi (`policy.vede_distintivi_da_comunicare`). For everybody else the Progressione is as it was
before: the path still to verify, the tappa still going on, nothing for what was recorded
directly. Every page, print and export that reads the Progressione for them goes through here."""

from apps.anagrafica.models import Persona
from apps.organizzazione.models import Branca
from apps.permessi import policy

from .models import ORDINE_FASI, Fase, PercorsoCompetenza, StatoCompetenza, Tappa


def tappe_viste(branca: str, tappe: list[Tappa], tutto: bool) -> tuple[list[Tappa], set[int]]:
    """The tappe to show and the ids of those to show as still going on, not completed. E/G:
    the badge is of the tappa that begins, so that one is not there yet; L/C: of the momento
    recognised, so that one still goes on."""
    if tutto or not any(t.da_comunicare for t in tappe):
        return tappe, set()
    viste: list[Tappa] = []
    for t in sorted(tappe, key=lambda t: ORDINE_FASI.index(Fase(t.fase))):
        if t.da_comunicare and branca != Branca.LC:
            return viste, {viste[-1].pk} if viste else set()
        viste.append(t)
        if t.da_comunicare:
            return viste, {t.pk}
    return viste, set()


def promessa_vista(periodo, tutto: bool):
    """The Promessa, or None: not made, or not told."""
    promessa = getattr(periodo, "promessa", None)
    return None if promessa is None or (promessa.da_comunicare and not tutto) else promessa


def nascosta(c: PercorsoCompetenza, user, persona: Persona) -> bool:
    """`c` does not exist for the user: conquered and recorded directly, never on the way; or
    reported by the CSQ and not confirmed yet, which the CSQ sees and the ragazzo does not."""
    if not c.da_comunicare or policy.vede_distintivi_da_comunicare(user):
        return False
    if c.da_confermare:
        return not policy.puo_segnalare_distintivi(user, persona)
    return c.storico


def ancora_da_verificare(c: PercorsoCompetenza, user) -> bool:
    """`c` is conquered, but the user still sees it to verify, as it was before."""
    return (
        c.da_comunicare
        and not c.da_confermare
        and not c.storico
        and c.stato == StatoCompetenza.RICONOSCIUTO
        and not policy.vede_distintivi_da_comunicare(user)
    )
