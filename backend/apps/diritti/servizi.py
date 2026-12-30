"""Full export and erasure of a person's data (DEC-102, DEC-136).

Export: everything the app holds about a person, as JSON (portability) that the PWA
also shows as a printable page. Erasure: the data that exist only in the app go; an
ex member is also anonymised, keeping only the periods in units for statistics.
BuonaStrada stays with the national office.
"""

from auditlog.context import disable_auditlog
from auditlog.models import LogEntry
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import Invito
from apps.anagrafica.models import (
    CAMPI_BUONASTRADA,
    ETICHETTE_CAMPI,
    Appartenenza,
    CorrezioneAnagrafica,
    DerogaSquadriglia,
    EccezioneUnita,
    FotoProfilo,
    PeriodoPercorso,
    Persona,
    PreferenzeEmail,
    RelazioneTutela,
    VisibilitaGenitori,
)
from apps.anagrafica.servizi import come_testo, telefono_in_squadriglia
from apps.buonacaccia.models import (
    EventoBuonaCaccia,
    IscrizioneBuonaCaccia,
    QuotaFormazione,
)
from apps.core.anno import AnnoAssociativo
from apps.dispositivi.models import Dispositivo
from apps.fascicolo.models import Formazione, ProgettoCapo, ServizioPassato
from apps.gruppi_google.models import MembroLista, SceltaPersona, Uscita
from apps.iscrizioni.models import RichiestaIscrizione
from apps.note.models import Nota, RegoleRapporto
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi.models import AccessoDatoSensibile
from apps.quote.models import Credito, OrdinePayPal, Quota
from apps.sanitaria.models import AllegatoSanitario, InformazioniSanitarie, ReperibilitaEvento
from apps.scoutshop.servizi import riunisci, stato_per_la_famiglia, valide
from apps.tribu.models import Totem
from apps.verbali.models import Verbale
from apps.verbali.servizi import alla_cancellazione, verbali_col_nome

from .models import RichiestaDiritti


def _periodo(oggetto) -> dict:
    return {"Dal": come_testo(oggetto.data_inizio), "Al": come_testo(oggetto.data_fine)}


def _valore(persona: Persona, campo: str):
    """A registry value for people: labels for codes, yes/no stays a boolean."""
    field = Persona._meta.get_field(campo)
    valore = getattr(persona, campo)
    if field.choices and valore:
        return getattr(persona, f"get_{campo}_display")()
    if isinstance(valore, bool):
        return valore
    return come_testo(valore)


def _giorno(momento) -> str:
    return come_testo(momento and momento.date())


def _telefono(persona: Persona) -> str:
    numero, genitore = telefono_in_squadriglia(persona)
    if not numero:
        return ""
    return f"{numero} (di {genitore.nome} {genitore.cognome})" if genitore else numero


def _mailing_list(persona: Persona) -> dict | None:
    """The address used in the Google groups and where it is (DEC-558)."""
    scelta = SceltaPersona.objects.filter(persona=persona).first()
    dentro = MembroLista.objects.filter(persona=persona, rifiutato=False).select_related("lista")
    uscite = Uscita.objects.filter(persona=persona).select_related("lista")
    if scelta is None and not dentro and not uscite:
        return None
    return {
        "Indirizzo scelto": (scelta.indirizzo if scelta else "") or "Quello dell'app",
        "Riceve le email": "Sì" if scelta is None or scelta.riceve else "No",
        "Mailing list": ", ".join(f"{r.lista.indirizzo} ({r.indirizzo})" for r in dentro),
        "Uscita da": ", ".join(u.lista.indirizzo for u in uscite),
    }


def fascicolo(persona: Persona) -> dict:
    """Everything the app holds about `persona`, in plain words where it helps."""
    utente = persona.utente
    sanitarie = InformazioniSanitarie.objects.filter(persona=persona).first()
    visibilita = VisibilitaGenitori.objects.filter(persona=persona).first()
    return {
        "generato_il": timezone.now().isoformat(),
        "anagrafica": {
            ETICHETTE_CAMPI[campo]: _valore(persona, campo) for campo in CAMPI_BUONASTRADA
        }
        | {
            "Codice socio": persona.codice_socio or "",
            "Telefono fisso o di lavoro": persona.telefono_fisso,
        },
        "account": (
            {
                "Email di accesso": utente.email,
                "Creato il": _giorno(utente.date_joined),
                "Ultimo accesso": _giorno(utente.last_login),
                "Dispositivi": [
                    {
                        "Nome": d.nome,
                        "Ultimo contatto": _giorno(d.ultimo_contatto),
                        "Scollegato il": _giorno(d.revocato_il),
                    }
                    for d in Dispositivo.objects.filter(utente=utente)
                ],
            }
            if utente
            else None
        ),
        "genitori_e_tutori": [
            {"Nome": f"{r.tutore.nome} {r.tutore.cognome}", "Relazione": r.get_tipo_display()}
            for r in RelazioneTutela.objects.filter(minore=persona).select_related("tutore")
        ],
        "figli_o_tutelati": [
            {"Nome": f"{r.minore.nome} {r.minore.cognome}", "Relazione": r.get_tipo_display()}
            for r in RelazioneTutela.objects.filter(tutore=persona).select_related("minore")
        ],
        "unita": [
            {"Unità": str(a.unita), "Ruolo": a.get_ruolo_display()} | _periodo(a)
            for a in Appartenenza.objects.filter(persona=persona).select_related("unita")
        ],
        "squadriglie": [
            {"Squadriglia": str(a.squadriglia)} | _periodo(a)
            for a in persona.appartenenze_squadriglia.select_related("squadriglia")
        ],
        "incarichi": [
            {"Incarico": i.get_ruolo_display(), "Dove": str(i.unita or i.squadriglia or i.gruppo)}
            | _periodo(i)
            for i in Incarico.objects.filter(persona=persona).select_related(
                "unita", "squadriglia", "gruppo"
            )
        ],
        # Who wrote them: the text itself is a document of the group (DEC-328).
        "verbali_scritti": [
            {"Riunione": str(v.evento)}
            for v in Verbale.objects.filter(autore=persona).select_related("evento")
        ],
        "telefono_in_squadriglia": {
            "Numero mostrato": _telefono(persona),
            "Numero di un genitore scelto per lui o lei": (
                str(persona.telefono_squadriglia_da) if persona.telefono_squadriglia_da else ""
            ),
            "Nascosto agli altri ragazzi/e": persona.telefono_squadriglia_nascosto,
            "Il suo numero vale per i figli senza cellulare": persona.telefono_per_i_figli,
        },
        "account_dal_link_personale": {
            "Autorizzato/a dai genitori a crearlo sotto i 14 anni": (
                persona.autoiscrizione_il is not None
            ),
        },
        "informazioni_sanitarie": (
            {
                "Nessuna allergia": sanitarie.nessuna_allergia,
                "Nessun farmaco": sanitarie.nessun_farmaco,
                "Esigenze alimentari": sanitarie.esigenze_alimentari,
                "Allergie e intolleranze": [
                    {
                        "Tipo": a.get_tipo_display(),
                        "Sostanza": a.sostanza,
                        "Gravità": a.get_gravita_display(),
                        "Reazione": a.reazione,
                        "Cosa fare": a.cosa_fare,
                    }
                    for a in sanitarie.allergie.all()
                ],
                "Farmaci": [
                    {
                        "Nome": f.nome,
                        "Posologia": f.posologia,
                        "Orari": f.orari,
                        "Lo prende da solo": f.autonomo,
                        "Note": f.note,
                    }
                    for f in sanitarie.farmaci.all()
                ],
                "Tessera sanitaria": sanitarie.tessera_sanitaria,
                "Reperibilità per emergenze": " ".join(
                    x for x in (sanitarie.reperibilita_nome, sanitarie.reperibilita_telefono) if x
                ),
                "Vaccinazione antitetanica": {True: "sì", False: "no"}.get(
                    sanitarie.antitetanica, "non indicata"
                ),
                "Ulteriori note sanitarie": sanitarie.note_sanitarie,
                "Gruppo sanguigno": sanitarie.gruppo_sanguigno,
                "Medico curante": sanitarie.medico_curante,
                "Telefono del medico": sanitarie.medico_telefono,
                "Altre vaccinazioni": sanitarie.altre_vaccinazioni,
                # The group's form (DEC-289).
                "Patologie rilevanti": sanitarie.patologie,
                "Patologie: dettaglio": sanitarie.patologie_dettaglio,
                "Interventi o traumi recenti": sanitarie.interventi,
                "Interventi: dettaglio": sanitarie.interventi_dettaglio,
                "Disturbi del sonno": sanitarie.disturbi_sonno,
                "Disturbi del sonno: dettaglio": sanitarie.disturbi_sonno_dettaglio,
                "Occhiali, lenti o apparecchi": sanitarie.occhiali,
                "Occhiali: dettaglio": sanitarie.occhiali_dettaglio,
                "Allergie a farmaci": sanitarie.allergie_farmaci,
                "Allergie alimentari": sanitarie.allergie_alimentari,
                "Intolleranze alimentari": sanitarie.intolleranze_alimentari,
                "Allergie a punture d'insetto": sanitarie.allergie_insetti,
                "Allergie ambientali": sanitarie.allergie_ambientali,
                "Farmaco salvavita": sanitarie.farmaco_salvavita,
                "Ultimo richiamo antitetanico": come_testo(sanitarie.antitetanica_data),
                "Farmaci da banco autorizzati": sanitarie.farmaci_da_banco,
                "Modulo firmato il": come_testo(sanitarie.firmata_il),
                "Prescrizione consegnata il": come_testo(sanitarie.prescrizione_consegnata_il),
                "Inserite da": sanitarie.get_inserite_da_display(),
                "Aggiornate il": _giorno(sanitarie.aggiornato_il),
            }
            if sanitarie
            else None
        ),
        # Every note about the person, also those not shared with them: it is all
        # personal data (DEC-102).
        "note": [
            {
                "Tipo": n.get_tipo_display(),
                "Testo": n.testo,
                "Scritta il": _giorno(n.creato_il),
                "La legge il socio": n.visibile_ragazzo,
                "La leggono i genitori": n.visibile_genitori,
            }
            for n in Nota.objects.filter(persona=persona)
        ],
        "regole_sul_rapporto_con_il_minore": (
            persona.regole_rapporto.testo if hasattr(persona, "regole_rapporto") else ""
        ),
        "servizio_ricostruito": [
            {
                "Anno": s.anno,
                "Ruolo": s.get_ruolo_display(),
                "Unità": str(s.unita or s.unita_testo),
                "Gruppo": s.gruppo,
            }
            for s in ServizioPassato.objects.filter(persona=persona).select_related("unita")
        ],
        # Documents of the medical form (DEC-290): the files are never in the export.
        "documenti_della_scheda_sanitaria": [
            {
                "Documento": a.get_tipo_display(),
                "Caricato il": _giorno(a.creato_il),
                "Verificato il": _giorno(a.verificato_il),
                "Salvato su": a.get_salvato_su_display() if a.salvato_su else "",
            }
            for a in AllegatoSanitario.objects.filter(persona=persona)
        ],
        # Periods outside the app's units: other groups, years rebuilt (DEC-287).
        "percorso_scout": [
            {
                "Gruppo": p.gruppo,
                "Unità": p.unita,
                "Ruolo": p.get_ruolo_display(),
                "Dal": AnnoAssociativo(p.anno_inizio).etichetta,
                "Al": AnnoAssociativo(p.anno_fine).etichetta,
                "Origine": p.get_fonte_display(),
            }
            for p in PeriodoPercorso.objects.filter(persona=persona)
        ],
        "formazione_capi": [
            {
                "Tipo": f.get_tipo_display(),
                "Titolo": f.specifica,
                "Data": come_testo(f.data),
                "Luogo": f.luogo,
            }
            for f in Formazione.objects.filter(persona=persona)
        ],
        "progetto_del_capo": [
            {"Data": _giorno(p.creato_il), "File": p.nome_file, "Testo": p.testo}
            for p in ProgettoCapo.objects.filter(persona=persona)
        ],
        "foto_profilo": [_giorno(f.creato_il) for f in FotoProfilo.objects.filter(persona=persona)],
        "nome_di_totem": [t.nome for t in Totem.objects.filter(persona=persona)],
        # The entries of the book of ceremonies one was added to by hand (DEC-437).
        "cerimonie_e_tradizioni": list(persona.voci_libro.values_list("titolo", flat=True)),
        "cerimonie_vissute": [
            {"Voce": p.voce.titolo, "Data": come_testo(p.data)}
            for p in persona.partecipazioni_voci.select_related("voce")
        ],
        "reperibilita_per_evento": [
            {"Evento": r.evento.titolo, "Chi": r.nome, "Telefono": r.telefono}
            for r in ReperibilitaEvento.objects.filter(persona=persona).select_related("evento")
        ],
        "eccezioni_squadriglia": [
            {
                "Reparto": str(d.reparto),
                "Squadriglie": d.get_sesso_squadriglia_display(),
                "Decisa il": come_testo(d.data_decisione),
                "Motivazione": d.motivazione,
                "Revocata il": come_testo(d.revocata_il),
            }
            for d in DerogaSquadriglia.objects.filter(persona=persona).select_related("reparto")
        ],
        "visibilita_ai_genitori": (
            {
                "Contatti e indirizzo": visibilita.contatti,
                "Farmaci, allergie e alimentazione": visibilita.sanitarie,
                "Scheda e attività": visibilita.scheda,
                "Quote e pagamenti": visibilita.quote,
                "Scelta il": _giorno(visibilita.decisa_il),
            }
            if visibilita and visibilita.decisa_il
            else None
        ),
        # Payments are accounting records: exported here, kept by an erasure.
        "quote": [
            {
                "Quota": q.descrizione,
                "Scadenza": come_testo(q.scadenza),
                "Importo": str(q.importo),
                "Sconto famiglia": str(q.sconto),
                "Agevolazione": str(q.agevolata),
                "Pagato": str(q.pagato),
                "Annullata": bool(q.annullata_il),
            }
            for q in Quota.objects.filter(persona=persona).select_related("tipo", "agevolazione")
        ],
        "crediti": [
            {
                "Quota": c.restituzione.riga.quota.descrizione,
                "Giorno": come_testo(c.restituzione.data),
                "Importo": str(c.importo),
                "Resta": str(c.residuo),
                "Motivo": c.restituzione.motivo,
            }
            for c in persona.crediti.select_related("restituzione__riga__quota__tipo")
        ],
        "pagamenti_con_paypal": [
            {
                "Giorno": come_testo(o.creato_il.date()),
                "Importo": str(o.importo),
                "Quota PayPal": str(o.quota_paypal),
                "Stato": o.get_stato_display(),
                "Codice PayPal": o.cattura_id,
            }
            for o in OrdinePayPal.objects.filter(righe__quota__persona=persona).distinct()
        ],
        "ordini_scoutshop": [
            {
                "Articolo": parti[0].nome_articolo,
                "Taglia": parti[0].taglia,
                "Quantità": sum(r.quantita for r in valide(parti)),
                "Prezzo": str(valide(parti)[-1].prezzo),
                "Stato": stato_per_la_famiglia(parti).label,
                "Richiesta il": come_testo(parti[0].creato_il.date()),
            }
            # One split between the stock and the order is one for the family (DEC-543).
            for parti in riunisci(persona.richieste_shop.order_by("-creato_il", "pk"))
        ],
        # Who is to be registered on BuonaCaccia (DEC-565), and the person as a capo there.
        "da_iscrivere_su_buonacaccia": [
            {
                "Evento": v.evento.titolo,
                "Dal": _giorno(v.evento.inizio),
                "Esito": v.get_esito_display() if v.esito else "Da iscrivere",
                "Esito del": come_testo(v.esito_il),
                "Nota": v.nota,
            }
            for v in persona.da_iscrivere.select_related("evento")
        ],
        "capo_unita_indicato_su_buonacaccia": sorted(
            set(persona.da_iscrivere_come_capo_unita.values_list("evento__titolo", flat=True))
        ),
        "promemoria_buonacaccia": list(
            persona.promemoria_buonacaccia.values_list("evento__titolo", flat=True)
        ),
        "mailing_list": _mailing_list(persona),
        "email_scelte": (
            {
                "Eventi": p.eventi,
                "Promemoria delle quote": p.promemoria_quote,
                "Avvisi dei 18 anni": p.maggiore_eta,
                "Riepiloghi per i capi": p.riepiloghi,
                "Avvisi della bacheca": p.avvisi,
            }
            if (p := PreferenzeEmail.objects.filter(persona=persona).first())
            else None
        ),
        "correzioni_ai_dati": [
            {
                "Dato": ETICHETTE_CAMPI.get(c.campo, c.campo),
                "Prima": c.valore_precedente,
                "Dopo": c.valore_corretto,
                "Stato": c.get_stato_display(),
                "Il": _giorno(c.creato_il),
            }
            for c in CorrezioneAnagrafica.objects.filter(persona=persona)
        ],
        "eccezioni_unita": [
            {
                "Unità su BuonaStrada": str(e.unita),
                "Motivo": e.motivo,
                "Dal": _giorno(e.creato_il),
                "Chiusa il": _giorno(e.chiusa_il),
            }
            for e in EccezioneUnita.objects.filter(persona=persona).select_related("unita")
        ],
        "inviti": [
            {
                "Email": i.email,
                "Creato il": _giorno(i.creato_il),
                "Usato il": _giorno(i.usato_il),
            }
            for i in Invito.objects.filter(persona=persona)
        ],
        "accessi_ai_dati_delicati": [
            {
                "Quando": a.creato_il.isoformat(),
                "Chi": a.utente.email if a.utente else "",
                "Cosa": a.get_categoria_display(),
                "Azione": a.get_azione_display(),
            }
            for a in AccessoDatoSensibile.objects.filter(persona=persona).select_related("utente")
        ],
        "iscrizioni_dall_app": [
            {
                "Unità": str(r.unita),
                "Stato": r.get_stato_display(),
                "Richiesta il": _giorno(r.creato_il),
                "Moduli firmati": ", ".join(a.nome_file for a in r.allegati.all()),
            }
            for r in RichiestaIscrizione.objects.filter(persona=persona).select_related("unita")
        ],
        # The privacy forms (DEC-447): what was checked, the files stay out of the JSON.
        "privacy": [
            {
                "Modulo": f.get_tipo_display(),
                "Stato": f.get_stato_display(),
                "Caricato il": _giorno(f.creato_il),
                "Verificato il": _giorno(f.verificata_il) if f.verificata_il else "",
                "Consenso foto": f.consenso_foto,
                "Consenso usi commerciali": f.consenso_commerciale,
            }
            for f in persona.privacy_firmate.all()
        ],
        "eventi_buonacaccia": [_iscrizione_buonacaccia(i) for i in _iscrizioni_bc(persona)],
        **_progressione(persona),
        "campi_di_formazione": [
            {
                "Evento": q.partecipazione.evento.titolo,
                "Dal": _giorno(q.partecipazione.evento.inizio),
                "Quota versata": str(q.importo),
            }
            for q in QuotaFormazione.objects.filter(partecipazione__persona=persona).select_related(
                "partecipazione__evento"
            )
        ],
        "richieste_dei_diritti": [
            {
                "Tipo": r.get_tipo_display(),
                "Ricevuta il": come_testo(r.ricevuta_il),
                "Chiusa il": come_testo(r.evasa_il),
            }
            for r in RichiestaDiritti.objects.filter(persona=persona)
        ],
    }


def _quando(data, precisione=None) -> str:
    from apps.core.date_parziali import DataParziale

    if data is None:
        return ""
    return str(DataParziale(data, precisione)) if precisione else data.isoformat()


def _progressione(persona: Persona) -> dict:
    """The Progressione Personale, private mete and the private part of the Punti della
    Strada included: it is all about the person. Not what the staff has decided and not told
    yet (DEC-556): as the ragazzo reads it."""
    from apps.progressione import visibilita
    from apps.progressione.models import (
        PassaggioPersona,
        PeriodoBranca,
        PostoAzione,
        StatoCompetenza,
    )

    periodi = list(
        PeriodoBranca.objects.filter(persona=persona).prefetch_related(
            "tappe", "mete", "impegni", "competenze", "punti_strada"
        )
    )
    percorso = []
    for periodo in periodi:
        promessa = visibilita.promessa_vista(periodo, False)
        tappe, ancora_in_corso = visibilita.tappe_viste(
            periodo.branca, list(periodo.tappe.all()), False
        )
        voce = {
            "Branca": periodo.get_branca_display(),
            "Dal": _quando(periodo.data_inizio, periodo.precisione_inizio),
            "Al": _quando(periodo.data_fine),
            "Come si è chiuso": periodo.motivo_fine,
            "Promessa": (_quando(promessa.data, promessa.precisione) if promessa else ""),
            "Distintivo della Promessa": (
                _quando(promessa.distintivo_il, promessa.precisione_distintivo) if promessa else ""
            ),
            "Firma della Carta di clan": (
                _quando(periodo.firma_carta.data, periodo.firma_carta.precisione)
                if hasattr(periodo, "firma_carta")
                else ""
            ),
            "Conclusione": (
                f"{periodo.conclusione.get_tipo_display()} "
                f"{_quando(periodo.conclusione.data, periodo.conclusione.precisione)}"
                if hasattr(periodo, "conclusione")
                else ""
            ),
            "Tappe o passi": "; ".join(
                f"{t.get_fase_display()} dal {_quando(t.data_inizio, t.precisione_inizio)}"
                + (
                    f", riconosciuta {_quando(t.completata_il, t.precisione_completata)}"
                    if t.completata_il and t.pk not in ancora_in_corso
                    else ""
                )
                + (
                    f", distintivo {_quando(t.distintivo.data, t.distintivo.precisione)}"
                    if hasattr(t, "distintivo")
                    else ""
                )
                + (
                    f", consegna simbolica {_quando(t.simbolica_il, t.precisione_simbolica)}"
                    if t.simbolica_il
                    else ""
                )
                for t in tappe
            ),
        }
        percorso.append(voce)
    return {
        "progressione_personale": percorso,
        "barrette_di_squadriglia": [
            {
                "Incarico": RuoloIncarico(b.ruolo).label,
                "Consegna simbolica": _quando(b.simbolica_il, b.precisione_simbolica),
                "Consegnata": _quando(b.distintivo_il, b.precisione_distintivo),
            }
            for b in persona.barrette.all()
        ],
        "mete_e_impegni": [
            {
                "Tipo": tipo if periodo.branca != "RS" or tipo != "Meta" else "Obiettivo",
                "Testo": v.testo,
                "Riservata": "sì" if getattr(v, "riservata", False) else "",
                "Stato": v.get_stato_display(),
                "Verificato il": _quando(v.verificato_il),
                "Interrotto": v.motivo_interruzione,
            }
            for periodo in periodi
            for tipo, righe in (("Meta", periodo.mete.all()), ("Impegno", periodo.impegni.all()))
            for v in righe
        ],
        "punti_della_strada": [
            {
                "Data": _quando(ps.data),
                "Sintesi": ps.sintesi,
                "Servizio": ps.servizio,
                "Parte riservata": ps.riservato,
                "La mia rilettura": ps.voce,
            }
            for periodo in periodi
            for ps in periodo.punti_strada.all()
        ],
        "specialita_e_brevetti": [
            {
                "Tipo": c.get_tipo_display(),
                "Nome": c.nome,
                "Stato": (
                    StatoCompetenza.DA_VERIFICARE.label
                    if c.da_comunicare
                    else c.get_stato_display()
                ),
                "Carta": c.carta,
                "Maestro": c.maestro,
                "Conquistata": (
                    "" if c.da_comunicare else _quando(c.riconosciuto_il, c.precisione_riconosciuto)
                ),
                "Consegna simbolica": _quando(c.simbolica_il, c.precisione_simbolica),
                "Distintivo": _quando(c.distintivo_il, c.precisione_distintivo),
                "Confermata dallo staff": "no" if c.da_confermare else "sì",
            }
            for periodo in periodi
            for c in periodo.competenze.all()
            # Recorded directly, or reported by the CSQ: nothing the ragazzo knows of.
            if not (c.da_comunicare and (c.storico or c.da_confermare))
        ],
        "posti_d_azione": [
            {
                "Impresa": p.impresa.titolo,
                "Ruolo": p.ruolo,
                "Verificato il": _quando(p.verificato_il),
            }
            for p in PostoAzione.objects.filter(persona=persona).select_related("impresa")
        ],
        "passaggi_di_branca": [
            {
                "Da": str(r.passaggio.unita_origine),
                "A": str(r.passaggio.unita_destinazione),
                "Dal": _quando(r.passaggio.data),
                "Stato": (
                    "annullato dopo l'esecuzione"
                    if r.rettificata_il
                    else r.passaggio.get_stato_display()
                ),
                # Without the summary for the new capi: only the capi read it (DEC-588).
            }
            for r in PassaggioPersona.objects.filter(persona=persona).select_related(
                "passaggio__unita_origine", "passaggio__unita_destinazione"
            )
        ],
    }


def _cancella_progressione(persona: Persona) -> None:
    """All of it is app-only: periods with tappe, Promessa, mete, impegni, specialità and
    brevetti, places in the imprese, the summaries written at the passages. Patrol
    specialità and imprese belong to the patrol and stay."""
    from apps.progressione.models import AllegatoPP, PassaggioPersona, PeriodoBranca, PostoAzione

    # Files first: the rows go with the periods, the files on disk would not.
    allegati = list(
        AllegatoPP.objects.filter(
            Q(obiettivo__periodo__persona=persona)
            | Q(impegno__periodo__persona=persona)
            | Q(competenza__periodo__persona=persona)
        )
    )
    _cancella_storico(allegati)
    for allegato in allegati:
        allegato.file.delete(save=False)
        allegato.delete()
    periodi = list(PeriodoBranca.objects.filter(persona=persona))
    figli = []
    for periodo in periodi:
        for relazione in periodo._meta.related_objects:
            if relazione.related_model is PassaggioPersona:
                continue
            accessor = relazione.get_accessor_name()
            if relazione.one_to_one:
                oggetto = getattr(periodo, accessor, None) if hasattr(periodo, accessor) else None
                figli += [oggetto] if oggetto is not None else []
            else:
                figli += list(getattr(periodo, accessor).all())
        for tappa in periodo.tappe.all():
            if hasattr(tappa, "distintivo"):
                figli.append(tappa.distintivo)
    posti = list(PostoAzione.objects.filter(persona=persona))
    passaggi = list(PassaggioPersona.objects.filter(persona=persona))
    barrette = list(persona.barrette.all())
    _cancella_storico([*figli, *periodi, *posti, *passaggi, *barrette])
    for oggetto in [*posti, *passaggi, *barrette]:
        oggetto.delete()
    for periodo in periodi:
        periodo.delete()


def _iscrizioni_bc(persona: Persona):
    return IscrizioneBuonaCaccia.objects.filter(partecipazione__persona=persona).select_related(
        "partecipazione__evento"
    )


def _iscrizione_buonacaccia(i: IscrizioneBuonaCaccia) -> dict:
    """A registration on BuonaCaccia: the answers with their questions, the staff's
    presentation too (it is about the person)."""
    from apps.buonacaccia.servizi import riepilogo

    return {
        "Evento": i.partecipazione.evento.titolo,
        "Dal": _giorno(i.partecipazione.evento.inizio),
        "Iscritto il": come_testo(i.iscritto_il),
        "Stato": i.get_stato_display(),
        "Liberatoria ricevuta il": come_testo(i.liberatoria_ricevuta_il),
        "Esito della liberatoria": i.get_esito_liberatoria_display(),
        "Risposte": "; ".join(
            f"{r['domanda']}: {r['risposta']}" for r in riepilogo(i) if r["risposta"]
        ),
        "Presentazione dello staff": i.presentazione,
    }


def _cancella_da_iscrivere(persona: Persona) -> None:
    """Their entries go; the entries of others where they are the capo unità stay without
    them, and they get no more reminders (DEC-565)."""
    voci = list(persona.da_iscrivere.all())
    _cancella_storico(voci)
    for voce in voci:
        voce.delete()
    for voce in persona.da_iscrivere_come_capo_unita.all():
        voce.capo_unita = None
        voce.save(update_fields=["capo_unita", "aggiornato_il"])
    persona.promemoria_buonacaccia.clear()
    # The history of that list holds names, also of who was taken off it before.
    nome = str(persona)
    for riga in LogEntry.objects.get_for_model(EventoBuonaCaccia).filter(
        changes__has_key="destinatari_promemoria"
    ):
        if nome in riga.changes["destinatari_promemoria"].get("objects", []):
            riga.delete()


def resta_in_anagrafica(persona: Persona) -> str | None:
    """Why the registry data of `persona` must stay (None: they can be anonymised)."""
    if Appartenenza.objects.attive().filter(persona=persona).exists():
        return "È ancora socio: i dati anagrafici arrivano da BuonaStrada."
    tutelati_attivi = Appartenenza.objects.attive().filter(persona__tutori__tutore=persona)
    if tutelati_attivi.exists():
        return "È genitore o tutore di un socio: i suoi recapiti servono per il figlio."
    return None


def anteprima_cancellazione(persona: Persona) -> dict:
    motivo = resta_in_anagrafica(persona)
    voci = [
        "Farmaci, allergie, intolleranze ed esigenze alimentari",
        "Eccezioni sulla squadriglia",
        "Scelte sul telefono in squadriglia e su cosa vedono i genitori",
        "Correzioni ai dati di BuonaStrada",
        "Note di staff e del capo squadriglia, regole sul rapporto con il minore",
        "Foto profilo, anche quelle precedenti, e allegati alla Progressione",
        "Anni di servizio ricostruiti e formazione inseriti a mano",
        "Progetto del capo, con tutte le versioni",
        "Account, dispositivi e inviti",
        "Iscrizioni dall'app e moduli firmati caricati",
        "Iscrizioni agli eventi su BuonaCaccia: liberatorie, risposte, foto e presentazione "
        "(le quote restano)",
        "Persone da iscrivere su BuonaCaccia, con l'esito, e scelta come capo unità o come "
        "destinatario dei promemoria",
        "Progressione personale: tappe e passi, Promessa, barrette di squadriglia, Carta di clan, mete, obiettivi e "
        "impegni, Punti della Strada, specialità e brevetti, posti d'azione nelle imprese, "
        "sintesi dei passaggi di branca",
        "Storico delle modifiche di questi dati",
    ]
    if motivo is None:
        voci.append(
            "Nome, codice fiscale, contatti e gli altri dati anagrafici (restano solo "
            "i periodi nelle unità, senza nome)"
        )
    return {
        "anonimizza": motivo is None,
        "motivo_anagrafica": motivo,
        "voci": voci,
        # The free text does not change by itself: a capogruppo checks it (DEC-328).
        "verbali_col_nome": [str(v.evento) for v in verbali_col_nome(persona)],
    }


def _cancella_storico(oggetti) -> None:
    for oggetto in oggetti:
        LogEntry.objects.get_for_object(oggetto).delete()


@transaction.atomic
def cancella(persona: Persona, *, conserva_nome: bool = False) -> dict:
    """Erase the app-only data of `persona`; anonymise an ex member. Returns what was
    done (the preview). The audit history of the erased data goes too: it holds their
    values. The access log stays (accountability), pointing to the anonymised record.

    `conserva_nome`: the archiving after two years (DEC-44): name and years in the units
    stay, to recognise who comes back; the rest of the registry data goes, and so do
    fees, payments and attendance (DEC-211)."""
    esito = anteprima_cancellazione(persona)
    if conserva_nome:
        esito["anonimizza"] = True
    if esito["anonimizza"] and Credito.objects.aperti().filter(persona=persona).exists():
        raise ValidationError(
            f"{persona} ha ancora un credito sulle quote: usalo o rimborsalo prima."
        )
    with disable_auditlog():
        alla_cancellazione(persona)
        sanitarie = InformazioniSanitarie.objects.filter(persona=persona).first()
        if sanitarie is not None:
            _cancella_storico([*sanitarie.allergie.all(), *sanitarie.farmaci.all(), sanitarie])
            sanitarie.delete()
        # Scans of the medical form still on the server, and the records of the
        # verified ones (DEC-290).
        allegati = list(AllegatoSanitario.objects.filter(persona=persona))
        _cancella_storico(allegati)
        for a in allegati:
            a.file.delete(save=False)
            a.delete()
        foto = list(FotoProfilo.objects.filter(persona=persona))
        _cancella_storico(foto)
        for f in foto:
            f.file.delete(save=False)
            f.delete()
        totem = list(Totem.objects.filter(persona=persona))
        _cancella_storico(totem)
        for t in totem:
            t.immagine.delete(save=False)
            t.immagine_in_attesa.delete(save=False)
            t.delete()
        # Added by hand to entries of the book of ceremonies (DEC-437): the entries stay.
        persona.voci_libro.clear()
        vissute = list(persona.partecipazioni_voci.all())
        _cancella_storico(vissute)
        for p in vissute:
            p.delete()
        progetti = list(ProgettoCapo.objects.filter(persona=persona))
        _cancella_storico(progetti)
        for p in progetti:
            p.file.delete(save=False)
            p.delete()
        for modello in (Nota, RegoleRapporto, ServizioPassato, Formazione, PeriodoPercorso):
            oggetti = list(modello.objects.filter(persona=persona))
            _cancella_storico(oggetti)
            for oggetto in oggetti:
                oggetto.delete()
        # Their address leaves the Google groups at the next update (DEC-558).
        MembroLista.objects.filter(persona=persona).update(persona=None)
        reperibilita = list(ReperibilitaEvento.objects.filter(persona=persona))
        _cancella_storico(reperibilita)
        for r in reperibilita:
            r.delete()
        for modello in (
            DerogaSquadriglia,
            CorrezioneAnagrafica,
            EccezioneUnita,
            VisibilitaGenitori,
            PreferenzeEmail,
            Invito,
            SceltaPersona,
            Uscita,
        ):
            oggetti = list(modello.objects.filter(persona=persona))
            _cancella_storico(oggetti)
            for oggetto in oggetti:
                oggetto.delete()
        for iscrizione in _iscrizioni_bc(persona):
            from apps.buonacaccia.servizi import elimina

            _cancella_storico([iscrizione])
            elimina(iscrizione)
        _cancella_da_iscrivere(persona)
        _cancella_progressione(persona)
        firmate = list(persona.privacy_firmate.all())
        _cancella_storico(firmate)
        for firmata in firmate:
            firmata.file.delete(save=False)
            firmata.delete()
        # ScoutShop requests (DEC-489): sizes and items are the person's; orders and their
        # outflows stay, without them.
        from apps.scoutshop.models import RichiestaShop

        richieste_shop = list(RichiestaShop.objects.filter(persona=persona))
        _cancella_storico(richieste_shop)
        RichiestaShop.objects.filter(pk__in=[r.pk for r in richieste_shop]).delete()
        iscrizioni = list(RichiestaIscrizione.objects.filter(persona=persona))
        for richiesta in iscrizioni:
            allegati = list(richiesta.allegati.all())
            _cancella_storico([*allegati, richiesta])
            for allegato in allegati:
                allegato.file.delete(save=False)
            richiesta.delete()
        if persona.utente_id:
            utente = persona.utente
            persona.utente = None
            persona.save(update_fields=["utente"])
            _cancella_storico([utente])
            utente.delete()  # devices and sessions go with it
        persona.telefono_squadriglia_da = None
        persona.telefono_squadriglia_nascosto = False
        persona.telefono_per_i_figli = False
        persona.autoiscrizione_il = None
        persona.autoiscrizione_da = None
        if conserva_nome:
            _cancella_contabilita_e_presenze(persona)
        if esito["anonimizza"]:
            nome, cognome = persona.nome, persona.cognome
            for campo in CAMPI_BUONASTRADA:
                field = Persona._meta.get_field(campo)
                setattr(persona, campo, None if field.null else "")
            persona.nome = nome if conserva_nome else "Persona"
            persona.cognome = cognome if conserva_nome else f"cancellata n. {persona.pk}"
            persona.codice_socio = None
            tutele = list(RelazioneTutela.objects.filter(tutore=persona)) + list(
                RelazioneTutela.objects.filter(minore=persona)
            )
            # Their history names the person: it goes; the periods themselves stay.
            _cancella_storico(
                [
                    persona,
                    *tutele,
                    *Appartenenza.objects.filter(persona=persona),
                    *persona.appartenenze_squadriglia.all(),
                    *Incarico.objects.filter(persona=persona),
                ]
            )
            for tutela in tutele:
                tutela.delete()
        persona.save()
    return esito


def _cancella_contabilita_e_presenze(persona: Persona) -> None:
    """At archiving (DEC-211): the group's accounts live in the AGESCI accounts app, the
    archive keeps the detail. A payment that also covered someone else stays for them;
    the cash movements stay, so past balances do not change, without the link."""
    from apps.cassa.models import Movimento
    from apps.eventi.models import Partecipazione, Presenza, PresenzeAnnue
    from apps.quote.models import Pagamento, Restituzione, RipartizionePagamento

    quote = list(Quota.objects.filter(persona=persona))
    righe = list(RipartizionePagamento.objects.filter(quota__in=quote))
    pagamenti = {r.pagamento_id for r in righe}
    # Money given back (DEC-472): the movement stays, without the link.
    restituzioni = list(Restituzione.objects.filter(riga__in=righe))
    # Credits, all used up or handed back by now (DEC-553).
    crediti = list(Credito.objects.filter(restituzione__in=restituzioni))
    Movimento.objects.filter(credito__in=crediti).update(
        credito=None, descrizione="Credito di una famiglia (dati archiviati)"
    )
    for credito in crediti:
        _cancella_storico([credito, *credito.usi.all(), *credito.rimborsi.all()])
        credito.delete()
    Movimento.objects.filter(restituzione__in=restituzioni).update(
        restituzione=None, descrizione="Quota restituita (dati archiviati)"
    )
    _cancella_storico(restituzioni)
    Restituzione.objects.filter(pk__in=[r.pk for r in restituzioni]).delete()
    _cancella_storico([*quote, *righe])
    RipartizionePagamento.objects.filter(pk__in=[r.pk for r in righe]).delete()
    for pagamento in Pagamento.objects.filter(pk__in=pagamenti):
        if pagamento.righe.exists():
            continue
        Movimento.objects.filter(pagamento=pagamento).update(
            pagamento=None, descrizione="Incasso di quote (dati archiviati)"
        )
        _cancella_storico([pagamento])
        pagamento.delete()
    for quota in quote:
        quota.delete()
    # Payments with PayPal left without any fee (DEC-533).
    vuoti = list(OrdinePayPal.objects.filter(righe__isnull=True, pagamento__isnull=True))
    _cancella_storico(vuoti)
    OrdinePayPal.objects.filter(pk__in=[o.pk for o in vuoti]).delete()
    for modello in (Presenza, PresenzeAnnue, Partecipazione):
        modello.objects.filter(persona=persona).delete()
