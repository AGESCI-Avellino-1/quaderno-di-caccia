"""The summary of the census in PDF, on the group's letterhead (DEC-551): for each member the
census and group fees of the year, the privacy and medical forms and the account. By unit, the
ragazzi only, or the whole group, capi included. Generated on request, never stored; states
only, never amounts nor health data."""

import io
from collections import Counter
from dataclasses import dataclass
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.core.anno import AnnoAssociativo
from apps.core.pdfa import FONT, GRASSETTO, disegnabile, registra_font
from apps.core.stampa import decora_pagina, intestazione
from apps.organizzazione.models import Gruppo, TipoUnita, Unita

from . import servizi
from .censimento import _ha_account

PAGATO = "Pagato"
IN_PARTE = "Pagato in parte"
RESTO_DA_VERIFICARE = "Pagato in parte, il resto da verificare"
DA_VERIFICARE = "Pagato, da verificare"
NON_PAGATO = "Non pagato"
NON_DOVUTA = "Non dovuta"
NON_EMESSA = "–"

CONFERMATA = "Confermata"
DA_RIFIRMARE = "Da rifirmare"
COMPILATA = "Compilata"
NON_COMPILATA = "Non compilata"
COMUNITA_CAPI = "Comunità Capi"

COLONNE = ("Nome", "Quota censimento", "Quota di gruppo", "Scheda privacy", "Scheda medica")
MARGINE = 18 * mm
TESTO = ParagraphStyle("censimento", fontName=FONT, fontSize=9, leading=11)
FORTE = ParagraphStyle("censimento-forte", TESTO, fontName=GRASSETTO)
SEZIONE = ParagraphStyle(
    "censimento-sezione",
    FORTE,
    fontSize=11,
    leading=14,
    spaceBefore=10,
    spaceAfter=4,
    keepWithNext=1,
)
TITOLO = ParagraphStyle("censimento-titolo", FORTE, fontSize=15, leading=19)


@dataclass
class Riga:
    nome: str
    censimento: str
    gruppo: str
    privacy: str
    medica: str
    account: bool


@dataclass
class Sezione:
    titolo: str
    righe: list[Riga]


def scelte(solo_unita: set[int] | None) -> list[dict]:
    """The PDFs a user may download (`policy.unita_censimento`): each unit, the two linked
    ones together, and for who manages the census the whole group and the capi (DEC-552)."""
    unita = Unita.objects.filter(attiva=True).exclude(tipo=TipoUnita.COMUNITA_CAPI)
    if solo_unita is not None:
        unita = unita.filter(pk__in=solo_unita)
    voci = []
    if solo_unita is None:
        voci.append({"nome": "Tutto il gruppo", "unita": None, "collegata": False})
        voci.append({"nome": COMUNITA_CAPI, "unita": None, "collegata": False, "capi": True})
    unita = sorted(unita.select_related("collegata_a"), key=str)
    voci += [{"nome": str(u), "unita": u.pk, "collegata": False} for u in unita]
    coppie = set()
    for u in unita:
        insieme = con_collegata(u)
        if len(insieme) == 2 and frozenset(x.pk for x in insieme) not in coppie:
            coppie.add(frozenset(x.pk for x in insieme))
            voci.append({"nome": " e ".join(map(str, insieme)), "unita": u.pk, "collegata": True})
    return voci


def con_collegata(unita: Unita) -> list[Unita]:
    altra = unita.collegata_a
    if altra is None or altra.collegata_a_id != unita.pk or not altra.attiva:
        return [unita]
    return sorted([unita, altra], key=str)


def _quota(persona: Persona, categoria: str, anno: int) -> str:
    """The fees of one kind issued to the member this year, as one state."""
    from apps.quote import segnalazioni
    from apps.quote.models import Quota

    quote = list(
        Quota.objects.valide().filter(persona=persona, tipo__categoria=categoria, tipo__anno=anno)
    )
    if not quote:
        return NON_EMESSA
    pagato = any(q.pagato > 0 for q in quote)
    dovute = [q for q in quote if q.residuo > 0]
    if not dovute:
        return PAGATO if pagato else NON_DOVUTA
    # Reported by the family, or waiting for PayPal, for all that is left.
    if len(segnalazioni.in_verifica(dovute)) == len(dovute):
        return RESTO_DA_VERIFICARE if pagato else DA_VERIFICARE
    return IN_PARTE if pagato else NON_PAGATO


def _privacy(persona: Persona) -> str:
    situazione = servizi.stato(persona)
    if situazione.a_posto:
        return CONFERMATA
    return COMPILATA if situazione.stato == "DA_VERIFICARE" else NON_COMPILATA


def _medica(persona: Persona) -> str:
    from apps.sanitaria.models import InformazioniSanitarie

    info = InformazioniSanitarie.objects.filter(persona=persona).first()
    if info is None:
        return NON_COMPILATA
    if info.firmata_il is None:
        return COMPILATA
    return DA_RIFIRMARE if info.da_rifirmare else CONFERMATA


def _riga(persona: Persona, anno: int) -> Riga:
    from apps.quote.models import CategoriaQuota

    return Riga(
        f"{persona.cognome} {persona.nome}",
        _quota(persona, CategoriaQuota.CENSIMENTO, anno),
        _quota(persona, CategoriaQuota.GRUPPO, anno),
        _privacy(persona),
        _medica(persona),
        _ha_account(persona),
    )


def sezioni(unita: list[Unita] | None, solo_capi: bool = False) -> list[Sezione]:
    """A list for each unit, by name. `unita` None: the whole group, everyone once, the capi
    at the end; otherwise the ragazzi of those units only. `solo_capi`: the capi
    alone."""
    anno = AnnoAssociativo.corrente().anno_fine
    attive = list(
        Appartenenza.objects.attive().select_related("persona__utente", "unita").order_by("pk")
    )
    capi = {a.persona_id: a.persona for a in attive if a.ruolo == RuoloAppartenenza.CAPO}
    if solo_capi:
        attive = []
    scelte_pk = None if unita is None else {u.pk for u in unita}
    per_unita: dict[str, dict[int, Persona]] = {str(u): {} for u in unita or []}
    messi: set[int] = set()
    for a in attive:
        if a.persona_id in capi or a.persona_id in messi:
            continue
        if scelte_pk is None or a.unita_id in scelte_pk:
            per_unita.setdefault(str(a.unita), {})[a.persona_id] = a.persona
            messi.add(a.persona_id)

    def righe(persone) -> list[Riga]:
        in_ordine = sorted(persone, key=lambda p: (p.cognome.casefold(), p.nome.casefold()))
        return [_riga(p, anno) for p in in_ordine]

    elenco = [Sezione(nome, righe(p.values())) for nome, p in sorted(per_unita.items())]
    if unita is None and capi:
        elenco.append(Sezione(COMUNITA_CAPI, righe(capi.values())))
    return elenco


def conteggi(righe: list[Riga]) -> list[str]:
    """What is to check is neither paid nor to pay (DEC-551)."""

    def frase(valori: Counter, voci) -> str:
        parti = [
            f"{nome} {sum(valori[v] for v in stati)}"
            for nome, stati, sempre in voci
            if sempre or any(valori[v] for v in stati)
        ]
        return ", ".join(parti)

    quote = (
        ("pagate", (PAGATO,), True),
        ("da verificare", (DA_VERIFICARE, RESTO_DA_VERIFICARE), False),
        ("da pagare", (NON_PAGATO, IN_PARTE), True),
        ("non dovute", (NON_DOVUTA,), False),
        ("non emesse", (NON_EMESSA,), False),
    )
    schede = (
        ("confermate", (CONFERMATA,), True),
        ("da rifirmare", (DA_RIFIRMARE,), False),
        ("compilate", (COMPILATA,), True),
        ("non compilate", (NON_COMPILATA,), True),
    )
    con_account = sum(r.account for r in righe)
    return [
        f"Soci: {len(righe)}.",
        f"Quota censimento: {frase(Counter(r.censimento for r in righe), quote)}.",
        f"Quota di gruppo: {frase(Counter(r.gruppo for r in righe), quote)}.",
        f"Scheda privacy: {frase(Counter(r.privacy for r in righe), schede)}.",
        f"Scheda medica: {frase(Counter(r.medica for r in righe), schede)}.",
        f"Account: sì {con_account}, no {len(righe) - con_account}.",
    ]


def _p(testo: str, stile=TESTO) -> Paragraph:
    return Paragraph(escape(disegnabile(testo)), stile)


def _tabella(righe: list[Riga], larghezza: float) -> Table:
    celle = [[_p(t, FORTE) for t in (*COLONNE, "Account")]]
    for r in righe:
        account = "Sì" if r.account else "No"
        celle.append(
            [_p(t) for t in (r.nome, r.censimento, r.gruppo, r.privacy, r.medica, account)]
        )
    tabella = Table(
        celle, colWidths=[larghezza * x for x in (0.28, 0.17, 0.17, 0.14, 0.14, 0.1)], repeatRows=1
    )
    tabella.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), FONT),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.whitesmoke]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tabella


def pdf(unita: list[Unita] | None, solo_capi: bool = False) -> bytes:
    registra_font()
    gruppo = Gruppo.objects.first()
    larghezza = A4[0] - 2 * MARGINE
    titolo = f"Censimento {AnnoAssociativo.corrente().etichetta}"
    elenco = sezioni(unita, solo_capi)
    elementi = [
        intestazione(gruppo, larghezza, font=FONT, filtro=disegnabile),
        Spacer(1, 6 * mm),
        _p(titolo, TITOLO),
    ]
    for sezione in elenco:
        elementi.append(_p(sezione.titolo, SEZIONE))
        elementi.append(
            _tabella(sezione.righe, larghezza) if sezione.righe else _p("Nessun socio.")
        )
    elementi.append(Spacer(1, 4 * mm))
    elementi += [_p(t, FORTE) for t in conteggi([r for s in elenco for r in s.righe])]
    elementi.append(Spacer(1, 2 * mm))
    elementi.append(
        _p(
            "Account: per i maggiorenni il proprio, per i minorenni quello di almeno un genitore. "
            "Un trattino: la quota non è stata emessa."
        )
    )
    elementi.append(
        _p(
            f"Situazione al {timezone.localtime():%d/%m/%Y, ore %H:%M}. "
            "Documento riservato alla Comunità Capi."
        )
    )
    uscita = io.BytesIO()
    documento = SimpleDocTemplate(
        uscita,
        pagesize=A4,
        initialFontName=FONT,
        title=titolo,
        leftMargin=MARGINE,
        rightMargin=MARGINE,
        topMargin=MARGINE,
        bottomMargin=MARGINE,
    )
    decora = decora_pagina(gruppo, MARGINE, font=FONT, filtro=disegnabile)
    documento.build(elementi, onFirstPage=decora, onLaterPages=decora)
    return uscita.getvalue()
