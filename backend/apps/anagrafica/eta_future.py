"""The ragazzi's ages in the next associative years, coloured by branch (DEC-532).

The age here is the year minus the year of birth, the associative year counting as the year it
starts in (2026/27 → 2026): not the age at the reference date of DEC-37.
"""

from __future__ import annotations

from apps.core.anno import AnnoAssociativo
from apps.impostazioni.models import Impostazioni

from .models import Appartenenza, Persona, RuoloAppartenenza

ANNI = 5


def eta_massime(imp: Impostazioni | None = None) -> dict[str, int]:
    imp = imp or Impostazioni.carica()
    return {"LC": imp.eta_massima_lc, "EG": imp.eta_massima_eg, "RS": imp.eta_massima_rs}


def branca(eta: int, massime: dict[str, int]) -> str:
    """The branch for an age: L/C up to its maximum, then E/G, then R/S; past it the capi."""
    for chiave in ("LC", "EG", "RS"):
        if eta <= massime[chiave]:
            return chiave
    return "CAPI"


def tabella(unita: int | None = None) -> dict:
    from .servizi import unita_delle_persone

    primo = AnnoAssociativo.corrente().anno_fine - 1
    anni = list(range(primo, primo + ANNI))
    massime = eta_massime()
    membri = Appartenenza.objects.attive().filter(ruolo=RuoloAppartenenza.RAGAZZO)
    if unita is not None:
        membri = membri.filter(unita_id=unita)
    persone = list(
        Persona.objects.filter(pk__in=membri.values("persona_id"), data_nascita__isnull=False)
        .only("nome", "cognome", "data_nascita")
        .order_by("-data_nascita", "cognome", "nome")
    )
    nomi_unita = unita_delle_persone(persone)
    righe = []
    for p in persone:
        nato = p.data_nascita.year
        righe.append(
            {
                "id": p.pk,
                "nome": p.nome,
                "cognome": p.cognome,
                "unita": nomi_unita.get(p.pk, ""),
                "anno_nascita": nato,
                "eta": [
                    {"eta": anno - nato, "branca": branca(anno - nato, massime)} for anno in anni
                ],
            }
        )
    return {
        "anni": [f"{a}/{str(a + 1)[-2:]}" for a in anni],
        "eta_massime": massime,
        "righe": righe,
    }
