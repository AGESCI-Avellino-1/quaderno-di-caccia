"""A fingerprint of what a user may see (DEC-594): when it changes, the PWA empties the copies
it keeps on the device before showing anything. It is not a permission: only a way to notice
that they changed, and it never changes by itself from one day to the next."""

import json

from django.utils.crypto import salted_hmac

from apps.anagrafica.models import Appartenenza, AppartenenzaSquadriglia

from . import policy

# What the parents of an adult may still see, one by one (VisibilitaGenitori).
CATEGORIE_GENITORI = ("contatti", "sanitarie", "scheda", "quote")


def impronta_permessi(user) -> str:
    """Keyed, so that nobody reads roles or children from it."""
    persona = policy.persona_di(user)
    dati = {
        "persona": persona.pk if persona else None,
        "capo": policy.e_capo(user),
        "in_attesa": policy.e_capo_in_attesa(user),
        "amministratore": policy.e_amministratore(user),
        "incarichi": sorted(
            [i.ruolo, i.unita_id or 0, i.squadriglia_id or 0] for i in policy.incarichi_validi(user)
        ),
        "unita_servite": sorted(policy._unita_servite(user)),
        "squadriglie_guidate": sorted(
            policy.squadriglie_guidate(user).values_list("pk", flat=True)
        ),
        "unita": sorted(
            Appartenenza.objects.attive().filter(persona=persona).values_list("unita_id", "ruolo")
        ),
        "squadriglie": sorted(
            AppartenenzaSquadriglia.objects.attive()
            .filter(persona=persona)
            .values_list("squadriglia_id", flat=True)
        ),
        "tutelati": sorted(
            [p.pk, *(policy.genitori_vedono(p, c) for c in CATEGORIE_GENITORI)]
            for p in policy.tutelati(user)
        ),
    }
    testo = json.dumps(dati, sort_keys=True)
    return salted_hmac("qdc.impronta_permessi", testo, algorithm="sha256").hexdigest()
