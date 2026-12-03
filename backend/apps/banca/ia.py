"""The optional AI for another bank's file (DEC-503): it proposes the format of the account
(which column is the date, the description, the amounts…) and the treasurer checks it with
the preview before saving.

Only the headers and two lines leave the server, and in those two lines every text is
replaced by «testo»: dates and amounts stay, no name, reason or account number goes out.
Nothing of the answer nor of the file is logged.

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
    """The header's line (1 = first): the first with at least three texts that are neither
    dates nor amounts, followed by a line with a date."""
    for i, riga in enumerate(righe[:30]):
        testi = [c for c in riga if testo_cella(c) and not _e_data(c) and not _e_importo(c)]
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


def _chiedi_claude(imp: Impostazioni, domanda: str, schema: dict) -> str:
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
            system=ISTRUZIONI,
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
        raise ValidationError("Claude non ha voluto rispondere: indica tu le colonne.")
    testo = next((b.text for b in risposta.content if b.type == "text"), "")
    if not testo:
        raise ValidationError("Claude non ha dato una proposta: indica tu le colonne.")
    return testo


def _chiedi_openai(imp: Impostazioni, domanda: str, schema: dict) -> str:
    if not imp.ia_modello:
        raise ValidationError("Indica il modello del servizio di IA nelle impostazioni.")
    indirizzo = (imp.ia_indirizzo or INDIRIZZO_OPENAI).rstrip("/")
    chiave = _chiave(imp)
    intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
    corpo = {
        "model": imp.ia_modello,
        "messages": [
            {"role": "system", "content": ISTRUZIONI},
            {"role": "user", "content": domanda},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "formato_estratto", "strict": True, "schema": schema},
        },
    }
    try:
        risposta = requests.post(
            f"{indirizzo}/chat/completions", json=corpo, headers=intestazioni, timeout=120
        )
    except requests.RequestException as e:
        raise ValidationError("Il servizio di IA non risponde: controlla l'indirizzo.") from e
    if risposta.status_code in (401, 403):
        raise ValidationError("La chiave del servizio di IA non è valida.")
    if risposta.status_code != 200:
        log.warning("IA dell'estratto conto: il servizio ha risposto %s", risposta.status_code)
        raise ValidationError(
            f"Il servizio di IA ha risposto con un errore ({risposta.status_code})."
        )
    try:
        return risposta.json()["choices"][0]["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise ValidationError("La risposta del servizio di IA non si legge.") from e


def proponi(contenuto: bytes) -> dict:
    """The format proposed for the file, ready for the form and its preview."""
    imp = Impostazioni.carica()
    if not imp.ia_servizio:
        raise ValidationError("Il servizio di IA non è impostato: lo fanno i capigruppo.")
    dati = campione(contenuto)
    schema = _schema(dati["intestazioni"])
    domanda = json.dumps(
        {"intestazioni": dati["intestazioni"], "esempi": dati["esempi"]}, ensure_ascii=False
    )
    chiedi = _chiedi_claude if imp.ia_servizio == "anthropic" else _chiedi_openai
    testo = chiedi(imp, domanda, schema)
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
