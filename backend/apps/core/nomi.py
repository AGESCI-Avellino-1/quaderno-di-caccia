"""Names written by who has no account yet: they end up in emails, to an address they chose."""

import re

from django.core.exceptions import ValidationError

# What a name never has and the address of a site or of a person does: "://", "/", "@",
# "www.", a dot between two letters ("esempio.it").
_DA_INDIRIZZO = re.compile(r"[/\\@<>]|://|www\.|\w\.[^\W\d_]{2,}", re.IGNORECASE)


def controlla_nomi(*nomi: str) -> None:
    if any(_DA_INDIRIZZO.search(nome) for nome in nomi):
        raise ValidationError(
            "Nel nome e nel cognome scrivi solo il nome e il cognome, senza indirizzi di siti o "
            "di posta. Dopo un punto metti uno spazio."
        )
