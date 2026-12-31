"""The Excel file of who has completed the census, to enter on BuonaStrada (DEC-548): their data
and their parents', what differs from the last import in evidence. Made on request, never stored;
never the medical form nor amounts."""

import io
from datetime import date

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.comments import Comment
from openpyxl.styles import Font, PatternFill

from apps.anagrafica import eccezioni
from apps.anagrafica.models import ETICHETTE_CAMPI, Persona, RelazioneTutela
from apps.core.anno import AnnoAssociativo
from apps.core.excel import scrivi
from apps.importazione import confronto
from apps.importazione.confronto import CambiSocio

from . import censimento
from .esportazione import _larghezze
from .models import ModoPrivacy

CAMBIATO = "FFE08A"
RESPONSABILITA = "Responsabilità genitoriale"
CAMPI_SOCIO = (
    "cognome",
    "nome",
    "sesso",
    "data_nascita",
    "luogo_nascita",
    "codice_fiscale",
    "indirizzo",
    "civico",
    "comune",
    "provincia",
    "cap",
    "email",
    "cellulare",
    "professione",
    "consenso_iscrizione",
    "consenso_foto",
    "consenso_commerciale",
    "consenso_riviste",
)
CAMPI_GENITORE = (
    "cognome",
    "nome",
    "codice_fiscale",
    "data_nascita",
    "luogo_nascita",
    "email",
    "cellulare",
)
PRIMA_DEI_DATI = ("Inserito su BuonaStrada", "Codice socio", "Unità", "Ragazzo/a o capo")
DOPO_I_DATI = ("Privacy", "Dati cambiati")
CAMBI = ("Unità", "Codice socio", "Socio", "Dato di", "Dato", "Su BuonaStrada", "Nell'app")


def leggibile(valore) -> str:
    if isinstance(valore, bool):
        return "sì" if valore else "no"
    if isinstance(valore, date):
        return f"{valore:%d/%m/%Y}"
    return "" if valore is None else str(valore)


def _genitori(persona: Persona) -> list[RelazioneTutela]:
    """Who holds the parental responsibility for a minor: BuonaStrada wants them only then."""
    if not persona.e_minorenne():
        return []
    return list(
        persona.tutori.filter(responsabilita_genitoriale=True)
        .select_related("tutore")
        .order_by("tutore__cognome", "tutore__nome")
    )


def _privacy(riga: dict) -> str:
    if riga["modo"] == ModoPrivacy.CARTACEA:
        fatto = "già caricato" if riga["caricato_su_buonastrada"] else "da caricare"
        return f"modulo firmato, {fatto} su BuonaStrada"
    return "gestione digitale" if riga["modo"] == ModoPrivacy.DIGITALE else ""


def righe() -> tuple[list[dict], confronto.Confronto | None]:
    """Who has completed the census, who is still to enter first."""
    anno = AnnoAssociativo.corrente().anno_fine
    ultimo = confronto.ultimo()
    completati = []
    for persona, unita, capo in censimento.membri():
        riga = censimento.riga(persona, unita, capo, anno)
        if riga["stato"] != censimento.COMPLETATO:
            continue
        tutele = _genitori(persona)
        eccezione = eccezioni.aperta(persona)
        completati.append(
            riga
            | {
                "persona": persona,
                # Where BuonaStrada has them, when it is another unit on purpose (DEC-549).
                "unita": str(eccezione.unita) if eccezione else unita,
                "tutele": tutele,
                "cambi": (
                    ultimo.socio(persona, [t.tutore for t in tutele]) if ultimo else CambiSocio()
                ),
            }
        )
    completati.sort(
        key=lambda r: (r["inserito_su_buonastrada"], r["unita"], r["cognome"], r["nome"])
    )
    return completati, ultimo


def _dettaglio(riga: dict) -> list[list[str]]:
    """The second sheet: BuonaStrada's value next to the new one, one row each."""
    cambi: CambiSocio = riga["cambi"]
    socio = f"{riga['cognome']} {riga['nome']}"
    base = [riga["unita"], riga["codice_socio"] or "", socio]
    if cambi.nuovo:
        return [[*base, "socio/a", "Tutti i dati", "non era nell'ultima importazione", "nuovo/a"]]
    voci = [
        [*base, "socio/a", c.etichetta, leggibile(c.prima), leggibile(c.dopo)] for c in cambi.cambi
    ]
    for g in cambi.genitori:
        nome = str(g.persona)
        if g.nuovo:
            voci.append([*base, nome, RESPONSABILITA, "non c'è", "aggiunto"])
        voci += [[*base, nome, c.etichetta, leggibile(c.prima), leggibile(c.dopo)] for c in g.cambi]
    voci += [[*base, nome, RESPONSABILITA, "c'è", "non c'è più"] for nome in cambi.genitori_tolti]
    return voci


def _evidenzia(cella, prima: str | None = None) -> None:
    cella.fill = PatternFill("solid", fgColor=CAMBIATO)
    if prima is not None:
        testo = ILLEGAL_CHARACTERS_RE.sub("", prima or "vuoto")
        cella.comment = Comment(f"Su BuonaStrada: {testo}", "Quaderno di Caccia")


def xlsx(dati: list[dict], ultimo: confronto.Confronto | None, giorno: date) -> bytes:
    """`dati` and `ultimo` are from `righe()`."""
    libro = Workbook()
    soci = libro.active
    soci.title = "Soci"
    quanti = max([1, *(len(r["tutele"]) for r in dati)])
    intestazione = [
        *PRIMA_DEI_DATI,
        *(ETICHETTE_CAMPI[c] for c in CAMPI_SOCIO),
        *DOPO_I_DATI,
        *(
            f"Genitore {n}: {nome}"
            for n in range(1, quanti + 1)
            for nome in ("tipo", *(ETICHETTE_CAMPI[c].lower() for c in CAMPI_GENITORE))
        ),
    ]
    scrivi(soci, intestazione, True)
    primo_genitore = len(PRIMA_DEI_DATI) + len(CAMPI_SOCIO) + len(DOPO_I_DATI) + 1
    larghezza = len(CAMPI_GENITORE) + 1
    dettaglio: list[list[str]] = []
    for riga in dati:
        persona, cambi = riga["persona"], riga["cambi"]
        voci = _dettaglio(riga)
        dettaglio += voci
        sintesi = (
            "nuovo/a: non era nell'ultima importazione"
            if cambi.nuovo
            else "; ".join(v[4] if v[3] == "socio/a" else f"{v[4]} di {v[3]}" for v in voci)
        )
        codice = persona.codice_socio or ""
        scrivi(
            soci,
            [
                "sì" if riga["inserito_su_buonastrada"] else "no",
                f"{codice} (provvisorio)" if riga["provvisorio"] else codice,
                riga["unita"],
                "capo" if riga["capo"] else "ragazzo/a",
                *(leggibile(getattr(persona, c)) for c in CAMPI_SOCIO),
                _privacy(riga),
                sintesi,
                *(
                    valore
                    for t in riga["tutele"]
                    for valore in (
                        t.get_tipo_display(),
                        *(leggibile(getattr(t.tutore, c)) for c in CAMPI_GENITORE),
                    )
                ),
            ],
        )
        numero = soci.max_row
        colonne = {"unita": 3} | {
            c: n for n, c in enumerate(CAMPI_SOCIO, start=len(PRIMA_DEI_DATI) + 1)
        }
        if cambi.nuovo:
            for colonna in colonne.values():
                _evidenzia(soci.cell(numero, colonna))
        for c in cambi.cambi:
            if c.campo in colonne:
                _evidenzia(soci.cell(numero, colonne[c.campo]), leggibile(c.prima))
        # In the same order as `tutele`.
        for n, g in enumerate(cambi.genitori):
            inizio = primo_genitore + n * larghezza
            if g.nuovo:
                for colonna in range(inizio, inizio + larghezza):
                    _evidenzia(soci.cell(numero, colonna))
            for c in g.cambi:
                colonna = inizio + 1 + CAMPI_GENITORE.index(c.campo)
                _evidenzia(soci.cell(numero, colonna), leggibile(c.prima))
    _larghezze(soci, 1)
    soci.freeze_panes = "G2"
    soci.auto_filter.ref = soci.dimensions

    cambiati = libro.create_sheet("Dati cambiati")
    scrivi(cambiati, CAMBI, True)
    for voce in dettaglio:
        scrivi(cambiati, voce)
    _larghezze(cambiati, 1)
    cambiati.freeze_panes = "A2"
    cambiati.auto_filter.ref = cambiati.dimensions

    note = libro.create_sheet("Informazioni")
    anno = AnnoAssociativo.corrente().etichetta
    da_inserire = sum(1 for r in dati if not r["inserito_su_buonastrada"])
    testi = [
        f"Censimento {anno}: chi l'ha completato, al {giorno:%d/%m/%Y}",
        f"Soci: {len(dati)}, di cui {da_inserire} da inserire su BuonaStrada",
    ]
    if ultimo is None:
        testi.append(
            "Dati cambiati: non c'è un'importazione da BuonaStrada con cui confrontare, quindi "
            "nel file non è segnato nessun cambiamento."
        )
    else:
        aggiornati = ultimo.importazione.dati_aggiornati_al
        testi.append(
            "Dati cambiati rispetto all'importazione da BuonaStrada del "
            f"{ultimo.importazione.applicata_il:%d/%m/%Y}"
            + (f" (dati aggiornati al {aggiornati:%d/%m/%Y})" if aggiornati else "")
        )
        testi.append(
            "Le celle gialle del foglio «Soci» sono i dati cambiati: il commento della cella dice "
            "il valore che ha BuonaStrada. Il foglio «Dati cambiati» li elenca uno per uno."
        )
    for numero, testo in enumerate(testi, start=1):
        note.cell(numero, 1, testo).font = Font(bold=numero == 1)
    uscita = io.BytesIO()
    libro.save(uscita)
    return uscita.getvalue()
