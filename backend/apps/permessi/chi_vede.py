"""«Chi vede cosa» (DEC-596): who reads and who changes each kind of data, in plain words.

The answers are read from `matrice.json`, which `tests/test_matrice_permessi.py` keeps equal to
what `policy.py` really answers for one invented person per profile. Here there are only the
names: which rows of the matrix the page shows and what the profiles are called. No personal
data: the matrix holds profiles, not people.
"""

import json
from functools import cache
from pathlib import Path
from typing import NamedTuple

FILE_MATRICE = Path(__file__).with_name("matrice.json")

# What a profile is called when none of the groups below holds it.
PROFILI = {
    "capogruppo": "i capigruppo",
    "ae_gruppo": "l'assistente ecclesiastico di gruppo",
    "capo_unita": "il capo unità",
    "staff": "gli altri capi dello staff dell'unità",
    "staff_altra_unita": "i capi in servizio in un'altra unità",
    "staff_clan": "i capi in servizio in un'altra unità",
    "capo_senza_servizio": "i capi che non servono in un'unità",
    "tesoriere_gruppo": "il tesoriere di gruppo",
    "delegato_censimenti": "il delegato censimenti",
    "amministratore_capo": "l'amministratore tecnico, se è un capo",
    "capo_in_attesa": "i capi non ancora registrati su BuonaStrada",
    "ex_capo": "chi non è più capo",
    "amministratore": "l'amministratore tecnico che non è un capo",
    "tesoriere_rs": "il tesoriere dell'unità, anche se non è un capo",
    "rs_maggiorenne": "i rover e le scolte maggiorenni",
    "csq": "il capo squadriglia",
    "vcsq": "il vice capo squadriglia",
    "ragazzo": "il ragazzo o la ragazza",
    "genitore": "i suoi genitori",
    "genitore_di_maggiorenne": "i genitori di un figlio maggiorenne",
    "ex_socio": "chi non è più socio",
    "estraneo": "chi ha un account ma non è del gruppo",
}

TUTTI_I_CAPI = (
    "capogruppo ae_gruppo capo_unita staff staff_altra_unita staff_clan capo_senza_servizio "
    "tesoriere_gruppo delegato_censimenti amministratore_capo"
)
# Profiles named together, the widest first.
INSIEME = [
    (TUTTI_I_CAPI, "tutti i capi del gruppo"),
    ("capogruppo ae_gruppo", "i capigruppo e l'assistente ecclesiastico di gruppo"),
    ("capo_unita staff", "lo staff dell'unità"),
    ("amministratore_capo amministratore", "l'amministratore tecnico"),
    ("csq vcsq ragazzo", "i ragazzi e le ragazze"),
]

# A capo and an adult member of the clan as the example, instead of a minor of a reparto.
CAPO = {"capo_senza_servizio": "il capo stesso"}
RS = {
    "staff_clan": "lo staff della sua unità",
    "capo_unita staff": "lo staff di un'altra unità",
    "rs_maggiorenne": "il rover o la scolta",
    "genitore_di_maggiorenne": "i suoi genitori",
}
AUTORE = {"staff": "chi l'ha scritta, finché serve nell'unità"}
FAMIGLIE = {"genitore": "i genitori"}


class Voce(NamedTuple):
    nome: str
    # Rule and case of the matrix: who reads, who changes.
    legge: tuple[str, str]
    cambia: tuple[str, str] | None
    nota: str = ""
    # What some profiles are in this example, when not the usual name.
    chiamali: dict[str, str] = {}


SEZIONI: list[tuple[str, str, list[Voce]]] = [
    (
        "Un ragazzo o una ragazza minorenne",
        "L'esempio è un socio minorenne di un reparto.",
        [
            Voce(
                "Nome e unità",
                ("puo_vedere_scheda", "ragazzo"),
                ("campi_correggibili", "ragazzo → i dati di identità"),
            ),
            Voce(
                "Data di nascita",
                ("vede_consensi_e_privacy", "ragazzo"),
                ("campi_correggibili", "ragazzo → i dati di identità"),
            ),
            Voce(
                "Contatti e indirizzo",
                ("puo_vedere_dati_sensibili", "ragazzo"),
                ("campi_correggibili", "ragazzo → i contatti"),
            ),
            Voce("Fotografia", ("puo_vedere_foto", "ragazzo"), ("puo_caricare_foto", "ragazzo")),
            Voce(
                "Scheda medica",
                ("puo_vedere_sanitarie", "ragazzo"),
                ("puo_modificare_sanitarie", "ragazzo"),
                "Ogni lettura di un capo resta nel registro degli accessi.",
            ),
            Voce(
                "Consensi sulla privacy",
                ("vede_consensi_e_privacy", "ragazzo"),
                ("campi_correggibili", "ragazzo → i consensi"),
            ),
            Voce(
                "Progressione",
                ("puo_vedere_progressione", "ragazzo"),
                ("puo_gestire_progressione", "ragazzo"),
            ),
            Voce(
                "Note dello staff aperte alla famiglia",
                ("note_visibili", "ragazzo → dello staff, per tutti"),
                ("puo_modificare_nota", "dello staff, per tutti"),
                "Chi scrive la nota sceglie chi la legge oltre ai capi. Quando non serve più "
                "nell'unità, la cambiano lo staff e i capigruppo.",
                AUTORE,
            ),
            Voce(
                "Note riservate dello staff",
                ("note_visibili", "ragazzo → dello staff, riservata"),
                ("puo_modificare_nota", "dello staff, riservata"),
                chiamali=AUTORE,
            ),
            Voce(
                "Regole sul rapporto con il minore",
                ("puo_vedere_regole_rapporto", "ragazzo"),
                ("puo_scrivere_regole_rapporto", "ragazzo"),
            ),
            Voce(
                "Quote e pagamenti",
                ("puo_vedere_quote", "ragazzo"),
                ("puo_registrare_pagamenti", "ragazzo"),
            ),
            Voce(
                "Agevolazioni sulle quote",
                ("puo_vedere_agevolazione_di", "ragazzo"),
                ("puo_registrare_agevolazioni", ""),
            ),
        ],
    ),
    (
        "Un rover o una scolta maggiorenne",
        "Dopo i 18 anni i genitori vedono quello che il figlio sceglie. L'esempio è di chi non ha "
        "scelto niente e ha compiuto 18 anni da più di sei mesi.",
        [
            Voce(
                "Contatti e indirizzo",
                ("puo_vedere_dati_sensibili", "rs_maggiorenne"),
                ("campi_correggibili", "rs_maggiorenne → i contatti"),
                chiamali=RS,
            ),
            Voce(
                "Scheda medica",
                ("puo_vedere_sanitarie", "rs_maggiorenne"),
                ("puo_modificare_sanitarie", "rs_maggiorenne"),
                chiamali=RS,
            ),
            Voce(
                "Progressione",
                ("puo_vedere_progressione", "rs_maggiorenne"),
                ("puo_gestire_progressione", "rs_maggiorenne"),
                chiamali=RS,
            ),
            Voce(
                "Quote e pagamenti",
                ("puo_vedere_quote", "rs_maggiorenne"),
                ("puo_registrare_pagamenti", "rs_maggiorenne"),
                chiamali=RS,
            ),
        ],
    ),
    (
        "Un capo",
        "",
        [
            Voce(
                "Contatti e indirizzo",
                ("puo_vedere_dati_sensibili", "capo_senza_servizio"),
                ("campi_correggibili", "capo_senza_servizio → i contatti"),
                chiamali=CAPO,
            ),
            Voce(
                "Scheda medica",
                ("puo_vedere_sanitarie", "capo_senza_servizio"),
                ("puo_modificare_sanitarie", "capo_senza_servizio"),
                "Nei giorni di un campo o di un'uscita la legge anche chi li gestisce, "
                "se quel capo ha confermato che partecipa.",
                chiamali=CAPO,
            ),
            Voce(
                "Anni di servizio e formazione",
                ("puo_vedere_fascicolo_capo", "capo_senza_servizio"),
                ("puo_modificare_fascicolo_capo", "capo_senza_servizio"),
                chiamali=CAPO,
            ),
            Voce(
                "Quote e pagamenti",
                ("puo_vedere_quote", "capo_senza_servizio"),
                ("puo_registrare_pagamenti", "capo_senza_servizio"),
                chiamali=CAPO,
            ),
        ],
    ),
    (
        "Eventi, riunioni e verbali",
        "Gli esempi dell'unità sono di un reparto.",
        [
            Voce(
                "Uscita dell'unità",
                ("eventi_visibili", "uscita_reparto"),
                ("puo_gestire_evento", "uscita_reparto"),
                chiamali=FAMIGLIE,
            ),
            Voce(
                "Chi partecipa e le presenze",
                ("puo_vedere_partecipanti", "uscita_reparto"),
                ("puo_segnare_presenze", "uscita_reparto"),
                "Una famiglia vede solo le proprie risposte e presenze.",
            ),
            Voce(
                "Evento di gruppo",
                ("eventi_visibili", "evento_di_gruppo"),
                ("puo_gestire_evento", "evento_di_gruppo"),
                chiamali=FAMIGLIE,
            ),
            Voce(
                "Verbale della Comunità capi",
                ("puo_leggere_verbale", "riunione_coca definitivo"),
                ("puo_scrivere_verbale", "riunione_coca in bozza"),
                "Una volta definitivo non si cambia più. Lo scrive anche chi è indicato per redigerlo.",
            ),
            Voce(
                "Verbale di una riunione dei genitori",
                ("puo_leggere_verbale", "riunione_genitori definitivo"),
                ("puo_scrivere_verbale", "riunione_genitori in bozza"),
                "Finché è in bozza i genitori non lo leggono.",
                FAMIGLIE,
            ),
        ],
    ),
    (
        "Bacheca",
        "",
        [
            Voce(
                "Avvisi alle famiglie di un'unità",
                ("avvisi_visibili", "in bacheca → alle famiglie del reparto"),
                ("puo_pubblicare_avviso", "al reparto"),
                "Un avviso pubblicato lo cambiano solo chi l'ha scritto e i capigruppo.",
                FAMIGLIE,
            ),
            Voce(
                "Avvisi alla Comunità capi",
                ("avvisi_visibili", "in bacheca → ai capi"),
                ("puo_pubblicare_avviso", "alla Co.Ca."),
                "Un avviso pubblicato lo cambiano solo chi l'ha scritto e i capigruppo.",
            ),
        ],
    ),
    (
        "Soldi del gruppo",
        "",
        [
            Voce(
                "Prima nota",
                ("puo_vedere_cassa", ""),
                ("puo_registrare_movimenti", "tutto il gruppo"),
                "Per la cassa di un'unità registrano anche il capo unità e il suo tesoriere.",
            ),
            Voce(
                "Estratto conto della banca",
                ("puo_gestire_estratto_conto", ""),
                ("puo_gestire_estratto_conto", ""),
            ),
        ],
    ),
    (
        "Il gruppo",
        "",
        [
            Voce(
                "Lista d'attesa",
                ("vede_lista_attesa", ""),
                ("puo_gestire_lista_attesa", "reparto"),
                "Lo staff segue la lista della propria unità.",
            ),
            Voce(
                "Richieste di iscrizione",
                ("unita_da_approvare", "reparto"),
                ("puo_approvare_iscrizione", "reparto"),
                "Lo staff segue le richieste della propria unità.",
            ),
            Voce(
                "Incarichi",
                ("puo_vedere_incarichi_di_gruppo", ""),
                ("puo_nominare", "STAFF"),
                "Il capo squadriglia e il suo vice li nomina lo staff del reparto.",
            ),
            Voce(
                "Impostazioni dell'app",
                ("vede_impostazioni", ""),
                ("puo_modificare_impostazioni", ""),
            ),
            Voce("Registro degli accessi", ("puo_vedere_registro_accessi", ""), None),
            Voce("Chi ha usato l'app al posto di altri", ("puo_vedere_impersonazioni", ""), None),
        ],
    ),
]


@cache
def _matrice() -> dict[str, dict[str, str]]:
    return json.loads(FILE_MATRICE.read_text(encoding="utf-8"))


def _profili(regola: str, caso: str) -> set[str]:
    trovati = _matrice()[regola][caso]
    return set() if trovati == "nessuno" else set(trovati.split())


def nomi(profili: set[str], chiamali: dict[str, str]) -> list[str]:
    """The profiles in plain words. Every one of them is named: none is ever left out."""
    trovati, restano = [], set(profili)
    for gruppo, nome in INSIEME:
        if (insieme := set(gruppo.split())) <= restano:
            trovati.append(chiamali.get(gruppo, nome))
            restano -= insieme
    trovati += [chiamali.get(p, nome) for p, nome in PROFILI.items() if p in restano]
    if ignoti := restano - PROFILI.keys():
        raise KeyError(f"Profiles without a name: {sorted(ignoti)}")
    return list(dict.fromkeys(trovati))


def _cella(cella: tuple[str, str] | None, chiamali: dict[str, str]) -> list[str]:
    if cella is None:
        return []
    regola, caso = cella
    interi = nomi(_profili(regola, caso), chiamali)
    # Who may change only some of those fields has a row of its own in the matrix.
    if (in_parte := f"{caso} (in parte)") in _matrice()[regola]:
        interi += [f"{n} (solo in parte)" for n in nomi(_profili(regola, in_parte), chiamali)]
    return interi


def pagina() -> list[dict]:
    return [
        {
            "titolo": titolo,
            "nota": nota,
            "voci": [
                {
                    "nome": v.nome,
                    "nota": v.nota,
                    "legge": _cella(v.legge, v.chiamali),
                    "cambia": _cella(v.cambia, v.chiamali),
                }
                for v in voci
            ],
        }
        for titolo, nota, voci in SEZIONI
    ]
