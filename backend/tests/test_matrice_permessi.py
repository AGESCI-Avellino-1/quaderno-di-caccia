"""Who may do what, for every rule of `policy.py`, against a file kept in the repository
(DEC-596): no change of a permission goes unseen.

The file is `apps/permessi/matrice.json`; when a change is wanted, write it again with

    AGGIORNA_MATRICE=1 uv run pytest tests/test_matrice_permessi.py

and read its diff before committing: it is what changes for the people. The page «Chi vede
cosa» reads the same file.
"""

import inspect
import json
import os
from collections import defaultdict
from functools import wraps
from itertools import product
from pathlib import Path

import pytest
from django.db.models import Model, QuerySet

from apps.anagrafica import models as anagrafica
from apps.eventi.models import Evento
from apps.organizzazione.models import Squadriglia, Unita
from apps.permessi import policy
from apps.permessi.chi_vede import FILE_MATRICE, PROFILI

from .mondo_permessi import Mondo, crea_mondo, richiesta_web

RIGENERA = "AGGIORNA_MATRICE=1 uv run pytest tests/test_matrice_permessi.py"

# Public functions of policy.py that are not a question «may this user…», with the reason.
FUORI_DALLA_MATRICE = {
    "persona_di": "who an account is, not what it may do",
    "tema_branca": "colours only",
    "genitori_vedono": "asked of a person: seen through figli_visibili and the rules on persona",
    "genitori_vedono_tutto_fino_al": "a date, for the notice on the page",
    "solo_i_capigruppo_invitano": "asked of a person: seen through puo_invitare",
    "autoiscrizione_consentita": "asked of a person: seen through puo_generare_link_attivazione",
    "incarichi_validi_di": "asked of a person: the roles that count, seen through every staff rule",
    "e_uscita": "what an event is: seen through puo_preparare_busta",
    "giorni_busta": "the days of an event: seen through puo_scaricare_busta",
    "staff_dell_unita": "who is told of something, chosen by the caller",
    "chi_puo": "applies a rule given by the caller",
    "da_avvisare_per_spesa": "who is told, among those puo_rimborsare_spesa allows",
    "da_avvisare_per_paypal": "who is told, among those puo_gestire_quote allows",
    "da_avvisare_per_crediti": "the same people as da_avvisare_per_paypal",
    "clan_letti_da": "asked of a person: seen through puo_vedere_carta_clan",
    "e_capo_persona": "what a person is: seen through the rules on persona",
    "nella_tribu": "who may have a totem name: seen through puo_assegnare_totem",
    "puo_avere_totem": "asked of a person: seen through puo_assegnare_totem",
    "modifica_totem_attiva": "asked of a person: seen through puo_scrivere_proprio_totem",
    "totem_dalla_cerimonia": "asked of a person: seen through puo_scrivere_proprio_totem",
    "tribu_della_cerimonia": "who lived a ceremony: seen through voci_visibili",
    "capi_con_totem": "a fact of the group: seen through puo_attivare_modifica_totem",
    "unita_della_voce": "asked of an entry: seen through puo_scrivere_voce",
    "aggiungibili_alle_voci_tutti": "seen through aggiungibili_alle_voci",
    "lettori_delle_condizioni": "a preview for who writes, the same rule as voci_visibili",
    "membri_della_squadriglia": "seen through candidati_scambio",
}

# The rules whose parameters are not one target each.
CASI = {
    "puo_nominare": lambda b: {
        ruolo: {"ruolo": ruolo, **dove}
        for ruolo, dove in {
            "CAPOGRUPPO": {},
            "AE_GRUPPO": {},
            "TESORIERE_GRUPPO": {},
            "AMMINISTRATORE": {},
            "DELEGATO_CENSIMENTI": {},
            "SUPPORTO_GRUPPO": {},
            "SUPPORTO_EDUCATIVO": {},
            "A_DISPOSIZIONE": {},
            "DEFINITO": {},
            "CAPO_UNITA": {"unita": b["unita"]["reparto"]},
            "STAFF": {"unita": b["unita"]["reparto"]},
            "TESORIERE_UNITA": {"unita": b["unita"]["reparto"]},
            "AE_UNITA": {"unita": b["unita"]["reparto"]},
            "CSQ": {"squadriglia": b["squadriglia"]["aquile"]},
            "VCSQ": {"squadriglia": b["squadriglia"]["aquile"]},
            "CASSIERE": {"squadriglia": b["squadriglia"]["aquile"]},
            "CONSIGLIO_ANZIANI": {"unita": b["unita"]["branco"]},
        }.items()
    },
    "puo_creare_evento": lambda b: {
        "di gruppo": {"livello": "GRUPPO", "tipo": "USCITA"},
        "riunione di gruppo": {"livello": "GRUPPO", "tipo": "RIUNIONE", "cerchia": "GRUPPO"},
        "di branca": {"livello": "BRANCA", "branca": "EG"},
        "del reparto": {"livello": "UNITA", "unita_ids": [b["unita"]["reparto"].pk]},
        "riunione di staff del reparto": {
            "livello": "UNITA",
            "unita_ids": [b["unita"]["reparto"].pk],
            "cerchia": "STAFF",
        },
        "con partecipanti scelti": {"livello": "UNITA", "cerchia": "SCELTI"},
        "riunione di squadriglia": {
            "livello": "SQUADRIGLIA",
            "tipo": "RIUNIONE",
            "squadriglia": b["squadriglia"]["aquile"],
        },
        "missione di squadriglia": {
            "livello": "SQUADRIGLIA",
            "tipo": "MISSIONE",
            "squadriglia": b["squadriglia"]["aquile"],
        },
        "su BuonaCaccia": {"livello": "ESTERNO"},
    },
    "puo_creare_impresa": lambda b: {
        "del reparto": {"reparto": b["reparto"]["reparto"], "livello": "REPARTO"},
        "della squadriglia": {
            "reparto": b["reparto"]["reparto"],
            "livello": "SQUADRIGLIA",
            "squadriglia": b["squadriglia"]["aquile"],
        },
    },
    "puo_pubblicare_avviso": lambda b: {
        "al gruppo": {"unita": None, "destinatari": "TUTTI"},
        "alla Co.Ca.": {"unita": None, "destinatari": "CAPI"},
        "al reparto": {"unita": b["unita"]["reparto"], "destinatari": "FAMIGLIE"},
        "a branco e cerchio": {
            "unita": b["unita"]["branco"],
            "altra": b["unita"]["cerchio_collegato"],
            "destinatari": "FAMIGLIE",
        },
    },
    "avvisi_visibili": lambda b: {
        "in bacheca": {"scaduti": False},
        "archivio": {"scaduti": True},
    },
    "puo_scaricare_riepilogo_censimento": lambda b: {
        "tutto il gruppo": {"unita": None},
        "del reparto": {"unita": [b["unita"]["reparto"]]},
    },
    "schede_stampabili": lambda b: {
        nome: {"evento": b["evento"][nome], "persone": list(b["persona"].values())}
        for nome in ("uscita_reparto", "evento_di_gruppo", "riunione_coca")
    },
    "riunioni_dei_verbali": lambda b: {"": {"riunioni": Evento.objects.filter(tipo="RIUNIONE")}},
    "puo_segnalare_assenza": lambda b: {
        f"{persona} a {evento}": {"persona": b["persona"][persona], "evento": b["evento"][evento]}
        for persona, evento in product(
            ("ragazzo", "rs_maggiorenne"),
            ("uscita_reparto", "evento_di_gruppo", "assemblea", "buonacaccia_di_un_rs"),
        )
    },
    "puo_confermare_capo": lambda b: {
        f"{persona} a {evento}": {"persona": b["persona"][persona], "evento": b["evento"][evento]}
        for persona, evento in product(
            ("staff_altra_unita", "capo_senza_servizio", "ragazzo"),
            ("uscita_reparto", "evento_di_gruppo", "riunione_staff"),
        )
    },
    "scheda_apribile": lambda b: {
        nome: {"persona_id": persona.pk} for nome, persona in b["persona"].items()
    },
    "e_capo": lambda b: {"": {}},
}

# What the numbers in an answer are; the units, when not said here.
NUMERI = {"squadriglie_delegate": Squadriglia}
# An answer of None that means «all», where elsewhere it means «none».
NESSUN_LIMITE = {
    "unita_censimento",
    "unita_cassa_visibili",
    "unita_dei_rimborsi",
    "unita_shop",
}
# The fields of a member by kind: one by one they would hide what matters.
CAMPI = {
    "i dati di identità": anagrafica.CAMPI_IDENTITA,
    "i contatti": anagrafica.CAMPI_CONTATTO,
    "i consensi": anagrafica.CAMPI_CONSENSO,
    "la professione": ("professione",),
}


# Asked again by almost every rule: in a group that stands still they are read once.
RIPETUTE = (
    "persona_di",
    "_sospese",
    "e_capo",
    "e_capogruppo",
    "e_amministratore",
    "e_capo_in_attesa",
    "_unita_servite",
    "_livello_personale",
    "e_capo_persona",
    "_staff_della_persona",
    "_ha_incarico",
    "_csq_di",
    "_unita_ids_evento",
    "_unita_del_tesoriere",
    "puo_gestire_quote",
    "puo_indicare_redattore",
    "tutelati",
    "squadriglie_guidate",
)


def _una_volta(funzione):
    """Each question asked once; a list is read again only to be narrowed."""
    risposte = {}

    @wraps(funzione)
    def ricordata(*args, **kwargs):
        chiave = tuple(frozenset(a) if isinstance(a, set) else a for a in args) + (repr(kwargs),)
        if chiave not in risposte:
            risposte[chiave] = funzione(*args, **kwargs)
        return risposte[chiave]

    return ricordata


def _regole() -> dict:
    return {
        nome: f
        for nome, f in vars(policy).items()
        if inspect.isroutine(inspect.unwrap(f))
        and f.__module__ == policy.__name__
        and not nome.startswith("_")
    }


def _casi(nome: str, funzione, mondo: Mondo) -> dict[str, dict]:
    """The questions to ask a rule: one per target of each parameter."""
    if nome in CASI:
        return CASI[nome](mondo.bersagli)
    parametri = list(inspect.signature(funzione).parameters)[1:]
    mancanti = [x for x in parametri if x not in mondo.bersagli]
    if mancanti:
        pytest.fail(
            f"policy.{nome} chiede {mancanti}, che non è tra i bersagli: aggiungilo in "
            "tests/mondo_permessi.py, oppure scrivi i casi in CASI."
        )
    return {
        ", ".join(n for n, _ in scelta): dict(zip(parametri, (x for _, x in scelta), strict=True))
        for scelta in product(*(mondo.bersagli[x].items() for x in parametri))
    }


def _risposte(nome: str, risposta, mondo: Mondo) -> list[str]:
    """The parts of an answer: [""] for a yes, nothing for a no, one text per thing listed."""
    if risposta is None:
        return ["tutte"] if nome in NESSUN_LIMITE else []
    if isinstance(risposta, bool):
        return [""] if risposta else []
    if isinstance(risposta, str):
        return [str(risposta)]
    if isinstance(risposta, int):
        risposta = [risposta]
    if nome == "campi_correggibili":
        parti = [
            f"{gruppo}{'' if set(campi) <= risposta else ' (in parte)'}"
            for gruppo, campi in CAMPI.items()
            if set(campi) & risposta
        ]
        altri = risposta - {c for campi in CAMPI.values() for c in campi}
        return parti + (["gli altri dati"] if altri else [])
    if isinstance(risposta, tuple):  # several lists
        return [x for parte in risposta for x in _risposte(nome, parte, mondo)]
    if isinstance(risposta, QuerySet):
        risposta = list(risposta)
    modello = NUMERI.get(nome, Unita)
    return [
        mondo.nome_di(x) if isinstance(x, Model) else mondo.nomi[(modello, x)] for x in risposta
    ]


def _calcola(mondo: Mondo) -> dict[str, dict[str, str]]:
    ordine = list(PROFILI)
    matrice = {}
    for nome, funzione in sorted(_regole().items()):
        if nome in FUORI_DALLA_MATRICE:
            continue
        righe: dict[str, set[str]] = defaultdict(set)
        con_richiesta = next(iter(inspect.signature(funzione).parameters)) == "request"
        for caso, argomenti in _casi(nome, funzione, mondo).items():
            righe[caso] = set()
            for profilo, utente in mondo.profili.items():
                chi = richiesta_web(utente) if con_richiesta else utente
                for parte in _risposte(nome, funzione(chi, **argomenti), mondo):
                    righe[" → ".join(x for x in (caso, parte) if x)].add(profilo)
        if any(" → " in caso for caso in righe) or len(righe) > 1:
            # A list: the bare question says nothing more, unless nobody gets anything.
            righe = {c: v for c, v in righe.items() if v or c not in _con_parti(righe)}
        matrice[nome] = {
            caso: " ".join(sorted(chi, key=ordine.index)) or "nessuno"
            for caso, chi in sorted(righe.items())
        }
    return matrice


def _con_parti(righe) -> set[str]:
    """The questions answered with a list by somebody."""
    parti = {caso.rpartition(" → ")[0] for caso in righe if " → " in caso}
    return parti | ({""} if len(righe) > 1 else set())


def _differenze(prima: dict, dopo: dict) -> list[str]:
    righe = []
    for regola in sorted(prima.keys() | dopo.keys()):
        if regola not in prima:
            righe.append(f"{regola}: regola nuova")
        elif regola not in dopo:
            righe.append(f"{regola}: regola tolta")
        vecchia, nuova = prima.get(regola, {}), dopo.get(regola, {})
        for caso in sorted(vecchia.keys() | nuova.keys()):
            a = set(vecchia.get(caso, "").split()) - {"nessuno"}
            b = set(nuova.get(caso, "").split()) - {"nessuno"}
            quale = f"{regola} [{caso}]" if caso else regola
            for verbo, chi in (("ora anche", b - a), ("non più", a - b)):
                if chi:
                    righe.append(f"{quale}: {verbo} {', '.join(sorted(chi))}")
            if a == b and (caso in vecchia) != (caso in nuova):
                righe.append(f"{quale}: caso {'nuovo' if caso in nuova else 'tolto'}")
    return righe


@pytest.mark.django_db
def test_la_matrice_dei_permessi_non_cambia_da_sola(monkeypatch):
    mondo = crea_mondo()
    for nome in RIPETUTE:
        monkeypatch.setattr(policy, nome, _una_volta(getattr(policy, nome)))
    assert list(PROFILI) == sorted(mondo.profili, key=list(PROFILI).index)
    calcolata = _calcola(mondo)
    if os.environ.get("AGGIORNA_MATRICE"):
        testo = json.dumps(calcolata, ensure_ascii=False, indent=1) + "\n"
        Path(FILE_MATRICE).write_text(testo, encoding="utf-8")
    salvata = json.loads(Path(FILE_MATRICE).read_text(encoding="utf-8"))
    if salvata != calcolata:
        pytest.fail(
            "I permessi sono cambiati:\n  "
            + "\n  ".join(_differenze(salvata, calcolata))
            + f"\nSe è quello che vuoi, da backend/: {RIGENERA}\npoi rileggi la differenza del file.",
            pytrace=False,
        )


def test_ogni_regola_e_nella_matrice_o_esclusa_con_un_motivo():
    nella_matrice = set(json.loads(Path(FILE_MATRICE).read_text(encoding="utf-8")))
    regole = set(_regole())
    assert regole - nella_matrice - FUORI_DALLA_MATRICE.keys() == set()
    assert (nella_matrice | FUORI_DALLA_MATRICE.keys()) - regole == set()
    assert nella_matrice & FUORI_DALLA_MATRICE.keys() == set()


def test_le_differenze_dicono_chi_guadagna_e_chi_perde():
    prima = {"puo_x": {"ragazzo": "capogruppo staff", "rs": "nessuno"}, "puo_y": {"": "staff"}}
    dopo = {"puo_x": {"ragazzo": "capogruppo csq", "rs": "nessuno"}}
    assert _differenze(prima, dopo) == [
        "puo_x [ragazzo]: ora anche csq",
        "puo_x [ragazzo]: non più staff",
        "puo_y: regola tolta",
        "puo_y: non più staff",
    ]
