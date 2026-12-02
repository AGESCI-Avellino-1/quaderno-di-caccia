"""Synthetic files with the structure of the bank's "Lista Movimenti" export, PayPal's
activity and Nexi's POS payments (docs/analisi/estratto-conto-banca.md). Fictional people
and codes only: the real examples in ignored/ must never be copied here."""

import csv
import io
from datetime import date, datetime
from decimal import Decimal

import openpyxl


def movimento(giorno: date, operazione: str, importo: str, dettaglio: str) -> tuple:
    return (giorno, operazione, Decimal(importo), dettaglio)


def costruisci_xlsx(
    saldo_iniziale: str,
    movimenti: list[tuple],
    saldo_finale: str | None = None,
    dal: str = "01.10.2025",
    al: str = "30.09.2026",
) -> bytes:
    iniziale = Decimal(saldo_iniziale)
    finale = (
        Decimal(saldo_finale)
        if saldo_finale is not None
        else iniziale + sum((m[2] for m in movimenti), Decimal("0"))
    )
    libro = openpyxl.Workbook()
    foglio = libro.active
    foglio.title = "Lista Movimenti"
    for _ in range(5):
        foglio.append([])
    foglio.append([None, None, None, None, None, "Avvertenza della banca"])
    foglio.append([None, None, "Intestatario conto:", "GRUPPO SCOUT DI PROVA"])
    foglio.append([None, None, "Numero conto:", "000000000000"])
    foglio.append([None, None, "Saldo contabile iniziale al:", dal, float(iniziale)])
    foglio.append([None, None, "Saldo contabile finale al:", al, float(finale)])
    foglio.append([])
    foglio.append([None, None, None, "Operazioni contabilizzate"])
    foglio.append([])
    foglio.append(
        [
            "Data contabile",
            "Data valuta",
            "Descrizione",
            "Accrediti",
            "Addebiti",
            "Descrizione estesa",
            "Effettuata tramite:",
        ]
    )
    foglio.append(["", "", "Saldo contabile iniziale in Euro", "", float(iniziale), ""])
    for giorno, operazione, importo, dettaglio in sorted(
        movimenti, key=lambda m: m[0], reverse=True
    ):
        quando = datetime.combine(giorno, datetime.min.time())
        foglio.append(
            [
                quando,
                quando,
                operazione,
                float(importo) if importo > 0 else None,
                float(importo) if importo < 0 else None,
                dettaglio,
                None,
            ]
        )
    foglio.append(["", "", "Saldo contabile finale in Euro", "", float(finale), ""])
    foglio.append([])
    foglio.append(["Operazioni non contabilizzate"])
    foglio.append(["Data", "Descrizione", "Accrediti", "Addebiti", "Descrizione estesa"])
    uscita = io.BytesIO()
    libro.save(uscita)
    return uscita.getvalue()


def bonifico_ricevuto(causale: str, ordinante: str, codice: str = "0000000001") -> str:
    return (
        f"COD.DISP.: {codice} CASH {causale} Bonifico a Vostro favore disposto da: "
        f"MITT.: {ordinante} BENEF.: GRUPPO SCOUT DI PROVA BIC. XXXXITXX ORD.: {ordinante}"
    )


# --- PayPal's activity export (DEC-494) -------------------------------------------------

INTESTAZIONE_PAYPAL = [
    "Data",
    "Orario",
    "Fuso orario",
    "Nome",
    "Tipo",
    "Stato",
    "Valuta",
    "Lordo",
    "Tariffa",
    "Netto",
    "Indirizzo email mittente",
    "Indirizzo email destinatario",
    "Codice transazione",
    "Indirizzo di spedizione",
    "Stato dell'indirizzo",
    "Titolo oggetto",
    "Codice articolo",
    "Importo spese di spedizione e imballaggio",
    "Importo assicurazione",
    "Imposte sulle vendite",
    "Nome opzione 1",
    "Valore opzione 1",
    "Nome opzione 2",
    "Valore opzione 2",
    "Codice transazione di riferimento",
    "N° ordine commerciante",
    "Numero personalizzato",
    "Quantità",
    "Codice ricevuta",
    "Saldo",
    "Indirizzo",
    "Indirizzo (continua)",
    "Città",
    "Provincia",
    "CAP/Codice postale",
    "Paese",
    "Telefono",
    "Oggetto",
    "Messaggio",
    "Prefisso internazionale",
    "Impatto sul saldo",
]


def _virgola(valore: Decimal) -> str:
    testo = f"{valore:,.2f}"  # 1,612.51
    return testo.replace(",", "X").replace(".", ",").replace("X", ".")


def movimento_paypal(
    giorno: date,
    tipo: str,
    lordo: str,
    codice: str,
    nome: str = "",
    tariffa: str = "0",
    oggetto: str = "",
    valuta: str = "EUR",
) -> dict:
    return {
        "giorno": giorno,
        "tipo": tipo,
        "lordo": Decimal(lordo),
        "tariffa": Decimal(tariffa),
        "codice": codice,
        "nome": nome,
        "oggetto": oggetto,
        "valuta": valuta,
    }


def costruisci_paypal(
    saldo_iniziale: str, movimenti: list[dict], *, al_contrario: bool = False, salta: int = -1
) -> bytes:
    """`salta`: the line whose balance is written wrong (a file that does not add up)."""
    saldo = Decimal(saldo_iniziale)
    righe = []
    for i, m in enumerate(movimenti):
        netto = m["lordo"] + m["tariffa"]
        saldo += netto
        valori = dict.fromkeys(INTESTAZIONE_PAYPAL, "")
        valori.update(
            {
                "Data": m["giorno"].strftime("%d/%m/%Y"),
                "Orario": "10:00:00",
                "Fuso orario": "CET",
                "Nome": m["nome"],
                "Tipo": m["tipo"],
                "Stato": "Completata",
                "Valuta": m["valuta"],
                "Lordo": _virgola(m["lordo"]),
                "Tariffa": _virgola(m["tariffa"]),
                "Netto": _virgola(netto),
                "Codice transazione": m["codice"],
                "Titolo oggetto": m["oggetto"],
                "Saldo": _virgola(saldo + (1 if i == salta else 0)),
                "Impatto sul saldo": "Accredito" if netto > 0 else "Addebito",
            }
        )
        righe.append(valori)
    # A line that does not touch the balance, left out by the reader.
    memo = dict.fromkeys(INTESTAZIONE_PAYPAL, "")
    memo.update({"Data": "01/10/2025", "Tipo": "Richiesta di pagamento", "Valuta": "EUR"})
    memo["Impatto sul saldo"] = "Memo"
    righe.insert(0, memo)
    if al_contrario:
        righe.reverse()
    uscita = io.StringIO()
    scrittore = csv.DictWriter(uscita, fieldnames=INTESTAZIONE_PAYPAL, quoting=csv.QUOTE_ALL)
    scrittore.writeheader()
    scrittore.writerows(righe)
    return ("\ufeff" + uscita.getvalue()).encode()


# --- Nexi's list of POS payments (DEC-495) ---------------------------------------------

INTESTAZIONE_NEXI = [
    "Data",
    "N. autorizzazione",
    "Numero Carta",
    "Scadenza carta",
    "Importo",
    "Stato transazione",
    "Circuito",
    "Tipo Cliente",
    "TERMINAL ID (TML)",
    "Micro",
    "Codice Punto vendita",
    "Commissione calcolata arrotondata",
    "Commissione calcolata",
    "Oneri merchant",
    "Commissione fissa",
    "Interchange fee",
    "Nazionalità carta",
    "Codice ABI",
    "Magg. Extra EEA",
    "Oneri circuito",
    "Netto transazione arrotondato",
    "Netto transazione",
    "Tipo carta",
    "Numero Ordine",
    "Data Contabilizzazione",
    "Omnichannel ID",
    "Codice Valuta",
    "Tasso di cambio",
    "MultiCurrency (SI/NO)",
    "Importo in valuta",
    "Valuta Multicurrency",
    "Commissione MultiCurrency",
]


def pagamento_pos(
    giorno: date,
    importo: str,
    commissione: str,
    circuito: str,
    codice: str,
    contabilizzato: date | None = None,
    stato: str = "Contabilizzata",
) -> dict:
    return {
        "giorno": giorno,
        "importo": Decimal(importo),
        "commissione": Decimal(commissione),
        "circuito": circuito,
        "codice": codice,
        "contabilizzato": contabilizzato or giorno,
        "stato": stato,
    }


def costruisci_nexi(pagamenti: list[dict]) -> bytes:
    righe = [";".join(INTESTAZIONE_NEXI)]
    for p in pagamenti:
        valori = dict.fromkeys(INTESTAZIONE_NEXI, "-")
        valori.update(
            {
                "Data": p["giorno"].strftime("%d.%m.%Y"),
                "N. autorizzazione": p["codice"][-6:],
                "Numero Carta": "0000",
                "Importo": _virgola(p["importo"]),
                "Stato transazione": p["stato"],
                "Circuito": p["circuito"],
                "Codice Punto vendita": "000000000 - GRUPPO SCOUT DI PROVA",
                "Commissione calcolata arrotondata": _virgola(p["commissione"]),
                "Netto transazione arrotondato": _virgola(p["importo"] - p["commissione"]),
                "Data Contabilizzazione": p["contabilizzato"].strftime("%d.%m.%Y"),
                "Omnichannel ID": p["codice"],
            }
        )
        righe.append(";".join(valori[c] for c in INTESTAZIONE_NEXI))
    return ("\ufeff" + "\r\n".join(righe) + "\r\n").encode()
