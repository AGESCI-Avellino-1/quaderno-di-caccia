"""AGESCI's privacy forms filled in with what the app knows (DEC-447).

The PDFs have no form fields: the data are drawn on a transparent sheet laid over the page
of the consent, at the positions of the revision of 10/11/2023 (measured on the files in
`data/moduli/`, in points from the bottom left corner). A form a group uploaded is another
file: it is given blank. A new revision = its file, its positions here, a release.
"""

import io
from dataclasses import dataclass
from pathlib import Path

import pikepdf
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from apps.anagrafica.models import Persona
from apps.anagrafica.servizi import e_codice_provvisorio

from .models import TipoModulo

CARTELLA = Path(__file__).resolve().parents[2] / "data" / "moduli"
FILE = {
    TipoModulo.MAGGIORENNI: CARTELLA / "privacy-maggiorenni-rev-2023-11-10.pdf",
    TipoModulo.MINORI: CARTELLA / "privacy-minori-rev-2023-11-10.pdf",
}
FONT = "Helvetica"
DIMENSIONE = 8.5
MINIMA = 6.0


@dataclass(frozen=True)
class Campo:
    x0: float
    x1: float
    y: float  # the baseline of the line of underscores


@dataclass(frozen=True)
class Righe:
    """The four lines of a person: name; birth place, date, codice fiscale; town, street,
    number; postcode, email, mobile."""

    nome: Campo
    nato_a: Campo
    il: Campo
    codice_fiscale: Campo
    residente_in: Campo
    via: Campo
    numero: Campo
    cap: Campo
    email: Campo
    cellulare: Campo


def _righe(y: tuple[float, float, float, float], x: dict[str, tuple[float, float]]) -> Righe:
    riga = dict(
        zip(
            Righe.__dataclass_fields__,
            (0, 1, 1, 1, 2, 2, 2, 3, 3, 3),
            strict=True,
        )
    )
    return Righe(**{nome: Campo(*x[nome], y[riga[nome]]) for nome in riga})


@dataclass(frozen=True)
class Posizioni:
    pagina: int  # from 0
    caselle_x: tuple[float, ...]  # the borders of the seven boxes of the codice socio
    caselle_y: float  # where the digits sit
    persone: dict[str, Righe]


_GENITORE_X = {
    "nome": (332.3, 529.1),
    "nato_a": (127.7, 265.4),
    "il": (277.3, 336.3),
    "codice_fiscale": (391.0, 529.1),
    "residente_in": (140.5, 268.4),
    "via": (285.3, 491.6),
    "numero": (504.2, 529.1),
    "cap": (108.7, 157.9),
    "email": (190.6, 382.4),
    "cellulare": (403.6, 531.4),
}
CASELLE = (381.4, 400.2, 418.8, 437.5, 455.6, 474.0, 492.8, 510.7)
POSIZIONI = {
    TipoModulo.MINORI: Posizioni(
        pagina=3,
        caselle_x=CASELLE,
        caselle_y=653.5,
        persone={
            "genitore_a": _righe((564.5, 542.8, 521.0, 499.3), _GENITORE_X),
            "genitore_b": _righe((455.9, 434.2, 412.4, 390.7), _GENITORE_X),
            "socio": _righe(
                (280.8, 259.1, 237.3, 215.6),
                {
                    "nome": (273.7, 524.6),
                    "nato_a": (128.2, 275.7),
                    "il": (288.1, 347.1),
                    "codice_fiscale": (402.5, 525.5),
                    "residente_in": (141.3, 264.3),
                    "via": (281.9, 493.3),
                    "numero": (506.6, 526.3),
                    "cap": (108.7, 157.9),
                    "email": (190.6, 387.4),
                    "cellulare": (408.7, 531.7),
                },
            ),
        },
    ),
    TipoModulo.MAGGIORENNI: Posizioni(
        pagina=3,
        caselle_x=CASELLE,
        caselle_y=669.6,
        persone={
            "socio": _righe(
                (591.0, 569.3, 547.6, 525.8),
                {
                    "nome": (177.8, 497.2),
                    "nato_a": (101.2, 243.8),
                    "il": (256.1, 325.0),
                    "codice_fiscale": (380.6, 498.7),
                    "residente_in": (114.3, 242.2),
                    "via": (259.9, 466.3),
                    "numero": (479.6, 499.3),
                    "cap": (81.7, 140.7),
                    "email": (173.4, 370.1),
                    "cellulare": (391.4, 504.4),
                },
            ),
        },
    ),
}


def _valori(persona: Persona) -> dict[str, str]:
    provincia = f" ({persona.provincia})" if persona.provincia else ""
    return {
        "nome": f"{persona.nome} {persona.cognome}",
        "nato_a": persona.luogo_nascita or "",
        "il": persona.data_nascita.strftime("%d/%m/%Y") if persona.data_nascita else "",
        "codice_fiscale": persona.codice_fiscale or "",
        "residente_in": f"{persona.comune}{provincia}" if persona.comune else "",
        "via": persona.indirizzo or "",
        "numero": persona.civico or "",
        "cap": persona.cap or "",
        "email": persona.email or (persona.utente.email if persona.utente_id else ""),
        "cellulare": persona.cellulare or "",
    }


def _scrivi(foglio: Canvas, testo: str, campo: Campo) -> None:
    """On the line, shrinking the font when the text is long; never past the line."""
    if not testo:
        return
    larghezza = campo.x1 - campo.x0 - 2
    dimensione = DIMENSIONE
    while dimensione > MINIMA and stringWidth(testo, FONT, dimensione) > larghezza:
        dimensione -= 0.5
    while testo and stringWidth(testo, FONT, dimensione) > larghezza:
        testo = testo[:-1]
    foglio.setFont(FONT, dimensione)
    foglio.drawString(campo.x0 + 1, campo.y + 2, testo)


def genitori(persona: Persona) -> list[Persona]:
    """Who holds parental responsibility, A and B in a stable order."""
    return [
        t.tutore
        for t in persona.tutori.filter(responsabilita_genitoriale=True)
        .select_related("tutore__utente")
        .order_by("tutore__cognome", "tutore__nome")[:2]
    ]


def compila(tipo: str, persona: Persona, vede_recapiti=None) -> bytes:
    """The app's own form with the member's data (and the parents', for a minor): only the
    name of a parent whose data the caller may not read (`vede_recapiti`, DEC-580)."""
    posizioni = POSIZIONI[tipo]
    pdf = pikepdf.open(FILE[tipo])
    pagina = pdf.pages[posizioni.pagina]
    larghezza = float(pagina.mediabox[2])
    altezza = float(pagina.mediabox[3])
    uscita = io.BytesIO()
    foglio = Canvas(uscita, pagesize=(larghezza, altezza))
    codice = persona.codice_socio or ""
    caselle = posizioni.caselle_x
    if codice.isdigit() and not e_codice_provvisorio(codice) and len(codice) <= len(caselle) - 1:
        # Right-aligned in the boxes, a digit each.
        foglio.setFont(FONT, 10)
        for i, cifra in enumerate(reversed(codice)):
            x0, x1 = caselle[-2 - i], caselle[-1 - i]
            foglio.drawCentredString((x0 + x1) / 2, posizioni.caselle_y, cifra)
    persone = {"socio": persona}
    if tipo == TipoModulo.MINORI:
        for chiave, genitore in zip(("genitore_a", "genitore_b"), genitori(persona), strict=False):
            persone[chiave] = genitore
    for chiave, chi in persone.items():
        righe = posizioni.persone[chiave]
        valori = _valori(chi)
        if chi != persona and vede_recapiti is not None and not vede_recapiti(chi):
            valori = {"nome": valori["nome"]}
        for nome, valore in valori.items():
            _scrivi(foglio, valore, getattr(righe, nome))
    foglio.save()
    with pikepdf.open(io.BytesIO(uscita.getvalue())) as sovrapposto:
        pagina.add_overlay(sovrapposto.pages[0])
        risultato = io.BytesIO()
        pdf.save(risultato)
    pdf.close()
    return risultato.getvalue()
