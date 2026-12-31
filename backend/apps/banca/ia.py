"""The optional AI of the bank statement.

For another bank's file (DEC-503) it proposes the format of the account (which column is the
date, the description, the amounts…) and the treasurer checks it with the preview before
saving. Only the headers and two lines leave the server, and in those two lines every text is
replaced by «testo»: dates and amounts stay, no name, reason or account number goes out. A
header that looks like a line, or holds a name of the registry, stops everything.

For the lines still without a category (DEC-513) it proposes one of the Modello D: the line's
text leaves the server without the names of the group's people, IBANs, codici fiscali, emails
and long numbers (`anonimo`), with the amount and whether money came in or went out. The name of
who is not in the registry (a grandparent who pays, a supplier) is not recognised and goes out:
the app says so next to the switch. The treasurer confirms every line.

Nothing of the answers, of the file or of the lines is logged.

The service is the group's (`Impostazioni.ia_*`): Claude through the Anthropic SDK, or a
service with OpenAI's chat completions interface (also a local one), by plain HTTP.
"""

import json
import logging
import re
from datetime import date, datetime

import requests
from django.core.exceptions import ValidationError

from apps.impostazioni import segreti
from apps.impostazioni.models import Impostazioni

from .configurabile import data, numero, righe_del_file, testo_cella
from .models import FormatoData

log = logging.getLogger(__name__)

MODELLO_CLAUDE = "claude-opus-5-5"
# Models that take the server-side fallback when a safety classifier declines.
CON_FALLBACK = {"claude-opus-5-5", "claude-opus-5", "claude-fable-5-2", "claude-fable-5-1"}
INDIRIZZO_OPENAI = "https://api.openai.com/v1"
TESTO = "testo"
RIGHE_DI_ESEMPIO = 2
# A long run of digits is an account or card number, not an amount.
TROPPE_CIFRE = 11
CAMPI_COLONNA = (
    "colonna_data",
    "colonna_descrizione",
    "colonna_dettaglio",
    "colonna_importo",
    "colonna_accrediti",
    "colonna_addebiti",
    "colonna_data_valuta",
    "colonna_saldo",
)
ISTRUZIONI = (
    "You configure how an Italian bank account statement file is read. You receive the "
    "column headers of the file and two example lines, where every text was replaced by "
    f"«{TESTO}»: only dates and amounts are real. Map each role to the header that holds it, "
    "or to an empty string when the file has none: colonna_data (the booking date), "
    "colonna_descrizione (the short description of the operation), colonna_dettaglio (a "
    "longer description, if separate), colonna_importo (one signed amount) or else "
    "colonna_accrediti and colonna_addebiti (money in and money out in two columns), "
    "colonna_data_valuta (the value date), colonna_saldo (the balance after each line). "
    "Use either colonna_importo or both colonna_accrediti and colonna_addebiti, never all "
    "three. Choose formato_data from the allowed values by the example dates, and "
    "separatore_decimali (',' or '.') by the example amounts."
)


# --- What goes out -------------------------------------------------------------------------------


def _e_data(valore) -> bool:
    if isinstance(valore, date | datetime):
        return True
    return any(data(valore, f) is not None for f in FormatoData.values)


def _e_importo(valore) -> bool:
    if isinstance(valore, int | float) and not isinstance(valore, bool):
        return len(str(abs(int(valore)))) < TROPPE_CIFRE
    testo = testo_cella(valore)
    if not re.fullmatch(r"[-+]?\s*€?\s*[\d.,]+\s*-?\s*€?", testo):
        return False
    cifre = re.sub(r"\D", "", testo)
    return 0 < len(cifre) < TROPPE_CIFRE and numero(testo) is not None


def maschera(valore) -> str:
    """A cell of an example line: dates and amounts stay, any other text becomes «testo»."""
    if valore in (None, ""):
        return ""
    if _e_data(valore) or _e_importo(valore):
        return testo_cella(valore)
    return TESTO


def trova_intestazione(righe: list[list]) -> int:
    """The header's line (1 = first): the first with at least three texts, no date, amount or
    number of three digits or more (it would be a line, or the account holder's data), followed
    by a line with a date."""
    for i, riga in enumerate(righe[:30]):
        testi = [c for c in riga if testo_cella(c)]
        if any(_e_data(c) or _e_importo(c) or re.search(r"\d{3}", testo_cella(c)) for c in testi):
            continue
        dopo = righe[i + 1] if i + 1 < len(righe) else []
        if len(testi) >= 3 and any(_e_data(c) for c in dopo):
            return i + 1
    raise ValidationError(
        "Non trovo la riga delle intestazioni: indica tu le colonne con l'anteprima."
    )


def campione(contenuto: bytes) -> dict:
    """What the AI receives: the headers and two masked lines."""
    righe = righe_del_file(contenuto)
    riga = trova_intestazione(righe)
    intestazioni = [testo_cella(c) for c in righe[riga - 1]]
    esempi = [[maschera(c) for c in r] for r in righe[riga:] if any(_e_data(c) for c in r)][
        :RIGHE_DI_ESEMPIO
    ]
    return {"riga_intestazione": riga, "intestazioni": intestazioni, "esempi": esempi}


def _schema(intestazioni: list[str]) -> dict:
    scelte = sorted({h for h in intestazioni if h}) + [""]
    proprieta = {c: {"type": "string", "enum": scelte} for c in CAMPI_COLONNA}
    proprieta["formato_data"] = {"type": "string", "enum": list(FormatoData.values)}
    proprieta["separatore_decimali"] = {"type": "string", "enum": [",", "."]}
    return {
        "type": "object",
        "properties": proprieta,
        "required": list(proprieta),
        "additionalProperties": False,
    }


# --- The services ----------------------------------------------------------------------------------


def _chiave(imp: Impostazioni) -> str:
    if not imp.ia_chiave:
        return ""
    chiave = segreti.decifra(imp.ia_chiave)
    if chiave is None:
        raise ValidationError(
            "La chiave del servizio di IA non si legge più: scrivila di nuovo nelle impostazioni."
        )
    return chiave


def _chiedi_claude(imp: Impostazioni, domanda: str, schema: dict, istruzioni: str) -> str:
    import anthropic

    chiave = _chiave(imp)
    if not chiave:
        raise ValidationError("Manca la chiave di Claude nelle impostazioni.")
    modello = imp.ia_modello or MODELLO_CLAUDE
    client = anthropic.Anthropic(api_key=chiave, timeout=120.0, max_retries=2)
    opzioni = {}
    if modello in CON_FALLBACK:
        # If a safety classifier declines, the server runs the request on another model.
        opzioni = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
    try:
        risposta = client.beta.messages.create(
            model=modello,
            max_tokens=4000,
            system=istruzioni,
            output_config={
                "effort": "low",
                "format": {"type": "json_schema", "schema": schema},
            },
            messages=[{"role": "user", "content": domanda}],
            **opzioni,
        )
    except anthropic.AuthenticationError as e:
        raise ValidationError("La chiave di Claude non è valida.") from e
    except anthropic.RateLimitError as e:
        raise ValidationError("Claude ha troppe richieste in questo momento: riprova.") from e
    except anthropic.APIConnectionError as e:
        raise ValidationError("Claude non risponde: riprova più tardi.") from e
    except anthropic.APIStatusError as e:
        log.warning("IA dell'estratto conto: Claude ha risposto %s", e.status_code)
        raise ValidationError(f"Claude ha risposto con un errore ({e.status_code}).") from e
    if risposta.stop_reason == "refusal":
        raise ValidationError("Claude non ha voluto rispondere: fai tu la scelta.")
    testo = next((b.text for b in risposta.content if b.type == "text"), "")
    if not testo:
        raise ValidationError("Claude non ha dato una proposta: fai tu la scelta.")
    return testo


# One message whatever went wrong at the address written in the settings; the log has the status.
NON_VA = (
    "Il servizio di IA non ha dato una risposta utilizzabile: controlla indirizzo, chiave e "
    "modello nelle impostazioni."
)


def _chiedi_openai(imp: Impostazioni, domanda: str, schema: dict, istruzioni: str) -> str:
    if not imp.ia_modello:
        raise ValidationError("Indica il modello del servizio di IA nelle impostazioni.")
    indirizzo = (imp.ia_indirizzo or INDIRIZZO_OPENAI).rstrip("/")
    chiave = _chiave(imp)
    intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
    corpo = {
        "model": imp.ia_modello,
        "messages": [
            {"role": "system", "content": istruzioni},
            {"role": "user", "content": domanda},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "proposta", "strict": True, "schema": schema},
        },
    }
    try:
        risposta = requests.post(
            f"{indirizzo}/chat/completions", json=corpo, headers=intestazioni, timeout=120
        )
    except requests.RequestException as e:
        raise ValidationError(NON_VA) from e
    if risposta.status_code != 200:
        log.warning("IA dell'estratto conto: il servizio ha risposto %s", risposta.status_code)
        raise ValidationError(NON_VA)
    try:
        return risposta.json()["choices"][0]["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise ValidationError(NON_VA) from e


def _servizio() -> Impostazioni:
    imp = Impostazioni.carica()
    if not imp.ia_servizio:
        raise ValidationError("Il servizio di IA non è impostato: lo fanno i capigruppo.")
    return imp


def _chiedi(imp: Impostazioni, domanda: str, schema: dict, istruzioni: str) -> str:
    chiedi = _chiedi_claude if imp.ia_servizio == "anthropic" else _chiedi_openai
    return chiedi(imp, domanda, schema, istruzioni)


def proponi(contenuto: bytes) -> dict:
    """The format proposed for the file, ready for the form and its preview."""
    imp = _servizio()
    dati = campione(contenuto)
    nomi = nomi_del_gruppo()
    if any(anonimo(h, nomi) != re.sub(r"\s+", " ", _maiuscolo(h)) for h in dati["intestazioni"]):
        raise ValidationError(
            "Nella riga delle intestazioni c'è un nome o un numero di conto: indica tu le colonne "
            "con l'anteprima."
        )
    schema = _schema(dati["intestazioni"])
    domanda = json.dumps(
        {"intestazioni": dati["intestazioni"], "esempi": dati["esempi"]}, ensure_ascii=False
    )
    testo = _chiedi(imp, domanda, schema, ISTRUZIONI)
    try:
        proposta = json.loads(testo)
    except ValueError as e:
        raise ValidationError("La risposta del servizio di IA non si legge.") from e
    return valida(proposta, dati["intestazioni"], dati["riga_intestazione"])


def valida(proposta: dict, intestazioni: list[str], riga: int) -> dict:
    """Only headers of the file, allowed date formats and separators: anything else is
    dropped, the treasurer fills it in."""
    uscita = {"riga_intestazione": riga}
    for campo in CAMPI_COLONNA:
        valore = proposta.get(campo) if isinstance(proposta, dict) else None
        uscita[campo] = valore if isinstance(valore, str) and valore in intestazioni else ""
    formato = proposta.get("formato_data") if isinstance(proposta, dict) else None
    uscita["formato_data"] = formato if formato in FormatoData.values else FormatoData.GG_MM_AAAA
    separatore = proposta.get("separatore_decimali") if isinstance(proposta, dict) else None
    uscita["separatore_decimali"] = separatore if separatore in (",", ".") else ","
    if uscita["colonna_importo"]:
        uscita["colonna_accrediti"] = uscita["colonna_addebiti"] = ""
    return uscita


# --- The categories of the lines without one (DEC-513) ------------------------------------------

ISTRUZIONI_VOCI = (
    "You help the treasurer of an Italian scout group (AGESCI) file the lines of the group's "
    "bank or PayPal statement under the categories of the Modello D, the association's "
    "cash-basis budget. You receive some lines, each with a number, whether money came in "
    "(entrata) or went out (uscita), the amount in euro and the bank's text, where the names "
    "of people and every account, card or tax number were replaced by placeholders in square "
    "brackets; and the categories, each with its id, side (E = income, U = expense), budget "
    "line and name. For each line choose the category that fits it best, on the line's side, "
    "or an empty string when the text does not tell enough. The treasurer checks every "
    "proposal."
)
MASSIMO_RIGHE_IA = 50
# Placeholders for what never leaves the server.
PERSONA, NUMERO = "[persona]", "[numero]"
# A letter: the text is in capitals without accents by then (`_maiuscolo`).
_LETTERA = r"[^\W\d_]"
_EMAIL = re.compile(r"[\w.%+-]+@[\w.-]+\.\w{2,}")
# Numbers are written whole or in groups, with spaces, dashes, dots or slashes in between.
_FRA = r"[ .\-/]?"
_IBAN = re.compile(rf"\b{_LETTERA}{{2}}\d{{2}}[^\W_]{{11,30}}\b")
# An Italian one split anywhere, then any other in groups of four.
_IBAN_ITALIANO = re.compile(
    rf"\bIT{_FRA}\d{_FRA}\d{_FRA}{_LETTERA}(?:{_FRA}\d){{10}}(?:{_FRA}[^\W_]){{12}}\b"
)
_IBAN_A_GRUPPI = re.compile(
    rf"\b{_LETTERA}{{2}}\d{{2}}(?:[ .\-][^\W_]{{4}}){{2,7}}(?:[ .\-][^\W_]{{1,3}})?\b"
)
_CODICE_FISCALE = re.compile(
    rf"\b{_LETTERA}{{3}} ?{_LETTERA}{{3}} ?\d{{2}}{_LETTERA}\d{{2}} ?{_LETTERA}\d{{3}} ?{_LETTERA}\b"
)
# A card with some digits already hidden by the bank: the last four too.
_CARTA = re.compile(r"(?<![^\W_])(?:[\dX*]{4}[ \-]?){3}[\dX*]{4}(?![^\W_])")
# Five digits or more, phones with brackets included.
_CIFRE = re.compile(r"\+?\d(?:[ .\-/()]{0,2}\d){4,}")
# Parts of surnames that alone say nothing about anyone, and are words of every text.
_PARTICELLE = {
    *("DA", "DE", "DI", "LA", "LE", "LO"),
    *("DAL", "DALLA", "DEGLI", "DEI", "DEL", "DELL", "DELLA", "DELLE"),
}


def _maiuscolo(testo: str) -> str:
    import unicodedata

    testo = unicodedata.normalize("NFKD", testo.upper())
    return "".join(c for c in testo if not unicodedata.combining(c))


def nomi_del_gruppo() -> set[str]:
    """Every word of the names and surnames in the registry, as the bank writes them."""
    from apps.anagrafica.models import Persona

    parole = set()
    for nome, cognome in Persona.objects.values_list("nome", "cognome"):
        parole.update(re.findall(rf"{_LETTERA}{{2,}}", _maiuscolo(f"{nome} {cognome}")))
        # "D'Amico" and "De Luca" may arrive as "DAMICO" and "DELUCA".
        parole.add("".join(re.findall(_LETTERA, _maiuscolo(cognome))))
    return {p for p in parole - _PARTICELLE if len(p) >= 2}


def anonimo(testo: str, nomi: set[str]) -> str:
    """The bank's text without emails, IBANs, codici fiscali, long numbers and the words of
    the group's people's names."""
    testo = _maiuscolo(testo)
    testo = _EMAIL.sub(PERSONA, testo)
    for numero_ in (_IBAN, _IBAN_ITALIANO):
        testo = numero_.sub(NUMERO, testo)
    # Four words of four letters are not an account: the digits tell.
    testo = _IBAN_A_GRUPPI.sub(
        lambda m: NUMERO if sum(c.isdigit() for c in m[0]) >= 12 else m[0], testo
    )
    for numero_ in (_CODICE_FISCALE, _CARTA, _CIFRE):
        testo = numero_.sub(NUMERO, testo)
    pezzi = re.split(rf"({_LETTERA}+)", testo)
    testo = "".join(PERSONA if p in nomi else p for p in pezzi)
    # One placeholder for a name and surname side by side.
    testo = re.sub(r"\[persona\](?:[\s,.']*\[persona\])+", PERSONA, testo, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", testo).strip()


def _schema_voci(ids: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "proposte": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "n": {"type": "integer"},
                        "voce_id": {"type": "string", "enum": [*ids, ""]},
                    },
                    "required": ["n", "voce_id"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["proposte"],
        "additionalProperties": False,
    }


def proponi_voci(righe: list) -> dict[int, str]:
    """A category for each line (RigaBanca) the AI can place: {line id: category id}. Only
    categories of the line's balance year, on its side, chosen by hand."""
    from apps.cassa.catalogo import ENTRATA, USCITA, catalogo_del_giorno

    imp = _servizio()
    nomi = nomi_del_gruppo()
    per_anno: dict[str, tuple] = {}
    for riga in righe[:MASSIMO_RIGHE_IA]:
        cat = catalogo_del_giorno(riga.data)
        per_anno.setdefault(cat.anno_bilancio, (cat, []))[1].append(riga)
    proposte: dict[int, str] = {}
    for cat, del_anno in per_anno.values():
        voci = [v for v in cat.voci if v.a_mano]
        domanda = json.dumps(
            {
                "righe": [
                    {
                        "n": n,
                        "verso": "entrata" if r.lordo > 0 else "uscita",
                        "importo": str(abs(r.lordo)),
                        "testo": anonimo(f"{r.operazione} {r.dettaglio}", nomi),
                    }
                    for n, r in enumerate(del_anno, 1)
                ],
                "voci": [
                    {
                        "id": v.id,
                        "lato": v.lato,
                        "riga": f"{v.riga} {v.titolo_riga}",
                        "nome": v.nome,
                    }
                    for v in voci
                ],
            },
            ensure_ascii=False,
        )
        testo = _chiedi(imp, domanda, _schema_voci([v.id for v in voci]), ISTRUZIONI_VOCI)
        try:
            risposta = json.loads(testo)
            elenco = risposta["proposte"] if isinstance(risposta, dict) else []
        except (ValueError, KeyError) as e:
            raise ValidationError("La risposta del servizio di IA non si legge.") from e
        lati = {v.id: v.lato for v in voci}
        for proposta in elenco if isinstance(elenco, list) else []:
            if not isinstance(proposta, dict):
                continue
            n, voce = proposta.get("n"), proposta.get("voce_id")
            if not isinstance(n, int) or not 1 <= n <= len(del_anno) or voce not in lati:
                continue
            riga = del_anno[n - 1]
            if lati[voce] == (ENTRATA if riga.lordo > 0 else USCITA):
                proposte[riga.pk] = voce
    return proposte
