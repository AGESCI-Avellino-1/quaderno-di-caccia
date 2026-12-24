"""What differs today from the last applied import of BuonaStrada (DEC-548): the export's file is
read again and compared with the registry, however a value changed in the app (a correction,
forwarded or not, or none at all). Read only."""

import logging
from dataclasses import dataclass, field

from apps.anagrafica import eccezioni
from apps.anagrafica.models import (
    CAMPI_BUONASTRADA,
    ETICHETTE_CAMPI,
    Appartenenza,
    Persona,
)
from apps.anagrafica.servizi import come_testo

from .buonastrada import RigaSocio, leggi_ricerca_soci
from .models import ImportazioneBuonaStrada, StatoImportazione
from .servizi import unita_della_riga, valori_genitore, valori_socio

logger = logging.getLogger(__name__)
# BuonaStrada's own state of the member, not something to enter there.
ESCLUSI = {"stato_socio"}
UNITA = "unita"


@dataclass
class Cambio:
    campo: str
    etichetta: str
    prima: object
    dopo: object


@dataclass
class CambiGenitore:
    persona: Persona
    # Not among the parents BuonaStrada has for this child.
    nuovo: bool = False
    cambi: list[Cambio] = field(default_factory=list)


@dataclass
class CambiSocio:
    # Not in the last import: everything is to enter.
    nuovo: bool = False
    cambi: list[Cambio] = field(default_factory=list)
    genitori: list[CambiGenitore] = field(default_factory=list)
    # Names of the parents BuonaStrada has and the app has not.
    genitori_tolti: list[str] = field(default_factory=list)


def _uguali(campo: str, a, b) -> bool:
    a, b = come_testo(a), come_testo(b)
    return a.casefold() == b.casefold() if campo == "email" else a == b


def _cambi(persona: Persona, valori: dict) -> list[Cambio]:
    return [
        Cambio(campo, ETICHETTE_CAMPI[campo], prima, getattr(persona, campo))
        for campo, prima in valori.items()
        if campo in CAMPI_BUONASTRADA
        and campo not in ESCLUSI
        and not _uguali(campo, prima, getattr(persona, campo))
    ]


class Confronto:
    def __init__(self, importazione: ImportazioneBuonaStrada, righe: list[RigaSocio]):
        self.importazione = importazione
        self._per_codice: dict[str, RigaSocio] = {}
        self._per_cf: dict[str, RigaSocio] = {}
        # Each member's latest year; BuonaStrada repeats a member once per role.
        for riga in sorted(righe, key=lambda r: r.anno_scout):
            self._per_codice[riga.codice_socio] = riga
            if riga.codice_fiscale:
                self._per_cf[riga.codice_fiscale] = riga

    def _riga(self, persona: Persona) -> RigaSocio | None:
        return self._per_codice.get(persona.codice_socio or "") or self._per_cf.get(
            persona.codice_fiscale or ""
        )

    def _unita(self, persona: Persona, riga: RigaSocio) -> list[Cambio]:
        attuali = [
            a.unita
            for a in Appartenenza.objects.attive().filter(persona=persona).select_related("unita")
        ]
        su_buonastrada = unita_della_riga(riga)
        if su_buonastrada is None or not attuali or su_buonastrada in attuali:
            return []
        eccezione = eccezioni.aperta(persona)
        if eccezione is not None and eccezione.unita_id == su_buonastrada.pk:
            return []  # registered there on purpose (DEC-549)
        dopo = eccezione.unita if eccezione is not None else attuali[0]
        return [Cambio(UNITA, "Unità", str(su_buonastrada), str(dopo))]

    def socio(self, persona: Persona, genitori: list[Persona]) -> CambiSocio:
        riga = self._riga(persona)
        if riga is None:
            return CambiSocio(nuovo=True, genitori=[CambiGenitore(g, nuovo=True) for g in genitori])
        esito = CambiSocio(cambi=self._unita(persona, riga) + _cambi(persona, valori_socio(riga)))
        # By codice fiscale, then by name: a corrected codice fiscale is a change, not another
        # parent. Without one the import skips the parent (DEC-32).
        restano = [g for g in riga.genitori if g.codice_fiscale]
        for genitore in genitori:
            trovato = next(
                (g for g in restano if g.codice_fiscale == genitore.codice_fiscale), None
            ) or next(
                (
                    g
                    for g in restano
                    if (g.nome.casefold(), g.cognome.casefold())
                    == (genitore.nome.casefold(), genitore.cognome.casefold())
                ),
                None,
            )
            if trovato is None:
                esito.genitori.append(CambiGenitore(genitore, nuovo=True))
                continue
            restano.remove(trovato)
            valori = valori_genitore(trovato) | {"codice_fiscale": trovato.codice_fiscale}
            esito.genitori.append(CambiGenitore(genitore, cambi=_cambi(genitore, valori)))
        if genitori:  # an adult member's parents are not asked for: nothing to say of them
            esito.genitori_tolti = [f"{g.cognome} {g.nome}".strip() for g in restano]
        return esito


def ultimo() -> Confronto | None:
    """None without an applied import, or when its file is gone or unreadable."""
    importazione = (
        ImportazioneBuonaStrada.objects.filter(stato=StatoImportazione.APPLICATA)
        .order_by("-applicata_il")
        .first()
    )
    if importazione is None:
        return None
    try:
        with importazione.file.open("rb") as file:
            righe = leggi_ricerca_soci(file.read()).righe
    except Exception as errore:  # noqa: BLE001 - the page says that nothing could be compared
        logger.warning("Importazione %s non riletta: %s", importazione.pk, type(errore).__name__)
        return None
    return Confronto(importazione, righe)
