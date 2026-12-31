"""Features the group may switch off (DEC-421).

A feature listed here is off until a capogruppo or the technical administrator switches it on
in the settings. Off, it is as if it did not exist: its API answers 404, its menu entry, its
notifications and its email templates disappear. Its data stay in the database, hidden, and come
back as they were when it is switched on again.

A new feature of this kind = an entry in `_FUNZIONI`, `richiedi()` at the top of each of its
endpoints, its email types in `email`, its menu entry behind the profile's `funzioni`.
"""

from dataclasses import dataclass

from ninja.errors import HttpError

from .models import Impostazioni

BABBO_NATALE = "babbo_natale"
CERIMONIE = "cerimonie"
SCOUTSHOP = "scoutshop"
IA_ESTRATTO = "ia_estratto"
AUTOISCRIZIONE = "autoiscrizione"
GRUPPI_GOOGLE = "gruppi_google"


@dataclass(frozen=True)
class Funzione:
    chiave: str
    nome: str
    # What it does, for the settings page.
    descrizione: str
    # Its email types (`catalogo_email`): hidden from the templates while it is off.
    email: tuple[str, ...] = ()


_FUNZIONI = (
    Funzione(
        BABBO_NATALE,
        "Babbo Natale segreto",
        "Scambi di regali anonimi: lo staff e i capigruppo scelgono i partecipanti, l'app "
        "estrae a caso a chi ognuno fa il regalo e lo dice solo a lui.",
        ("babbo_natale_account", "babbo_natale_partecipante", "babbo_natale_genitori"),
    ),
    Funzione(
        CERIMONIE,
        "Cerimonie e tradizioni",
        "Il libro delle cerimonie e delle tradizioni del gruppo, con la cerimonia del totem: i "
        "capi leggono tutto, i ragazzi/e solo le voci scelte per loro, i genitori niente.",
    ),
    Funzione(
        SCOUTSHOP,
        "Ordini ScoutShop",
        "Uniformi e distintivi persi da ricomprare, dal catalogo dello ScoutShop Campania: le "
        "famiglie chiedono, lo staff conferma e ordina, la famiglia rimborsa con una quota.",
        (
            "scoutshop_nuova",
            "scoutshop_da_confermare",
            "scoutshop_confermata",
            "scoutshop_pronta",
            "scoutshop_consegnata",
            "scoutshop_cambiata",
            "scoutshop_catalogo",
            "scoutshop_catalogo_fermo",
            "scoutshop_mancante",
            "scoutshop_scelta",
            "scoutshop_mancante_attesa",
        ),
    ),
)
_FUNZIONI += (
    Funzione(
        IA_ESTRATTO,
        "IA per l'estratto conto",
        "Un servizio di intelligenza artificiale aiuta il tesoriere con l'estratto conto. Per "
        "il file di una banca che l'app non conosce propone quali colonne sono data, "
        "descrizione e importi: riceve solo le intestazioni e due righe senza testi (restano "
        "date e importi). Per le righe che l'app non sa dove mettere propone la voce del "
        "Modello D: riceve il testo della banca senza i nomi delle persone del gruppo, gli "
        "IBAN, i codici fiscali, le email e i numeri lunghi, con l'importo. Attenzione: il nome "
        "di chi non è in anagrafica (un nonno che paga, un fornitore) l'app non lo riconosce e "
        "può arrivare al servizio. Il tesoriere conferma sempre. Accenderla è una scelta della Comunità capi. Va impostato il "
        "servizio, con la sua chiave, più sotto.",
    ),
)
# DEC-519
_FUNZIONI += (
    Funzione(
        AUTOISCRIZIONE,
        "Account dei ragazzi/e sotto i 14 anni dal link personale",
        "Il link personale per creare l'account, che lo staff, i capigruppo e il capo "
        "squadriglia mandano ai ragazzi/e dai 14 anni, vale anche per chi ne ha meno, se i "
        "genitori lo hanno autorizzato per iscritto. Lo staff dell'unità o un capogruppo lo "
        "segna nella scheda del ragazzo/a con «Autoiscrizione»; l'autorizzazione firmata la "
        "conserva il gruppo.",
    ),
)
# DEC-558
_FUNZIONI += (
    Funzione(
        GRUPPI_GOOGLE,
        "Mailing list con i gruppi Google",
        "Per chi ha Google Workspace: l'app crea e tiene aggiornati i gruppi Google di staff, "
        "genitori, R/S e Comunità capi, per scrivere a tutti con un solo indirizzo e per "
        "condividere le cartelle di foto e video. Gli indirizzi email dei membri vanno a "
        "Google. Spenta, i gruppi restano su Google ma l'app non li aggiorna più.",
        ("conferma_mailing_list",),
    ),
)
FUNZIONI: dict[str, Funzione] = {f.chiave: f for f in _FUNZIONI}


def attive() -> set[str]:
    return {c for c in Impostazioni.carica().funzioni_attive if c in FUNZIONI}


def attiva(chiave: str) -> bool:
    return chiave in attive()


def richiedi(chiave: str) -> None:
    """At the top of every endpoint of a feature: off, it does not exist."""
    if not attiva(chiave):
        raise HttpError(404, "Pagina non trovata.")


def imposta(chiave: str, accesa: bool) -> None:
    if chiave not in FUNZIONI:
        raise KeyError(chiave)
    imp = Impostazioni.carica()
    scelte = [c for c in imp.funzioni_attive if c in FUNZIONI and c != chiave]
    if accesa:
        scelte.append(chiave)
    imp.funzioni_attive = sorted(scelte)
    imp.save(update_fields=["funzioni_attive", "aggiornato_il"])


def email_nascoste() -> set[str]:
    """The email types of the features switched off."""
    accese = attive()
    return {e for f in _FUNZIONI if f.chiave not in accese for e in f.email}
