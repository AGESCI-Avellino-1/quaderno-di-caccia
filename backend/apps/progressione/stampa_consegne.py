"""The badges to hand over, on paper for the staff (DEC-559): what to prepare, with what the
stocks have, then who receives what, with a box to tick. Never stored."""

import io
from collections import Counter
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.anagrafica.models import Appartenenza, RuoloAppartenenza
from apps.core.stampa import decora_pagina, intestazione
from apps.organizzazione.elenco_incarichi import LARGHEZZA, SEZIONE, TESTATA, TESTO, TITOLO
from apps.organizzazione.models import Gruppo, Unita
from apps.scoutshop import deposito

from . import consegne

# The order the staff hands them over (maintainer, 27/12).
PARTI = (
    (("PROMESSA",), "Promesse"),
    (("TAPPA",), "Tappe"),
    (("COMPETENZA",), "Specialità e brevetti"),
    (consegne.BARRETTE, "Incarichi di squadriglia"),
)


class Casella(Flowable):
    """An empty box to tick."""

    LATO = 3.6 * mm

    def wrap(self, *_):
        return self.LATO, self.LATO

    def draw(self) -> None:
        self.canv.setLineWidth(0.7)
        self.canv.rect(0, 0, self.LATO, self.LATO)


def _tabella(righe: list, colonne: list[float]) -> Table:
    tabella = Table(righe, colWidths=colonne, repeatRows=1)
    tabella.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, "#cccccc"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.75, "#462d7b"),
            ]
        )
    )
    return tabella


def _t(testo: str, stile=TESTO) -> Paragraph:
    return Paragraph(escape(testo), stile)


def _nome(v: consegne.Voce) -> str:
    return v.nome if v.nome == v.gruppo else f"{v.nome} ({v.gruppo})"


def _in_deposito(depositi: consegne.Depositi, chiave: str, unita: list[Unita]) -> int:
    """Two linked units share theirs: counted once, like the group's."""
    propri = {d.pk: u for u in unita if (d := deposito.deposito_di(u))}
    della_unita = sum(depositi.disponibili(chiave, u).unita for u in propri.values())
    return della_unita + depositi.disponibili(chiave, None).gruppo


def _riepilogo(voci: list[consegne.Voce], unita: list[Unita]) -> Table:
    depositi = consegne.Depositi([v.chiave for v in voci])
    ordine = {tipo: n for n, (tipi, _) in enumerate(PARTI) for tipo in tipi}
    quanti = Counter((ordine[v.tipo], _nome(v), v.chiave) for v in voci)
    testata = ["Distintivo", "Da consegnare"] + (["In deposito"] if depositi.attivi else [])
    righe = [[_t(t, TESTATA) for t in testata]]
    for (_, nome, chiave), n in sorted(quanti.items()):
        riga = [nome, str(n)]
        if depositi.attivi:
            riga.append(str(_in_deposito(depositi, chiave, unita)))
        righe.append([_t(t) for t in riga])
    altre = [32 * mm] * (len(testata) - 1)
    return _tabella(righe, [LARGHEZZA - sum(altre), *altre])


def _nota(v: consegne.Voce) -> str:
    if v.oggetto.da_comunicare:
        return "non ancora comunicato"
    if v.simbolica:
        return f"consegna simbolica nel {v.simbolica[0].year}"
    return ""


def pdf(unita: list[Unita]) -> bytes:
    gruppo = Gruppo.objects.first()
    di_chi = {
        a.persona_id: str(a.unita)
        for a in Appartenenza.objects.attive()
        .filter(unita__in=unita, ruolo=RuoloAppartenenza.RAGAZZO)
        .select_related("unita")
    }
    voci = [v for v in consegne.voci_di(di_chi) if not v.consegnato]
    uscita = io.BytesIO()
    documento = SimpleDocTemplate(
        uscita,
        pagesize=A4,
        title="Distintivi da consegnare",
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=14 * mm,
        bottomMargin=18 * mm,
    )
    elementi = [
        intestazione(gruppo, LARGHEZZA),
        Spacer(1, 4 * mm),
        _t("Distintivi da consegnare", TITOLO),
        _t(f"{', '.join(str(u) for u in unita)}. Al {date.today():%d/%m/%Y}."),
    ]
    if any(v.oggetto.da_comunicare for v in voci):
        elementi.append(
            _t("Solo per lo staff: alcuni non sono ancora stati comunicati ai ragazzi e ragazze.")
        )
    if voci:
        elementi += [_t("Da preparare", SEZIONE), _riepilogo(voci, unita)]
    else:
        elementi += [Spacer(1, 4 * mm), _t("Nessun distintivo da consegnare.")]
    con_unita = len(unita) > 1
    colonne = [8 * mm, 55 * mm] + ([38 * mm] if con_unita else [])
    colonne += [LARGHEZZA - sum(colonne) - 38 * mm, 38 * mm]
    for tipi, titolo in PARTI:
        parte = sorted(
            (v for v in voci if v.tipo in tipi),
            key=lambda v: (v.persona.cognome.lower(), v.persona.nome.lower(), v.nome),
        )
        if not parte:
            continue
        testata = ["", "Ragazzo/a", *(["Unità"] if con_unita else []), "Distintivo", ""]
        righe = [[_t(t, TESTATA) for t in testata]]
        for v in parte:
            righe.append(
                [
                    Casella(),
                    _t(f"{v.persona.cognome} {v.persona.nome}"),
                    *([_t(di_chi[v.persona.pk])] if con_unita else []),
                    _t(_nome(v)),
                    _t(_nota(v)),
                ]
            )
        elementi += [_t(f"{titolo} ({len(parte)})", SEZIONE), _tabella(righe, colonne)]
    pagina = decora_pagina(gruppo)
    documento.build(elementi, onFirstPage=pagina, onLaterPages=pagina)
    return uscita.getvalue()
