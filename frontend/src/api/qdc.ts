/** Typed client for the QdC API (/api/v1). Mirrors the ninja schemas in the backend. */
import type { PulsanteTelefono } from '@/navigazione/telefono'

import { richiesta, richiestaFile } from './http'

export type Branca = 'generico' | 'capi' | 'lc' | 'eg' | 'rs'

/** Theme name (theme/_branche.scss) for a backend Branca value (LC, EG, RS, COCA). */
export function temaDellaBranca(branca: string): Branca {
  const tema = branca.toLowerCase()
  if (tema === 'coca') return 'capi'
  return (['lc', 'eg', 'rs'] as const).find((b) => b === tema) ?? 'generico'
}

/** A news that asks to do something, shown once after login (DEC-610). */
export interface MessaggioImportante {
  codice: string
  titolo: string
  testo: string
  /** A page of the app, or "" when there is none. */
  link: string
  testo_link: string
}

/** How many devices run each version of the app (DEC-611). */
export interface VersioniDispositivi {
  /** Devices seen in the last `giorni` days are counted. */
  giorni: number
  versione_server: string
  /** "" is a version that did not say which one it was (before 2.39.0). */
  voci: { versione: string; dispositivi: number }[]
}

/** An account of the platform, for the technical administrator (DEC-313). */
export interface AccountPiattaforma {
  id: number
  email: string
  attivo: boolean
  persona: { id: number; nome: string; cognome: string } | null
  creato_il: string
  ultimo_accesso: string | null
  password: boolean
  passkey: number
  secondo_fattore: boolean
  accessi_esterni: string[]
  dispositivi: number
  bloccato: boolean
  amministratore_tecnico: boolean
}

export type TipoAzioneAccount =
  | 'SBLOCCA'
  | 'DISATTIVA'
  | 'RIATTIVA'
  | 'CAMBIA_EMAIL'
  | 'REVOCA_DISPOSITIVI'
  | 'TOGLI_PASSKEY'
  | 'TOGLI_SECONDO_FATTORE'
  | 'CANCELLA'
  // The link for a new password (DEC-535): by email, or to copy.
  | 'EMAIL_PASSWORD'
  | 'LINK_PASSWORD'
  // The emergency (DEC-577).
  | 'NOMINA_CAPOGRUPPO'
  // Only in the history: a new password from a personal link (DEC-576).
  | 'PASSWORD_DA_LINK'

export interface AzioneAccountFatta {
  creato_il: string
  email: string
  tipo: TipoAzioneAccount
  tipo_nome: string
  motivo: string
  dettaglio: string
  fatta_da: string
}

/** Who may get an invitation now, in a bulk sending (DEC-308). */
export interface CandidatoInvito {
  id: number
  nome: string
  cognome: string
  email: string
  /** A parent's active children (DEC-448). */
  figli?: string[]
}

/** Who cannot get an invitation now, and why (DEC-451). */
export interface EsclusoInvito {
  id: number
  nome: string
  cognome: string
  figli?: string[]
  motivo: string
}

export interface EsitoInviti {
  invitati: number
  saltati: { id: number; nome: string; cognome: string; motivo: string }[]
}

export interface PersonaBreve {
  id: number
  nome: string
  cognome: string
  /** The user may open the person's file: the avatar is a link (DEC-314). */
  scheda?: boolean
}

export interface Profilo {
  email: string
  persona: PersonaBreve | null
  /** One's own current profile photo, for the avatar (DEC-297). */
  foto_id?: number | null
  branca: Branca
  capo: boolean
  capogruppo: boolean
  tesoriere: boolean
  /** The census table and BuonaStrada (DEC-458): capigruppo and the census delegate. */
  censimento?: boolean
  /** A staff reads its units' rows of the census table, without changing them (DEC-516). */
  vede_censimento?: boolean
  delegato_censimenti?: boolean
  amministratore_tecnico: boolean
  squadriglie_guidate: number[]
  /** The list of the patrol animals: ragazzi and staff of the reparti, capigruppo. */
  vede_animali?: boolean
  /** Patrols the user is a member of. */
  squadriglie: number[]
  /** Joining from the app: own requests, and waiting requests this user decides. */
  mie_iscrizioni: number
  iscrizioni_da_decidere: number
  /** Accepted registrations whose signed forms wait for this user's check. */
  iscrizioni_da_verificare?: number
  /** Capigruppo: completed registrations to enter in BuonaStrada. */
  iscrizioni_da_inserire?: number
  /** A capo not yet in BuonaStrada: no sensitive data of other members. */
  capo_in_attesa: boolean
  tutelati: PersonaBreve[]
  /** Fees: the group sets them; units whose payment situation the user may see. */
  gestisce_quote: boolean
  unita_quote: number[]
  /** Cash book: the Co.Ca. and the unit treasurers. */
  vede_cassa: boolean
  /** Patrols whose meetings the user may create as the CSQ's delegate. */
  squadriglie_delegate: number[]
  /** Events on BuonaCaccia: registers someone (capi) or themself (adults). */
  eventi_buonacaccia: boolean
  /** The capi: who is to be registered on BuonaCaccia (DEC-565). */
  da_iscrivere_buonacaccia?: boolean
  /** Capigruppo: the training camps of the capi, for the Zona. */
  formazione_capi: boolean
  /** May use the app as another user (capigruppo, administrators, unit staff). */
  puo_impersonare: boolean
  /** Set while using the app as another user; `solo_visione`: only looking (DEC-528). */
  impersonazione: {
    impersonato: string
    email: string
    scade_il: string
    solo_visione?: boolean
  } | null
  /** Capigruppo: may look at the app as someone else, view only (DEC-528). */
  puo_vedere_come?: boolean
  /** The page «Chi vede cosa»: capigruppo, administrators who are capi (DEC-596). */
  vede_chi_vede_cosa?: boolean
  /** An account without an email: one logs in with this codice socio (DEC-530). */
  senza_email?: boolean
  codice_socio?: string
  /** Without an email and now in R/S: the app asks for one. */
  email_da_aggiungere?: boolean
  /** A ragazzo who helps run imprese (CSQ, Consiglio d'impresa): their reparto. */
  imprese_reparto: number | null
  /** The settings page: capigruppo, technical administrator, group treasurer. */
  vede_impostazioni?: boolean
  /** Units the capo serves: their Progressione personale entries in the menu. */
  unita_servizio?: { id: number; nome: string; tipo: string; branca: string }[]
  /** The patrols' history of one's reparto (DEC-407): esploratori and guide. */
  storia_squadriglie?: boolean
  /** The future patrols the staff shows to the future CSQ and VCSQ (DEC-410). */
  bozza_squadriglie?: number | null
  /** Units the capo does not serve, whose progression they read (DEC-381). */
  altre_unita?: { id: number; nome: string; tipo: string; branca: string }[]
  /** L/C setting of the child's unit, which names their Progressione personale. */
  ambiente?: 'GIUNGLA' | 'BOSCO' | null
  /** Payments families reported that this user may check (DEC-255). */
  pagamenti_da_verificare?: number
  /** Signed privacy forms and scans of the medical form this user may check (DEC-516). */
  documenti_da_verificare?: number
  /** Expenses of capi: who may refund them, and how many wait for this user (DEC-379). */
  rimborsa_spese?: boolean
  spese_da_rimborsare?: number
  /** The waiting list (DEC-259): every capo. */
  vede_lista_attesa?: boolean
  /** Changes with roles, units served and children: the device then empties its copies
   * (DEC-594). */
  impronta_permessi?: string
  /** The server knows this browser as a device with a PIN: compared with what it is. */
  dispositivo_protetto?: boolean
  /** The buttons next to phone numbers, one's own choice (DEC-301). */
  pulsanti_telefono?: PulsanteTelefono[]
  /** «La mia tribù» (DEC-416): the capi and who has a totem name. */
  tribu?: boolean
  /** The capi: totem images uploaded by ragazzi, waiting for one of them. */
  immagini_totem_da_approvare?: number
  /** Whose privacy form this user still has to fill in (DEC-447). */
  privacy_da_compilare?: { id: number; nome: string; cognome: string }[]
  /** By when, when the capigruppo set the year's deadline (DEC-455), ISO date. */
  scadenza_privacy?: string | null
  /** The features switched on in the settings (DEC-421). */
  funzioni?: string[]
  /** Babbo Natale segreto (DEC-422): who organises, who takes part or whose child does. */
  babbo_natale?: boolean
  /** ScoutShop orders (DEC-483): who may ask, who handles the requests. */
  scoutshop?: boolean
  scoutshop_gestisce?: boolean
  /** The requests waiting for this capo's confirmation (DEC-544). */
  scoutshop_da_confermare?: number
  /** News of the catalog not seen yet (DEC-598). */
  scoutshop_catalogo_da_vedere?: number
  /** The stocks of its items: every capo (DEC-543). */
  scoutshop_deposito?: boolean
  /** Badges to hand over in the units served (DEC-559); null: serves none. */
  distintivi_da_consegnare?: number | null
  /** The images of the barrette, if loaded, by symbol: csq, vcsq (DEC-560). */
  barrette?: Record<string, string>
  /** The mailing lists as Google Groups (DEC-558): who manages them. */
  gruppi_google?: boolean
  /** The book of ceremonies (DEC-437): who reads some entry or writes them. */
  cerimonie?: boolean
  /** The «Verbali» page (DEC-460): who reads at least one set of minutes. */
  verbali?: boolean
}

/** The mailing lists as Google Groups (DEC-558). */
export interface ListaGoogle {
  id: number | null
  tipo: 'STAFF' | 'GENITORI' | 'SOCI' | 'COCA' | 'TUTTI_GENITORI'
  nome: string
  scelta: boolean
  indirizzo: string
  collegata: boolean
  aggiornata_il: string | null
  problema: string
  da_riconfermare: boolean
  membri: number
  senza_indirizzo: number
  rifiutati: number
}
export interface PrefissoGoogle {
  id: number | null
  ambito: 'UNITA' | 'COPPIA' | 'COCA' | 'GENITORI'
  unita_id: number | null
  nome: string
  prefisso: string
  superato: boolean
  liste: ListaGoogle[]
}
export interface GruppiGoogle {
  configurato: boolean
  dominio: string
  proprietario: string
  in_corso: boolean
  prefissi: PrefissoGoogle[]
}
export interface AnteprimaLista {
  indirizzo: string
  nome: string
  esiste: boolean
  entrano: { nomi: string[]; indirizzo: string; gestore: boolean }[]
  escono: { indirizzo: string; nomi: string[]; gruppo: boolean }[]
  restano: { nomi: string[]; indirizzo: string; gestore: boolean }[]
  senza_indirizzo: string[]
  usciti: string[]
}
export interface PersonaListe {
  persona_id: number
  nome: string
  chi: string[]
  indirizzo: string
  origine: '' | 'APP' | 'PERSONA' | 'ASSISTENZA'
  indirizzo_app: string
  riceve: boolean
  /** A new address, not used until its mailbox confirms it. */
  in_attesa: string
  modificata_da: string
  modificata_il: string | null
  liste: {
    id: number
    nome: string
    indirizzo: string
    stato: 'DA_CONFERMARE' | 'DENTRO' | 'IN_ARRIVO' | 'USCITO' | 'RIFIUTATO' | 'SENZA_INDIRIZZO'
    da_google: boolean
    puo_uscire: boolean
  }[]
}
export interface MieListe extends PersonaListe {
  puo_buonastrada: boolean
}
export interface ListaGoogleUnita {
  nome: string
  indirizzo: string
  attiva: boolean
  senza_indirizzo: string[]
  rifiutati: string[]
}

/** Someone on the waiting list, as the family writes it (DEC-256). */
export interface DatiAttesa {
  nome: string
  cognome: string
  sesso: 'M' | 'F' | ''
  data_nascita: string
  luogo_nascita: string
  /** An adult on the list by themself: the contact is them. */
  da_se: boolean
  contatto_nome: string
  contatto_cognome: string
  telefono: string
  email: string
  indirizzo: string
  comune: string
  provincia: string
  cap: string
  /** «Conosce già qualcuno nel gruppo?», optional (DEC-479). */
  conosce?: string
}

/** What the family sees through its link: never the place in the list (DEC-257). */
export interface MiaAttesa extends DatiAttesa {
  conferma_chiesta: boolean
  contattabile_dal: string
}

export interface VoceAttesa extends DatiAttesa {
  id: number
  eta: number
  eta_prossimo: number
  consigliate: { id: number; nome: string }[]
  consigliate_prossimo: { id: number; nome: string }[]
  stato: 'DA_CONTATTARE' | 'CONTATTATO'
  contattato_per: { id: number; nome: string } | null
  contattato_il: string | null
  contattato_da: string
  inserito_il: string
  inserito_da_un_capo: boolean
  possibile_doppione: boolean
  conferma_chiesta_il: string | null
  /** The order the national guidelines propose, 1 = first, and why (DEC-479). */
  ordine_proposto: number
  anni_di_ciclo: number
  fratelli: string[]
  unita_proposta: { id: number; nome: string } | null
  maschi: number
  femmine: number
}

export interface ListaAttesa {
  /** «30 su 45», only for the units with a maximum (DEC-358). */
  posti?: Record<string, string>
  anno: string
  anno_prossimo: string
  voci: VoceAttesa[]
  unita: { id: number; nome: string }[]
  puo_inserire: boolean
}

/** What every page needs for its title and footer, also before the login (DEC-246). */
export interface Sito {
  nome_sito: string
  sigla_sito: string
  gruppo: string
  sigla_gruppo: string
  anno: string
  titolo_completo: string
  titolo_breve: string
  riga_piede: string
  /** Emails go to Mailpit, nobody receives them (DEC-249). */
  email_di_prova?: boolean
  /** When the privacy policy changed: the cookie banner shows again (DEC-266). */
  privacy_aggiornata_il?: string
  /** Maintenance (DEC-268): only the technical administrators get in. */
  manutenzione?: boolean
  messaggio_manutenzione?: string
  /** This version of the app is below the minimum (DEC-611). */
  da_aggiornare?: boolean
  /** The version installed on the server: [Release server], Aggiorna (DEC-380). */
  versione?: string
  /** The Informazioni page: where to report (DEC-387). */
  email_gruppo?: string
  link_segnalazioni?: string
  /** Days before a closed install banner shows again (DEC-283). */
  banner_installazione_giorni?: number
}

/** Privacy policy or terms, as published (DEC-266). */
export interface PaginaLegale {
  titolo: string
  html: string
  aggiornata_il: string | null
}

export interface PaginaLegaleModifica {
  titolo: string
  testo: string
  base: string
  personalizzata: boolean
  segnaposto: string[]
}

export interface ImpostazioniSito {
  nome_sito: string
  sigla_sito: string
  nome_gruppo: string
  sigla_gruppo: string
  titolo_completo: string
  titolo_breve: string
  riga_piede: string
  link_segnalazioni?: string
}

/** An email the group may personalise (DEC-250). */
export interface ModelloEmailBreve {
  chiave: string
  nome: string
  descrizione: string
  personalizzato: boolean
  /** Personalised but lacking something indispensable: the default text is sent. */
  da_correggere: boolean
  /** The group of the templates page (DEC-423), in the order of the list. */
  gruppo: string
}

export interface ModelloEmail extends ModelloEmailBreve {
  oggetto: string
  corpo: string
  oggetto_predefinito: string
  corpo_predefinito: string
  segnaposto: { nome: string; descrizione: string; indispensabile: boolean }[]
  facoltativa: boolean
  /** The common footer is added to this email. */
  con_piede?: boolean
}

/** The common footer of the emails (DEC-250). */
export interface PiedeEmail {
  html: string
  /** Empty: derived from the HTML. */
  testo: string
  segnaposto: string[]
  anteprima_html: string
  anteprima_testo: string
}

export interface AnteprimaEmail {
  oggetto: string
  html: string
  testo: string
}

export interface Impostazioni extends ImpostazioniSito {
  /** The group's name in the title when nome_gruppo is empty. */
  gruppo_predefinito: string
  puo_modificare: boolean
  puo_modificare_intestazione: boolean
  puo_modificare_pagamenti: boolean
  /** The group's PayPal account (DEC-533). */
  puo_collegare_paypal?: boolean
  email_di_prova: boolean
  email_di_prova_consentita: boolean
  puo_email_di_prova: boolean
  /** Maintenance (DEC-268): the saved message, empty = the default one. */
  manutenzione: boolean
  messaggio_manutenzione: string
  messaggio_manutenzione_predefinito: string
  puo_manutenzione: boolean
  /** Login locks (DEC-269). */
  puo_sbloccare_accessi: boolean
  /** Who receives the emails (DEC-276) and how many a group switched off did not get. */
  email_capi?: boolean
  email_genitori?: boolean
  email_ragazzi?: boolean
  email_scartate?: Record<string, number>
  puo_destinatari_email?: boolean
  /** The SMTP server (DEC-277): the technical administrator only; never the password. */
  puo_smtp?: boolean
  smtp_disponibile?: boolean
  smtp_host?: string
  smtp_porta?: number
  smtp_sicurezza?: string
  smtp_utente?: string
  smtp_password_salvata?: boolean
  mittente?: string
  mittente_predefinito?: string
  /** Gmail linked with a Google login (DEC-278); never the secret nor the token. */
  modo_invio?: 'SMTP' | 'GMAIL'
  gmail_client_id?: string
  gmail_secret_salvato?: boolean
  gmail_indirizzo?: string
  gmail_redirect_uri?: string
  /** After a change of the mail server: whether the notice to the capigruppo went out
   * through the server of before too; null when nothing changed. */
  avviso_dal_server_di_prima?: boolean | null
  /** Emails to many a few at a time (DEC-311): the three values and the queue now. */
  coda_attiva?: boolean
  coda_blocco?: number
  coda_pausa_minuti?: number
  coda_massimo_giorno?: number
  coda_in_attesa?: number
  coda_inviate_oggi?: number
  coda_abbandonate?: number
  /** The texts of the medical form (DEC-289): the group's, and the base ones. */
  scheda_dichiarazione?: string
  scheda_consenso?: string
  scheda_dichiarazione_base?: string
  scheda_consenso_base?: string
  puo_modificare_scheda?: boolean
  /** The waiting list flyer (DEC-304): the group's text and the base one. */
  volantino_attesa?: string
  volantino_attesa_base?: string
  puo_modificare_volantino?: boolean
  /** «La mia tribù» (DEC-416): only for who may change them, the capigruppo. */
  descrizione_tribu?: string
  descrizione_tribu_base?: string
  /** What the ragazzi read next to a totem (DEC-454). */
  nome_in_tribu?: NomeInTribu
  puo_modificare_tribu?: boolean
  /** «A chi rivolgersi» (DEC-457): the group's text, the base one, the policy in Download. */
  testo_tutela?: string
  testo_tutela_base?: string
  documento_tutela?: number | null
  puo_modificare_tutela?: boolean
  /** The birthday wishes (DEC-435): the group's text and the base one. */
  testo_auguri?: string
  testo_auguri_base?: string
  puo_modificare_auguri?: boolean
  /** The ages up to which one is in each branch (DEC-532): LC, EG, RS. */
  eta_massime?: Record<string, number>
  puo_modificare_eta_branche?: boolean
  /** The images of the badges of the Progressione (DEC-557). */
  puo_aggiornare_immagini?: boolean
  /** The features the group may switch off (DEC-421): for who may switch them. */
  funzioni?: FunzioneFacoltativa[]
}

/** A feature the group may switch off in the settings (DEC-421). */
export interface FunzioneFacoltativa {
  chiave: string
  nome: string
  descrizione: string
  attiva: boolean
}

/** Babbo Natale segreto (DEC-422). `a_chi` empty while using the app as another user. */
export interface RegaloSegreto {
  scambio: string
  consegna_il: string
  luogo: string
  chi: string
  proprio: boolean
  a_chi: string
  chiuso: boolean
}

export interface ScambioBreve {
  id: number
  nome: string
  unita: string
  consegna_il: string
  luogo: string
  estratto: boolean
  chiuso: boolean
  partecipanti: number
}

export interface BabboNatale {
  regali: RegaloSegreto[]
  nascosti: boolean
  puo_organizzare: boolean
  scambi: ScambioBreve[]
  unita: { id: number; nome: string }[]
  puo_tutto_il_gruppo: boolean
  /** The patrols the user leads as CSQ: their own exchange (DEC-529). */
  squadriglie?: { id: number; nome: string }[]
}

/** How a participant is told: never to whom they give their gift. */
export type AvvisoScambio = 'app' | 'email' | 'genitori' | 'nessuno'

export interface ScambioRegali extends ScambioBreve {
  unita_id: number | null
  /** A patrol's own exchange (DEC-529). */
  squadriglia_id?: number | null
  elenco: {
    id: number
    nome: string
    cognome: string
    avviso: AvvisoScambio
    /** Only for who nobody can tell, after the draw: to say it aloud (DEC-422). */
    a_chi?: string | null
  }[]
  minimo: number
  /** Only right after the draw: how many were told, by way. */
  avvisati?: Partial<Record<AvvisoScambio, number>>
}

export interface CandidatoScambio {
  id: number
  nome: string
  cognome: string
  unita: { id: number; nome: string }[]
  squadriglia: { id: number; nome: string } | null
}

export interface ScambioIn {
  nome: string
  unita_id: number | null
  squadriglia_id?: number | null
  consegna_il: string
  luogo: string
}

/** A totem name in «La mia tribù» (DEC-416); `persona` only for who may know whose. */
/** What the ragazzi read next to a totem whose holder they may know (DEC-454). */
export type NomeInTribu = 'NIENTE' | 'NOME' | 'NOME_COGNOME'

export interface TotemTribu {
  id: number
  nome: string
  /** Whose it is; the surname empty when the group shows the ragazzi the name only (DEC-454). */
  persona: { id: number; nome: string; cognome: string } | null
  immagine: boolean
  /** The owner and the capi: an image waiting for a capo. */
  in_attesa: boolean
  versione: string
  /** The holder's branch, for the card's colour (DEC-454). */
  branca?: 'lc' | 'eg' | 'rs' | 'capi' | null
}

/** The book of ceremonies and traditions (DEC-437). */
export type TipoVoceLibro = 'CERIMONIA' | 'TRADIZIONE'

/** Whose an entry is (DEC-438): it decides who writes it, never who reads it. */
export type AmbitoVoceLibro =
  'GRUPPO' | 'COCA' | 'UNITA' | 'ALTA_SQ' | 'CONSIGLIO_CAPI' | 'SQUADRIGLIE' | 'CONSIGLIO_ANZIANI'

export interface UnitaVoceLibro {
  id: number
  nome: string
  tipo: string
  /** The unit linked to it: two linked reparti share one Alta Squadriglia (DEC-439). */
  collegata_id?: number | null
  collegata?: string
}

/** An Alta Squadriglia, by name with its reparti (DEC-440). */
export interface AltaVoceLibro {
  id: number
  nome: string
  chiusa?: boolean
}

export interface SquadrigliaVoceLibro {
  id: number
  nome: string
  unita_id: number
}

export interface VoceLibroBreve {
  id: number
  titolo: string
  tipo: TipoVoceLibro
  ambito: AmbitoVoceLibro
  /** Whose it is, in words: «Tutto il gruppo», the units, the patrols… */
  unita: string
  cerimonia_del_totem: boolean
  /** The entry ceremony of its Alta Squadriglia (DEC-439). */
  cerimonia_ingresso_alta?: boolean
}

/** An entry's text, for the copy on the device (DEC-437): nothing else. */
export interface TestoVoceLibro extends VoceLibroBreve {
  testo: string
}

export interface LibroCerimonie {
  voci: VoceLibroBreve[]
  puo_scrivere: boolean
  /** Where a new entry may go; the group's and the Co.Ca.'s only for the capigruppo. */
  unita: UnitaVoceLibro[]
  squadriglie: SquadrigliaVoceLibro[]
  puo_tutto_il_gruppo: boolean
  /** For the conditions, to who writes: every active unit and patrol, the roles. */
  unita_condizioni: UnitaVoceLibro[]
  squadriglie_condizioni: SquadrigliaVoceLibro[]
  /** The open Alte Squadriglie one writes the entries of; every one for the conditions. */
  alte?: AltaVoceLibro[]
  alte_condizioni?: AltaVoceLibro[]
  incarichi: { valore: string; nome: string }[]
}

/** One condition of an entry (DEC-437): a kind and its own fields. */
export interface CondizioneVoce {
  tipo:
    | 'unita'
    | 'branca'
    | 'squadriglia'
    | 'incarico'
    | 'consiglio_capi'
    | 'alta_squadriglia'
    | 'totem'
    | 'passaggio'
    | 'promessa'
    | 'tappa'
    | 'partenza'
    | 'partecipazione'
  /** `unita`; for `consiglio_capi`, the reparto (none = any). */
  unita?: number
  /** `alta_squadriglia`: which one (none = any, DEC-440). */
  alta?: number
  squadriglia?: number
  branca?: string
  ruolo?: string
  da?: string
  a?: string
  fase?: string
  /** `partecipazione`: the entry of the book one lived. */
  voce?: number
}

/** Someone in the register of an entry: who lived it, and when (DEC-437). */
export interface PartecipanteVoce extends PersonaScelta {
  /** Null for who is there by themselves, «nella tribù» (DEC-438). */
  data: string | null
  tribu?: boolean
  /** In the register by themselves (the tribe, who entered the Alta Squadriglia). */
  automatica?: boolean
}

export interface VoceLibro extends VoceLibroBreve {
  unita_ids: number[]
  squadriglie_ids: number[]
  alta_id?: number | null
  testo: string
  /** Read by who reads the entry, online only. */
  allegati: { id: number; titolo: string; tipo_file: string }[]
  puo_modificare: boolean
  /** Who was added by hand and the conditions: only for who may change the entry. */
  aggiunti: number[]
  /** Groups of conditions: all of a group, one group is enough. */
  condizioni: CondizioneVoce[][]
  /** The register: every capo, and the participants of this entry. */
  vede_registro: boolean
  partecipanti: PartecipanteVoce[]
}

export interface VoceLibroIn {
  titolo: string
  tipo: TipoVoceLibro
  ambito: AmbitoVoceLibro
  unita_ids: number[]
  squadriglie_ids: number[]
  /** ALTA_SQ: which Alta Squadriglia (DEC-440). */
  alta_id?: number | null
  testo: string
  aggiunti: number[]
  condizioni: CondizioneVoce[][]
  /** «La mia tribù» links to it: one entry of the whole group, set by a capogruppo. */
  cerimonia_del_totem: boolean
  /** One per Alta Squadriglia: marked in its register, a ragazzo/a enters (DEC-439). */
  cerimonia_ingresso_alta: boolean
}

/** Someone to choose from a list (DEC-395). */
export interface PersonaScelta {
  id: number
  nome: string
  cognome: string
  unita: string
}

export interface Tribu {
  descrizione: string
  /** The totem ceremony in the book of ceremonies (DEC-437), for who reads it there. */
  cerimonia: number | null
  mio: TotemTribu | null
  totem: TotemTribu[]
  /** The capi: images waiting for approval. */
  da_approvare: TotemTribu[]
  /** Who may write their own totem name and has none yet: the tribe stays empty (DEC-418). */
  scrivi_il_tuo: boolean
}

/** Leaving the group, recorded in the app (DEC-420). */
export interface UscitaGruppo {
  puo_registrare: boolean
  /** Unpaid fees that may be cancelled with the exit. */
  quote: { id: number; descrizione: string; importo: string }[]
  uscita: {
    data: string
    registrata_il: string
    registrata_da: string
    /** Where the correction to forward to the office stands. */
    stato: string
    puo_annullare: boolean
  } | null
}

/** The totem on the person's page: the capi and the person themself. */
export interface TotemPersona {
  id: number | null
  nome: string
  immagine: boolean
  in_attesa: boolean
  /** Why a capo refused or took away the image. */
  avviso: string
  versione: string
  puo_assegnare: boolean
  /** One's own totem name, once, while «Modifica totem» is on (DEC-418). */
  puo_scrivere: boolean
  /** The switch, only for who may turn it on or off. */
  puo_attivare_modifica: boolean
  modifica_attiva: boolean
  puo_caricare: boolean
  /** An image uploaded now waits for a capo. */
  da_approvare: boolean
  puo_moderare: boolean
}

export interface SmtpIn {
  host: string
  porta: number
  sicurezza: string
  utente: string
  /** Empty: the saved one stays. */
  password: string
  mittente: string
  modo: 'SMTP' | 'GMAIL'
  gmail_client_id: string
  /** Empty: the saved one stays. */
  gmail_client_secret: string
}

/** A login lock for too many wrong attempts (DEC-269): an account (email) or an address. */
export interface BloccoAccesso {
  tipo: 'account' | 'indirizzo'
  valore: string
  tentativi: number
  fino_al: string
}

export interface Impersonazione {
  id: number
  impersonatore: string
  impersonato: string
  motivo: string
  iniziata_il: string
  scade_il: string
  finita_il: string | null
}

/** «Chi vede cosa» (DEC-596): who reads and who changes each kind of data, in plain words. */
export interface SezioneChiVede {
  titolo: string
  nota: string
  voci: { nome: string; nota: string; legge: string[]; cambia: string[] }[]
}

/** Looking at the app as someone else, view only (DEC-528). */
export interface PersonaVista {
  persona_id: number
  nome: string
  account: boolean
}

export interface RuoloVista {
  chiave: string
  nome: string
  esempi: PersonaVista[]
}

export interface Visione {
  id: number
  capogruppo: string
  persona: string
  ruolo: string
  iniziata_il: string
  scade_il: string
  finita_il: string | null
}

export interface CandidatoImpersonazione {
  utente_id: number
  persona_id: number | null
  nome: string
  email: string
}

/** Who matches the search but has no account to act as (DEC-572). */
export interface SenzaAccountImpersonazione {
  persona_id: number
  nome: string
  puo_invitare: boolean
  invito_scadenza: string | null
  invito_valido: boolean
}

/** The ragazzi's ages in the next five associative years (DEC-532). */
export interface EtaFuture {
  anni: string[]
  eta_massime: Record<string, number>
  righe: {
    id: number
    nome: string
    cognome: string
    unita: string
    anno_nascita: number
    /** `branca`: LC, EG, RS or CAPI, the colour of the cell. */
    eta: { eta: number; branca: string }[]
  }[]
}

export interface PersonaElenco extends PersonaBreve {
  codice_socio: string | null
  /** Next to the name where a person is chosen (DEC-395). */
  unita?: string
  /** A parent's active children, to tell them apart (DEC-448). */
  figli?: string[]
  /** A parent's way into the app, for the capi (DEC-450). */
  accesso?: 'ACCOUNT' | 'INVITATO' | 'SCADUTO' | 'MAI' | null
  invito_valido_fino_al?: string | null
  senza_email?: boolean
}

export interface StatoPrivacy {
  /** CENSITO: brought by BuonaStrada for the current year (DEC-455). */
  stato:
    | 'DIGITALE'
    | 'SEGNATA'
    | 'CENSITO'
    | 'VALIDA'
    | 'DA_VERIFICARE'
    | 'MANCANTE'
    /** A capo: online only (DEC-458). */
    | 'DIGITALE_DA_COMPLETARE'
  a_posto: boolean
  testo: string
  tipo: 'MAGGIORENNI' | 'MINORI'
  /** GESTIONE DIGITALE of the last export; null = the export did not say. */
  gestione_digitale: boolean | null
  segnata_il: string | null
  segnata_da: string | null
}

export interface PersonaDettaglio extends PersonaBreve {
  livello_accesso: 'squadriglia' | 'tutore' | 'proprio' | 'completo'
  data_nascita: string | null
  codice_socio: string | null
  /** Joined from the app, not yet in BuonaStrada. */
  codice_provvisorio?: boolean
  /** Joined from the app and the deadline to complete passed. */
  iscrizione_sospesa?: boolean
  /** A capo with a provisional code let in by a capogruppo (DEC-400). */
  abilitato_come_censito_il?: string | null
  abilitato_come_censito_da?: string | null
  puo_abilitare_come_censito?: boolean
  /** BuonaStrada's code written by a capogruppo before an export brings it (DEC-443). */
  codice_socio_a_mano_il?: string | null
  codice_socio_a_mano_da?: string | null
  puo_scrivere_codice_socio?: boolean
  /** Registered on BuonaStrada in another unit (DEC-549). */
  eccezione_unita?: { unita_id: number; unita: string; motivo: string; dal: string } | null
  puo_gestire_eccezione_unita?: boolean
  /** A parent's active children, for the capi (DEC-448). */
  figli?: string[]
  /** A parent with no child in a unit today (DEC-449). */
  genitore_inattivo?: boolean
  /** Whether the privacy is in order (DEC-447); null for who is not a member. */
  privacy?: StatoPrivacy | null
  puo_gestire_privacy?: boolean
  email: string | null
  /** «Cambia» next to the email, a correction to forward to BuonaStrada (DEC-490). */
  puo_cambiare_email?: boolean
  email_da_inoltrare?: boolean
  cellulare: string | null
  /** From BuonaStrada; the person and the Co.Ca. only (DEC-296). */
  professione?: string | null
  indirizzo: string | null
  comune: string | null
  consenso_foto: boolean | null
  unita: string[]
  /** Profile photo (DEC-201): there is one the user may see; who may upload one. */
  foto?: boolean
  puo_caricare_foto?: boolean
  /** A parent who becomes a capo: a capogruppo sends the joining link (DEC-282). */
  /** A parent who becomes a capo, in two steps that can be undone (DEC-307). */
  puo_portare_in_coca?: boolean
  puo_annullare_coca?: boolean
  /** A ragazzo's personal link to create their account (DEC-309). */
  puo_link_attivazione?: boolean
  /** Under 14, allowed in writing by the parents to use it (DEC-519). */
  autoiscrizione?: boolean
  puo_segnare_autoiscrizione?: boolean
  vede_storico_foto?: boolean
  vede_registro_accessi?: boolean
  /** The capi's file (DEC-47, DEC-206), when the person has been a capo. */
  fascicolo_capo?: boolean
}

// --- Accounts and invitations (DEC-21, DEC-24, DEC-25) ---------------------------------

export interface Invito {
  id: number
  email: string
  creato_il: string
  scadenza: string
  usato_il: string | null
  valido: boolean
}

export interface SchedaAccount extends PersonaBreve {
  ha_account: boolean
  puo_invitare: boolean
  richiede_consenso_genitore: boolean
  /** The person's own address from the registry, proposed in the form. */
  email: string | null
  inviti: Invito[]
  /** An account without an email (DEC-530), and in R/S without one yet. */
  senza_email?: boolean
  email_da_aggiungere?: boolean
  /** The email with the link for a new password (DEC-535). */
  puo_mandare_password?: boolean
}

export interface StatoAccount {
  persona: SchedaAccount
  genitori: SchedaAccount[]
  metodi_consenso: { valore: string; etichetta: string }[]
}

export interface NuovoInvito {
  persona_id: number
  email: string
  consenso_genitore_da_id?: number
  consenso_genitore_metodo?: string
}

export interface Unita {
  id: number
  nome: string
  /** BuonaStrada code (O1, G1…): unique, unlike the name chosen by the group. */
  codice: string
  /** Created by the import: the group has still to name it. */
  senza_nome?: boolean
  tipo: string
  branca: string
  composizione: string
  ambiente: string
  attiva: boolean
  /** Archived: out of the lists, back when someone of its history returns (DEC-275). */
  archiviata_il?: string | null
  collegata_a: number | null
  /** The linked unit as "type name (code)"; links are two-way (DEC-279). */
  collegata_nome?: string
  /** Its type: a linked branco's sestiglie and turns are on this page too (DEC-405). */
  collegata_tipo?: string
  nota_collegamento: string
  /** Shared cash with the linked unit since this day (DEC-288). */
  cassa_comune_dal?: string | null
  /** Ages for the waiting list (DEC-260); null for the Co.Ca. */
  eta_minima?: number | null
  eta_massima?: number | null
}

// --- Units, staff and roles (DEC-10, DEC-11, DEC-14, DEC-18) --------------------------

export interface Scelta {
  valore: string
  etichetta: string
}

/** Same values as the backend TextChoices (organizzazione/models.py). */
export const TIPI_UNITA: Scelta[] = [
  { valore: 'BRANCO', etichetta: 'Branco' },
  { valore: 'CERCHIO', etichetta: 'Cerchio' },
  { valore: 'BRANCO_CERCHIO', etichetta: 'Branco/Cerchio' },
  { valore: 'REPARTO', etichetta: 'Reparto' },
  { valore: 'NOVIZIATO', etichetta: 'Noviziato' },
  { valore: 'CLAN_FUOCO', etichetta: 'Clan/Fuoco' },
  { valore: 'COMUNITA_CAPI', etichetta: 'Comunità Capi' },
]
export const COMPOSIZIONI: Scelta[] = [
  { valore: 'M', etichetta: 'Maschile' },
  { valore: 'F', etichetta: 'Femminile' },
  { valore: 'X', etichetta: 'Mista' },
]
export const AMBIENTI: Scelta[] = [
  { valore: 'NESSUNO', etichetta: 'Nessuno' },
  { valore: 'GIUNGLA', etichetta: 'Giungla' },
  { valore: 'BOSCO', etichetta: 'Bosco' },
]

/** Type, name, code: "Clan/Fuoco Hirpinia (T1)" (DEC-128). The name is
 * the group's and may repeat or be missing; the BuonaStrada code does not. */
export function nomeUnita(u: {
  nome: string
  codice?: string
  tipo: string
  ambiente?: string
}): string {
  // A branco/cerchio is called by its setting once known (DEC-225).
  const ambientazione =
    u.tipo === 'BRANCO_CERCHIO' ? { GIUNGLA: 'Branco', BOSCO: 'Cerchio' }[u.ambiente ?? ''] : ''
  const tipo = ambientazione || (TIPI_UNITA.find((t) => t.valore === u.tipo)?.etichetta ?? '')
  const testo = `${tipo} ${u.nome}`.trim()
  return u.codice ? `${testo} (${u.codice})` : testo
}

export interface UnitaIn {
  nome: string
  tipo: string
  composizione: string
  ambiente: string
  collegata_a: number | null
  nota_collegamento: string
  attiva: boolean
}

export interface Incarico {
  id: number
  ruolo: string
  ruolo_nome: string
  persona: PersonaBreve
  data_inizio: string
  data_fine: string | null
  /** A role of a type switched off: no longer offered, it can still be closed (DEC-347). */
  chiudibile?: boolean
}

/** The admission criteria of the year (DEC-355...DEC-359). */
export interface VersioneCriteri {
  id: number
  anno: number
  anno_nome: string
  valida_dal: string
  valida_fino_al: string
  in_vigore: boolean
  verbale_numero: string
  verbale_data: string
}

export interface CriteriPubblici {
  /** The last year's, only an outline while the new one is missing. */
  traccia: boolean
  anno_nome: string
  anno_corrente_nome: string
  versioni: VersioneCriteri[]
}

export interface MassimoUnita {
  unita_id: number
  massimo: number
}

export interface GestioneCriteri {
  versioni: VersioneCriteri[]
  anni: { valore: number; nome: string }[]
  unita: {
    id: number
    nome: string
    /** The capi serving it today and their training (DEC-482): help to choose the maximum. */
    staff?: { nome: string; livello_formazione: number | null }[]
    soci_giovani?: number
  }[]
  /** Where a new version starts from: the latest one's, or the template. */
  testo: string
  massimi: MassimoUnita[]
  verbale_numero: string
  verbale_data: string | null
}

export interface NuovaVersioneCriteri {
  anno: number
  valida_dal: string
  verbale_numero: string
  verbale_data: string
  testo: string
  massimi: MassimoUnita[]
}

export const criteriPubbliciPdf = (id: number) => `/api/v1/criteri-ammissione/pubblici/${id}.pdf`
export const criteriPdf = (id: number) => `/api/v1/criteri-ammissione/${id}.pdf`

/** A patrol animal (DEC-350...DEC-354). */
export interface ColoreAnimale {
  nome: string
  codice: string
  significato: string
}

/** What a patrol's name shows next to it (DEC-353). `immagine` is "" when there is none. */
export interface AnimaleBreve {
  nome: string
  immagine: string
  /** A symbol of the catalog takes the theme's colour; an uploaded file stays as it is. */
  simbolo: string
  colori: ColoreAnimale[]
}

export interface AnimaleIn {
  nome: string
  plurale: string
  tipo: 'GENERALE' | 'NAUTICO'
  colore_1: string
  significato_1: string
  colore_2: string
  significato_2: string
  richiamo: string
  attivo: boolean
}

export interface AnimaleSquadriglia extends AnimaleIn {
  id: number
  tipo_nome: string
  colori: ColoreAnimale[]
  immagine: string
  simbolo: string
  /** Chosen by a patrol, even a closed one: it is not deleted (DEC-352). */
  usato: boolean
}

export interface ElencoAnimali {
  animali: AnimaleSquadriglia[]
  colori: string[]
  puo_modificare: boolean
}

/** A role the capigruppo defined (DEC-347...DEC-349). */
export interface TipoIncaricoIn {
  nome: string
  ambito: 'GRUPPO' | 'UNITA'
  di_servizio: boolean
  educativo: boolean
  attivo: boolean
}

export interface TipoIncarico extends TipoIncaricoIn {
  id: number
  /** Assigned at least once: what it is no longer changes, it is not deleted. */
  usato: boolean
}

export interface SchedaIncarichi {
  /** The fixed roles of the capi, read only (DEC-349). */
  esistenti: {
    nome: string
    ambito: 'GRUPPO' | 'UNITA'
    di_servizio: boolean
    educativo: boolean
  }[]
  definiti: TipoIncarico[]
  puo_modificare: boolean
}

export interface AllegatoVerbale {
  id: number
  nome_file: string
  dimensione: number
  di_convocazione: boolean
}

/** The convocation of a meeting, with its attachments (DEC-327). */
export interface Convocazione {
  convocata_il: string | null
  /** The assembly: the letter comes from the AGESCI template (DEC-337). */
  da_modello: boolean
  /** At the assembly: who marks the attendance besides the capigruppo. */
  puo_indicare_presenze: boolean
  presenze_da: PersonaBreve | null
  candidati_presenze: PersonaBreve[]
  allegati: AllegatoVerbale[]
  puo_gestire: boolean
  puo_inviare: boolean
  massimo_allegato: number
  pezzo: number
}

/** The minutes of a meeting (DEC-322…DEC-331). */
export interface Verbale {
  tipo: string
  /** The assembly: data asked for, the text comes from the template (DEC-336). */
  /** Offers the placeholder of the agenda in the editor (DEC-363). */
  con_ordine_del_giorno?: boolean
  /** The placeholders the editor offers: for who writes a text by hand (DEC-372). */
  segnaposto?: string[]
  da_modello: boolean
  stato: 'BOZZA' | 'DEFINITIVO'
  /** Empty unless asked for: reading the Co.Ca.'s goes to the access log. */
  testo: string
  non_previsto: boolean
  puo_dire_non_previsto: boolean
  redattore: PersonaBreve | null
  autore_nome: string
  definitivo_il: string | null
  puo_scrivere: boolean
  puo_indicare: boolean
  puo_riaprire: boolean
  puo_stampare: boolean
  candidati: PersonaBreve[]
  allegati: AllegatoVerbale[]
  massimo_allegato: number
  /** How big each uploaded piece is. */
  pezzo: number
  zip_possibile: boolean
  /** Who read it: for the capigruppo, on the Co.Ca.'s only. */
  accessi: { chi: string; azione: string; quando: string }[] | null
  /** Who was there: Co.Ca. and assembly, with the right to vote at the assembly. */
  presenti: { nome: string; qualita: string; voto: boolean }[]
  puo_cariche: boolean
  candidati_cariche: PersonaBreve[]
  presidente: string
  segretari: string[]
  presidente_id: number | null
  segretari_ids: number[]
}

export interface LuogoModello {
  presso?: string
  via: string
  civico: string
  cap: string
  citta: string
  provincia: string
}

export interface DatiConvocazione {
  punti: string[]
  prima_il: string | null
  anno_bilancio: number | null
  anno_elezione: number | null
  luogo: LuogoModello
}

export interface ConvocazioneModello {
  dati: DatiConvocazione
  mancanti: string[]
  testo: string
  puo_modificare: boolean
  prima_il: string
}

export interface VotiDelibera {
  unanimita: boolean
  favorevoli: number | null
  contrari: number | null
}

export interface DatiVerbaleAssemblea {
  ora_apertura: string
  ora_chiusura: string
  scrutatori: number[]
  voti: Record<string, VotiDelibera>
  risultato: string
  quota_gruppo: string
  quota_totale: string
  quota_modalita: string
  varie: string
  bilancio_separato: boolean
  /** Saved with the rest of the form; among who is marked present. */
  presidente_id: number | null
  segretari_ids: number[]
}

export interface VerbaleModello {
  dati: DatiVerbaleAssemblea
  punti: string[]
  delibere: Record<string, string>
  mancanti: string[]
  testo: string
  candidati_scrutatori: PersonaBreve[]
  puo_modificare: boolean
}

export interface DatiCapiGruppo {
  ora_apertura: string
  ora_chiusura: string
  luogo: LuogoModello
  cambia_capi_gruppo: boolean
  capi_gruppo: number[]
  cambia_rappresentante: boolean
  rappresentante: number | null
  cambia_sede: boolean
  sede: LuogoModello
  varie: string
}

/** Separate minutes of a meeting, from a template (DEC-339). */
export interface VerbaleCollegato {
  tipo: string
  nome: string
  stato: 'BOZZA' | 'DEFINITIVO'
  definitivo_il: string | null
  /** Empty in the list: reading the Co.Ca.'s goes to the access log. */
  testo: string
  dati: DatiCapiGruppo | null
  mancanti: string[]
  puo_gestire: boolean
}

export type DurataDocumento = 'ANNO' | 'DATA' | 'SEMPRE'

/** A document of the group (DEC-341, DEC-342). */
export interface DocumentoDownload {
  id: number
  titolo: string
  descrizione: string
  nome_file: string
  dimensione: number
  durata: DurataDocumento
  anno: number | null
  scade_il: string | null
  ultimo_giorno: string | null
  per_coca: boolean
  per_genitori: boolean
  unita_ids: number[]
  unita_nomi: string[]
  unita_ragazzi: boolean
  unita_genitori: boolean
  aggiornato: boolean
  puo_modificare: boolean
}

/** A version of the Progetto Educativo di Gruppo (DEC-343). */
export interface VersionePeg {
  id: number
  nome_file: string
  dimensione: number
  ha_testo: boolean
  approvato_il: string
  durata: string
  in_vigore: boolean
}

/** One member in the census table (DEC-458). */
export interface RigaCensimento {
  persona_id: number
  nome: string
  cognome: string
  unita: string
  capo: boolean
  codice_socio: string | null
  provvisorio: boolean
  privacy_a_posto: boolean
  privacy_testo: string
  modo: '' | 'DIGITALE' | 'CARTACEA'
  digitale_completata: boolean
  /** GESTIONE DIGITALE = True from the export: completed, not to switch off by hand. */
  digitale_da_export: boolean
  modulo: 'VALIDA' | 'DA_VERIFICARE' | 'RIFIUTATA' | null
  caricato_su_buonastrada: boolean
  /** The member's data entered there this year (DEC-548); from the export: not to switch off. */
  inserito_su_buonastrada: boolean
  inserito_da_export: boolean
  quota: 'PAGATA' | 'DA_PAGARE' | 'NESSUNA'
  scheda: { compilata: boolean; firmata_il: string | null; documenti_da_verificare: number }
  da_completare: boolean
}

/** No unit: the whole group; `collegata`: with the unit linked to it (DEC-551). */
export interface RiepilogoCensimento {
  nome: string
  unita: number | null
  collegata: boolean
  /** The Comunità Capi alone (DEC-552). */
  capi: boolean
}

export interface Censimento {
  anno: string
  /** False for a staff, who reads its units' rows only (DEC-516). */
  puo_modificare: boolean
  /** The summaries in PDF this user may download (DEC-551). */
  riepiloghi: RiepilogoCensimento[]
  righe: RigaCensimento[]
}

/** A document waiting for a check, in the list to go through one by one (DEC-516). */
export interface DocumentoDaVerificare {
  genere: 'PRIVACY' | 'SANITARIO'
  id: number
  persona_id: number
  nome: string
  cognome: string
  unita: string
  documento: string
  /** For a scan: SCHEDA asks the day of the signature. */
  tipo: string
  nome_file: string
  tipo_contenuto: string
  caricato_il: string
  /** A scan: the medical form is in the app, and this user may transcribe it (DEC-517). */
  scheda_compilata?: boolean
  puo_trascrivere?: boolean
}

export interface DocumentiDaVerificare {
  documenti: DocumentoDaVerificare[]
  /** The group's Drive is linked: a scan may be saved there. */
  drive: boolean
}

export type ModificaCensimento = Pick<
  RigaCensimento,
  | 'persona_id'
  | 'modo'
  | 'digitale_completata'
  | 'caricato_su_buonastrada'
  | 'inserito_su_buonastrada'
>

/** «A chi rivolgersi» (DEC-457, AGESCI policy «Crescere protetti»). */
export interface ARivolgersi {
  riferimenti: {
    persona_id: number
    nome: string
    cognome: string
    ruolo: string
    unita: string | null
    email: string | null
    cellulare: string | null
  }[]
  testo: string
  indirizzo_nazionale: string
  documento: { id: number; titolo: string } | null
}

export interface Download {
  documenti: DocumentoDownload[]
  /** Null for who has only the public page. */
  peg: { in_redazione: boolean; versioni: VersionePeg[]; puo_gestire: boolean } | null
  puo_caricare: boolean
  unita: { id: number; nome: string }[]
  anni: { anno: number; etichetta: string }[]
  massimo: number
}

export interface PegPubblico {
  gruppo: string
  in_redazione: boolean
  approvato_il: string | null
  durata: string
  testo: string
  ha_pdf: boolean
}

/** What a person wants as notifications, on all their devices (DEC-345). */
export interface PreferenzePush {
  eventi: boolean
  promemoria_quote: boolean
  riepiloghi: boolean
  avvisi: boolean
  compleanni: boolean
}

export interface StatoPush {
  disponibili: boolean
  chiave_pubblica: string
  questo_browser: boolean
  preferenze: PreferenzePush
  /** Whether the person gets the day's birthdays: ragazzi/e and capi (DEC-417). */
  compleanni: boolean
}

/** The capo's project (DEC-335). */
export interface ProgettoCapo {
  versioni: {
    id: number
    data: string
    ha_testo: boolean
    nome_file: string
    dimensione: number
    in_vigore: boolean
  }[]
  puo_modificare: boolean
  massimo: number
}

export const fileProgettoCapo = (id: number) => `/api/v1/progetti-capo/${id}/file`
export const fileDocumento = (id: number) => `/api/v1/documenti/${id}/file`
export const fileVersionePeg = (id: number) => `/api/v1/peg/versioni/${id}/file`
export const PEG_PUBBLICO_PDF = '/api/v1/peg/pubblico.pdf'
export const convocazionePdf = (evento: number) => `/api/v1/eventi/${evento}/convocazione.pdf`
export const verbaleCollegatoPdf = (evento: number, tipo: string) =>
  `/api/v1/eventi/${evento}/verbali-collegati/${tipo}.pdf`
export const verbalePdf = (evento: number) => `/api/v1/eventi/${evento}/verbale.pdf`
export const verbaleZip = (evento: number) => `/api/v1/eventi/${evento}/verbale.zip`
export const allegatoVerbale = (id: number) => `/api/v1/allegati-verbale/${id}`

/** The roles of a patrol (DEC-321). */
export interface IncarichiDiSquadriglia {
  id: number
  nome: string
  animale?: AnimaleBreve | null
  incarichi: Incarico[]
  nomina: Scelta[]
  /** From a person's file: the last day they are treated as CSQ (DEC-419); only for the
   * capi, the person and their parents. */
  equiparato_fino_al?: string | null
}

/** An active patrol membership (DEC-65). */
export interface Membro {
  id: number
  persona: PersonaBreve
  data_inizio: string
  /** Treated as the patrol's CSQ by the reparto staff (DEC-419). */
  equiparato?: boolean
}

export interface Squadriglia {
  id: number
  /** Its reparto, and its name when two linked reparti share the page (DEC-405). */
  unita_id: number
  /** Created without an animal, waiting for its CSQ (DEC-409). */
  provvisoria?: boolean
  /** Last day the staff may correct the animal its CSQ chose. */
  correggibile_fino?: string | null
  unita_nome?: string
  nome: string
  animale?: AnimaleBreve | null
  sesso: 'M' | 'F'
  attiva: boolean
  membri: Membro[]
  incarichi: Incarico[]
  /** Roles the user may assign (and close) here: the backend policy decides. */
  nomina: Scelta[]
  /** The reparto staff may treat a member as the CSQ (DEC-419). */
  puo_equiparare?: boolean
}

export interface UnitaDettaglio {
  unita: Unita
  incarichi: Incarico[]
  squadriglie: Squadriglia[]
  puo_modificare: boolean
  /** Ragazzi of a reparto who are in no patrol today, with their reparto. */
  senza_squadriglia: (PersonaBreve & { reparto_id: number })[]
  /** The two linked reparti whose patrols are on this page (DEC-405); empty for one. */
  reparti?: { id: number; nome: string; composizione: string }[]
  /** Single-sex check: members without a sex, or of the other sex without an exception. */
  avvisi: string[]
  puo_gestire_squadriglie: boolean
  /** The ages for the waiting list (DEC-260). */
  puo_modificare_eta?: boolean
  /** Closed and empty, created by mistake: the capigruppo may delete it (DEC-273). */
  puo_eliminare?: boolean
  nomina: Scelta[]
  /** Shared cash with the linked unit (DEC-288): may unite, may split now. */
  puo_unire_casse?: boolean
  puo_dividere_casse?: boolean
  /** How many patrols are archived, on a page of their own (DEC-403). */
  squadriglie_archiviate?: number
  /** The open draft of the patrols whose PDF the user may download (DEC-411). */
  bozza_squadriglie_pdf?: number | null
  /** The flame of each reparto on the page (DEC-525). */
  fiamme?: { reparto_id: number; reparto: string; persona_id: number | null }[]
  puo_nominare_fiamma?: boolean
  simboli?: SimboliReparto
}

/** Flame, CSQ and VCSQ by the names on the reparto's pages, by person id (DEC-526). */
export type SimboliReparto = Record<string, string[]>

/** One reparto in the patrols' history for the ragazzi (DEC-407): no names of people. */
export interface StoriaReparto {
  id: number
  nome: string
  squadriglie: (SquadrigliaArchiviata & { attiva: boolean })[]
}

/** A draft of the future patrols of a reparto, or of two linked ones (DEC-410). */
export interface BozzaSquadriglie {
  id: number
  data_inizio: string
  stato: 'APERTA' | 'APPLICATA'
  visibile_ai_capi_squadriglia: boolean
  /** From its first day on. */
  si_applica: boolean
  annullabile: boolean
  applicata_il: string | null
  applicata_da: string
  reparti: { id: number; nome: string; composizione: string }[]
  squadriglie: {
    id: number
    nome: string
    /** Does not exist yet. */
    nuova: boolean
    unita_id: number
    unita_nome: string
    animale?: AnimaleBreve | null
    sesso: 'M' | 'F'
    capo_id: number | null
    vice_id: number | null
    membri: { id: number; nome: string; cognome: string }[]
    /** «Come capo squadriglia» (DEC-419): for who prepares the draft only. */
    equiparati?: number[]
  }[]
  senza_squadriglia: {
    id: number
    nome: string
    cognome: string
    reparto_id: number | null
    /** Goes to R/S: shown apart, nothing more (DEC-411). */
    passa_in_rs?: boolean
  }[]
  /** Changes in reality since the draft, for who prepares it. */
  differenze: string[]
  puo_gestire: boolean
}

/** An archived patrol, kept as a memory (DEC-403). */
export interface SquadrigliaArchiviata {
  id: number
  nome: string
  animale?: AnimaleBreve | null
  sesso: 'M' | 'F'
  dal: string
  al: string | null
}

/** Exception to single-sex patrols decided by the Co.Ca. Special-category data: capi
 * only, never cached on the device. */
export interface Deroga {
  id: number
  reparto: string
  sesso_squadriglia: 'M' | 'F'
  squadriglie_ammesse: string
  data_decisione: string
  motivazione: string
  registrata_da: string | null
  revocata_il: string | null
  valida: boolean
}

export interface DerogheSquadriglia {
  deroghe: Deroga[]
  puo_gestire: boolean
  /** Reparti the person belongs to (valore = unit id). */
  reparti: Scelta[]
}

export interface NuovaDeroga {
  reparto_id: number
  sesso_squadriglia: string
  data_decisione: string
  motivazione: string
}

export interface IncarichiGruppo {
  /** Additional group roles: capigruppo, group treasurers, technical administrators. */
  incarichi: Incarico[]
  nomina: Scelta[]
  /** Capi of the Co.Ca. serving outside the units; "a disposizione" until replaced. */
  supporto: Incarico[]
  nomina_supporto: Scelta[]
  /** For the capigruppo: capi with no service at all. */
  senza_servizio: PersonaBreve[]
  /** For the capigruppo: who serves more than one unit (DEC-384). Missing in an older copy. */
  capi_in_piu_unita?: { persona: PersonaBreve; unita: string[] }[]
  /** Staff of every active unit (DEC-316), appointed here by the capigruppo (DEC-384). */
  staff_unita: { unita_id: number; unita: string; incarichi: Incarico[]; nomina?: Scelta[] }[]
}

/** Where a role is held: the group (nothing), a unit or a patrol. */
export type DoveIncarico = { unita_id: number } | { squadriglia_id: number } | object

/** Which side wins when the app and BuonaStrada disagree. */
export type Lato = 'APP' | 'BUONASTRADA'

export interface EsitoImportazione {
  id: number
  stato: 'ANTEPRIMA' | 'APPLICATA' | 'ANNULLATA'
  /** When the BuonaStrada data were updated, as stated at upload. */
  dati_aggiornati_al: string | null
  riepilogo: {
    persone_create: string[]
    persone_aggiornate: string[]
    genitori_creati: string[]
    unita_create: string[]
    appartenenze_aperte: string[]
    appartenenze_chiuse: string[]
    /** Roles that end with the membership. Missing in older imports. */
    incarichi_chiusi?: string[]
    /** Past periods in the units, from an export with several years (DEC-271). Missing in older imports. */
    periodi_passati?: string[]
    /** Years in other groups of the members imported (DEC-287). Missing in older imports. */
    periodi_altri_gruppi?: string[]
    /** Members who have just left, imported as suspended (DEC-274). Missing in older imports. */
    sospesi?: string[]
    /** Members who joined from the app, now with their real code. Missing in older imports. */
    iscrizioni_recepite?: string[]
    /** Archived people who come back (DEC-217). Missing in older imports. */
    rientri?: string[]
    /** Corrections BuonaStrada now has: closed (DEC-31). Missing in older imports. */
    correzioni_recepite?: string[]
    eccezioni_chiuse?: string[]
    differenze: {
      persona: string
      campo: string
      valore_app: string
      valore_buonastrada: string
      motivo: string
      /** Missing in older imports, made before the choice existed. */
      chiave?: string
      data_app?: string | null
      proposta?: Lato
      scelta?: Lato
      /** GENITORE_MANCANTE: a parent the export no longer has, to keep or remove. */
      tipo?: string
    }[]
    avvisi: { gravita: string; messaggio: string; riga: number | null }[]
  }
}

// --- Phones within the patrol (DEC-13) ------------------------------------------------

export interface TelefonoMembro extends PersonaBreve {
  incarico: string | null
  telefono: string | null
  /** First name of the parent whose phone it is, when the child has none. */
  del_genitore: string | null
  /** The CSQ may give them the personal link to create their account (DEC-309). */
  link_attivazione?: boolean
}

export interface MiaSquadriglia {
  id: number
  nome: string
  animale?: AnimaleBreve | null
  reparto: string
  sono_capo: boolean
  /** Waiting for its CSQ to choose the animal (DEC-409). */
  provvisoria?: boolean
  /** The user is treated as its CSQ until that day (DEC-419). */
  equiparato_fino_al?: string | null
  membri: TelefonoMembro[]
  simboli?: SimboliReparto
  /** Parents' phones: for the capo squadriglia only. */
  genitori: { figlio_id: number; id: number; nome: string; cognome: string; telefono: string }[]
}

export interface ImpostazioneTelefono {
  in_squadriglia: boolean
  /** The child's own BuonaStrada mobile, "" if none: when present it is the one shown. */
  proprio: string
  /** Parent or guardian chosen for this child. */
  genitore_id: number | null
  /** Parent or guardian chosen for all the children without a phone. */
  famiglia_id: number | null
  nascosto: boolean
  /** `scelto_da_altri`: the other parent, whose number is in force; without the number. */
  genitori: (Scelta & { scelto_da_altri?: boolean })[]
}

// --- Joining from the app (registration codes) ----------------------------------------

export interface CodiceIscrizione {
  id: number
  codice: string
  /** Link to share; the QR code encodes it. */
  link: string
  tipo: 'UNITA' | 'PERSONALE'
  tipo_nome: string
  scadenza: string
  usi: number
  valido: boolean
  creato_il: string
}

export interface InfoCodice {
  codice: string
  unita: string
  per_capi: boolean
  /** From the waiting list (DEC-261): to fill in the form. */
  proposti?: {
    nome?: string
    cognome?: string
    data_nascita?: string
    sesso?: string
    luogo_nascita?: string
    codice_fiscale?: string
    telefono?: string
    contatto_nome?: string
    contatto_cognome?: string
    email?: string
    da_se?: boolean
  }
}

export interface DatiIscrizione {
  nome: string
  cognome: string
  data_nascita: string
  codice_fiscale: string
  email: string
  genitore_nome: string
  genitore_cognome: string
  genitore_codice_fiscale: string
  /** Asked at once since DEC-264. */
  sesso?: string
  luogo_nascita?: string
  responsabilita?: '' | 'GENITORI' | 'UNICO_GENITORE' | 'TUTORE'
  genitore_cellulare?: string
  altro_nome?: string
  altro_cognome?: string
  altro_codice_fiscale?: string
  altro_cellulare?: string
  altro_email?: string
}

export type StatoIscrizione =
  'IN_ATTESA' | 'APPROVATA' | 'SOSPESA' | 'COMPLETATA' | 'INSERITA' | 'RECEPITA' | 'RIFIUTATA'

/** Someone named in a request whom the app already has, for who decides (DEC-573). */
export interface PersonaTrovata {
  ruolo: 'SOCIO' | 'GENITORE' | 'ALTRO'
  persona_id: number
  nome: string
  cognome: string
  data_nascita: string | null
  capo: boolean
  unita: string[]
  genitori: string[]
  dati_diversi: boolean
  collegata: boolean
  collegabile: boolean
}

export interface RichiestaIscrizione {
  /** Only for who decides. */
  trovate?: PersonaTrovata[]
  /** The member was already in the app: the capi complete the data, not the family. */
  dati_dai_capi?: boolean
  /** The Co.Ca. meeting that decided it (DEC-480). */
  delibera?: string | null
  id: number
  unita: string
  unita_id: number
  stato: StatoIscrizione
  stato_nome: string
  nome: string
  cognome: string
  data_nascita: string
  codice_fiscale: string
  email: string
  per_minore: boolean
  genitore: string | null
  richiesta_da: string | null
  creata_il: string
  scadenza_completamento: string | null
  motivo_rifiuto: string
  persona_id: number | null
  /** What the family still has to complete, in words. */
  mancanti: string[]
  /** For who decides: days left, negative past the term (DEC-359). */
  giorni_per_decidere?: number | null
  /** The unit's ragazzi against its maximum, "" without one (DEC-358). */
  posti?: string
  al_completo?: boolean
}

export interface Completamento {
  sesso: string
  luogo_nascita: string
  indirizzo: string
  civico: string
  comune: string
  provincia: string
  cap: string
  /** The member's own: required for adults and minors in Clan/Fuoco or Noviziato. */
  cellulare: string
  email: string
  contatti_obbligatori?: boolean
  /** For a minor, the parent's mobile; null for an adult member. */
  cellulare_genitore: string | null
  /** For a minor: one parent with exclusive custody, or both (null: not said yet). */
  genitore_unico: boolean | null
  altro_genitore: AltroGenitore | null
}

export interface AltroGenitore {
  nome: string
  cognome: string
  codice_fiscale: string
  cellulare: string
  email: string
}

export const qrCodice = (id: number) => `/api/v1/codici-iscrizione/${id}/qr.svg`

export interface ModuloVuoto {
  id: number
  titolo: string
  attivo: boolean
}

export interface ModuliFirmati {
  allegati: { id: number; nome_file: string; tipo_contenuto: string; caricato_il: string }[]
  verificati_il: string | null
  /** Who approves checks the forms and reports the consents. */
  puo_verificare: boolean
}

export interface Consensi {
  consenso_iscrizione: boolean
  consenso_foto: boolean
  consenso_commerciale: boolean
  consenso_riviste: boolean
}

export interface DaInserire {
  id: number
  colonne: string[]
  valori: string[]
  stato: 'COMPLETATA' | 'INSERITA'
}

export const esportazioneBuonaStrada = (formato: 'xlsx' | 'pdf') =>
  `/api/v1/iscrizioni-buonastrada.${formato}`

export const fileModulo = (id: number) => `/api/v1/modulistica/${id}/file`

/** AGESCI's privacy forms (DEC-447): the app's own, or one the group uploaded instead. */
export interface ModuloPrivacy {
  tipo: 'MAGGIORENNI' | 'MINORI'
  nome: string
  del_gruppo: boolean
  caricato_il: string | null
}
export const moduloPrivacyVuoto = (tipo: string) => `/api/v1/privacy/moduli/${tipo}/vuoto`
export const filePrivacyFirmata = (id: number) => `/api/v1/privacy/firmate/${id}/file`

/** A member without the privacy in order, in the list for the capi (DEC-447). */
export interface SenzaPrivacy {
  persona_id: number
  nome: string
  cognome: string
  unita: string
  stato: 'DA_VERIFICARE' | 'MANCANTE' | 'DIGITALE_DA_COMPLETARE'
  testo: string
  /** Past the year's deadline (DEC-455). */
  scaduta?: boolean
}

/** The year's privacy deadline (DEC-455). */
export interface ScadenzaPrivacy {
  /** The associative year, e.g. 2025/26. */
  anno: string
  data: string | null
  puo_fissare: boolean
}

export interface PrivacyFirmata {
  id: number
  tipo: 'MAGGIORENNI' | 'MINORI'
  tipo_nome: string
  stato: 'DA_VERIFICARE' | 'VALIDA' | 'RIFIUTATA'
  stato_nome: string
  caricata_il: string
  verificata_il: string | null
  verificata_da: string | null
  motivo_rifiuto: string
  consenso_foto: boolean | null
  consenso_commerciale: boolean | null
}

/** A member's privacy (DEC-447): its state, the form to fill in, the signed ones. */
export interface PrivacyPersona {
  stato: StatoPrivacy['stato']
  a_posto: boolean
  testo: string
  tipo: 'MAGGIORENNI' | 'MINORI'
  tipo_nome: string
  /** The app's own form, filled in; false = the group's, blank. */
  compilato: boolean
  firmate: PrivacyFirmata[]
  puo_verificare: boolean
  /** False for a capo, who does it online only (DEC-458). */
  cartacea?: boolean
}
/** A member's form, already filled in with what the app knows. */
export const moduloPrivacyDaCompilare = (persona: number) =>
  `/api/v1/persone/${persona}/privacy/modulo`
export const fileModuloFirmato = (id: number) => `/api/v1/moduli-firmati/${id}/file`

/** Documents of the medical form (DEC-290): on the server only until a capo saves them. */
export interface AllegatoSanitario {
  id: number
  tipo: string
  tipo_nome: string
  nome_file: string
  caricato_il: string
  verificato_il: string | null
  verificato_da: string | null
  salvato_su: string
}

export interface AllegatiSanitari {
  allegati: AllegatoSanitario[]
  tipi: { valore: string; nome: string }[]
  puo_caricare: boolean
  puo_verificare: boolean
  drive: boolean
  /** The signed form is confirmed on the medical form in the app (DEC-517). */
  scheda_compilata?: boolean
}

export const fileAllegatoSanitario = (id: number) => `/api/v1/allegati-sanitari/${id}/file`

function conFile(campi: Record<string, string>, file: File): FormData {
  const dati = new FormData()
  for (const [nome, valore] of Object.entries(campi)) dati.append(nome, valore)
  dati.append('file', file)
  return dati
}

// --- What the parents of an adult see (DEC-26) ----------------------------------------

export interface SceltaVisibilita {
  contatti: boolean
  sanitarie: boolean
  scheda: boolean
  quote: boolean
  /** At the meetings of the parents the adult member comes in their place. */
  al_posto_dei_genitori: boolean
}

export interface VisibilitaGenitori extends SceltaVisibilita {
  decisa_il: string | null
  /** Not chosen yet: from this day the parents see the fees only; null when already so. */
  fino_al: string | null
  /** Names of the parents concerned. */
  genitori: string[]
}

// --- Requests from data subjects (DEC-102) --------------------------------------------

export const TIPI_RICHIESTA: Scelta[] = [
  { valore: 'ACCESSO', etichetta: 'Accesso ai dati' },
  { valore: 'ESPORTAZIONE', etichetta: 'Copia dei dati (portabilità)' },
  { valore: 'RETTIFICA', etichetta: 'Rettifica' },
  { valore: 'CANCELLAZIONE', etichetta: 'Cancellazione' },
  { valore: 'ALTRO', etichetta: 'Altro (limitazione, opposizione…)' },
]

export interface RichiestaDiritti {
  id: number
  persona: PersonaBreve
  tipo: string
  tipo_nome: string
  richiedente: string
  ricevuta_il: string
  /** Answer due by (one month). */
  scadenza: string
  note: string
  inoltrata_nazionale_il: string | null
  evasa_il: string | null
  registrata_da: string | null
}

export interface NuovaRichiesta {
  persona_id: number
  tipo: string
  richiedente: string
  ricevuta_il: string
  note: string
}

export interface AnteprimaCancellazione {
  anonimizza: boolean
  /** Why the registry data stay, when they do. */
  motivo_anagrafica: string | null
  voci: string[]
  /** The medical documents on the group's Drive, to delete there by hand. */
  file_sul_drive: string[]
  /** Meetings whose minutes name the person in their text: to be checked by hand. */
  verbali_col_nome: string[]
}

/** An item of the full file that who asks for it may not read in the app. */
export interface VoceRiservata {
  cosa: string
  di: string
  il: string
  chi_legge: string
}

/** Everything the app holds about a person: sections of values, lists or nothing. */
export type Fascicolo = { persona: PersonaBreve; generato_il: string } & Record<string, unknown>

// --- Corrections to BuonaStrada data (DEC-31) ------------------------------------------

export type StatoCorrezione = 'IN_ATTESA' | 'INOLTRATA' | 'RECEPITA' | 'SUPERATA' | 'SCARTATA'

export interface Correzione {
  id: number
  campo: string
  etichetta: string
  /** Values as text: dates YYYY-MM-DD, yes/no "True"/"False", "" when empty. */
  valore_precedente: string
  valore_corretto: string
  stato: StatoCorrezione
  stato_nome: string
  creata_il: string
  richiesta_da: string | null
  inoltrata_il: string | null
  chiusa_il: string | null
  motivo_scarto: string
  /** A consent taken from a signed form: its date. */
  modulo_firmato_il?: string | null
}

export interface CorrezioneElenco extends Correzione {
  persona: { id: number; nome: string; cognome: string; codice_socio: string | null }
}

export interface CampoCorreggibile {
  campo: string
  etichetta: string
  tipo: 'testo' | 'data' | 'numero' | 'si_no' | 'scelta'
  valore: string
  scelte: Scelta[]
  /** The open correction, if any: the value is "in attesa di BuonaStrada". */
  correzione: Correzione | null
  /** A consent the user writes only from the signed form, giving its date. */
  serve_modulo?: boolean
  /** The signed form today's value comes from. */
  dal_modulo?: { firmato_il: string; scritto_da: string | null } | null
}

/** A correction value for people: "Sì"/"No", dd/mm/yyyy, the choice label, "—". */
export function valoreLeggibile(testo: string, scelte: Scelta[] = []): string {
  if (testo === '') return '—'
  if (testo === 'True') return 'Sì'
  if (testo === 'False') return 'No'
  const data = /^(\d{4})-(\d{2})-(\d{2})$/.exec(testo)
  if (data) return `${data[3]}/${data[2]}/${data[1]}`
  return scelte.find((s) => s.valore === testo)?.etichetta ?? testo
}

export interface SchedaCorrezioni {
  campi: CampoCorreggibile[]
  chiuse: Correzione[]
}

// --- Health essentials (DEC-48 core, DEC-55) -------------------------------------------

/** The five kinds of the group's form (DEC-289). */
export type TipoAllergia = 'FARMACI' | 'ALIMENTARE' | 'INTOLLERANZA' | 'INSETTI' | 'AMBIENTALE'

/** Each kind, its label and its yes/no field (DEC-289), in the order of the form. */
export const TIPI_ALLERGIA = [
  {
    tipo: 'FARMACI',
    nome: 'Allergie a farmaci',
    esempio: 'es. antibiotici',
    campo: 'allergie_farmaci',
  },
  { tipo: 'ALIMENTARE', nome: 'Allergie alimentari', esempio: '', campo: 'allergie_alimentari' },
  {
    tipo: 'INTOLLERANZA',
    nome: 'Intolleranze alimentari',
    esempio: 'es. celiachia, lattosio',
    campo: 'intolleranze_alimentari',
  },
  {
    tipo: 'INSETTI',
    nome: "Allergie a punture d'insetto",
    esempio: 'api, vespe',
    campo: 'allergie_insetti',
  },
  {
    tipo: 'AMBIENTALE',
    nome: 'Allergie ambientali',
    esempio: 'polline, polvere',
    campo: 'allergie_ambientali',
  },
] as const

/** The four questions of the medical history (DEC-289). */
export const ANAMNESI = [
  {
    campo: 'patologie',
    domanda: 'Soffre o ha sofferto di patologie rilevanti?',
    esempio: 'es. asma, epilessia, diabete, problemi cardiaci, convulsioni febbrili',
  },
  {
    campo: 'interventi',
    domanda: 'Ha subito interventi chirurgici o traumi recenti?',
    esempio: '',
  },
  {
    campo: 'disturbi_sonno',
    domanda: 'Soffre di disturbi del sonno?',
    esempio: 'es. sonnambulismo, incubi frequenti, enuresi notturna',
  },
  {
    campo: 'occhiali',
    domanda: 'Porta occhiali da vista, lenti a contatto o apparecchi ortodontici mobili?',
    esempio: '',
  },
] as const
export type Gravita = 'LIEVE' | 'MODERATA' | 'GRAVE'

export interface Allergia {
  tipo: TipoAllergia
  sostanza: string
  gravita: Gravita
  reazione: string
  cosa_fare: string
}

export interface Farmaco {
  nome: string
  posologia: string
  orari: string
  autonomo: boolean
  note: string
}

export interface SanitarieIn {
  nessuna_allergia: boolean
  nessun_farmaco: boolean
  /** Non-medical dietary needs (vegetarian…): the need, never the reason. */
  esigenze_alimentari: string
  allergie: Allergia[]
  farmaci: Farmaco[]
  // The rest of the AGESCI form and the optional fields (DEC-48, DEC-49). Absent from
  // the camp download (DEC-55) and from copies saved before they existed.
  tessera_sanitaria?: string
  reperibilita_nome?: string
  reperibilita_telefono?: string
  antitetanica?: boolean | null
  note_sanitarie?: string
  gruppo_sanguigno?: string
  medico_curante?: string
  altre_vaccinazioni?: string
  // The group's form (DEC-289); null = not answered yet.
  medico_telefono?: string
  patologie?: boolean | null
  patologie_dettaglio?: string
  interventi?: boolean | null
  interventi_dettaglio?: string
  disturbi_sonno?: boolean | null
  disturbi_sonno_dettaglio?: string
  occhiali?: boolean | null
  occhiali_dettaglio?: string
  allergie_farmaci?: boolean | null
  allergie_alimentari?: boolean | null
  intolleranze_alimentari?: boolean | null
  allergie_insetti?: boolean | null
  allergie_ambientali?: boolean | null
  /** Also offline at camp (DEC-291). */
  farmaco_salvavita?: boolean | null
  farmaci_da_banco?: boolean | null
  antitetanica_data?: string | null
}

/** A parent on the form with the phones (DEC-289): the landline is on the parent. */
export interface GenitoreScheda {
  id: number
  nome: string
  cellulare: string
  telefono_fisso: string
  puo_modificare: boolean
  /** False: the other parent, whose numbers are not sent. Missing in older copies. */
  vede_recapiti?: boolean
}

export interface Sanitarie extends SanitarieIn {
  compilate: boolean
  inserite_da: string | null
  aggiornate_il: string | null
  puo_modificare: boolean
  // Paper (DEC-52, DEC-54).
  firmata_il?: string | null
  da_rifirmare?: boolean
  prescrizione_consegnata_il?: string | null
  puo_registrare_firma?: boolean
  genitori?: GenitoreScheda[]
}

export type TipoNota = 'STAFF' | 'CSQ'

/** A note on a ragazzo (DEC-39, DEC-40). */
export interface Nota {
  id: number
  tipo: TipoNota
  tipo_nome: string
  testo: string
  autore: string
  creata_il: string
  aggiornata_il: string
  visibile_ragazzo: boolean
  visibile_genitori: boolean
  visibile_csq: boolean
  condivisa_fuori_coca: boolean
  puo_modificare: boolean
  puo_cambiare_visibilita: boolean
}

export interface NoteSchede {
  note: Nota[]
  /** The type a new note by this user would have; null: they write none here. */
  scrive: TipoNota | null
  csq_possibile: boolean
  /** Rules on the relationship with the minor: null for who may not read them (DEC-43). */
  regole: string | null
  regole_aggiornate_il: string | null
  puo_scrivere_regole: boolean
}

export interface NotaIn {
  testo: string
  visibile_ragazzo: boolean
  visibile_genitori: boolean
  visibile_csq: boolean
}

export const percorsoNote = (persona: number) => `/api/v1/persone/${persona}/note`
export const percorsoNota = (nota: number) => `/api/v1/note/${nota}`

/** One device's outcome of a test notification (DEC-377). */
export interface EsitoProvaPush {
  servizio: string
  accettata: boolean
  /** What the push service answered; null: it could not be reached. */
  codice: number | null
}

export interface Intestazione {
  /** The official name for the prints, not the one in the title (DEC-245). */
  denominazione: string
  denominazione_sociale: string
  codice_fiscale: string
  partita_iva: string
  sede_indirizzo: string
  sede_cap: string
  sede_comune: string
  sede_provincia: string
  telefono: string
  cellulare: string
  email: string
  pec: string
  sito: string
  runts_repertorio: string
  runts_data: string | null
  logo?: boolean
  puo_modificare?: boolean
}

export interface Contatto {
  nome: string
  relazione: string
  cellulare: string
}

export interface SchedaCampo {
  id: number
  nome: string
  cognome: string
  data_nascita: string | null
  contatti: Contatto[]
  sanitarie: Sanitarie
  /** A capo's, which this user may not read (DEC-593): not «still to fill in». */
  sanitarie_riservate?: boolean
  /** For the Co.Ca. only, in evidence at camp (DEC-43, DEC-95). */
  regole_rapporto?: string
  /** A small copy of the profile photo, as a data URL (DEC-201). */
  foto?: string | null
}

export interface Campo {
  unita: string
  scaricato_il: string
  persone: SchedaCampo[]
}

/** The envelope for the hospital (DEC-595): the complete forms of an outing's participants. */
export interface SchedaBusta {
  id: number
  nome: string
  cognome: string
  data_nascita: string | null
  luogo_nascita: string
  codice_fiscale: string
  cellulare: string
  capo: boolean
  sanitarie: Sanitarie
  /** The contact given for this event only (DEC-53). */
  reperibilita_evento: { nome: string; telefono: string } | null
}

export interface ScansioneBusta {
  persona_id: number
  tipo: string
  tipo_nome: string
  /** Null: there is none to download, `motivo` says why. */
  id: number | null
  tipo_contenuto: string
  /** Why it is missing; empty when it is on the device. */
  motivo: string
}

export interface BustaOspedale {
  evento_id: number
  titolo: string
  scaricata_il: string
  /** From this moment the device deletes it. */
  scade_il: string
  persone: SchedaBusta[]
  scansioni: ScansioneBusta[]
  /** The capi expected whose form is not here, and why; missing in older copies (DEC-593). */
  capi_senza_scheda?: { nome: string; cognome: string; motivo: string }[]
}

export interface FotoStorica {
  id: number
  creata_il: string
}

export interface AccessoSensibile {
  quando: string
  chi: string | null
  azione: string
  categoria: string
  dispositivo: string | null
}

// --- Devices (DEC-23, DEC-97) ---------------------------------------------------------

export interface Dispositivo {
  id: string
  nome: string
  utente: string
  ultimo_contatto: string
  revocato_il: string | null
  corrente: boolean
  offline_fino_al: string
  /** Keeps nothing: no PIN, it works with the network only. */
  solo_online: boolean
}

// --- Fees and payments (amounts are decimal strings, e.g. "12.50") --------------------------

export type CategoriaQuota = 'CENSIMENTO' | 'GRUPPO' | 'MENSILE'
export type Destinatari = 'TUTTI' | 'RAGAZZI' | 'CAPI' | 'UNITA'
export type MetodoPagamento = 'CONTANTI' | 'BONIFICO' | 'PAYPAL' | 'CARTA' | 'ALTRO'

export interface TipoQuotaIn {
  nome: string
  categoria: CategoriaQuota
  anno: number
  importo: string
  sconto_famiglia: string
  destinatari: Destinatari
  unita: number[]
  scadenza: string | null
  mesi: number[]
  giorno_scadenza: number | null
}

export interface TipoQuota extends TipoQuotaIn {
  id: number
  categoria_nome: string
  destinatari_nome: string
  anno_etichetta: string
  emesse: number
}

export interface Quota {
  id: number
  persona_id: number
  persona: string
  descrizione: string
  categoria: CategoriaQuota
  periodo: string
  scadenza: string
  /** Hidden, with `sconto` and `dovuto`, from an R/S treasurer (DEC-586). */
  importo: string | null
  sconto: string | null
  /** Seen by the Co.Ca. and by the family on its own fees; the note only by the Co.Ca. */
  agevolazione: { importo: string; decisa_il: string; nota: string } | null
  dovuto: string | null
  pagato: string
  residuo: string
  annullata: boolean
  motivo_annullamento: string
  /** Still unpaid from an earlier year, carried over (DEC-216). */
  arretrata: boolean
  /** A payment the family reported waits for the check (DEC-255). */
  in_verifica?: boolean
}

/** What the group owes a family and keeps for its next fees (DEC-553). */
export interface Credito {
  id: number
  persona_id: number
  persona: string
  importo: string
  residuo: string
  data: string
  motivo: string
  quota: string
  ricevuta: string
  /** Empty for who does not keep the group's fees. */
  cassa: string
  /** Left the group, and nobody of the family is in it. */
  da_rimborsare: boolean
  puo_rimborsare: boolean
}

/** An event the member paid for, to close if they no longer take part (DEC-553). */
export interface RinunciaPossibile {
  evento_id: number
  evento: string
  pagato: string
  /** Of it, what was paid on PayPal inside the app. */
  su_paypal: string
  partecipa: boolean
  buonacaccia: boolean
  /** The group already paid it to BuonaCaccia. */
  anticipata: boolean
  /** The unit's staff may only leave a credit. */
  puo_rimborsare: boolean
}

export interface RinunciaIn {
  persona_id: number
  evento_id: number
  rimborso: string
  credito: string
  motivo: string
  data?: string | null
  cassa_id?: number | null
  su_paypal?: boolean
}

export interface RimborsoCreditoIn {
  importo: string
  data: string
  motivo: string
  cassa_id?: number | null
}

export interface QuotePersona {
  /** Missing in a device copy saved before DEC-553. */
  crediti?: Credito[]
  rinunce?: RinunciaPossibile[]
  quote: Quota[]
  /** Open fees of the rest of the family, to record one payment over several. */
  famiglia: Quota[]
  puo_registrare: boolean
  puo_gestire: boolean
  puo_agevolare: boolean
  /** Proposed in «Chi ha pagato» (DEC-459): parents and guardians, an adult member. */
  pagatori?: string[]
}

export interface PagamentoIn {
  data: string
  metodo: MetodoPagamento
  versato_da: string
  note: string
  righe: { quota_id: number; importo: string }[]
  /** Default: the unit's cash box for cash, else the bank account. */
  cassa_id?: number | null
  /** PayPal (DEC-459): the extra the family paid, and what PayPal credited. */
  quota_paypal?: string | null
  accreditato?: string | null
}

/** A PayPal payment estimated (DEC-459): to confirm against PayPal's email. */
export interface StimaPaypal {
  quota_paypal: string
  totale: string
  commissione: string
  accreditato: string
}

export interface Pagamento {
  id: number
  numero: string
  data: string
  importo: string
  metodo: MetodoPagamento
  metodo_nome: string
  versato_da: string
  note: string
  righe: {
    quota_id: number
    persona: string
    descrizione: string
    importo: string
    /** Given back to the family so far (DEC-472). */
    restituito?: string
    /** Asked to PayPal, not confirmed yet (DEC-533). */
    in_restituzione?: string
  }[]
  registrato_da: string | null
  ricevuta_inviata_il: string | null
  annullato: boolean
  motivo_annullamento: string
  /** The capigruppo and group treasurer; who recorded it, until a cash check. */
  puo_annullare: boolean
  /** Give money of a fee back to the family: capigruppo and group treasurer (DEC-472). */
  puo_restituire?: boolean
  /** Paid with PayPal inside the app: it may be given back there (DEC-533). */
  dall_app?: boolean
  /** What the family paid on top for PayPal, in the receipt's total (DEC-540). */
  costi_paypal?: string
  /** It pays fees of others too, which the reader may not see: only their lines are here. */
  altre_quote?: boolean
}

export interface RestituzioneIn {
  quota_id: number
  importo: string
  data: string
  motivo: string
  cassa_id?: number | null
  /** Back to who paid, on PayPal, today (DEC-533). */
  su_paypal?: boolean
}

export type StatoOrdinePaypal =
  | 'CREATO'
  | 'IN_CORSO'
  | 'SOSPESO'
  | 'COMPLETATO'
  | 'RIFIUTATO'
  | 'ANNULLATO'
  | 'DA_SISTEMARE'
  | 'SISTEMATO'

/** A payment of the family through PayPal, inside the app (DEC-533). */
export interface OrdinePaypal {
  riferimento: string
  stato: StatoOrdinePaypal
  stato_nome: string
  importo: string
  quota_paypal: string
  totale: string
  /** PayPal's page, while it can still be paid. */
  pagina: string
  problema: string
  /** The receipt's number, once paid. */
  ricevuta: string
  /** PayPal's sandbox: invented money. */
  prova: boolean
}

/** The group's PayPal account (DEC-533): never the secret. */
export interface CollegamentoPaypal {
  collegato: boolean
  ambiente: 'REALE' | 'PROVA' | ''
  client_id: string
  collegato_il: string | null
  avvisi_attivi: boolean
  prova_consentita: boolean
  conto_paypal_creato: boolean
}

export interface PaypalDaControllare {
  riferimento: string
  stato: StatoOrdinePaypal
  stato_nome: string
  del_giorno: string
  persone: string[]
  totale: string
  problema: string
  codice: string
  si_rimborsa: boolean
}

/** The national fees of a year and what was sent to each level (DEC-475). */
export interface Censimenti {
  anno_etichetta: string
  incassato: string
  versati: { nazionale: string; zona: string; regione: string }
  proposta: string
}

/** How to pay, only the ways the group enabled (DEC-253). */
export interface ModiPagamento {
  contanti: boolean
  /** Credit or debit cards to the capi. */
  carte?: boolean
  bonifico: { iban: string; intestatario: string; banca?: string; bic?: string } | null
  paypal: {
    /** Paid inside the app (DEC-533): no link, PayPal's fee on top of the fees chosen. */
    dentro_l_app?: boolean
    /** Inside the app: PayPal's exact fee on top; otherwise the group's rule (DEC-539). */
    esatta?: boolean
    percentuale?: string | null
    fissa?: string | null
    tipo?: string
    valore?: string | null
    fasce?: FasciaPaypal[]
    /** With the amount already in it, for everything due. */
    link: string
    regola: string
    maggiorazione: string
    totale: string
    per_quota?: { quota_id: number; maggiorazione: string; totale: string; link: string }[]
  } | null
}

export interface MieQuote {
  /** Missing in a device copy saved before DEC-553. */
  crediti?: Credito[]
  quote: Quota[]
  pagamenti: Pagamento[]
  /** Missing in a device copy saved before DEC-253. */
  modi_pagamento?: ModiPagamento
  /** Payments the family reported, waiting for the check (DEC-255). */
  segnalazioni?: Segnalazione[]
}

/** A payment the family made outside the app and reported (DEC-255). */
export interface Segnalazione {
  id: number
  metodo: 'PAYPAL' | 'BONIFICO'
  metodo_nome: string
  quote: Quota[]
  importo: string
  maggiorazione: string
  data: string
  segnalata_da: string
  ricevuta: boolean
  creata_il: string
  puo_modificare: boolean
  puo_verificare: boolean
  /** For who checks it (DEC-464): still to pay, and the receipts recorded meanwhile. */
  da_pagare?: string | null
  ricevute_registrate?: RicevutaRegistrata[]
}

/** A receipt a capo recorded by hand on the fees of a report (DEC-464). */
export interface RicevutaRegistrata {
  id: number
  numero: string
  data: string
  metodo: MetodoPagamento
  metodo_nome: string
  importo: string
}

export const ricevutaSegnalazione = (id: number) => `/api/v1/segnalazioni/${id}/ricevuta`

export interface FasciaPaypal {
  fino_a: string | null
  quota: string
}

/** The payment section of the settings (DEC-253). */
export interface ImpostazioniPagamenti {
  contanti_attivo: boolean
  carte_attivo: boolean
  bonifico_attivo: boolean
  iban: string
  intestatario_conto: string
  banca: string
  bic: string
  paypal_attivo: boolean
  link_pagamento: string
  paypal_maggiorazione: 'NESSUNA' | 'FISSA' | 'PERCENTUALE' | 'FASCE'
  paypal_valore: string | null
  paypal_fasce: FasciaPaypal[]
  /** PayPal's own fee (DEC-459), to estimate it on a payment recorded by hand. */
  paypal_commissione_percentuale?: string
  paypal_commissione_fissa?: string
  /** Inside the app: PayPal's exact fee on top, or the rule above (DEC-539). */
  paypal_commissione_esatta?: boolean
  /** The group's account is linked: the link is not used (DEC-533). */
  paypal_collegato?: boolean
  /** Set when enabling PayPal created the PayPal account of the cash book. */
  conto_paypal_creato?: boolean
}

export interface RigaSituazione {
  persona_id: number
  persona: string
  /** Hidden from an R/S treasurer (DEC-586). */
  dovuto: string | null
  pagato: string
  residuo: string
  scadute: number
}

export interface Coniugi {
  id: number
  persona: string
  coniuge: string
}

// --- Cash book --------------------------------------------------------------------------------

export type TipoCassa = 'BANCA' | 'CONTANTI' | 'PAYPAL'
export type TipoMovimento = 'ENTRATA' | 'USCITA' | 'GIROCONTO' | 'RETTIFICA'

export interface VoceModelloD {
  id: string
  lato: 'E' | 'U'
  riga: string
  titolo_riga: string
  nome: string
}

/** The bank statement (DEC-93, DEC-221…DEC-224). */
export interface CarteUnita {
  carte: { id: number; unita_id: number; unita: string; ultime_cifre: string }[]
  puo_configurare: boolean
}

export interface EsitoEstratto {
  /** Recognised from the file: the bank's, PayPal's, Nexi's POS payments (DEC-494, DEC-495),
   * or another bank's with the account's own format (DEC-503). */
  formato: 'banca' | 'paypal' | 'pos' | 'configurato'
  /** A file without balances loaded without them: nothing to compare (DEC-503). */
  senza_controllo_saldi: boolean
  righe_nuove: number
  righe_gia_presenti: number
  saldo_iniziale: string | null
  saldo_finale: string | null
  data_finale: string | null
  /** POS payouts of the bank that found their payments. */
  abbinate: number
}

/** How to read another bank's file (DEC-503): columns by the text of their header. */
export interface FormatoEstratto {
  riga_intestazione: number
  colonna_data: string
  colonna_descrizione: string
  colonna_dettaglio: string
  colonna_importo: string
  colonna_accrediti: string
  colonna_addebiti: string
  colonna_data_valuta: string
  colonna_saldo: string
  formato_data: string
  separatore_decimali: ',' | '.'
}
export interface FormatoConto {
  formato: FormatoEstratto | null
  formati_data: { valore: string; nome: string }[]
  /** The optional AI is on and set. */
  ia: boolean
}
export interface AnteprimaFormato {
  /** The first lines of the file, to choose the header's. */
  inizio: string[][]
  intestazioni: string[]
  movimenti: {
    data: string
    descrizione: string
    dettaglio: string
    importo: string
    saldo: string | null
  }[]
  letti: number
  errore: string
  proposta: FormatoEstratto | null
}
/** The service of the optional AI (DEC-503); the key is never sent back. */
export interface ServizioIA {
  servizio: '' | 'anthropic' | 'openai'
  indirizzo: string
  modello: string
  chiave_salvata: boolean
  modello_predefinito: string
  segreti_disponibili: boolean
}

export interface RigaBanca {
  id: number
  data: string
  operazione: string
  dettaglio: string
  importo: string
  /** The fee kept on the way (negative or zero) and the money moved before it. */
  commissione: string
  lordo: string
  /** Nexi's payments a POS payout is made of (DEC-495), and those the treasurer may add. */
  transazioni_pos: TransazionePOS[]
  pos_liberi: TransazionePOS[]
  /** The treasurer changed the match: the app no longer redoes it. */
  pos_a_mano: boolean
  /** Money in: the box it comes from, proposed for money between bank and PayPal. */
  cassa_origine_id: number | null
  ordinante: string
  /** Movements recorded by hand that may be this line. */
  registrati: { movimenti: number[]; descrizione: string; data: string }[]
  /** Families with open fees, best first (money in only). */
  famiglie: {
    quote: {
      id: number
      persona: string
      descrizione: string
      residuo: string
      proposto: string
    }[]
  }[]
  /** Money out: what the app proposes. */
  uscita: {
    tipo: 'USCITA' | 'GIROCONTO'
    unita_id: number | null
    voce_id: string
    cassa_destinazione_id: number | null
  } | null
  /** What was chosen last time for a line with the same text (DEC-513). */
  imparata?: {
    azione: 'movimento' | 'giroconto'
    voce_id: string
    unita_id: number | null
    /** Where a transfer goes, or, for money in, where it comes from. */
    altra_cassa_id: number | null
    descrizione: string
  } | null
}

export interface TransazionePOS {
  id: number
  data: string
  importo: string
  commissione: string
  circuito: string
}

export interface RigheBanca {
  righe: RigaBanca[]
  confermate: number
  saldo: { al: string; banca: string; prima_nota: string; differenza: string } | null
  /** The optional AI may propose the categories of the lines without one (DEC-513). */
  ia?: boolean
}

export interface ConfermaRiga {
  azione: 'collega' | 'quote' | 'movimento' | 'giroconto'
  movimenti?: number[]
  quote?: { quota_id: number; importo: string }[]
  versato_da?: string
  descrizione?: string
  voce_id?: string
  unita_id?: number | null
  cassa_destinazione_id?: number | null
  // Money in from another box: cash, PayPal, the bank (DEC-465, DEC-494).
  cassa_origine_id?: number | null
}

/** The associative year of a day, by its end year (2025/26 = 2026), as the server does. */
export function annoDelGiorno(giorno: string): number {
  const [anno, mese] = giorno.split('-').map(Number)
  return mese! >= 10 ? anno! + 1 : anno!
}

export interface CassaIn {
  nome: string
  tipo: TipoCassa
  unita_id: number | null
  saldo_iniziale: string
  data_saldo_iniziale: string
  attiva: boolean
  /** Required to correct the initial balance after the first movements (DEC-491). */
  motivo_saldo?: string
}

export interface Cassa extends Omit<CassaIn, 'saldo_iniziale'> {
  id: number
  /** Hidden, with `saldo`, from an R/S treasurer on the group's accounts (DEC-586). */
  saldo_iniziale: string | null
  saldo: string | null
  puo_registrare: boolean
  senza_giustificativo: number
  /** Of the balance, what is still the families': their credits (DEC-553). */
  crediti?: string | null
  /** With movements the initial balance is corrected only with a reason (DEC-491). */
  ha_movimenti?: boolean
  /** The day of the last cash check, when what was counted no longer matches the balance. */
  verifica_superata?: string | null
}

export interface MovimentoIn {
  cassa_id: number
  tipo: TipoMovimento
  data: string
  importo: string
  descrizione: string
  voce_id: string
  unita_id: number | null
  cassa_destinazione_id: number | null
  evento_id: number | null
  /** Base64 data URL: the record can wait, encrypted, in the offline queue. */
  giustificativo: string
}

export interface Movimento {
  id: number
  cassa_id: number
  cassa: string
  tipo: TipoMovimento
  tipo_nome: string
  data: string
  importo: string
  effetto: string
  descrizione: string
  voce_riga: string
  voce_nome: string
  unita_id: number | null
  cassa_destinazione: string | null
  ha_giustificativo: boolean
  senza_giustificativo: boolean
  storno_di: number | null
  stornato: boolean
  motivo_storno: string
  da_quote: boolean
  // The fee payment it comes from: receipt number, how it was paid, detail to who sees
  // those fees (DEC-462).
  pagamento_id: number | null
  ricevuta: string | null
  metodo_nome: string | null
  puo_vedere_pagamento: boolean
  motivo_spostamento: string
  spostabile: boolean
  /** A reversed movement made by mistake, deleted with its reversal (DEC-492). */
  cancellabile?: boolean
  /** Date, description, category, unit and event change, with a reason (DEC-493). */
  modificabile?: boolean
  voce_id?: string
  evento_id: number | null
  evento: string | null
  registrato_da: string | null
  creato_il: string
}

export interface SpostaMovimenti {
  movimenti: number[]
  cassa_id: number
  motivo: string
  // In the bank or PayPal account: each its proposed unit, or `unita_id` (null = group).
  unita_proposta: boolean
  unita_id: number | null
  metodo: MetodoPagamento | null
}

export interface Verifica {
  id: number
  data: string
  saldo_contato: string
  saldo_app: string
  differenza: string
  motivo: string
  registrata_da: string | null
}

export interface SpesaAnticipata {
  id: number
  capo_id: number
  capo: string
  data: string
  importo: string
  descrizione: string
  unita_id: number | null
  /** The event it was for: its refund enters the event's accounts (DEC-471). */
  evento_id?: number | null
  evento?: string | null
  ha_giustificativo: boolean
  stato: 'da_rimborsare' | 'rimborsata' | 'respinta'
  rimborsata_il: string | null
  motivo_rifiuto: string
  puo_rimborsare: boolean
  /** The refund took its unit below zero (DEC-463): said, never a block. */
  avviso?: string | null
}

/** A unit's money (DEC-463): its part of the group's accounts plus its cash box. No ids: the
 * group; two: linked units with their cash united. */
export interface SoldiUnita {
  unita_ids: number[]
  conto: string
  paypal: string
  cassa: string
  totale: string
  sotto_zero: boolean
}

/** A part of the bank or PayPal account given to a unit, or back to the group (DEC-463). */
export interface AssegnazioneConto {
  id: number
  conto_id: number
  conto: string
  data: string
  importo: string
  unita_id: number
  al_unita: boolean
  motivo: string
  registrata_da: string | null
}

export interface SoldiPerUnita {
  dal: string
  righe: SoldiUnita[]
  assegnazioni: AssegnazioneConto[]
  puo_assegnare: boolean
}

export interface ModelloD {
  anno_bilancio: string
  anno_etichetta: string
  righe: { lato: 'E' | 'U'; riga: string; titolo: string; totale: string }[]
  entrate: string
  uscite: string
  rettifiche: string
  saldi: Cassa[]
}

// --- ScoutShop orders (DEC-483…DEC-489) ---------------------------------------------------------

/** The shop's categories, Abbigliamento since DEC-507. */
export type CategoriaShop = 'UNIFORME' | 'DISTINTIVI' | 'ABBIGLIAMENTO' | 'ALTRO'
export const CATEGORIE_SHOP: [CategoriaShop, string][] = [
  ['UNIFORME', 'Uniforme'],
  ['DISTINTIVI', 'Distintivi'],
  ['ABBIGLIAMENTO', 'Abbigliamento'],
  ['ALTRO', 'Altro'],
]
export const nomeCategoriaShop = (c: CategoriaShop) =>
  CATEGORIE_SHOP.find(([k]) => k === c)?.[1] ?? c

export interface TagliaShop {
  id?: number | null
  taglia: string
  prezzo: string
  disponibile: boolean
}
export interface ArticoloShop {
  id: number
  categoria: CategoriaShop
  nome: string
  link: string
  prezzo: string | null
  disponibile: boolean
  taglie: TagliaShop[]
  attivo: boolean
  corretto_a_mano: boolean
  /** The one branch the item is for, from its name; null = every branch (DEC-496). */
  branca?: 'LC' | 'EG' | 'RS' | null
  /** The group's own item, not on the online shop (DEC-506); some pieces are in stock. */
  del_gruppo?: boolean
  in_deposito?: boolean
}
export type ArticoloShopIn = Omit<
  ArticoloShop,
  'id' | 'link' | 'corretto_a_mano' | 'branca' | 'in_deposito'
>
/** A generic item (DEC-505): «Camicia» and its versions, the shop's items. */
export interface VoceShop {
  id: number
  nome: string
  categoria: CategoriaShop
  articoli: ArticoloShop[]
  /** A version of text only, bought elsewhere (DEC-508). */
  alternativa: string
}
/** Who a family may ask for, with the branch of their unit (null for the Co.Ca.). */
export interface PerChiShop {
  id: number
  nome: string
  branca: 'LC' | 'EG' | 'RS' | null
}
export type StatoRichiestaShop =
  'INVIATA' | 'CONFERMATA' | 'ORDINATA' | 'PRONTA' | 'CONSEGNATA' | 'ANNULLATA'
export interface RichiestaShop {
  id: number
  /** null: the unit's (or the group's) own request, no fee (DEC-497). */
  persona_id: number | null
  /** The member's name, or the unit's for its own request. */
  persona: string
  della_unita: boolean
  unita: string | null
  unita_id: number | null
  nome_articolo: string
  link: string
  taglia: string
  quantita: number
  prezzo: string
  totale: string
  stato: StatoRichiestaShop
  stato_nome: string
  quando_pagare: '' | 'SUBITO' | 'CONSEGNA'
  scadenza_quota: string | null
  /** Still to pay on its fee; null when there is no fee yet. */
  da_pagare: string | null
  pagata: boolean
  /** How many requests share its fee, confirmed together (DEC-534); 0 without a fee. */
  articoli_nella_quota?: number
  note: string
  motivo_annullamento: string
  dallo_staff: boolean
  creata_il: string
  ordine_id: number | null
  puo_annullare: boolean
  /** Missing at the shop since (DEC-502); what was chosen: '' still to choose. */
  mancante_il: string | null
  scelta_mancante: '' | 'ASPETTA' | 'ANNULLA'
  /** Pieces missing at the shop, or already delivered, when not all of them (DEC-543). */
  pezzi_mancanti?: number
  consegnati?: number
}
/** The pieces taken from the unit's and the group's stocks; the rest is to order (DEC-543). */
export interface DaDoveShop {
  unita: number
  gruppo: number
}
/** A request as the staff sees it: the families are never told of the stock (DEC-543). */
export interface RichiestaStaffShop extends RichiestaShop {
  dal_deposito?: boolean
  nome_deposito?: string
  /** Of a unit or the group, to fill its stock. */
  per_deposito?: boolean
  /** A part of a request split between the stock and the order. */
  divisa?: boolean
  del_gruppo?: boolean
  /** The free pieces and the app's proposal, until it is ordered. */
  provenienza?: {
    nome_unita: string | null
    liberi_unita: number
    liberi_gruppo: number
    da_unita: number
    da_gruppo: number
  } | null
}
/** A stock of ScoutShop items (DEC-543); `unita_id` null = the group's. */
export interface DepositoBreveShop {
  unita_id: number | null
  nome: string
  mio: boolean
}
export interface RigaDepositoShop {
  articolo_id: number
  nome_articolo: string
  categoria: CategoriaShop
  taglia: string
  /** Still in the catalog, with this size. */
  attivo: boolean
  del_gruppo: boolean
  pezzi: number
  prenotati: number
  soglia: number | null
}
export interface DepositoShop {
  unita_id: number | null
  nome: string
  righe: RigaDepositoShop[]
}
/** A row counted: `prima` is what the page showed; null leaves it, soglia 0 = none. */
export interface ConteggioShop {
  articolo_id: number
  taglia: string
  prima: number
  pezzi: number | null
  soglia: number | null
}
/** The differences of a filled-in Excel file, still to confirm. */
export interface AnteprimaDepositoShop {
  differenze: (ConteggioShop & {
    nome_articolo: string
    categoria: CategoriaShop
    soglia_prima: number | null
    al_file: number
    cambiato: boolean
  })[]
  non_riconosciute: number
}
export interface MovimentoDepositoShop {
  quando: string
  quantita: number
  motivo: string
  da: string
}
export const fileDepositoShop = (unita_id: number | null) =>
  `/api/v1/scoutshop/deposito.xlsx${unita_id ? `?unita_id=${unita_id}` : ''}`
export interface MieRichiesteShop {
  richieste: RichiestaShop[]
  /** Closed for an update (DEC-504): the message the families see; who may reopen. */
  chiuso: boolean
  messaggio_chiusura: string
  puo_chiudere: boolean
  per_chi: PerChiShop[]
  gestisce: boolean
}
/** A category of the shop's site, read if switched on, in its tab (DEC-509). */
export interface CategoriaSitoShop {
  codice_sito: number
  nome: string
  genitore: number | null
  livello: number
  attiva: boolean
  categoria: CategoriaShop
  /** Uniforme and Distintivi: always read. */
  fissa: boolean
  sul_sito: boolean
  /** The category switched on that already brings its products, if any. */
  compresa_in: string
}
/** The ScoutShop closed for an update (DEC-504). */
export interface ChiusuraShop {
  chiuso: boolean
  nota: string
  chiuso_il: string | null
  chiuso_da: string
}
export interface GestioneShop {
  richieste: RichiestaStaffShop[]
  soci: { id: number; nome: string; unita: string }[]
  /** The units the user may ask for and prepare kits for (DEC-497, DEC-498). */
  unita: { id: number; nome: string }[]
  /** Orders with items the shop did not have, refund not recorded yet (DEC-502). */
  ordini_da_rimborsare: {
    id: number
    data: string
    importo: string
    unita_id: number | null
    mancanti: string[]
    proposta: string
  }[]
  puo_ordinare_per_il_gruppo: boolean
  puo_aggiornare_catalogo: boolean
}
export interface AggiornamentoShop {
  id: number
  avviato_il: string
  finito: boolean
  errore: string
  applicato: boolean
  /** The nightly reading (DEC-501): prices and availability already applied. */
  automatico: boolean
  /** The first reading of the site: the catalog was empty (DEC-496). */
  primo: boolean
  /** News not seen yet: the number in the menu (DEC-598). */
  da_vedere: number
  /** Corrected by hand and changed on the site. */
  a_mano: string[]
  nuovi: {
    nome: string
    categoria: CategoriaShop
    prezzo: string | null
    taglie: TagliaShop[]
  }[]
  prezzi: { nome: string; prima: string; dopo: string }[]
  esauriti: string[]
  tolti: string[]
}
/** A kit (DEC-498): what a member needs, some items optional (bought elsewhere too). */
export interface KitShop {
  id: number
  nome: string
  descrizione: string
  unita_id: number | null
  branca: '' | 'LC' | 'EG' | 'RS'
  /** "Reparto …", "Branca E/G", "Gruppo". */
  di_chi: string
  per_chi_entra: boolean
  /** An item, or a generic item whose version the family chooses (DEC-505). */
  righe: {
    articolo: ArticoloShop | null
    voce: VoceShop | null
    /** Or text only: a reminder to tick (DEC-508). */
    testo: string
    quantita: number
    facoltativo: boolean
  }[]
  /** For the family: the members it is for, and those it is shown first to (DEC-499). */
  per: number[]
  in_evidenza: number[]
}
export interface KitShopIn {
  nome: string
  descrizione: string
  unita_id: number | null
  branca: '' | 'LC' | 'EG' | 'RS'
  per_chi_entra: boolean
  righe: {
    articolo_id: number | null
    voce_id: number | null
    testo: string
    quantita: number
    facoltativo: boolean
  }[]
}
/** The list for the order (DEC-500): one row per item and size. */
export interface ElencoShop {
  titolo: string
  totale: string
  /** What is below its threshold in the stocks (DEC-506, DEC-543). */
  da_ricomprare: {
    nome_articolo: string
    taglia: string
    deposito: string
    scorta: number
    in_arrivo: number
    soglia: number
  }[]
  righe: {
    nome_articolo: string
    taglia: string
    link: string
    categoria: string
    disponibile: boolean
    quantita: number
    prezzi: string[]
    totale: string
    per_chi: {
      nome: string
      unita: string
      quantita: number
      della_unita: boolean
      /** Missing at the shop before, waiting for it (DEC-502). */
      mancante_il: string | null
    }[]
  }[]
}
export interface OrdineShopIn {
  richieste: number[]
  data: string
  importo: string
  cassa_id: number
  del_gruppo: boolean
  giustificativo?: string
}

/** The complete Modello D (DEC-477): the year and the one before, side by side. */
export interface Coppia {
  corrente: string
  precedente: string
}
export interface Saldi {
  cassa: string
  depositi: string
  totale: string
}
export interface RendicontoCompleto {
  anno_bilancio: string
  anno_etichetta: string
  precedente_etichetta: string
  sezioni: {
    lato: 'E' | 'U'
    /** Empty for investments and divestments, which have no letter on the form. */
    lettera: string
    titolo: string
    righe: { riga: string; numero: string; titolo: string; corrente: string; precedente: string }[]
    corrente: string
    precedente: string
  }[]
  entrate_gestione: Coppia
  uscite_gestione: Coppia
  avanzo_gestione: Coppia
  entrate_investimenti: Coppia
  uscite_investimenti: Coppia
  avanzo_investimenti: Coppia
  avanzo_complessivo: Coppia
  /** The year before written by hand has no start (DEC-478). */
  inizio: { corrente: Saldi; precedente: Saldi | null }
  fine: { corrente: Saldi; precedente: Saldi | null }
  /** The year before is not in the cash book: written by hand (DEC-478). */
  precedente_a_mano: boolean
  precedente_scrivibile: boolean
  quadra: boolean
}
/** PDF/A for BuonaStrada, and Excel (DEC-477). */
export const modelloDFile = (anno: number, formato: 'pdf' | 'xlsx') =>
  `/api/v1/modello-d.${formato}?anno=${anno}`

// --- Events and attendance ---------------------------------------------------------------------

export type TipoEvento =
  'RIUNIONE' | 'USCITA' | 'CAMPO' | 'AUTOFINANZIAMENTO' | 'MISSIONE' | 'ALTRO'
/** Who of the reparti involved is invited: all, CSQ, CSQ and VCSQ, Alta Squadriglia. */
export type Cerchia =
  | 'TUTTI'
  | 'CONCA'
  | 'CONCAVI'
  | 'ALTA_SQ'
  | 'CDA'
  | 'GENITORI'
  | 'SOCI'
  /** The staff of one unit or of several (DEC-401). */
  | 'STAFF'
  /** People chosen one by one (DEC-430). */
  | 'SCELTI'
  /** Every member of the group, ragazzi/e and capi (DEC-522). */
  | 'GRUPPO'
/** Where a meeting is held (DEC-402): online it has only the link, mixed place and link. */
export type ModalitaRiunione = 'PRESENZA' | 'ONLINE' | 'MISTA'
export type LivelloEvento = 'GRUPPO' | 'BRANCA' | 'UNITA' | 'SQUADRIGLIA' | 'ESTERNO'
export type StatoPartecipazione = 'INVITATO' | 'NON_PARTECIPA' | 'NON_INVITATO'
export type StatoPresenza = 'PRESENTE' | 'ASSENTE' | 'GIUSTIFICATO'

export interface EventoIn {
  titolo: string
  tipo: TipoEvento
  livello: LivelloEvento
  branca: string | null
  unita: number[]
  squadriglia_id: number | null
  inizio: string
  fine: string
  luogo: string
  descrizione: string
  /** A patrol's mission: for the parents and the capi, not the ragazzi. */
  note_genitori: string
  cerchia: Cerchia
  /** An Alta Squadriglia's: its antechamber invited too (DEC-439); left out, as it is. */
  anticamera?: boolean
  /** Of people chosen one by one (DEC-531): who is invited, when it is created. */
  persone?: number[]
  /** Its cash: a unit's, null for the group's; left out of a change, it stays. */
  unita_cassa_id?: number | null
}

export interface MiaPartecipazione {
  persona_id: number
  persona: string
  stato: StatoPartecipazione
  /** The staff's reason when not invited: the family reads it. */
  motivo: string
  puo_segnalare: boolean
}

export interface Evento {
  id: number
  titolo: string
  tipo: TipoEvento
  tipo_nome: string
  livello: LivelloEvento
  livello_nome: string
  branca: string
  unita: number[]
  unita_nomi: string[]
  /** The type of an event on BuonaCaccia (DEC-398). */
  tipologia_bc?: string
  squadriglia_id: number | null
  squadriglia: string | null
  animale?: AnimaleBreve | null
  inizio: string
  fine: string
  /** Only the day is known, on BuonaCaccia (DEC-391). */
  senza_ora_inizio?: boolean
  senza_ora_fine?: boolean
  luogo: string
  descrizione: string
  /** null: not for this user (the ragazzi). */
  note_genitori: string | null
  cerchia: Cerchia
  cerchia_nome: string
  riunione: boolean
  /** A meeting (DEC-310): its series, place, uniform and the staff's notes (HTML). */
  serie_id?: number | null
  localita?: Localita | null
  uniforme?: boolean | null
  /** An Alta Squadriglia's: its antechamber invited too (DEC-439). */
  anticamera?: boolean
  informazioni?: string
  modalita?: ModalitaRiunione
  link?: string
  /** Co.Ca., staff and parents' meetings may be online or mixed (DEC-402). */
  puo_essere_online?: boolean
  /** Whether it has an agenda, read online with `ordineDelGiorno` (DEC-365). */
  con_ordine_del_giorno?: boolean
  /** The turns of the meeting (DEC-312): all for the capi, one's own for the others. */
  turni?: TurnoRiunione[]
  /** The groups a turn may be given to, for who manages the turns. */
  gruppi_turni?: GruppoTurni[]
  /** The group's turns that fall on this meeting's unit (DEC-406). */
  turni_gruppo?: { turno: string; unita: string }[]
  annullato: boolean
  motivo_annullamento: string
  /** On BuonaCaccia, and nobody goes: only for the capi (DEC-567). */
  archiviato?: boolean
  mie: MiaPartecipazione[]
  /** The user's own, apart from what they only see (DEC-432). */
  mio?: boolean
  puo_gestire: boolean
  /** Fee, budget and accounts: the capi only (DEC-585). */
  puo_gestire_soldi?: boolean
  /** The event's fee, also in instalments (DEC-77); null: no fee. */
  quota: QuotaEvento | null
  /** Of people chosen (DEC-531): its cash, and whether it may still change (no money yet). */
  unita_cassa_id?: number | null
  cassa?: string
  cassa_modificabile?: boolean
}

export interface RataEvento {
  descrizione: string
  importo: string
  scadenza: string
}

export interface QuotaEvento {
  nome: string
  rate: RataEvento[]
  totale: string
  sconto_famiglia: string
  /** What the capi pay, once with the balance (DEC-428); null = nothing. */
  importo_capi?: string | null
  /** Not defined yet (DEC-444): shown «da confermare», never issued. */
  provvisoria?: boolean
}

export interface QuotaPartecipante {
  quota_id: number
  descrizione: string
  scadenza: string
  importo: string
  dovuto: string
  pagato: string
  residuo: string
  annullata: boolean
}

export interface BudgetEvento {
  partecipanti: number
  /** All the staff of the units involved, with their own contribution per head. */
  staff: number
  quota_staff: string
  quota: string | null
  contributo: string
  totale: string
  /** Which of the three the app computed. */
  calcolato: 'quota' | 'contributo' | 'totale'
}

export interface RendicontoEvento {
  budget: BudgetEvento | null
  entrate: string
  uscite: string
  saldo: string
  quote_dovute: string
  quote_incassate: string
  agevolazioni: string
  puo_gestire: boolean
  /** Fees of people not in the registry (DEC-461): how many, and whether the user adds them. */
  esterni?: number
  puo_quote_esterne?: boolean
}

/** A fee of someone not in the registry, recorded after the event (DEC-461). */
export interface QuotaEsternaIn {
  nome: string
  importo: string
  data: string
  metodo: MetodoPagamento
}

export interface SituazioneQuoteEvento {
  persona_id: number
  persona: string
  quote: QuotaPartecipante[]
  /** The same number for one family: its fees with the same data make one receipt (DEC-442). */
  famiglia: number
  /** Who pays, as proposed: a parent for a minor, the member for an adult. */
  versato_da: string
  /** Whether this user may record the payment (DEC-148). */
  puo_pagare: boolean
}

// --- Updating the server from the administration (DEC-446) ----------------------------------

export interface ReleaseServer {
  versione: string
  nome: string
  /** The release notes, in Markdown as GitHub keeps them. */
  note: string
  pubblicata_il: string | null
  url: string
  controllata_il: string | null
  errore: string
}

export type StatoAggiornamento =
  'IN_ATTESA' | 'IN_CORSO' | 'RIUSCITO' | 'NON_RIUSCITO' | 'ANNULLATO'

export interface RichiestaAggiornamento {
  id: number
  versione: string
  versione_partenza: string
  richiesta_da: string | null
  richiesta_il: string
  stato: StatoAggiornamento
  stato_nome: string
  fase: string
  messaggio: string
  percentuale: number | null
  log: string
  concluso_il: string | null
  annullabile: boolean
}

export interface Aggiornamenti {
  installata: string
  ultima: ReleaseServer | null
  disponibile: boolean
  richiesta: RichiestaAggiornamento | null
  storico: RichiestaAggiornamento[]
}

/** A 401 of «Aggiorna»: allauth's ways to confirm one's identity, as in its own answers. */
export interface RiautenticazioneServer {
  detail: string
  riautenticazione_richiesta: true
  flussi: FlussoConferma[]
}

/** A way of allauth to confirm one's identity. */
export interface FlussoConferma {
  id: string
  types?: string[]
}

/** Whether the administration panel opens now, and otherwise how to confirm. */
export interface ConfermaPannello {
  confermata: boolean
  flussi: FlussoConferma[]
  codice_via_email: boolean
}

export interface RigaPagamentoEvento {
  quota_id: number
  importo: string
  data: string
  metodo: MetodoPagamento
  versato_da: string
  cassa_id: number | null
}

/** Several fees of an event marked paid together, all or none (DEC-442). */
export const percorsoPagamentiEvento = (evento: number) => `/api/v1/eventi/${evento}/pagamenti`

export interface Partecipante {
  persona_id: number
  cognome: string
  nome: string
  stato: StatoPartecipazione
  /** Null: not for this user, only for the family and the capi. */
  motivo: string | null
  presenza: StatoPresenza | null
}

export interface DettaglioEvento extends Evento {
  partecipanti: Partecipante[]
  puo_presenze: boolean
  puo_non_invitare: boolean
  /** Of people chosen one by one, who is invited (DEC-430). */
  puo_scegliere?: boolean
  /** A meeting deleted for good, and what goes with it (DEC-413). */
  puo_eliminare?: boolean
  si_perde?: string[]
  /** The participants' medical forms (DEC-195). */
  /** With a fee only the capi (DEC-585). */
  puo_annullare?: boolean
  puo_stampare_schede?: boolean
  /** The envelope for the hospital, for who manages a camp or an outing (DEC-595): the first
   * and the last day (ISO dates), and whether today is among them. */
  busta?: { dal: string; al: string; aperta: boolean } | null
  /** The capi expected at a camp or an outing, for who manages it: without the confirmation
   * their medical form is not there (DEC-593). */
  capi?: (CapoBreve & { confermato: boolean; puo_confermare: boolean })[]
  /** The user is one of them: whether they confirmed; null otherwise. */
  mia_conferma?: boolean | null
  /** The staff: capi who are not participants, proposed or marked (DEC-452). */
  staff?: CapoStaff[]
  /** The other capi of the Co.Ca., to add to the staff when marking attendance. */
  altri_capi?: CapoBreve[]
  /** The table of soci and capi with their fees. */
  puo_tabella?: boolean
  /** The PDF of who paid the fee, when there is something to print (DEC-550). */
  puo_stampare_quote?: boolean
}

export interface CapoBreve {
  persona_id: number
  cognome: string
  nome: string
}

export interface CapoStaff extends CapoBreve {
  presenza: StatoPresenza | null
  /** Staff of a unit involved; the others were added when marking. */
  proposto: boolean
}

/** One line of the participants' table (DEC-452). */
export interface RigaTabellaPartecipanti {
  persona_id: number
  cognome: string
  nome: string
  unita: string | null
  capo: boolean
  /** PAGATA, DA_PAGARE, NON_PAGA; null when the event has no fee. */
  quota: 'PAGATA' | 'DA_PAGARE' | 'NON_PAGA' | null
}

export interface TabellaPartecipanti {
  /** Attendance not marked yet: the invited and the staff proposed. */
  previsione: boolean
  con_quota: boolean
  righe: RigaTabellaPartecipanti[]
  soci: number
  capi: number
  pagano: number | null
  non_pagano: number | null
}

/** One turn of a meeting and the patrol or sestiglia that has it (DEC-312). */
export interface TurnoRiunione {
  turno: string
  gruppo: string
  mio: boolean
  cambiato: boolean
  squadriglia_id: number | null
  sestiglia_id: number | null
}

export interface GruppoTurni {
  nome: string
  squadriglia_id: number | null
  sestiglia_id: number | null
}

export type Rotazione = 'SETTIMANALE' | 'MENSILE'

/** A turn of the group that goes round the units (DEC-406). */
export type PeriodoTurno = 'SETTIMANA' | 'MESE' | 'TRIMESTRE'

export interface TurnoGruppo {
  id: number
  nome: string
  periodo: PeriodoTurno
  dal: string
  unita: { id: number; nome: string }[]
  /** The current period and the next ones. */
  prossimi: {
    indice: number
    dal: string
    al: string
    unita_id: number | null
    unita: string
    cambiato: boolean
  }[]
}

export interface TurniGruppo {
  turni: TurnoGruppo[]
  /** The units to choose from; empty for who may not change the turns. */
  unita: { id: number; nome: string }[]
  puo_gestire: boolean
}

export interface TurnoGruppoIn {
  nome: string
  unita: number[]
  periodo: PeriodoTurno
  dal: string
}

export interface TurniUnita {
  nomi: string[]
  rotazione: Rotazione
  dal: string | null
  con_collegata: boolean
  collegata: string | null
  gruppi: string[]
  prossime: { id: number; inizio: string; turni: { turno: string; gruppo: string }[] }[]
}

export interface Sestiglie {
  sestiglie: {
    id: number
    nome: string
    membri: { id: number; persona: { id: number; nome: string; cognome: string } }[]
  }[]
  senza_sestiglia: { id: number; nome: string; cognome: string }[]
}

/** A place of the group for meetings and events (DEC-310). */
export interface Localita {
  id: number
  nome: string
  /** Its own name, what who is invited reads (DEC-367). */
  denominazione: string
  indirizzo: string
  /** Apart from the address (DEC-366); `indirizzo_completo` has it after the street. */
  civico: string
  indirizzo_completo: string
  mappa: string
}

/** An address proposed while a place is written (DEC-360). */
export interface PropostaIndirizzo {
  nome: string
  indirizzo: string
  civico: string
}

export interface LocalitaIn {
  nome: string
  denominazione?: string
  indirizzo?: string
  civico?: string
  mappa?: string
}

/** A place written while creating a meeting (DEC-310). */
export interface NuovaLocalita {
  nome: string
  denominazione: string
  indirizzo: string
  civico: string
}

/** The agenda of a meeting (DEC-362). */
export interface OrdineDelGiorno {
  testo: string
  puo_scrivere: boolean
}

/** A series of meetings or a single one (DEC-310): `giorno` for a single meeting. */
export interface RiunioneIn {
  titolo?: string
  cerchia: Cerchia
  /** A meeting of the parents of the whole group. */
  di_gruppo?: boolean
  unita: number[]
  squadriglia_id: number | null
  ora_inizio: string
  ora_fine: string
  giorno?: string | null
  giorno_settimana?: number | null
  dal?: string | null
  al?: string | null
  localita_id: number | null
  nuova_localita: LocalitaIn | null
  uniforme: boolean
  /** An Alta Squadriglia's: its antechamber invited too (DEC-439). */
  anticamera?: boolean
  modalita?: ModalitaRiunione
  link?: string
  ordine_del_giorno?: string
  /** Who is invited, one by one (DEC-430). */
  persone?: number[]
  /** An email to the invited (DEC-431). */
  avvisa?: boolean
}

export interface SerieRiunioni {
  id: number
  titolo: string
  cerchia: Cerchia
  cerchia_nome: string
  unita: string[]
  squadriglia: string | null
  giorno_settimana: number
  ora_inizio: string
  ora_fine: string
  dal: string
  al: string
  localita: Localita | null
  luogo: string
  uniforme: boolean
  anticamera?: boolean
  modalita: ModalitaRiunione
  link: string
  puo_essere_online: boolean
  riunioni: number
  puo_gestire: boolean
}

export interface ModificaRiunione {
  inizio: string
  fine: string
  localita_id: number | null
  nuova_localita: LocalitaIn | null
  luogo?: string
  /** null: as its series. */
  uniforme: boolean | null
  anticamera?: boolean
  informazioni: string
  modalita?: ModalitaRiunione
  link?: string
}

/** Optional emails; access codes, invitations, security warnings, registration and
 * receipts are always sent. */
export interface PreferenzeEmail {
  eventi: boolean
  promemoria_quote: boolean
  maggiore_eta: boolean
  riepiloghi: boolean
  avvisi: boolean
}

/** The notice board (DEC-03, DEC-218…DEC-220, DEC-545). */
export type DestinatariAvviso = 'FAMIGLIE' | 'TUTTI' | 'GENITORI' | 'RAGAZZI' | 'CAPI'

export interface Avviso {
  id: number
  titolo: string
  /** HTML cleaned by the server. */
  testo: string
  /** The public link on Google Drive and the address of its player; empty: no video. */
  video: string
  video_riquadro: string
  unita_id: number | null
  /** For the unit linked to it too (DEC-546). */
  con_collegata: boolean
  dove: string
  destinatari: DestinatariAvviso
  destinatari_nome: string
  scade_il: string
  /** Only the capi get what is not out yet. */
  stato: 'BOZZA' | 'PIANIFICATO' | 'PUBBLICATO'
  pubblicato_il: string | null
  pubblica_il: string | null
  /** Whether publishing it sends the email and the notification. */
  invia_email: boolean
  autore: string
  email_inviata: boolean
  scaduto: boolean
  puo_modificare: boolean
  allegati: { id: number; titolo: string; tipo_file: string }[]
}

export interface LuogoAvviso {
  unita_id: number | null
  nome: string
  destinatari: DestinatariAvviso[]
}

export interface Bacheca {
  avvisi: Avviso[]
  /** Where the user may publish; empty: nowhere. */
  pubblica_in: LuogoAvviso[]
  /** The linked units together, by the first of the two (DEC-546). */
  coppie: LuogoAvviso[]
  vede_archivio: boolean
}

export interface AvvisoIn {
  titolo: string
  testo: string
  video: string
  unita_id: number | null
  con_collegata: boolean
  destinatari: DestinatariAvviso
  scade_il: string
  invia_email: boolean
  /** When to publish what is not out yet; null: it stays a draft. */
  pubblica_il: string | null
}

export const allegatoAvviso = (id: number) => `/api/v1/allegati-avviso/${id}`

/** The Carta di clan as PDF versions (DEC-227…DEC-229). */
export interface CartaClan {
  unita: string
  versioni: {
    id: number
    in_vigore_dal: string | null
    corrente: boolean
    nota: string
    caricata_da: string
    caricata_il: string
    firme: number
    puo_togliere: boolean
  }[]
  puo_proporre: boolean
  puo_approvare: boolean
}

export const pdfCartaClan = (id: number) => `/api/v1/carta-clan/${id}/pdf`

/** The personal calendar; a capo has three views (their unit; Co.Ca. and their unit;
 * the whole group), everyone else one. */
export interface Calendario {
  url: string
  viste: { vista: string; nome: string; url: string }[]
  /** Whether the page shows the birthdays: ragazzi/e and capi (DEC-417). */
  compleanni: boolean
}

/** A birthday on the calendar page (DEC-417); `coca` only for the capi. */
export interface Compleanno {
  persona_id: number
  nome: string
  cognome: string
  giorno: string
  anni: number
  unita: string
  coca: boolean
  scheda: boolean
}

/** An event on the calendar page (DEC-286): only title, kind, dates and place. */
export interface EventoCalendario {
  id: number
  titolo: string
  tipo_nome: string
  inizio: string
  fine: string
  senza_ora_inizio?: boolean
  senza_ora_fine?: boolean
  luogo: string
  annullato: boolean
  /** On BuonaCaccia, and nobody goes (DEC-567). */
  archiviato?: boolean
  /** The user's own, apart from what they only see (DEC-432). */
  mio?: boolean
}

/** The calendar as a file, for a capo in one of the views (DEC-286). */
export const calendarioIcs = (vista: string) =>
  `/api/v1/calendario.ics${vista ? `?vista=${encodeURIComponent(vista)}` : ''}`
/** One event as a file, to add it to the phone's calendar (DEC-286). */
export const eventoIcs = (evento: number) => `/api/v1/eventi/${evento}/evento.ics`

export interface Delega {
  persona_id: number | null
  persona: string | null
  puo_delegare: boolean
}

/** A period in the Alta Squadriglia, or a place in its antechamber (DEC-439). */
export interface MembroAlta {
  /** 0 for who is not in it (a candidate). */
  id: number
  persona_id: number
  nome: string
  cognome: string
  unita: string
  /** Null: in the antechamber since `in_anticamera_dal`. */
  dal: string | null
  in_anticamera_dal: string | null
  al: string | null
}

/** The Alta Squadriglia of a reparto, shared with the linked one (DEC-439). */
export interface AltaSquadriglia {
  entrati: MembroAlta[]
  anticamera: MembroAlta[]
  /** Who was in and is out, last first. */
  usciti: MembroAlta[]
  candidati: MembroAlta[]
  puo_scegliere: boolean
  /** The entry ceremony in the book, if written. */
  cerimonia: number | null
  /** The linked reparto it is shared with, if any. */
  insieme_a?: string
  /** The one open now, with its name (DEC-440); null: to be created. */
  alta?: AltaBreve | null
  /** The closed ones, last first, with who was in them. */
  chiuse?: (AltaBreve & { chiusa_il: string; membri: MembroAlta[] })[]
  /** Entries of the book of the one closed last, to copy into a new one. */
  da_copiare?: { id: number; titolo: string; cerimonia_ingresso_alta: boolean }[]
}

export interface AltaBreve {
  id: number
  /** As the staff wrote it. */
  nome: string
  /** As it is shown: «Alta Squadriglia «…»». */
  titolo: string
  aperta_il: string
}

export const percorsoPresenze = (evento: number) => `/api/v1/eventi/${evento}/presenze`
/** Who paid the event's fee, when and how (DEC-550). */
export const quoteEventoPdf = (evento: number) => `/api/v1/eventi/${evento}/quote.pdf`
export const foglioPresenze = (evento: number) => `/api/v1/eventi/${evento}/foglio-presenze.pdf`

// --- Events on BuonaCaccia (DEC-158…DEC-164) -----------------------------------------------

export type TipoDomanda =
  'SCELTA_SINGOLA' | 'SCELTA_MULTIPLA' | 'BREVE' | 'LUNGA' | 'SI_NO' | 'FOTO'
export type StatoIscrizioneBC = 'AMMESSO' | 'IN_ATTESA' | 'NON_AMMESSO' | 'CANCELLATA'
export type ModoLiberatoria = 'APP' | 'ALTRI_CANALI'
export type TipoCampoFormazione = 'CFT' | 'CFM' | 'CFA' | 'CCG' | 'MODULO' | 'ALTRO'
export type RispostaScheda = string | string[] | boolean

export const TIPI_DOMANDA: [TipoDomanda, string][] = [
  ['SCELTA_SINGOLA', 'Scelta singola'],
  ['SCELTA_MULTIPLA', 'Scelta multipla'],
  ['BREVE', 'Risposta breve'],
  ['LUNGA', 'Risposta lunga'],
  ['SI_NO', 'Sì / no'],
  ['FOTO', 'Foto'],
]

export interface Domanda {
  id: string
  tipo: TipoDomanda
  testo: string
  opzioni: string[]
  obbligatoria: boolean
}

export interface VersioneScheda {
  id: number
  modello_id: number
  nome: string
  numero: number
  domande: Domanda[]
  chiede_foto: boolean
}

export interface SchedaBC {
  id: number
  nome: string
  ultima: VersioneScheda
  versioni: number
  usata: number
}

export type EventoBCIn = {
  titolo: string
  tipo: TipoEvento
  inizio: string
  fine: string
  senza_ora_inizio: boolean
  senza_ora_fine: boolean
  luogo: string
  descrizione: string
  link: string
  /** The type, always, and its constraints for this event (DEC-398). */
  tipologia_id: number
  /** Only these members, instead of the branches (DEC-520); left out = as they are. */
  soci?: number[]
  /** BuonaCaccia's window, only the day: there it is always 09:00 (DEC-521). */
  apertura_iscrizioni: string | null
  chiusura_iscrizioni: string | null
} & VincoliBC

/** A member who may be chosen for an event open only to some (DEC-520). */
export interface SocioBC {
  id: number
  nome: string
  cognome: string
  unita: string
}

/** Who may register (DEC-398): empty = no limit. The two maximums only warn. */
export interface VincoliBC {
  branche: BrancaVincolo[]
  eta_minima: number | null
  eta_massima: number | null
  livello_minimo: number | null
  massimo_per_unita: number | null
  massimo_per_gruppo: number | null
}

export type BrancaVincolo = 'LC' | 'EG' | 'RS' | 'COCA'

export const BRANCHE_VINCOLO: [BrancaVincolo, string][] = [
  ['LC', 'Lupetti e Coccinelle'],
  ['EG', 'Esploratori e Guide'],
  ['RS', 'Rover e Scolte'],
  ['COCA', 'Comunità Capi'],
]

export type CategoriaBC = 'LC' | 'EG' | 'RS' | 'FORMAZIONE_CAPI' | 'SPECIALE' | 'ALTRO'

export const CATEGORIE_BC: [CategoriaBC, string][] = [
  ['LC', 'L/C'],
  ['EG', 'E/G'],
  ['RS', 'R/S'],
  ['FORMAZIONE_CAPI', 'Formazione capi'],
  ['SPECIALE', 'Speciale'],
]

export interface TipologiaBC extends VincoliBC {
  id: number
  /** BuonaCaccia's code; empty for the group's own. */
  codice: string
  nome: string
  categoria: CategoriaBC
  categoria_nome: string
  attiva: boolean
  /** «Altro»: no constraints, never removed. */
  altro: boolean
  eventi: number
}

export type TipologiaBCIn = Pick<TipologiaBC, 'nome' | 'categoria' | 'attiva'> & VincoliBC

export interface EventoBCTrovato {
  id: number
  titolo: string
  inizio: string
  fine: string
  luogo: string
  formazione_capi: boolean
  piccole_orme: boolean
  tipologia: string
  archiviato?: boolean
}

export interface QuotaIscrizioneBC {
  id: number
  importo: string
  scadenza: string
  dovuto: string
  pagato: string
  residuo: string
  annullata: boolean
}

export interface IscrizioneBC {
  id: number
  evento_id: number
  evento: string
  inizio: string
  persona_id: number
  persona: string
  stato: StatoIscrizioneBC
  stato_nome: string
  attiva: boolean
  iscritto_il: string
  scadenza: string
  limite_cancellazione: string
  cancellata_il: string | null
  /** Only for who manages the registration. */
  link_gestione: string | null
  modo_liberatoria: ModoLiberatoria
  scadenza_liberatoria: string
  scadenza_liberatoria_fissata: boolean
  liberatoria_da_firmare: boolean
  liberatoria_firmata: boolean
  liberatoria_ricevuta_il: string | null
  liberatoria_caricata_il: string | null
  esito_liberatoria: '' | 'VALIDATA' | 'RIGETTATA'
  motivo_rigetto: string
  risposte: Record<string, RispostaScheda>
  risposte_il: string | null
  risposte_mancanti: string[]
  /** Still to do on BuonaCaccia: liberatoria, scheda, pagamento (DEC-394). */
  mancanti: string[]
  foto: boolean
  /** Capi only; null also in the list of the registrations to follow (DEC-592). */
  presentazione: string | null
  // Piccole Orme: what does not fit (lived before, not in Responsabilità, too short).
  avvisi: string[]
  scheda_inviata_il: string | null
  /** The filled-in form in PDF took the place of the answers (DEC-597): capi only. */
  scheda_pdf: boolean
  vede_scheda_pdf: boolean
  pagata_il: string | null
  quota: QuotaIscrizioneBC | null
  puo_gestire: boolean
  /** The family: release form, answers. */
  puo_rispondere: boolean
  /** Answers and photo: the family or who manages the registration. */
  puo_scrivere_scheda: boolean
  puo_togliere_quota: boolean
}

export interface IscrizioneBCIn {
  persona_id: number
  iscritto_il: string
  stato: StatoIscrizioneBC
  link_gestione: string
  modo_liberatoria: ModoLiberatoria
  scadenza_liberatoria: string | null
  importo: string | null
  scadenza_quota: string | null
}

/** Several registrations with the same data (DEC-396). */
export interface IscrizioniBCIn {
  persone: number[]
  iscritto_il: string
  stato: StatoIscrizioneBC
  modo_liberatoria: ModoLiberatoria
  scadenza_liberatoria: string | null
  importo: string | null
  scadenza_quota: string | null
}

export interface AdultoBC {
  persona_id: number
  persona: string
  partecipa: boolean
  quota_versata: string | null
  /** Paid by the group: an outflow in the cash book (DEC-474). */
  pagata_dal_gruppo?: boolean
  puo_far_pagare_al_gruppo?: boolean
  puo_modificare: boolean
  /** A training level missing from BuonaStrada (DEC-398). */
  avvisi: string[]
}

/** «PROBLEMI»: still to be registered, with a note on what is being done (DEC-568). */
export type EsitoBC = 'AMMESSO' | 'IN_ATTESA' | 'NON_AMMESSO' | 'PROBLEMI'

export interface CapoUnitaBC {
  id: number
  nome: string
}

/** One person to register on BuonaCaccia, or registered, with how it went (DEC-565). */
export interface VoceDaIscrivere {
  id: number
  persona_id: number
  persona: string
  unita: string
  e_capo: boolean
  minorenne: boolean
  codice_socio: string
  /** Only for who is not a capo: BuonaCaccia asks the capo unità's codice socio. */
  capo_unita_id: number | null
  capo_unita: string
  capo_unita_codice: string
  capi_unita: CapoUnitaBC[]
  /** Empty: still to be registered. */
  esito: EsitoBC | ''
  esito_nome: string
  esito_il: string | null
  nota?: string
  avvisi: string[]
}

export interface EventoDaIscrivere {
  id: number
  titolo: string
  inizio: string
  fine: string
  luogo: string
  tipologia: string
  link: string
  apertura_iscrizioni: string | null
  chiusura_iscrizioni: string | null
  avvisi: string[]
  persone: VoceDaIscrivere[]
}

export interface CandidatoBC {
  id: number
  nome: string
  cognome: string
  unita: string
  e_capo: boolean
  capi_unita: CapoUnitaBC[]
}

/** A member who may not be added, with the reason (DEC-566). */
export interface EsclusoBC {
  id: number
  nome: string
  cognome: string
  unita: string
  motivo: string
}

export interface DettaglioBC extends VincoliBC {
  /** Who is to be registered and who gets the reminders: capi only (DEC-565). */
  da_iscrivere: VoceDaIscrivere[]
  destinatari_promemoria: SocioBC[]
  puo_gestire_da_iscrivere: boolean
  /** Out of the capi's calendar and lists: nobody goes (DEC-567). */
  archiviato?: boolean
  puo_archiviare?: boolean
  id: number
  titolo: string
  tipo: TipoEvento
  inizio: string
  fine: string
  senza_ora_inizio: boolean
  senza_ora_fine: boolean
  luogo: string
  descrizione: string
  link: string
  annullato: boolean
  formazione_capi: boolean
  piccole_orme: boolean
  tipo_campo: TipoCampoFormazione | ''
  tipo_campo_nome: string
  specifica: string
  tipologia_id: number
  tipologia: string
  branche_nomi: string[]
  /** Open only to some members (DEC-520); their names only to who may choose them. */
  solo_soci_scelti: boolean
  soci: SocioBC[]
  apertura_iscrizioni: string | null
  chiusura_iscrizioni: string | null
  /** Registering today is outside BuonaCaccia's window: a warning only (DEC-521). */
  fuori_dalle_iscrizioni: string | null
  /** Past a maximum of participants: a warning only. */
  avvisi: string[]
  /** Why the user may not add themself. */
  non_puoi_partecipare: string | null
  scheda: VersioneScheda | null
  iscrizioni: IscrizioneBC[]
  adulti: AdultoBC[]
  puo_gestire: boolean
  /** Also who created it and is not a capo: title, dates and page only (DEC-585). */
  puo_modificare: boolean
  puo_iscrivere: boolean
  puo_partecipare: boolean
}

export interface PassiBC {
  liberatoria_ricevuta_il?: string | null
  liberatoria_caricata_il?: string | null
  scheda_inviata_il?: string | null
  pagata_il?: string | null
  /** Where the money paid to BuonaCaccia leaves (DEC-473); default PayPal, else the bank. */
  cassa_id?: number | null
}

export interface RiepilogoBC {
  persona: string
  righe: { domanda: string; tipo: TipoDomanda; risposta: string }[]
  presentazione: string
  foto: boolean
}

export interface FormazioneCapo {
  persona_id: number
  persona: string
  evento_id: number
  evento: string
  dal: string
  al: string
  luogo: string
  tipo_campo: string
  quota_versata: string | null
}

// --- Progressione Personale E/G (DEC-56…DEC-74, DEC-171…DEC-173) -------------------------

export type Precisione = 'GIORNO' | 'MESE' | 'ANNO' | 'IGNOTA'
export type FaseProgressione = 'SCOPERTA' | 'COMPETENZA' | 'RESPONSABILITA'
export type StatoPercorso =
  'BOZZA' | 'CONCORDATO' | 'IN_CORSO' | 'DA_VERIFICARE' | 'CONCLUSO' | 'INTERROTTO'
export type AzionePercorso =
  'concorda' | 'avvia' | 'proponi_verifica' | 'prosegui' | 'convalida' | 'interrompi'

export interface DataParziale {
  data: string | null
  precisione: Precisione
}

export interface TappaSentiero {
  id: number
  fase: FaseProgressione
  fase_nome: string
  inizio: DataParziale
  collocamento: boolean
  motivazione: string
  completata: DataParziale | null
  in_corso: boolean
  distintivo: DataParziale | null
  nota_rettifica: string
  /** The badge's image, empty without one (DEC-557). */
  immagine?: string
  /** For the capi only: the ragazzo does not know yet (DEC-556). */
  da_comunicare?: boolean
  simbolica?: DataParziale | null
}

export interface RevisionePercorso {
  testo: string
  criterio_verifica: string
  termine: string | null
  sostituita_il: string
}

/** An image or a PDF on an item of the Progressione (DEC-42, DEC-202). */
export interface AllegatoPP {
  id: number
  titolo: string
  tipo_file: string
  caricato_il: string
}

export type TipoVoceAllegato = 'mete' | 'impegni' | 'competenze'
export const allegatoPP = (id: number) => `/api/v1/allegati-pp/${id}`

/** The file of a year (DEC-38, DEC-203): sections of labelled rows. */
export interface SezioneFascicolo {
  titolo: string
  voci: { etichetta: string; valore: string }[]
  vuota: string
}

/** One meeting on the «Verbali» page (DEC-460): states only, never the text. */
export interface RigaVerbali {
  evento_id: number
  titolo: string
  inizio: string
  /** The type of minutes (`TipoVerbale`), and its name. */
  tipo: string
  tipo_nome: string
  /** DA_FARE: expected and not begun; null: only linked minutes to show. */
  stato: 'BOZZA' | 'DEFINITIVO' | 'DA_FARE' | null
  collegati: { tipo: string; nome: string; stato: 'BOZZA' | 'DEFINITIVO' }[]
}

export interface ElencoVerbali {
  anno: number
  anni: { anno: number; etichetta: string }[]
  righe: RigaVerbali[]
}

export interface FascicoloAnno {
  persona_id: number
  persona: string
  anno: number
  etichetta: string
  sezioni: SezioneFascicolo[]
  foto: boolean
  anni: { anno: number; etichetta: string }[]
}

/** The capi's file (DEC-47, DEC-134, DEC-206…DEC-208). */
export interface FascicoloCapo {
  persona_id: number
  persona: string
  livello_formazione: number | null
  anno_ingresso_coca: number | null
  numero_nomina: string
  data_nomina: string | null
  anni_di_servizio: number
  anni: {
    anno: number
    etichetta: string
    ruoli: string[]
    in_coca: boolean
    ricostruiti: { id: number; testo: string }[]
    /** In the Co.Ca. of other groups (DEC-287). */
    altri_gruppi: string[]
    /** This group's name when the year comes from the app. */
    gruppo: string
  }[]
  formazione: {
    id: number | null
    tipo: string
    tipo_nome: string
    specifica: string
    data: string
    precisione: Precisione
    luogo: string
    note: string
    da_buonacaccia: boolean
  }[]
  puo_modificare: boolean
  tipi_formazione: Scelta[]
  ruoli_passati: Scelta[]
}

export interface ServizioPassatoIn {
  anno: number
  unita_testo: string
  /** Empty: this group (DEC-287). */
  gruppo: string
  ruolo: string
  note: string
}

/** The scout path of a member (DEC-287): one line per period. */
export interface Percorso {
  anno_ingresso: string
  periodi: {
    id: number | null
    gruppo: string
    altro_gruppo: boolean
    unita: string
    ruolo: string
    ruolo_nome: string
    anni: string
    ricostruito: boolean
    rimovibile: boolean
  }[]
  puo_modificare: boolean
}

export interface PeriodoPercorsoIn {
  gruppo: string
  unita: string
  ruolo: string
  anno_inizio: number
  anno_fine: number
}

export interface FormazioneIn {
  tipo: string
  specifica: string
  data: string
  precisione: Precisione
  luogo: string
  note: string
}

/** Associative years: closed, reopened (DEC-45, DEC-209, DEC-210). */
export interface AnniGruppo {
  anni: {
    anno: number
    etichetta: string
    in_corso: boolean
    chiuso_il: string | null
    riaperto_fino_al: string | null
    motivo_riapertura: string
  }[]
  da_chiudere: number | null
}

/** Archiving two years after leaving (DEC-44, DEC-211). */
export interface ArchivioGruppo {
  drive_configurato: boolean
  /** With the parents that go with them (DEC-214). */
  da_archiviare: { id: number; nome: string; uscita: string; genitori: string[] }[]
  archiviate: { nome: string; nome_file: string; archiviata_il: string }[]
  /** Closed units with only archived people in their history, and the archived ones
   * (DEC-275). */
  unita_da_archiviare?: { id: number; nome: string }[]
  unita_archiviate?: { id: number; nome: string; archiviata_il: string }[]
}

export interface EsitoImportazione {
  persona_id: number
  persona: string
  periodi: number
  note: number
  anni_di_servizio: number
  formazione: number
  /** Periods of the scout path added (DEC-287). */
  percorso: number
  /** The name on an archived record left alone, not surely of the same person; or empty. */
  archivio_non_unito: string
}

export const trasferimentoJson = (persona: number) =>
  `/api/v1/persone/${persona}/trasferimento.json`

export const fotoProfilo = (persona: number) => `/api/v1/persone/${persona}/foto`
export const fascicoloAnnoPdf = (persona: number, anno: number) =>
  `/api/v1/persone/${persona}/fascicolo-anno.pdf?anno=${anno}`
/** The open draft of the patrols as a PDF, for the Co.Ca. (DEC-411). */
/** The staff's sheet of the badges to hand over (DEC-559): one unit, or all of theirs. */
export function distintiviDaConsegnarePdf(unita: number | null, immagini = false) {
  const scelte = new URLSearchParams()
  if (unita) scelte.set('unita', String(unita))
  if (immagini) scelte.set('immagini', 'true')
  return `/api/v1/distintivi-da-consegnare.pdf${scelte.size ? `?${scelte}` : ''}`
}
export const bozzaSquadrigliePdf = (bozza: number) => `/api/v1/bozze-squadriglie/${bozza}/bozza.pdf`

export const reportPassaggioPdf = (passaggio: number, persona: number) =>
  `/api/v1/passaggi/${passaggio}/report/${persona}.pdf`

export interface PercorsoPersonale {
  id: number
  testo: string
  termine: string | null
  stato: StatoPercorso
  stato_nome: string
  proposto_dal_ragazzo: boolean
  concordato_il: string | null
  avviato_il: string | null
  verifica_proposta: boolean
  verificato_il: string | null
  sede: string
  sede_nome: string
  interrotto_il: string | null
  motivo_interruzione: string
  revisioni: RevisionePercorso[]
  allegati?: AllegatoPP[]
}

export interface MetaEG extends PercorsoPersonale {
  riservata: boolean
}

export interface ImpegnoEG extends PercorsoPersonale {
  criterio_verifica: string
  mete: number[]
  // L/C: the stagione of a preda or volo.
  stagione_id: number | null
  stagione: string
}

export type StatoStagione = 'PREVISTA' | 'APERTA' | 'CHIUSA' | 'ANNULLATA'

/** A stagione di caccia o di volo of a branco or cerchio (DEC-66, DEC-183). */
export interface Stagione {
  id: number
  nome: string
  stato: StatoStagione
  stato_nome: string
  inizio_previsto: string
  fine_prevista: string
  lancio: string | null
  chiusa_il: string | null
  prede: number
  conquistate: number
  da_rileggere: string[]
  avvisi: string[]
}

export interface StagioniUnita {
  unita: string
  stagioni: Stagione[]
  puo_gestire: boolean
}

export interface StagioneIn {
  nome: string
  inizio_previsto: string
  fine_prevista: string
}

export type TipoConclusione = 'PARTENZA' | 'SALUTO_FRATERNO' | 'INTERRUZIONE' | 'TRASFERIMENTO'

/** A Punto della Strada (DEC-67); `riservato` is null for who may not read it (DEC-180). */
export interface PuntoStrada {
  id: number
  periodo_id: number
  data: string
  sintesi: string
  servizio: string
  riservato: string | null
  /** The rover's or scolta's own reading (DEC-188). */
  voce: string | null
  obiettivi: number[]
}

export interface PuntoStradaIn {
  data: string
  sintesi: string
  servizio: string
  riservato?: string
  obiettivi: number[]
}

export interface PeriodoBranca {
  id: number
  branca: string
  branca_nome: string
  inizio: DataParziale
  fine: string | null
  motivo_fine: string
  attivo: boolean
  passaggio: {
    data: string
    da: string
    a: string
    data_cerimonia: string | null
    /** Null for who may not read it: it is for the capi only (DEC-588). */
    sintesi: string | null
  } | null
  promessa: DataParziale | null
  immagine_promessa?: string
  promessa_da_comunicare?: boolean
  tappe: TappaSentiero[]
  // R/S only (DEC-67).
  firma_carta: DataParziale | null
  /** The version of the Carta signed (DEC-229). */
  carta_firmata: number | null
  conclusione: {
    tipo: TipoConclusione
    tipo_nome: string
    data: DataParziale
    nota: string
  } | null
}

export type StatoPassaggio = 'PREPARATO' | 'ESEGUITO' | 'ANNULLATO' | 'RETTIFICATO'

export interface PersonaPassaggio {
  persona_id: number
  persona: string
  sintesi: string
  rettificata: boolean
  motivo_rettifica: string
}

export interface PassaggioBranca {
  id: number
  unita_origine_id: number
  unita_origine: string
  unita_destinazione_id: number
  unita_destinazione: string
  data: string
  data_decisione: string | null
  data_cerimonia: string | null
  stato: StatoPassaggio
  stato_nome: string
  motivo_annullamento: string
  nota_rettifica: string
  persone: PersonaPassaggio[]
  puo_gestire: boolean
}

export interface PassaggiUnita {
  unita: string
  in_uscita: PassaggioBranca[]
  in_entrata: PassaggioBranca[]
  ragazzi: { id: number; nome: string }[]
  destinazioni: { id: number; nome: string }[]
  puo_preparare: boolean
}

export interface PassaggioIn {
  unita_destinazione_id: number
  data: string
  data_decisione: string | null
  data_cerimonia: string | null
  persone: { persona_id: number; sintesi: string }[]
}

export type TipoCompetenza = 'SPECIALITA' | 'BREVETTO' | 'SPECIALITA_SQ' | 'SPECIALITA_LC'
export type StatoCompetenza =
  'PROPOSTO' | 'IN_CORSO' | 'DA_VERIFICARE' | 'RICONOSCIUTO' | 'INTERROTTO'
export type AzioneCompetenza =
  'avvia' | 'proponi_verifica' | 'prosegui' | 'riconosci' | 'interrompi'

export interface Competenza {
  id: number
  tipo: TipoCompetenza
  tipo_nome: string
  codice: string
  nome: string
  stato: StatoCompetenza
  stato_nome: string
  carta: string
  maestro: string
  confronto: string
  collegati: number[]
  avviato_il: string | null
  verifica_proposta: boolean
  riconosciuto: DataParziale | null
  storico: boolean
  distintivo: DataParziale | null
  interrotto_il: string | null
  motivo_interruzione: string
  allegati?: AllegatoPP[]
  /** Inserted by the E/G or their CSQ, waiting for the reparto staff (DEC-524). */
  da_confermare: boolean
  proposta_da: string
  immagine?: string
  da_comunicare?: boolean
  simbolica?: DataParziale | null
}

export interface PostoAzione {
  id: number
  impresa_id: number
  impresa: string
  impresa_livello: string
  persona_id: number
  persona: string
  ruolo: string
  impegno_id: number | null
  verificato_il: string | null
  sede_nome: string
}

export interface VoceCatalogo {
  codice: string
  nome: string
  immagine?: string
}

/** The images of the badges, read from the ScoutShop's site (DEC-557). */
export interface DistintivoSito {
  codice_sito: number
  nome: string
  immagini: { origine: string; piccola: string }[]
}
export interface VoceImmagine {
  chiave: string
  gruppo: string
  nome: string
  stato: 'nuova' | 'cambiata' | 'uguale' | 'resta' | 'manca'
  codice_sito: number | null
  nome_sito: string
  origine: string
  a_mano: boolean
  attuale: string
}
export interface ImmaginiPP {
  con_immagine: number
  totale: number
  lettura: {
    id: number
    avviata_il: string
    finita: boolean
    errore: string
    in_applicazione: boolean
    da_scaricare: number
    scaricate: number
    non_scaricate: string[]
    applicata: boolean
    voci: VoceImmagine[]
    distintivi: DistintivoSito[]
  } | null
}
export interface SceltaImmagine {
  chiave: string
  codice_sito: number | null
  origine: string
}

export interface CataloghiPP {
  specialita: VoceCatalogo[]
  brevetti: VoceCatalogo[]
  specialita_squadriglia: VoceCatalogo[]
  specialita_lc: VoceCatalogo[]
}

export type LivelloImpresa = 'REPARTO' | 'SQUADRIGLIA' | 'ALTA_SQ'

export interface ImpresaEG {
  id: number
  livello: LivelloImpresa
  livello_nome: string
  squadriglia_id: number | null
  squadriglia: string | null
  animale?: AnimaleBreve | null
  titolo: string
  descrizione: string
  dal: string
  al: string | null
  posti: PostoAzione[]
  /** Reparto and Alta Squadriglia: the Consiglio d'impresa (DEC-187). */
  consiglio: { id: number; nome: string }[]
  puo_modificare: boolean
  puo_gestire_posti: boolean
}

export interface ImpreseReparto {
  reparto_id: number
  reparto: string
  imprese: ImpresaEG[]
  squadriglie: {
    id: number
    nome: string
    animale?: AnimaleBreve | null
    competenze: Competenza[]
    individuali: { id: number; testo: string }[]
  }[]
  ragazzi: { id: number; nome: string }[]
  simboli?: SimboliReparto
  puo_gestire: boolean
  /** The staff, or a CSQ for their patrol's imprese. */
  puo_creare: boolean
  sedi: Scelta[]
}

/** A badge conquered (DEC-556): to tell, to receive or received. */
export interface DistintivoPP {
  /** CSQ and VCSQ: the barretta of the role, with the person's id (DEC-560). */
  tipo: 'TAPPA' | 'COMPETENZA' | 'PROMESSA' | 'CSQ' | 'VCSQ'
  id: number
  persona_id: number
  persona: string
  gruppo: string
  nome: string
  immagine: string
  conquistato: DataParziale | null
  da_comunicare: boolean
  simbolica: DataParziale | null
  consegnato: DataParziale | null
  /** The free pieces of the stocks: for the capi, when the ScoutShop orders are on. */
  disponibili: { unita: number; gruppo: number } | null
  dal_deposito: string
}
export type ModoConsegna = 'DEPOSITO' | 'A_MANO' | 'SIMBOLICA'
export interface DistintiviUnita {
  unita_id: number
  unita: string
  branca: string
  puo_gestire: boolean
  con_deposito: boolean
  ragazzi: { id: number; nome: string }[]
  comunicati: DistintivoPP[]
  da_comunicare: DistintivoPP[]
  consegnati: DistintivoPP[]
}
export interface DistintiviSquadriglia {
  squadriglia_id: number
  squadriglia: string
  ragazzi: { id: number; nome: string }[]
  distintivi: DistintivoPP[]
}

export interface SchedaProgressione {
  persona_id: number
  persona: string
  /** What the CSQ reads of the others of the patrol: no tappe, Promessa or other branches
   * (DEC-588). */
  ridotta?: boolean
  periodi: PeriodoBranca[]
  mete: MetaEG[]
  impegni: ImpegnoEG[]
  competenze: Competenza[]
  posti_azione: PostoAzione[]
  punti_strada: PuntoStrada[]
  puo_gestire: boolean
  puo_proporre: boolean
  puo_proporre_verifica: boolean
  /** The E/G or their CSQ: specialità and brevetti for the staff to confirm (DEC-524). */
  puo_proporre_competenza: boolean
  /** The CSQ, for the others of the patrol (DEC-556). */
  segnala?: boolean
  distintivi?: DistintivoPP[]
  sedi: Scelta[]
  tipi_conclusione: Scelta[]
  // L/C (DEC-66, DEC-184, DEC-185).
  ambiente: 'GIUNGLA' | 'BOSCO' | null
  /** The clan whose Carta the person reads (DEC-228). */
  carta_clan_unita: number | null
  stagioni: { id: number; nome: string; stato: StatoStagione }[]
  piccole_orme: { evento: string; inizio: string; fine: string; stato: string }[]
  puo_scrivere_voce: boolean
}

export interface RagazzoSentiero {
  /** The badge of the tappa or momento they are in, if loaded (DEC-559). */
  immagine?: string
  persona_id: number
  persona: string
  sentiero_aperto: boolean
  tappa: string | null
  tappa_dal: DataParziale | null
  distintivo: boolean
  promessa: boolean
  impegni_in_corso: number
  impegni_da_verificare: number
  bozze: number
  mete_aperte: number
  specialita: number
  brevetto: string | null
  da_confermare: number
  /** Badges to hand over, told or not (DEC-556). */
  distintivi?: number
}

export interface SentieroUnita {
  unita: string
  branca: string
  ragazzi: RagazzoSentiero[]
  puo_gestire: boolean
  simboli?: SimboliReparto
}

/** The Sentiero of a patrol's members, for their CSQ (DEC-564). */
export interface SentieroSquadriglia {
  squadriglia_id: number
  squadriglia: string
  ragazzi: {
    persona_id: number
    persona: string
    sentiero_aperto: boolean
    tappa: string | null
    immagine: string
    impegni_in_corso: number
    specialita: number
  }[]
  simboli?: SimboliReparto
}

/** Paths of the writes that may wait in the offline queue (DEC-95). */
export const percorsoNuovoImpegno = (persona: number) =>
  `/api/v1/persone/${persona}/progressione/impegni`
export const percorsoAzione = (tipo: 'mete' | 'impegni', id: number, azione: AzionePercorso) =>
  `/api/v1/progressione/${tipo}/${id}/${azione}`

export const percorsoAzioneCompetenza = (id: number, azione: AzioneCompetenza) =>
  `/api/v1/competenze/${id}/${azione}`

const MESI = [
  'gennaio',
  'febbraio',
  'marzo',
  'aprile',
  'maggio',
  'giugno',
  'luglio',
  'agosto',
  'settembre',
  'ottobre',
  'novembre',
  'dicembre',
]

/** "il 12/03/2025", "a marzo 2025", "nel 2025": a partial date after a verb. */
export function quandoParziale(d: DataParziale | null): string {
  if (!d?.data) return d ? '(data non documentata)' : ''
  const [anno, mese] = d.data.split('-')
  if (d.precisione === 'ANNO') return `nel ${anno}`
  if (d.precisione === 'MESE') return `a ${MESI[Number(mese) - 1]} ${anno}`
  return `il ${testoDataParziale(d)}`
}

/** A partial date as Italians read it: 12/03/2025, 03/2025, 2025 (DEC-70). */
export function testoDataParziale(d: DataParziale | null): string {
  if (!d?.data) return d ? 'data non documentata' : ''
  const [anno, mese, giorno] = d.data.split('-')
  if (d.precisione === 'ANNO') return anno!
  if (d.precisione === 'MESE') return `${mese}/${anno}`
  return `${giorno}/${mese}/${anno}`
}

const bc = (iscrizione: number, resto = '') =>
  `/api/v1/buonacaccia/iscrizioni/${iscrizione}${resto}`
export const fileLiberatoria = (iscrizione: number) => bc(iscrizione, '/liberatoria')
export const fileLiberatoriaFirmata = (iscrizione: number) => bc(iscrizione, '/liberatoria-firmata')
export const fileFotoBC = (iscrizione: number) => bc(iscrizione, '/foto')
export const fileSchedaBC = (iscrizione: number) => bc(iscrizione, '/scheda-pdf')
/** The whole group's census in Excel, for the Comunità Capi (DEC-536). */
export const FILE_CENSIMENTO = '/api/v1/censimento.xlsx'
/** Fees, forms and account of each member in PDF, by unit or for the group (DEC-551). */
export const censimentoPdf = ({ unita, collegata, capi }: RiepilogoCensimento) =>
  '/api/v1/censimento.pdf' +
  (unita === null
    ? capi
      ? '?capi=true'
      : ''
    : `?unita=${unita}${collegata ? '&collegata=true' : ''}`)
export const FILE_PER_BUONASTRADA = '/api/v1/censimento-buonastrada.xlsx'
/** The list to register on BuonaCaccia, for one event or for all of them (DEC-565). */
export const daIscriverePdf = (evento?: number) =>
  `/api/v1/buonacaccia/da-iscrivere.pdf${evento ? `?evento=${evento}` : ''}`
export const fileFormazione = (anno: number) => `/api/v1/buonacaccia/formazione.xlsx?anno=${anno}`

export const PERCORSO_MOVIMENTI = '/api/v1/movimenti'
export const PERCORSO_SPESE_ANTICIPATE = '/api/v1/spese-anticipate'
export const giustificativoMovimento = (id: number) => `/api/v1/movimenti/${id}/giustificativo`
export const giustificativoSpesa = (id: number) => `/api/v1/spese-anticipate/${id}/giustificativo`

export const PERCORSO_PAGAMENTI = '/api/v1/pagamenti'
/** What the PDF list of the group's roles can include (DEC-284). */
export interface OpzioniElencoIncarichi {
  /** `educativo`: for the quick choice of the educational roles or the others (DEC-318). */
  ruoli: { valore: string; nome: string; educativo: boolean }[]
  anni: { valore: string; nome: string }[]
}

/** The PDF list of the group's roles: chosen kinds, grouped by unit or role (DEC-284). */
export function elencoIncarichiPdf(
  ruoli: string[],
  raggruppa: 'unita' | 'incarico',
  anno: string | null,
): string {
  const parametri = new URLSearchParams(ruoli.map((r) => ['ruoli', r]))
  parametri.set('raggruppa', raggruppa)
  if (anno) parametri.set('anno', anno)
  return `/api/v1/gruppo/incarichi/elenco.pdf?${parametri}`
}

/** A totem's image; the one waiting for a capo with `inAttesa` (DEC-416). */
export const immagineTotem = (totem: number, versione: string, inAttesa = false) =>
  `/api/v1/tribu/${totem}/immagine?v=${encodeURIComponent(versione)}${inAttesa ? '&in_attesa=true' : ''}`
export const pdfVoceLibro = (id: number) => `/api/v1/cerimonie/${id}/pdf`
export const allegatoVoceLibro = (id: number) => `/api/v1/allegati-voce/${id}`

/** The waiting list flyer to print (DEC-304): anyone with an account, online. */
export const volantinoListaAttesa = '/api/v1/volantino-lista-attesa.pdf'
export const ricevutaPdf = (pagamento: number) => `/api/v1/pagamenti/${pagamento}/ricevuta.pdf`
export const moduloSanitarioPdf = (persona: number) =>
  `/api/v1/persone/${persona}/sanitarie/modulo.pdf`
export const schedeSanitarieEventoPdf = (evento: number) =>
  `/api/v1/eventi/${evento}/schede-sanitarie.pdf`

/** "12.50" → "12,50 €" */
/** What a receipt says was received: the fees and PayPal's costs (DEC-540). */
export function totaleRicevuta(pagamento: Pick<Pagamento, 'importo' | 'costi_paypal'>): string {
  const centesimi =
    Math.round(Number(pagamento.importo) * 100) +
    Math.round(Number(pagamento.costi_paypal ?? 0) * 100)
  return (centesimi / 100).toFixed(2)
}

export function euro(valore: string | number): string {
  return `${Number(valore).toLocaleString('it-IT', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`
}

export const percorsoSanitarie = (persona: number) => `/api/v1/persone/${persona}/sanitarie`

/** The filters of the bulk invitations, shared by candidates and excluded. */
function queryInviti(unita?: number, tipo?: 'soci' | 'genitori', soloAttivi = false): string {
  const query = new URLSearchParams()
  if (unita) query.set('unita', String(unita))
  if (tipo) query.set('tipo', tipo)
  if (soloAttivi) query.set('solo_attivi', 'true')
  const testo = query.toString()
  return testo ? `?${testo}` : ''
}

export const api = {
  profilo: () => richiesta<Profilo>('/api/v1/io'),
  sito: () => richiesta<Sito>('/api/v1/sito'),
  impostazioni: () => richiesta<Impostazioni>('/api/v1/impostazioni'),
  salvaImpostazioniSito: (dati: ImpostazioniSito) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/sito', { metodo: 'PUT', corpo: dati }),
  salvaTestiScheda: (dati: { dichiarazione: string; consenso: string }) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/scheda-sanitaria', {
      metodo: 'PUT',
      corpo: dati,
    }),
  salvaTestoVolantino: (testo: string) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/volantino-attesa', {
      metodo: 'PUT',
      corpo: { testo },
    }),
  salvaTribu: (descrizione: string, nomeInTribu?: NomeInTribu) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/tribu', {
      metodo: 'PUT',
      corpo: { descrizione, nome_in_tribu: nomeInTribu },
    }),
  salvaEtaBranche: (eta: { lc: number; eg: number; rs: number }) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/eta-branche', { metodo: 'PUT', corpo: eta }),
  etaFuture: (unita?: number) =>
    richiesta<EtaFuture>(`/api/v1/soci/eta-future${unita ? `?unita=${unita}` : ''}`),
  salvaTestoAuguri: (testo: string) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/auguri', { metodo: 'PUT', corpo: { testo } }),
  tribu: () => richiesta<Tribu>('/api/v1/tribu'),
  attivaFunzione: (chiave: string, attiva: boolean) =>
    richiesta<Impostazioni>(`/api/v1/impostazioni/funzioni/${chiave}`, {
      metodo: 'PUT',
      corpo: { attiva },
    }),
  gruppiGoogle: () => richiesta<GruppiGoogle>('/api/v1/gruppi-google'),
  configuraGruppiGoogle: (dominio: string, proprietario: string) =>
    richiesta<GruppiGoogle>('/api/v1/gruppi-google/configurazione', {
      metodo: 'PUT',
      corpo: { dominio, proprietario },
    }),
  controllaGruppiGoogle: () =>
    richiesta<{ ok: boolean; messaggio: string }>('/api/v1/gruppi-google/controlla', {
      metodo: 'POST',
    }),
  salvaPrefissoGoogle: (dati: {
    ambito: string
    unita_id: number | null
    prefisso: string
    liste: string[]
  }) => richiesta<GruppiGoogle>('/api/v1/gruppi-google/prefissi', { metodo: 'PUT', corpo: dati }),
  togliPrefissoGoogle: (id: number) =>
    richiesta<GruppiGoogle>(`/api/v1/gruppi-google/prefissi/${id}`, { metodo: 'DELETE' }),
  anteprimaListaGoogle: (id: number) =>
    richiesta<AnteprimaLista>(`/api/v1/gruppi-google/liste/${id}/anteprima`),
  confermaListaGoogle: (id: number, escono: string[]) =>
    richiesta<GruppiGoogle>(`/api/v1/gruppi-google/liste/${id}/conferma`, {
      metodo: 'POST',
      corpo: { escono },
    }),
  personeGruppiGoogle: () => richiesta<PersonaListe[]>('/api/v1/gruppi-google/persone'),
  scriviIndirizzoGoogle: (persona: number, indirizzo: string) =>
    richiesta<PersonaListe>(`/api/v1/gruppi-google/persone/${persona}`, {
      metodo: 'PUT',
      corpo: { indirizzo },
    }),
  annullaIndirizzoGoogle: (persona: number) =>
    richiesta<PersonaListe>(`/api/v1/gruppi-google/persone/${persona}/in-attesa`, {
      metodo: 'DELETE',
    }),
  confermaIndirizzoListe: (segreto: string) =>
    richiesta<void>('/api/v1/gruppi-google/indirizzo/conferma', {
      metodo: 'POST',
      corpo: { segreto },
    }),
  rimettiInLista: (persona: number, lista: number) =>
    richiesta<PersonaListe>(`/api/v1/gruppi-google/persone/${persona}/liste/${lista}/rimetti`, {
      metodo: 'POST',
      corpo: { richiesto: true },
    }),
  mieListe: () => richiesta<MieListe>('/api/v1/io/gruppi-google'),
  scegliMieListe: (indirizzo: string, riceve: boolean) =>
    richiesta<MieListe>('/api/v1/io/gruppi-google', {
      metodo: 'PUT',
      corpo: { indirizzo, riceve },
    }),
  annullaIndirizzoListe: () =>
    richiesta<MieListe>('/api/v1/io/gruppi-google/in-attesa', { metodo: 'DELETE' }),
  indirizzoListeInBuonaStrada: () =>
    richiesta<MieListe>('/api/v1/io/gruppi-google/buonastrada', { metodo: 'POST' }),
  esciORientraLista: (lista: number, azione: 'esci' | 'rientra') =>
    richiesta<MieListe>(`/api/v1/io/gruppi-google/${lista}/${azione}`, { metodo: 'POST' }),
  gruppiGoogleUnita: (unita: number) =>
    richiesta<ListaGoogleUnita[]>(`/api/v1/unita/${unita}/gruppi-google`),
  babboNatale: () => richiesta<BabboNatale>('/api/v1/babbo-natale'),
  creaScambio: (dati: ScambioIn) =>
    richiesta<ScambioRegali>('/api/v1/babbo-natale/scambi', { metodo: 'POST', corpo: dati }),
  scambio: (id: number) => richiesta<ScambioRegali>(`/api/v1/babbo-natale/scambi/${id}`),
  modificaScambio: (id: number, dati: ScambioIn) =>
    richiesta<ScambioRegali>(`/api/v1/babbo-natale/scambi/${id}`, { metodo: 'PUT', corpo: dati }),
  eliminaScambio: (id: number) =>
    richiesta<void>(`/api/v1/babbo-natale/scambi/${id}`, { metodo: 'DELETE' }),
  candidatiScambio: (id: number) =>
    richiesta<CandidatoScambio[]>(`/api/v1/babbo-natale/scambi/${id}/candidati`),
  partecipantiScambio: (id: number, persone: number[]) =>
    richiesta<ScambioRegali>(`/api/v1/babbo-natale/scambi/${id}/partecipanti`, {
      metodo: 'PUT',
      corpo: { persone },
    }),
  estraiScambio: (id: number) =>
    richiesta<ScambioRegali>(`/api/v1/babbo-natale/scambi/${id}/estrai`, { metodo: 'POST' }),
  aggiungiAlloScambio: (id: number, persona_id: number) =>
    richiesta<ScambioRegali>(`/api/v1/babbo-natale/scambi/${id}/aggiungi`, {
      metodo: 'POST',
      corpo: { persona_id },
    }),
  ritiraDalloScambio: (id: number, persona_id: number) =>
    richiesta<ScambioRegali>(`/api/v1/babbo-natale/scambi/${id}/ritira`, {
      metodo: 'POST',
      corpo: { persona_id },
    }),
  reinviaScambio: (id: number, persone: number[]) =>
    richiesta<{ reinviati: number }>(`/api/v1/babbo-natale/scambi/${id}/reinvia`, {
      metodo: 'POST',
      corpo: { persone },
    }),
  libroCerimonie: () => richiesta<LibroCerimonie>('/api/v1/cerimonie'),
  testiCerimonie: () => richiesta<TestoVoceLibro[]>('/api/v1/cerimonie/testi'),
  voceLibro: (id: number) => richiesta<VoceLibro>(`/api/v1/cerimonie/${id}`),
  aggiungibiliVoci: () => richiesta<PersonaScelta[]>('/api/v1/cerimonie/aggiungibili'),
  segnabiliRegistro: () => richiesta<PersonaScelta[]>('/api/v1/cerimonie/segnabili'),
  segnaPartecipanti: (id: number, persone: number[], data: string) =>
    richiesta<VoceLibro>(`/api/v1/cerimonie/${id}/partecipanti`, {
      metodo: 'POST',
      corpo: { persone, data },
    }),
  togliPartecipante: (id: number, persona: number) =>
    richiesta<VoceLibro>(`/api/v1/cerimonie/${id}/partecipanti/${persona}`, {
      metodo: 'DELETE',
    }),
  anteprimaLettori: (
    condizioni: CondizioneVoce[][],
    aggiunti: number[],
    voce_id?: number,
    di?: { alta_id: number | null },
  ) =>
    richiesta<PersonaScelta[]>('/api/v1/cerimonie/anteprima', {
      metodo: 'POST',
      corpo: { condizioni, aggiunti, voce_id: voce_id ?? null, ...di },
    }),
  creaVoceLibro: (dati: VoceLibroIn) =>
    richiesta<VoceLibro>('/api/v1/cerimonie', { metodo: 'POST', corpo: dati }),
  modificaVoceLibro: (id: number, dati: VoceLibroIn) =>
    richiesta<VoceLibro>(`/api/v1/cerimonie/${id}`, { metodo: 'PUT', corpo: dati }),
  eliminaVoceLibro: (id: number) =>
    richiesta<void>(`/api/v1/cerimonie/${id}`, { metodo: 'DELETE' }),
  caricaAllegatoVoce: (id: number, titolo: string, file: File) =>
    richiesta<VoceLibro>(`/api/v1/cerimonie/${id}/allegati`, {
      metodo: 'POST',
      corpo: conFile({ titolo }, file),
    }),
  togliAllegatoVoce: (id: number) =>
    richiesta<VoceLibro>(allegatoVoceLibro(id), { metodo: 'DELETE' }),
  approvaImmagineTotem: (totem: number) =>
    richiesta<TotemTribu>(`/api/v1/tribu/${totem}/immagine/approva`, { metodo: 'POST' }),
  rifiutaImmagineTotem: (totem: number, motivo: string) =>
    richiesta<TotemTribu>(`/api/v1/tribu/${totem}/immagine/rifiuta`, {
      metodo: 'POST',
      corpo: { motivo },
    }),
  togliImmagineTotem: (totem: number, motivo: string) =>
    richiesta<TotemTribu>(`/api/v1/tribu/${totem}/immagine/togli`, {
      metodo: 'POST',
      corpo: { motivo },
    }),
  uscita: (persona: number) => richiesta<UscitaGruppo>(`/api/v1/persone/${persona}/uscita`),
  registraUscita: (persona: number, data: string, quote: number[]) =>
    richiesta<UscitaGruppo>(`/api/v1/persone/${persona}/uscita`, {
      metodo: 'POST',
      corpo: { data, quote },
    }),
  annullaUscita: (persona: number) =>
    richiesta<UscitaGruppo>(`/api/v1/persone/${persona}/uscita/annulla`, { metodo: 'POST' }),
  totemPersona: (persona: number) => richiesta<TotemPersona>(`/api/v1/persone/${persona}/totem`),
  assegnaTotem: (persona: number, nome: string) =>
    richiesta<TotemPersona>(`/api/v1/persone/${persona}/totem`, {
      metodo: 'PUT',
      corpo: { nome },
    }),
  modificaTotem: (persona: number, attiva: boolean) =>
    richiesta<TotemPersona>(`/api/v1/persone/${persona}/totem/modifica`, {
      metodo: 'PUT',
      corpo: { attiva },
    }),
  caricaImmagineTotem: (persona: number, file: Blob) => {
    const corpo = new FormData()
    corpo.append('file', file, 'totem.jpg')
    return richiesta<TotemPersona>(`/api/v1/persone/${persona}/totem/immagine`, {
      metodo: 'POST',
      corpo,
    })
  },
  modelliEmail: () => richiesta<ModelloEmailBreve[]>('/api/v1/impostazioni/email'),
  modelloEmail: (chiave: string) =>
    richiesta<ModelloEmail>(`/api/v1/impostazioni/email/${encodeURIComponent(chiave)}`),
  salvaModelloEmail: (chiave: string, dati: { oggetto: string; corpo: string }) =>
    richiesta<ModelloEmail>(`/api/v1/impostazioni/email/${encodeURIComponent(chiave)}`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  ripristinaModelloEmail: (chiave: string) =>
    richiesta<ModelloEmail>(`/api/v1/impostazioni/email/${encodeURIComponent(chiave)}`, {
      metodo: 'DELETE',
    }),
  anteprimaModelloEmail: (chiave: string, dati: { oggetto: string; corpo: string }) =>
    richiesta<AnteprimaEmail>(
      `/api/v1/impostazioni/email/${encodeURIComponent(chiave)}/anteprima`,
      { metodo: 'POST', corpo: dati },
    ),
  manutenzione: (attiva: boolean, messaggio: string) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/manutenzione', {
      metodo: 'PUT',
      corpo: { attiva, messaggio },
    }),
  blocchiAccesso: () => richiesta<BloccoAccesso[]>('/api/v1/impostazioni/blocchi-accesso'),
  sbloccaAccesso: (blocco: Pick<BloccoAccesso, 'tipo' | 'valore'>) =>
    richiesta<BloccoAccesso[]>('/api/v1/impostazioni/blocchi-accesso/sblocca', {
      metodo: 'POST',
      corpo: { tipo: blocco.tipo, valore: blocco.valore },
    }),
  destinatariEmail: (gruppi: { capi: boolean; genitori: boolean; ragazzi: boolean }) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/destinatari-email', {
      metodo: 'PUT',
      corpo: gruppi,
    }),
  salvaSmtp: (dati: SmtpIn) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/smtp', { metodo: 'PUT', corpo: dati }),
  collegaGmail: () =>
    richiesta<{ url: string }>('/api/v1/impostazioni/gmail/collega', { metodo: 'POST' }),
  scollegaGmail: () =>
    richiesta<Impostazioni>('/api/v1/impostazioni/gmail/scollega', { metodo: 'POST' }),
  salvaCodaEmail: (dati: { blocco: number; pausa_minuti: number; massimo_giorno: number }) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/coda-email', { metodo: 'PUT', corpo: dati }),
  riprovaCodaEmail: () =>
    richiesta<Impostazioni>('/api/v1/impostazioni/coda-email/riprova', { metodo: 'POST' }),
  accountPiattaforma: (cerca = '') =>
    richiesta<AccountPiattaforma[]>(
      `/api/v1/amministrazione/account${cerca ? `?cerca=${encodeURIComponent(cerca)}` : ''}`,
    ),
  azioneAccount: (id: number, tipo: TipoAzioneAccount, motivo: string, email = '') =>
    richiesta<AccountPiattaforma[]>(`/api/v1/amministrazione/account/${id}`, {
      metodo: 'POST',
      corpo: { tipo, motivo, email },
    }),
  linkPassword: (id: number, motivo: string) =>
    richiesta<{ link: string; scadenza: string }>(
      `/api/v1/amministrazione/account/${id}/link-password`,
      { metodo: 'POST', corpo: { motivo } },
    ),
  azioniAccount: () => richiesta<AzioneAccountFatta[]>('/api/v1/amministrazione/account-azioni'),
  provaSmtp: () =>
    richiesta<{ inviata_a: string }>('/api/v1/impostazioni/smtp/prova', { metodo: 'POST' }),
  emailDiProva: (attiva: boolean) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/email-di-prova', {
      metodo: 'PUT',
      corpo: { attiva },
    }),
  unita: (tutte = false) => richiesta<Unita[]>(`/api/v1/unita${tutte ? '?tutte=true' : ''}`),
  dettaglioUnita: (id: number) => richiesta<UnitaDettaglio>(`/api/v1/unita/${id}`),
  nominaFiamma: (unita: number, persona_id: number | null) =>
    richiesta<UnitaDettaglio>(`/api/v1/unita/${unita}/fiamma`, {
      metodo: 'PUT',
      corpo: { persona_id },
    }),
  creaUnita: (dati: UnitaIn) => richiesta<Unita>('/api/v1/unita', { metodo: 'POST', corpo: dati }),
  modificaUnita: (id: number, dati: UnitaIn) =>
    richiesta<Unita>(`/api/v1/unita/${id}`, { metodo: 'PUT', corpo: dati }),
  eliminaUnita: (id: number) => richiesta<void>(`/api/v1/unita/${id}`, { metodo: 'DELETE' }),
  unisciCasse: (id: number) =>
    richiesta<Unita>(`/api/v1/unita/${id}/casse-unite`, { metodo: 'POST' }),
  dividiCasse: (id: number) =>
    richiesta<Unita>(`/api/v1/unita/${id}/casse-unite`, { metodo: 'DELETE' }),
  creaSquadriglia: (unita: number, dati: { animale_id?: number; sesso: string }) =>
    richiesta<Squadriglia>(`/api/v1/unita/${unita}/squadriglie`, { metodo: 'POST', corpo: dati }),
  modificaSquadriglia: (id: number, dati: { animale_id?: number; sesso: string }) =>
    richiesta<Squadriglia>(`/api/v1/squadriglie/${id}`, { metodo: 'PUT', corpo: dati }),
  scegliAnimaleSquadriglia: (id: number, animale_id: number) =>
    richiesta<Squadriglia>(`/api/v1/squadriglie/${id}/animale`, {
      metodo: 'POST',
      corpo: { animale_id },
    }),
  archiviaSquadriglia: (id: number) =>
    richiesta<Squadriglia>(`/api/v1/squadriglie/${id}/archivia`, { metodo: 'POST' }),
  bozzeSquadriglie: (unita: number) =>
    richiesta<{ aperta: BozzaSquadriglie | null; applicata: BozzaSquadriglie | null }>(
      `/api/v1/unita/${unita}/bozza-squadriglie`,
    ),
  creaBozzaSquadriglie: (unita: number, data_inizio: string) =>
    richiesta<BozzaSquadriglie>(`/api/v1/unita/${unita}/bozza-squadriglie`, {
      metodo: 'POST',
      corpo: { data_inizio },
    }),
  bozzaSquadriglie: (id: number) => richiesta<BozzaSquadriglie>(`/api/v1/bozze-squadriglie/${id}`),
  impostaBozza: (
    id: number,
    dati: { data_inizio: string; visibile_ai_capi_squadriglia: boolean },
  ) =>
    richiesta<BozzaSquadriglie>(`/api/v1/bozze-squadriglie/${id}`, { metodo: 'PUT', corpo: dati }),
  scartaBozza: (id: number) =>
    richiesta<void>(`/api/v1/bozze-squadriglie/${id}`, { metodo: 'DELETE' }),
  nuovaSquadrigliaInBozza: (
    id: number,
    dati: { unita_id: number; animale_id: number | null; sesso: string },
  ) =>
    richiesta<BozzaSquadriglie>(`/api/v1/bozze-squadriglie/${id}/squadriglie`, {
      metodo: 'POST',
      corpo: dati,
    }),
  togliSquadrigliaDaBozza: (id: number, posto: number) =>
    richiesta<BozzaSquadriglie>(`/api/v1/bozze-squadriglie/${id}/squadriglie/${posto}`, {
      metodo: 'DELETE',
    }),
  guideInBozza: (
    id: number,
    posto: number,
    dati: { capo_id: number | null; vice_id: number | null },
  ) =>
    richiesta<BozzaSquadriglie>(`/api/v1/bozze-squadriglie/${id}/squadriglie/${posto}/guide`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  spostaInBozza: (id: number, persona: number, squadriglia_id: number | null) =>
    richiesta<BozzaSquadriglie>(`/api/v1/bozze-squadriglie/${id}/membri/${persona}`, {
      metodo: 'PUT',
      corpo: { squadriglia_id },
    }),
  equiparaInBozza: (id: number, persona: number, equiparato: boolean) =>
    richiesta<BozzaSquadriglie>(`/api/v1/bozze-squadriglie/${id}/membri/${persona}/equiparato`, {
      metodo: 'PUT',
      corpo: { equiparato },
    }),
  segnaRsInBozza: (id: number, persona: number, passa: boolean) =>
    richiesta<BozzaSquadriglie>(`/api/v1/bozze-squadriglie/${id}/membri/${persona}/rs`, {
      metodo: 'PUT',
      corpo: { passa },
    }),
  applicaBozza: (id: number) =>
    richiesta<BozzaSquadriglie>(`/api/v1/bozze-squadriglie/${id}/applica`, { metodo: 'POST' }),
  annullaBozza: (id: number) =>
    richiesta<BozzaSquadriglie>(`/api/v1/bozze-squadriglie/${id}/annulla`, { metodo: 'POST' }),
  storiaSquadriglie: () => richiesta<StoriaReparto[]>('/api/v1/storia-squadriglie'),
  squadriglieArchiviate: (unita: number) =>
    richiesta<SquadrigliaArchiviata[]>(`/api/v1/unita/${unita}/squadriglie-archiviate`),
  incarichiDiGruppo: () => richiesta<IncarichiGruppo>('/api/v1/gruppo/incarichi'),
  criteriPubblici: () => richiesta<CriteriPubblici>('/api/v1/criteri-ammissione/pubblici'),
  gestioneCriteri: () => richiesta<GestioneCriteri>('/api/v1/criteri-ammissione'),
  nuovaVersioneCriteri: (dati: NuovaVersioneCriteri) =>
    richiesta<VersioneCriteri>('/api/v1/criteri-ammissione', { metodo: 'POST', corpo: dati }),
  eliminaVersioneCriteri: (id: number) =>
    richiesta<void>(`/api/v1/criteri-ammissione/${id}`, { metodo: 'DELETE' }),
  animali: () => richiesta<ElencoAnimali>('/api/v1/animali'),
  animaliInUso: () => richiesta<string[]>('/api/v1/animali/in-uso'),
  creaAnimale: (dati: AnimaleIn) =>
    richiesta<AnimaleSquadriglia>('/api/v1/animali', { metodo: 'POST', corpo: dati }),
  modificaAnimale: (id: number, dati: AnimaleIn) =>
    richiesta<AnimaleSquadriglia>(`/api/v1/animali/${id}`, { metodo: 'PUT', corpo: dati }),
  eliminaAnimale: (id: number) => richiesta<void>(`/api/v1/animali/${id}`, { metodo: 'DELETE' }),
  caricaImmagineAnimale: (id: number, file: File) => {
    const corpo = new FormData()
    corpo.append('file', file)
    return richiesta<AnimaleSquadriglia>(`/api/v1/animali/${id}/immagine`, {
      metodo: 'POST',
      corpo,
    })
  },
  schedaIncarichi: () => richiesta<SchedaIncarichi>('/api/v1/gruppo/scheda-incarichi'),
  creaTipoIncarico: (dati: TipoIncaricoIn) =>
    richiesta<TipoIncarico>('/api/v1/gruppo/tipi-incarico', { metodo: 'POST', corpo: dati }),
  modificaTipoIncarico: (id: number, dati: TipoIncaricoIn) =>
    richiesta<TipoIncarico>(`/api/v1/gruppo/tipi-incarico/${id}`, { metodo: 'PUT', corpo: dati }),
  eliminaTipoIncarico: (id: number) =>
    richiesta<void>(`/api/v1/gruppo/tipi-incarico/${id}`, { metodo: 'DELETE' }),
  opzioniElencoIncarichi: () =>
    richiesta<OpzioniElencoIncarichi>('/api/v1/gruppo/incarichi/elenco'),
  /** `presbiteri`: only who may be assistente ecclesiastico (DEC-296). */
  capi: (presbiteri = false) =>
    richiesta<PersonaBreve[]>(`/api/v1/capi${presbiteri ? '?presbiteri=true' : ''}`),
  aggiungiMembro: (squadriglia: number, persona: number) =>
    richiesta<Membro>(`/api/v1/squadriglie/${squadriglia}/membri`, {
      metodo: 'POST',
      corpo: { persona_id: persona },
    }),
  equiparaCsq: (membro: number, attiva: boolean) =>
    richiesta<Membro>(`/api/v1/membri-squadriglia/${membro}/equiparazione`, {
      metodo: 'PUT',
      corpo: { attiva },
    }),
  togliMembro: (id: number) =>
    richiesta<{ id: number; rimosso: boolean }>(`/api/v1/membri-squadriglia/${id}/termina`, {
      metodo: 'POST',
    }),
  deroghe: (persona: number) =>
    richiesta<DerogheSquadriglia>(`/api/v1/persone/${persona}/deroghe-squadriglia`),
  registraDeroga: (persona: number, dati: NuovaDeroga) =>
    richiesta<Deroga>(`/api/v1/persone/${persona}/deroghe-squadriglia`, {
      metodo: 'POST',
      corpo: dati,
    }),
  revocaDeroga: (id: number) =>
    richiesta<Deroga>(`/api/v1/deroghe-squadriglia/${id}/revoca`, { metodo: 'POST' }),
  miaSquadriglia: () => richiesta<MiaSquadriglia[]>('/api/v1/mia-squadriglia'),
  ordineDelGiorno: (evento: number) =>
    richiesta<OrdineDelGiorno>(`/api/v1/eventi/${evento}/ordine-del-giorno`),
  scriviOrdineDelGiorno: (evento: number, testo: string) =>
    richiesta<OrdineDelGiorno>(`/api/v1/eventi/${evento}/ordine-del-giorno`, {
      metodo: 'PUT',
      corpo: { testo },
    }),
  verbale: (evento: number, testo = false) =>
    richiesta<Verbale>(`/api/v1/eventi/${evento}/verbale${testo ? '?testo=true' : ''}`),
  scriviVerbale: (evento: number, testo: string) =>
    richiesta<Verbale>(`/api/v1/eventi/${evento}/verbale`, { metodo: 'PUT', corpo: { testo } }),
  anteprimaVerbale: (evento: number, testo: string) =>
    richiesta<{ testo: string; mancanti: string[] }>(`/api/v1/eventi/${evento}/verbale/anteprima`, {
      metodo: 'POST',
      corpo: { testo },
    }),
  indicaRedattore: (evento: number, persona_id: number | null) =>
    richiesta<Verbale>(`/api/v1/eventi/${evento}/verbale/redattore`, {
      metodo: 'PUT',
      corpo: { persona_id },
    }),
  verbaleNonPrevisto: (evento: number, non_previsto: boolean) =>
    richiesta<Verbale>(`/api/v1/eventi/${evento}/verbale/non-previsto`, {
      metodo: 'PUT',
      corpo: { non_previsto },
    }),
  verbaleDefinitivo: (evento: number) =>
    richiesta<Verbale>(`/api/v1/eventi/${evento}/verbale/definitivo`, { metodo: 'POST' }),
  riapriVerbale: (evento: number, motivo: string) =>
    richiesta<Verbale>(`/api/v1/eventi/${evento}/verbale/riapri`, {
      metodo: 'POST',
      corpo: { motivo },
    }),
  nuovoAllegatoVerbale: (evento: number, nome: string, dimensione: number) =>
    richiesta<{ id: number }>(`/api/v1/eventi/${evento}/verbale/allegati`, {
      metodo: 'POST',
      corpo: { nome, dimensione },
    }),
  pezzoAllegatoVerbale: (id: number, inizio: number, pezzo: Blob) => {
    const corpo = new FormData()
    corpo.append('inizio', String(inizio))
    corpo.append('file', pezzo, 'pezzo')
    return richiesta<{ ricevuti: number; completo: boolean }>(
      `/api/v1/allegati-verbale/${id}/pezzo`,
      { metodo: 'POST', corpo },
    )
  },
  caricheVerbale: (evento: number, presidente_id: number | null, segretari_ids: number[]) =>
    richiesta<Verbale>(`/api/v1/eventi/${evento}/verbale/cariche`, {
      metodo: 'PUT',
      corpo: { presidente_id, segretari_ids },
    }),
  verbali: (anno?: number) =>
    richiesta<ElencoVerbali>(`/api/v1/verbali${anno ? `?anno=${anno}` : ''}`),
  verbaliMancanti: () =>
    richiesta<{ id: number; titolo: string; inizio: string }[]>('/api/v1/verbali-mancanti'),
  indicaPresenze: (evento: number, persona_id: number | null) =>
    richiesta<Convocazione>(`/api/v1/eventi/${evento}/convocazione/presenze`, {
      metodo: 'PUT',
      corpo: { persona_id },
    }),
  convocazione: (evento: number) =>
    richiesta<Convocazione>(`/api/v1/eventi/${evento}/convocazione`),
  inviaConvocazione: (evento: number) =>
    richiesta<Convocazione>(`/api/v1/eventi/${evento}/convocazione/invia`, { metodo: 'POST' }),
  nuovoAllegatoConvocazione: (evento: number, nome: string, dimensione: number) =>
    richiesta<{ id: number }>(`/api/v1/eventi/${evento}/convocazione/allegati`, {
      metodo: 'POST',
      corpo: { nome, dimensione },
    }),
  statoPush: (endpoint = '') =>
    richiesta<StatoPush>(
      `/api/v1/push${endpoint ? `?endpoint=${encodeURIComponent(endpoint)}` : ''}`,
    ),
  scegliPreferenzePush: (corpo: PreferenzePush) =>
    richiesta<PreferenzePush>('/api/v1/push/preferenze', { metodo: 'PUT', corpo }),
  iscriviPush: (corpo: { endpoint: string; p256dh: string; auth: string }) =>
    richiesta<null>('/api/v1/push/iscrizioni', { metodo: 'POST', corpo }),
  provaPush: () => richiesta<EsitoProvaPush[]>('/api/v1/push/prova', { metodo: 'POST' }),
  togliPush: (endpoint: string) =>
    richiesta<null>('/api/v1/push/iscrizioni/togli', { metodo: 'POST', corpo: { endpoint } }),
  progettoCapo: (persona: number) =>
    richiesta<ProgettoCapo>(`/api/v1/persone/${persona}/progetto-capo`),
  nuovoProgettoCapo: (persona: number, corpo: FormData) =>
    richiesta<ProgettoCapo>(`/api/v1/persone/${persona}/progetto-capo`, { metodo: 'POST', corpo }),
  testoProgettoCapo: (id: number) =>
    richiesta<{ testo: string }>(`/api/v1/progetti-capo/${id}/testo`),
  togliProgettoCapo: (id: number) =>
    richiesta<ProgettoCapo>(`/api/v1/progetti-capo/${id}`, { metodo: 'DELETE' }),
  download: () => richiesta<Download>('/api/v1/download'),
  aChiRivolgersi: () => richiesta<ARivolgersi>('/api/v1/a-chi-rivolgersi'),
  censimento: () => richiesta<Censimento>('/api/v1/censimento'),
  documentiDaVerificare: () => richiesta<DocumentiDaVerificare>('/api/v1/documenti-da-verificare'),
  stimaPaypal: (importo: number) =>
    richiesta<StimaPaypal>(`/api/v1/quote/stima-paypal?importo=${importo.toFixed(2)}`),
  salvaCensimento: (righe: ModificaCensimento[]) =>
    richiesta<Censimento>('/api/v1/censimento', { metodo: 'PUT', corpo: { righe } }),
  salvaTutela: (testo: string, documento: number | null) =>
    richiesta<Impostazioni>('/api/v1/impostazioni/tutela', {
      metodo: 'PUT',
      corpo: { testo, documento },
    }),
  caricaDocumento: (corpo: FormData) =>
    richiesta<DocumentoDownload>('/api/v1/documenti', { metodo: 'POST', corpo }),
  modificaDocumento: (id: number, corpo: FormData) =>
    richiesta<DocumentoDownload>(`/api/v1/documenti/${id}`, { metodo: 'POST', corpo }),
  eliminaDocumento: (id: number) =>
    richiesta<null>(`/api/v1/documenti/${id}`, { metodo: 'DELETE' }),
  nuovaVersionePeg: (corpo: FormData) =>
    richiesta<VersionePeg>('/api/v1/peg/versioni', { metodo: 'POST', corpo }),
  eliminaVersionePeg: (id: number) =>
    richiesta<null>(`/api/v1/peg/versioni/${id}`, { metodo: 'DELETE' }),
  testoVersionePeg: (id: number) =>
    richiesta<{ testo: string }>(`/api/v1/peg/versioni/${id}/testo`),
  pegInRedazione: (in_redazione: boolean) =>
    richiesta<null>('/api/v1/peg/in-redazione', { metodo: 'PUT', corpo: { in_redazione } }),
  pegPubblico: () => richiesta<PegPubblico>('/api/v1/peg/pubblico'),
  convocazioneModello: (evento: number) =>
    richiesta<ConvocazioneModello>(`/api/v1/eventi/${evento}/convocazione/modello`),
  salvaConvocazioneModello: (evento: number, corpo: DatiConvocazione) =>
    richiesta<ConvocazioneModello>(`/api/v1/eventi/${evento}/convocazione/modello`, {
      metodo: 'PUT',
      corpo,
    }),
  verbaleModello: (evento: number) =>
    richiesta<VerbaleModello>(`/api/v1/eventi/${evento}/verbale/modello`),
  salvaVerbaleModello: (evento: number, corpo: DatiVerbaleAssemblea) =>
    richiesta<VerbaleModello>(`/api/v1/eventi/${evento}/verbale/modello`, {
      metodo: 'PUT',
      corpo,
    }),
  verbaliCollegati: (evento: number) =>
    richiesta<{
      collegati: VerbaleCollegato[]
      da_aggiungere: string[]
      candidati_capi_gruppo: PersonaBreve[]
    }>(`/api/v1/eventi/${evento}/verbali-collegati`),
  verbaleCollegato: (evento: number, tipo: string) =>
    richiesta<VerbaleCollegato>(`/api/v1/eventi/${evento}/verbali-collegati/${tipo}`),
  salvaCapiGruppo: (evento: number, corpo: DatiCapiGruppo) =>
    richiesta<VerbaleCollegato>(`/api/v1/eventi/${evento}/verbali-collegati/CAPI_GRUPPO`, {
      metodo: 'PUT',
      corpo,
    }),
  verbaleCollegatoDefinitivo: (evento: number, tipo: string) =>
    richiesta<VerbaleCollegato>(`/api/v1/eventi/${evento}/verbali-collegati/${tipo}/definitivo`, {
      metodo: 'POST',
    }),
  riapriVerbaleCollegato: (evento: number, tipo: string, motivo: string) =>
    richiesta<VerbaleCollegato>(`/api/v1/eventi/${evento}/verbali-collegati/${tipo}/riapri`, {
      metodo: 'POST',
      corpo: { motivo },
    }),
  togliVerbaleCollegato: (evento: number, tipo: string) =>
    richiesta<null>(`/api/v1/eventi/${evento}/verbali-collegati/${tipo}`, { metodo: 'DELETE' }),
  togliAllegatoVerbale: (id: number) =>
    richiesta<null>(`/api/v1/allegati-verbale/${id}`, { metodo: 'DELETE' }),
  incarichiSquadriglia: (squadriglia: number) =>
    richiesta<IncarichiDiSquadriglia>(`/api/v1/squadriglie/${squadriglia}/incarichi`),
  incarichiSquadrigliaDi: (persona: number) =>
    richiesta<IncarichiDiSquadriglia>(`/api/v1/persone/${persona}/incarichi-squadriglia`),
  telefonoSquadriglia: (persona: number) =>
    richiesta<ImpostazioneTelefono>(`/api/v1/persone/${persona}/telefono-squadriglia`),
  impostaTelefonoSquadriglia: (
    persona: number,
    dati: { genitore_id: number | null; per_tutti_i_figli: boolean; nascosto: boolean },
  ) =>
    richiesta<ImpostazioneTelefono>(`/api/v1/persone/${persona}/telefono-squadriglia`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  codiciIscrizione: (unita: number) =>
    richiesta<{ puo_creare: boolean; codici: CodiceIscrizione[] }>(
      `/api/v1/unita/${unita}/codici-iscrizione`,
    ),
  creaCodiceIscrizione: (unita: number, dati: { tipo: string; scadenza: string }) =>
    richiesta<CodiceIscrizione>(`/api/v1/unita/${unita}/codici-iscrizione`, {
      metodo: 'POST',
      corpo: dati,
    }),
  disattivaCodice: (id: number) =>
    richiesta<CodiceIscrizione>(`/api/v1/codici-iscrizione/${id}/disattiva`, { metodo: 'POST' }),
  infoCodice: (codice: string) =>
    richiesta<InfoCodice>(`/api/v1/iscrizione/${encodeURIComponent(codice)}`),
  chiediIscrizione: (codice: string, dati: DatiIscrizione) =>
    richiesta<{ serve_account: boolean; richiesta_id: number | null }>(
      `/api/v1/iscrizione/${encodeURIComponent(codice)}`,
      { metodo: 'POST', corpo: dati },
    ),
  mieIscrizioni: () => richiesta<RichiestaIscrizione[]>('/api/v1/mie-iscrizioni'),
  iscrizioniDaDecidere: (tutte = false) =>
    richiesta<RichiestaIscrizione[]>(`/api/v1/iscrizioni${tutte ? '?tutte=true' : ''}`),
  approvaIscrizione: (id: number, scadenza: string, delibera_id: number | null = null) =>
    richiesta<RichiestaIscrizione>(`/api/v1/iscrizioni/${id}/approva`, {
      metodo: 'POST',
      corpo: { scadenza_completamento: scadenza, delibera_id },
    }),
  collegaGenitoreIscrizione: (id: number, ruolo: PersonaTrovata['ruolo']) =>
    richiesta<RichiestaIscrizione>(`/api/v1/iscrizioni/${id}/collega-genitore`, {
      metodo: 'POST',
      corpo: { ruolo },
    }),
  /** The Co.Ca. meetings, latest first (DEC-480). */
  riunioniCoca: () =>
    richiesta<{ id: number; titolo: string; inizio: string }[]>('/api/v1/iscrizioni/riunioni-coca'),
  inOrdineDelGiorno: (id: number, riunione_id: number) =>
    richiesta<null>(`/api/v1/iscrizioni/${id}/ordine-del-giorno`, {
      metodo: 'POST',
      corpo: { riunione_id },
    }),
  completamento: (id: number) =>
    richiesta<Completamento & { richiesta: RichiestaIscrizione }>(
      `/api/v1/iscrizioni/${id}/completamento`,
    ),
  completa: (id: number, dati: Completamento) =>
    richiesta<Completamento & { richiesta: RichiestaIscrizione }>(
      `/api/v1/iscrizioni/${id}/completamento`,
      { metodo: 'PUT', corpo: dati },
    ),
  modulistica: () =>
    richiesta<{ puo_gestire: boolean; moduli: ModuloVuoto[] }>('/api/v1/modulistica'),
  moduliPrivacy: () => richiesta<ModuloPrivacy[]>('/api/v1/privacy/moduli'),
  senzaPrivacy: () => richiesta<SenzaPrivacy[]>('/api/v1/privacy/elenco'),
  scadenzaPrivacy: () => richiesta<ScadenzaPrivacy>('/api/v1/privacy/scadenza'),
  fissaScadenzaPrivacy: (data: string | null) =>
    richiesta<ScadenzaPrivacy>('/api/v1/privacy/scadenza', { metodo: 'PUT', corpo: { data } }),
  promemoriaPrivacy: (persone: number[]) =>
    richiesta<{ inviate: number; senza_indirizzo: string[] }>('/api/v1/privacy/promemoria', {
      metodo: 'POST',
      corpo: { persone },
    }),
  privacyPersona: (persona: number) =>
    richiesta<PrivacyPersona>(`/api/v1/persone/${persona}/privacy`),
  caricaPrivacyFirmata: (persona: number, file: File[]) => {
    const dati = new FormData()
    for (const f of file) dati.append('file', f)
    return richiesta<PrivacyPersona>(`/api/v1/persone/${persona}/privacy/firmata`, {
      metodo: 'POST',
      corpo: dati,
    })
  },
  verificaPrivacy: (
    firmata: number,
    dati: {
      valida: boolean
      motivo?: string
      consenso_foto?: boolean | null
      consenso_commerciale?: boolean | null
    },
  ) =>
    richiesta<PrivacyPersona>(`/api/v1/privacy/firmate/${firmata}/verifica`, {
      metodo: 'POST',
      corpo: dati,
    }),
  caricaModuloPrivacy: (tipo: string, file: File) =>
    richiesta<ModuloPrivacy>(`/api/v1/privacy/moduli/${tipo}`, {
      metodo: 'POST',
      corpo: conFile({}, file),
    }),
  moduloPrivacyDellApp: (tipo: string) =>
    richiesta<ModuloPrivacy>(`/api/v1/privacy/moduli/${tipo}`, { metodo: 'DELETE' }),
  caricaModulo: (titolo: string, file: File) =>
    richiesta<ModuloVuoto>('/api/v1/modulistica', {
      metodo: 'POST',
      corpo: conFile({ titolo }, file),
    }),
  attivaModulo: (id: number, attivo: boolean) =>
    richiesta<ModuloVuoto>(`/api/v1/modulistica/${id}/attivo`, {
      metodo: 'POST',
      corpo: { attivo },
    }),
  moduliFirmati: (iscrizione: number) =>
    richiesta<ModuliFirmati>(`/api/v1/iscrizioni/${iscrizione}/moduli`),
  caricaModuloFirmato: (iscrizione: number, file: File) =>
    richiesta<ModuliFirmati>(`/api/v1/iscrizioni/${iscrizione}/moduli`, {
      metodo: 'POST',
      corpo: conFile({}, file),
    }),
  togliModuloFirmato: (id: number) =>
    richiesta<ModuliFirmati>(`/api/v1/moduli-firmati/${id}`, { metodo: 'DELETE' }),
  verificaModuli: (iscrizione: number, consensi: Consensi) =>
    richiesta<RichiestaIscrizione>(`/api/v1/iscrizioni/${iscrizione}/verifica-moduli`, {
      metodo: 'POST',
      corpo: consensi,
    }),
  iscrizioniBuonaStrada: () => richiesta<DaInserire[]>('/api/v1/iscrizioni-buonastrada'),
  segnaInserita: (id: number) =>
    richiesta<RichiestaIscrizione>(`/api/v1/iscrizioni/${id}/inserita`, { metodo: 'POST' }),
  rifiutaIscrizione: (id: number, motivo: string, delibera_id: number | null = null) =>
    richiesta<RichiestaIscrizione>(`/api/v1/iscrizioni/${id}/rifiuta`, {
      metodo: 'POST',
      corpo: { motivo, delibera_id },
    }),
  visibilitaGenitori: (persona: number) =>
    richiesta<VisibilitaGenitori>(`/api/v1/persone/${persona}/visibilita-genitori`),
  scegliVisibilitaGenitori: (persona: number, dati: SceltaVisibilita) =>
    richiesta<VisibilitaGenitori>(`/api/v1/persone/${persona}/visibilita-genitori`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  richiesteDiritti: () => richiesta<RichiestaDiritti[]>('/api/v1/richieste-diritti'),
  registraRichiesta: (dati: NuovaRichiesta) =>
    richiesta<RichiestaDiritti>('/api/v1/richieste-diritti', { metodo: 'POST', corpo: dati }),
  aggiornaRichiesta: (
    id: number,
    dati: { inoltrata_nazionale_il?: string | null; evasa_il?: string | null },
  ) =>
    richiesta<RichiestaDiritti>(`/api/v1/richieste-diritti/${id}`, {
      metodo: 'PATCH',
      corpo: dati,
    }),
  fascicolo: (persona: number) => richiesta<Fascicolo>(`/api/v1/persone/${persona}/fascicolo`),
  vociRiservate: (persona: number) =>
    richiesta<VoceRiservata[]>(`/api/v1/persone/${persona}/fascicolo/riservate`),
  anteprimaCancellazione: (persona: number) =>
    richiesta<AnteprimaCancellazione>(`/api/v1/persone/${persona}/cancellazione`),
  cancella: (persona: number, cognome: string) =>
    richiesta<AnteprimaCancellazione>(`/api/v1/persone/${persona}/cancellazione`, {
      metodo: 'POST',
      corpo: { cognome },
    }),
  correzioniPersona: (persona: number) =>
    richiesta<SchedaCorrezioni>(`/api/v1/persone/${persona}/correzioni`),
  correggi: (
    persona: number,
    dati: { campo: string; valore: string; modulo_firmato_il?: string },
  ) =>
    richiesta<SchedaCorrezioni>(`/api/v1/persone/${persona}/correzioni`, {
      metodo: 'POST',
      corpo: dati,
    }),
  correzioni: (aperte = true) =>
    richiesta<CorrezioneElenco[]>(`/api/v1/correzioni${aperte ? '' : '?aperte=false'}`),
  inoltraCorrezione: (id: number) =>
    richiesta<CorrezioneElenco>(`/api/v1/correzioni/${id}/inoltra`, { metodo: 'POST' }),
  scartaCorrezione: (id: number, motivo: string) =>
    richiesta<CorrezioneElenco>(`/api/v1/correzioni/${id}/scarta`, {
      metodo: 'POST',
      corpo: { motivo },
    }),
  nomina: (dati: { persona_id: number; ruolo: string } & DoveIncarico) =>
    richiesta<Incarico>('/api/v1/incarichi', { metodo: 'POST', corpo: dati }),
  terminaIncarico: (id: number) =>
    richiesta<{ id: number; rimosso: boolean }>(`/api/v1/incarichi/${id}/termina`, {
      metodo: 'POST',
      corpo: {},
    }),
  /** `tipo`: members (capi and ragazzi) or parents; `unita`: of that unit. */
  candidatiInvito: (unita?: number, tipo?: 'soci' | 'genitori', soloAttivi = false) =>
    richiesta<CandidatoInvito[]>(`/api/v1/inviti/candidati${queryInviti(unita, tipo, soloAttivi)}`),
  esclusiInvito: (unita?: number, tipo?: 'soci' | 'genitori', soloAttivi = false) =>
    richiesta<EsclusoInvito[]>(`/api/v1/inviti/esclusi${queryInviti(unita, tipo, soloAttivi)}`),
  invitaMolti: (persone: number[]) =>
    richiesta<EsitoInviti>('/api/v1/inviti/molti', { metodo: 'POST', corpo: { persone } }),
  persone: (unita?: number, tipo?: 'soci' | 'genitori', inattivi = false) => {
    const query = new URLSearchParams()
    if (unita) query.set('unita', String(unita))
    if (tipo) query.set('tipo', tipo)
    if (inattivi) query.set('inattivi', 'true')
    const testo = query.toString()
    return richiesta<PersonaElenco[]>(`/api/v1/persone${testo ? `?${testo}` : ''}`)
  },
  persona: (id: number) => richiesta<PersonaDettaglio>(`/api/v1/persone/${id}`),
  statoAccount: (persona: number) => richiesta<StatoAccount>(`/api/v1/persone/${persona}/account`),
  mandaNuovaPassword: (persona: number) =>
    richiesta<{ email: string }>(`/api/v1/persone/${persona}/nuova-password`, { metodo: 'POST' }),
  portaInCoca: (persona: number) =>
    richiesta<null>(`/api/v1/persone/${persona}/coca`, { metodo: 'POST' }),
  annullaPassaggioInCoca: (persona: number) =>
    richiesta<null>(`/api/v1/persone/${persona}/coca`, { metodo: 'DELETE' }),
  segnaPrivacyBuonaStrada: (persona: number) =>
    richiesta<null>(`/api/v1/persone/${persona}/privacy-buonastrada`, { metodo: 'POST' }),
  togliPrivacyBuonaStrada: (persona: number) =>
    richiesta<null>(`/api/v1/persone/${persona}/privacy-buonastrada`, { metodo: 'DELETE' }),
  scriviCodiceSocio: (persona: number, codice: string) =>
    richiesta<null>(`/api/v1/persone/${persona}/codice-socio`, {
      metodo: 'PUT',
      corpo: { codice },
    }),
  registraEccezioneUnita: (persona: number, unita_id: number, motivo: string) =>
    richiesta<null>(`/api/v1/persone/${persona}/eccezione-unita`, {
      metodo: 'PUT',
      corpo: { unita_id, motivo },
    }),
  togliEccezioneUnita: (persona: number) =>
    richiesta<null>(`/api/v1/persone/${persona}/eccezione-unita`, { metodo: 'DELETE' }),
  abilitaComeCensito: (persona: number) =>
    richiesta<null>(`/api/v1/persone/${persona}/censito`, { metodo: 'POST' }),
  togliAbilitazione: (persona: number) =>
    richiesta<null>(`/api/v1/persone/${persona}/censito`, { metodo: 'DELETE' }),
  segnaAutoiscrizione: (persona: number) =>
    richiesta<null>(`/api/v1/persone/${persona}/autoiscrizione`, { metodo: 'POST' }),
  togliAutoiscrizione: (persona: number) =>
    richiesta<null>(`/api/v1/persone/${persona}/autoiscrizione`, { metodo: 'DELETE' }),
  invita: (dati: NuovoInvito) =>
    richiesta<{ id: number }>('/api/v1/inviti', { metodo: 'POST', corpo: dati }),
  annullaInvito: (id: number) =>
    richiesta<Invito>(`/api/v1/inviti/${id}/annulla`, { metodo: 'POST' }),
  statoLinkAttivazione: (persona: number) =>
    richiesta<{ attivo_fino_al: string | null }>(`/api/v1/persone/${persona}/link-attivazione`),
  generaLinkAttivazione: (persona: number) =>
    richiesta<{ link: string; scadenza: string }>(`/api/v1/persone/${persona}/link-attivazione`, {
      metodo: 'POST',
    }),
  apriLinkAttivazione: (codice: string, segreto: string) =>
    richiesta<{ nome: string; senza_email?: boolean; nuova_password?: boolean }>(
      `/api/v1/attivazione/${encodeURIComponent(codice)}/${encodeURIComponent(segreto)}`,
    ),
  usaLinkAttivazione: (dati: {
    codice_socio: string
    segreto: string
    data_nascita: string
    email: string
    senza_email?: boolean
  }) =>
    richiesta<{ email: string; link?: string | null }>('/api/v1/attivazione', {
      metodo: 'POST',
      corpo: dati,
    }),
  /** A new password for an account without an email, from a new personal link (DEC-530). */
  passwordDaLink: (dati: {
    codice_socio: string
    segreto: string
    data_nascita: string
    password: string
  }) => richiesta<{ ok: boolean }>('/api/v1/attivazione/password', { metodo: 'POST', corpo: dati }),
  /** An account without an email gives its own; confirmed, it replaces the internal one. */
  emailPropria: (email: string) =>
    richiesta<{ ok: boolean }>('/api/v1/io/email-propria', { metodo: 'POST', corpo: { email } }),
  /** The address to log in with for a codice socio (DEC-530). */
  indirizzoDaCodice: (codice_socio: string) =>
    richiesta<{ email: string }>('/api/v1/accesso/codice', {
      metodo: 'POST',
      corpo: { codice_socio },
    }),
  accettaInvito: (token: string) =>
    richiesta<{
      email: string
      persona: string
      senza_email?: boolean
      codice_socio?: string
      /** An account with this address is already there: log in with it (DEC-575). */
      account_esistente?: boolean
      /** They were logged in with it: linked now. */
      collegato?: boolean
    }>('/api/v1/inviti/accetta', {
      metodo: 'POST',
      corpo: { token },
    }),
  caricaExport: (file: File, aggiornatoAl: string) => {
    const dati = new FormData()
    dati.append('file', file)
    dati.append('aggiornato_al', aggiornatoAl)
    return richiesta<EsitoImportazione>('/api/v1/importazioni', { metodo: 'POST', corpo: dati })
  },
  telefonoFisso: (genitore: number, telefono: string) =>
    richiesta<{ telefono: string }>(`/api/v1/persone/${genitore}/telefono-fisso`, {
      metodo: 'PUT',
      corpo: { telefono },
    }),
  sanitarie: (persona: number) => richiesta<Sanitarie>(percorsoSanitarie(persona)),
  allegatiSanitari: (persona: number) =>
    richiesta<AllegatiSanitari>(`/api/v1/persone/${persona}/sanitarie/allegati`),
  caricaAllegatoSanitario: (persona: number, tipo: string, file: File) =>
    richiesta<AllegatiSanitari>(`/api/v1/persone/${persona}/sanitarie/allegati`, {
      metodo: 'POST',
      corpo: conFile({ tipo }, file),
    }),
  togliAllegatoSanitario: (id: number) =>
    richiesta<AllegatiSanitari>(`/api/v1/allegati-sanitari/${id}`, { metodo: 'DELETE' }),
  rifiutaAllegatoSanitario: (id: number, motivo: string) =>
    richiesta<AllegatiSanitari>(`/api/v1/allegati-sanitari/${id}/rifiuta`, {
      metodo: 'POST',
      corpo: { motivo },
    }),
  allegatoSulDrive: (id: number, firmataIl: string | null) =>
    richiesta<AllegatiSanitari>(`/api/v1/allegati-sanitari/${id}/drive`, {
      metodo: 'POST',
      corpo: { firmata_il: firmataIl },
    }),
  allegatoScaricato: (id: number, firmataIl: string | null) =>
    richiesta<AllegatiSanitari>(`/api/v1/allegati-sanitari/${id}/conferma`, {
      metodo: 'POST',
      corpo: { firmata_il: firmataIl },
    }),
  cartaSanitaria: (
    persona: number,
    dati: { firmata_il: string | null; prescrizione_consegnata_il: string | null },
  ) =>
    richiesta<Sanitarie>(`/api/v1/persone/${persona}/sanitarie/carta`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  reperibilitaEvento: (evento: number, persona: number) =>
    richiesta<{ nome: string; telefono: string } | null>(
      `/api/v1/eventi/${evento}/reperibilita/${persona}`,
    ),
  salvaReperibilitaEvento: (evento: number, persona: number, nome: string, telefono: string) =>
    richiesta<{ nome: string; telefono: string } | null>(
      `/api/v1/eventi/${evento}/reperibilita/${persona}`,
      { metodo: 'PUT', corpo: { nome, telefono } },
    ),
  note: (persona: number) => richiesta<NoteSchede>(percorsoNote(persona)),
  regoleRapporto: (persona: number, testo: string) =>
    richiesta<NoteSchede>(`/api/v1/persone/${persona}/regole-rapporto`, {
      metodo: 'PUT',
      corpo: { testo },
    }),
  intestazione: () => richiesta<Intestazione>('/api/v1/gruppo/intestazione'),
  salvaIntestazione: (dati: Intestazione) =>
    richiesta<Intestazione>('/api/v1/gruppo/intestazione', { metodo: 'PUT', corpo: dati }),
  caricaLogo: (file: File) => {
    const corpo = new FormData()
    corpo.append('file', file)
    return richiesta<Intestazione>('/api/v1/gruppo/logo', { metodo: 'POST', corpo })
  },
  togliLogo: () => richiesta<Intestazione>('/api/v1/gruppo/logo', { metodo: 'DELETE' }),
  campo: (unita: number) => richiesta<Campo>(`/api/v1/campo/${unita}`),
  busta: (evento: number) => richiesta<BustaOspedale>(`/api/v1/eventi/${evento}/busta`),
  statoBusta: (evento: number) =>
    richiesta<{ valida: boolean; scade_il: string | null }>(`/api/v1/eventi/${evento}/busta/stato`),
  scansioneBusta: (evento: number, allegato: number) =>
    richiestaFile(`/api/v1/eventi/${evento}/busta/scansioni/${allegato}`),
  accessiSensibili: (persona: number) =>
    richiesta<AccessoSensibile[]>(`/api/v1/persone/${persona}/accessi-sensibili`),
  storicoFoto: (persona: number) =>
    richiesta<FotoStorica[]>(`/api/v1/persone/${persona}/foto/storico`),
  dispositivi: (tutti = false) =>
    richiesta<Dispositivo[]>(`/api/v1/dispositivi${tutti ? '?tutti=true' : ''}`),
  // Online only: neither cached nor queued (DEC-610, DEC-611).
  messaggi: () => richiesta<MessaggioImportante[]>('/api/v1/io/messaggi'),
  messaggioLetto: (codice: string) =>
    richiesta<void>(`/api/v1/io/messaggi/${encodeURIComponent(codice)}/letto`, { metodo: 'POST' }),
  versioniDispositivi: () => richiesta<VersioniDispositivi>('/api/v1/dispositivi/versioni'),
  registraDispositivo: (dati: { nome: string; id: string | null; solo_online: boolean }) =>
    richiesta<Dispositivo>('/api/v1/dispositivi', { metodo: 'POST', corpo: dati }),
  statoDispositivo: (id: string) =>
    richiesta<{ revocato: boolean }>(`/api/v1/dispositivi/${id}/stato`),
  esciDagliAltriDispositivi: () =>
    richiesta<Dispositivo[]>('/api/v1/dispositivi/esci-dagli-altri', { metodo: 'POST' }),
  revocaDispositivo: (id: string) =>
    richiesta<Dispositivo>(`/api/v1/dispositivi/${id}/revoca`, { metodo: 'POST' }),
  tipiQuota: (anno?: number) =>
    richiesta<TipoQuota[]>(`/api/v1/quote/tipi${anno ? `?anno=${anno}` : ''}`),
  creaTipoQuota: (dati: TipoQuotaIn) =>
    richiesta<TipoQuota>('/api/v1/quote/tipi', { metodo: 'POST', corpo: dati }),
  modificaTipoQuota: (id: number, dati: TipoQuotaIn) =>
    richiesta<TipoQuota>(`/api/v1/quote/tipi/${id}`, { metodo: 'PUT', corpo: dati }),
  emettiQuote: (id: number) =>
    richiesta<{ emesse: number }>(`/api/v1/quote/tipi/${id}/emetti`, { metodo: 'POST' }),
  quotePersona: (persona: number, anno?: number) =>
    richiesta<QuotePersona>(`/api/v1/persone/${persona}/quote${anno ? `?anno=${anno}` : ''}`),
  pagamentiPersona: (persona: number, anno?: number) =>
    richiesta<Pagamento[]>(`/api/v1/persone/${persona}/pagamenti${anno ? `?anno=${anno}` : ''}`),
  annullaQuota: (id: number, motivo: string) =>
    richiesta<Quota>(`/api/v1/quote/${id}/annulla`, { metodo: 'POST', corpo: { motivo } }),
  agevola: (id: number, dati: { importo: string; decisa_il: string; nota: string }) =>
    richiesta<Quota>(`/api/v1/quote/${id}/agevolazione`, { metodo: 'PUT', corpo: dati }),
  togliAgevolazione: (id: number) =>
    richiesta<Quota>(`/api/v1/quote/${id}/agevolazione`, { metodo: 'DELETE' }),
  situazioneQuote: (unita: number, anno?: number) =>
    richiesta<RigaSituazione[]>(
      `/api/v1/quote/situazione?unita=${unita}${anno ? `&anno=${anno}` : ''}`,
    ),
  reinviaRicevuta: (id: number) =>
    richiesta<Pagamento>(`/api/v1/pagamenti/${id}/invia`, { metodo: 'POST' }),
  quoteEsterne: (evento: number) =>
    richiesta<{ quote: Pagamento[]; puo_gestire: boolean }>(
      `/api/v1/eventi/${evento}/quote-esterne`,
    ),
  aggiungiQuotaEsterna: (evento: number, corpo: QuotaEsternaIn) =>
    richiesta<Pagamento>(`/api/v1/eventi/${evento}/quote-esterne`, { metodo: 'POST', corpo }),
  annullaPagamento: (id: number, motivo: string) =>
    richiesta<Pagamento>(`/api/v1/pagamenti/${id}/annulla`, { metodo: 'POST', corpo: { motivo } }),
  mieQuote: (anno?: number) =>
    richiesta<MieQuote>(`/api/v1/mie-quote${anno ? `?anno=${anno}` : ''}`),
  coniugi: () => richiesta<Coniugi[]>('/api/v1/quote/coniugi'),
  aggiungiConiugi: (persona_id: number, coniuge_id: number) =>
    richiesta<Coniugi>('/api/v1/quote/coniugi', {
      metodo: 'POST',
      corpo: { persona_id, coniuge_id },
    }),
  togliConiugi: (id: number) =>
    richiesta<void>(`/api/v1/quote/coniugi/${id}`, { metodo: 'DELETE' }),
  mettitiInLista: (dati: DatiAttesa & { privacy: boolean }) =>
    richiesta<void>('/api/v1/lista-attesa', { metodo: 'POST', corpo: dati }),
  chiediLinkAttesa: (email: string) =>
    richiesta<void>('/api/v1/lista-attesa/link', { metodo: 'POST', corpo: { email } }),
  miaAttesa: (token: string) =>
    richiesta<MiaAttesa>(`/api/v1/lista-attesa/${encodeURIComponent(token)}`),
  correggiAttesa: (token: string, dati: DatiAttesa) =>
    richiesta<MiaAttesa>(`/api/v1/lista-attesa/${encodeURIComponent(token)}`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  confermaAttesa: (token: string) =>
    richiesta<MiaAttesa>(`/api/v1/lista-attesa/${encodeURIComponent(token)}/conferma`, {
      metodo: 'POST',
    }),
  esciDallaLista: (token: string) =>
    richiesta<void>(`/api/v1/lista-attesa/${encodeURIComponent(token)}`, { metodo: 'DELETE' }),
  listaAttesa: () => richiesta<ListaAttesa>('/api/v1/attesa'),
  inserisciInLista: (dati: DatiAttesa) =>
    richiesta<void>('/api/v1/attesa', { metodo: 'POST', corpo: dati }),
  contattoAttesa: (id: number, unita_id: number | null) =>
    richiesta<void>(`/api/v1/attesa/${id}/contatto`, { metodo: 'POST', corpo: { unita_id } }),
  iscriviDallaLista: (id: number, unita_id: number) =>
    richiesta<void>(`/api/v1/attesa/${id}/iscrivi`, { metodo: 'POST', corpo: { unita_id } }),
  togliDallaLista: (id: number) => richiesta<void>(`/api/v1/attesa/${id}`, { metodo: 'DELETE' }),
  etaUnita: (id: number, dati: { eta_minima: number | null; eta_massima: number | null }) =>
    richiesta<{ eta_minima: number; eta_massima: number }>(`/api/v1/unita/${id}/eta`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  proponiCodiceFiscale: (dati: {
    nome: string
    cognome: string
    sesso: string
    data_nascita: string
    luogo_nascita: string
  }) =>
    richiesta<{ codice_fiscale: string; comune: string }>('/api/v1/codice-fiscale', {
      metodo: 'POST',
      corpo: dati,
    }),
  comuni: (cerca: string) =>
    richiesta<string[]>(`/api/v1/comuni?cerca=${encodeURIComponent(cerca)}`),
  paginaLegale: (chiave: string) =>
    richiesta<PaginaLegale>(`/api/v1/pagine/${encodeURIComponent(chiave)}`),
  paginaLegaleDaModificare: (chiave: string) =>
    richiesta<PaginaLegaleModifica>(`/api/v1/impostazioni/pagine/${encodeURIComponent(chiave)}`),
  salvaPaginaLegale: (chiave: string, testo: string) =>
    richiesta<PaginaLegaleModifica>(`/api/v1/impostazioni/pagine/${encodeURIComponent(chiave)}`, {
      metodo: 'PUT',
      corpo: { testo },
    }),
  paginaLegaleDiBase: (chiave: string) =>
    richiesta<PaginaLegaleModifica>(`/api/v1/impostazioni/pagine/${encodeURIComponent(chiave)}`, {
      metodo: 'DELETE',
    }),
  caricaImmagine: (file: File) => {
    const corpo = new FormData()
    corpo.append('file', file)
    return richiesta<{ url: string }>('/api/v1/impostazioni/immagini', { metodo: 'POST', corpo })
  },
  piedeEmail: () => richiesta<PiedeEmail>('/api/v1/impostazioni/email-piede'),
  salvaPiedeEmail: (dati: { html: string; testo: string }) =>
    richiesta<PiedeEmail>('/api/v1/impostazioni/email-piede', { metodo: 'PUT', corpo: dati }),
  piedeDelModello: (chiave: string, attivo: boolean) =>
    richiesta<ModelloEmail>(`/api/v1/impostazioni/email/${encodeURIComponent(chiave)}/piede`, {
      metodo: 'PUT',
      corpo: { attivo },
    }),
  segnalaPagamento: (dati: { metodo: 'PAYPAL' | 'BONIFICO'; quote: number[]; data?: string }) =>
    richiesta<Segnalazione>('/api/v1/mie-quote/segnalazioni', { metodo: 'POST', corpo: dati }),
  caricaRicevutaSegnalazione: (id: number, file: File) => {
    const corpo = new FormData()
    corpo.append('file', file)
    return richiesta<Segnalazione>(`/api/v1/segnalazioni/${id}/ricevuta`, {
      metodo: 'POST',
      corpo,
    })
  },
  annullaSegnalazione: (id: number) =>
    richiesta<void>(`/api/v1/segnalazioni/${id}`, { metodo: 'DELETE' }),
  segnalazioni: () => richiesta<Segnalazione[]>('/api/v1/segnalazioni'),
  confermaSegnalazione: (id: number, dati: { data?: string; accreditato?: string | null }) =>
    richiesta<Pagamento>(`/api/v1/segnalazioni/${id}/conferma`, { metodo: 'POST', corpo: dati }),
  collegaSegnalazione: (
    id: number,
    dati: { correggi_modo: boolean; accreditato?: string | null },
  ) =>
    richiesta<Segnalazione>(`/api/v1/segnalazioni/${id}/collega`, { metodo: 'POST', corpo: dati }),
  rifiutaSegnalazione: (id: number, motivo: string) =>
    richiesta<Segnalazione>(`/api/v1/segnalazioni/${id}/rifiuta`, {
      metodo: 'POST',
      corpo: { motivo },
    }),
  creaOrdinePaypal: (quote: number[]) =>
    richiesta<OrdinePaypal>('/api/v1/pagamenti-paypal', { metodo: 'POST', corpo: { quote } }),
  ordinePaypal: (riferimento: string) =>
    richiesta<OrdinePaypal>(`/api/v1/pagamenti-paypal/${riferimento}`),
  catturaOrdinePaypal: (riferimento: string) =>
    richiesta<OrdinePaypal>(`/api/v1/pagamenti-paypal/${riferimento}/cattura`, { metodo: 'POST' }),
  annullaOrdinePaypal: (riferimento: string) =>
    richiesta<OrdinePaypal>(`/api/v1/pagamenti-paypal/${riferimento}/annulla`, { metodo: 'POST' }),
  paypalDaControllare: () => richiesta<PaypalDaControllare[]>('/api/v1/pagamenti-paypal'),
  sistemaPaypal: (riferimento: string, rimborsa: boolean) =>
    richiesta<OrdinePaypal>(`/api/v1/pagamenti-paypal/${riferimento}/sistema`, {
      metodo: 'POST',
      corpo: { rimborsa },
    }),
  collegamentoPaypal: () => richiesta<CollegamentoPaypal>('/api/v1/quote/paypal'),
  collegaPaypal: (dati: { ambiente: string; client_id: string; segreto: string }) =>
    richiesta<CollegamentoPaypal>('/api/v1/quote/paypal', { metodo: 'PUT', corpo: dati }),
  scollegaPaypal: () => richiesta<CollegamentoPaypal>('/api/v1/quote/paypal', { metodo: 'DELETE' }),
  impostazioniQuote: () => richiesta<ImpostazioniPagamenti>('/api/v1/quote/impostazioni'),
  salvaImpostazioniQuote: (dati: ImpostazioniPagamenti) =>
    richiesta<ImpostazioniPagamenti>('/api/v1/quote/impostazioni', {
      metodo: 'PUT',
      corpo: dati,
    }),
  eventi: (filtri: { dal?: string; al?: string; unita?: number; archiviati?: boolean } = {}) => {
    const parametri = new URLSearchParams(
      Object.entries(filtri)
        .filter(([, v]) => v !== undefined)
        .map(([k, v]) => [k, String(v)]),
    )
    return richiesta<Evento[]>(`/api/v1/eventi?${parametri}`)
  },
  evento: (id: number) => richiesta<DettaglioEvento>(`/api/v1/eventi/${id}`),
  tabellaPartecipanti: (id: number) =>
    richiesta<TabellaPartecipanti>(`/api/v1/eventi/${id}/tabella-partecipanti`),
  creaEvento: (dati: EventoIn) =>
    richiesta<Evento>('/api/v1/eventi', { metodo: 'POST', corpo: dati }),
  modificaEvento: (id: number, dati: EventoIn) =>
    richiesta<Evento>(`/api/v1/eventi/${id}`, { metodo: 'PUT', corpo: dati }),
  eliminaRiunione: (id: number, avvisa: boolean) =>
    richiesta<void>(`/api/v1/riunioni/${id}${avvisa ? '?avvisa=true' : ''}`, { metodo: 'DELETE' }),
  annullaEvento: (id: number, motivo: string) =>
    richiesta<Evento>(`/api/v1/eventi/${id}/annulla`, { metodo: 'POST', corpo: { motivo } }),
  partecipa: (evento: number, persona: number, partecipa: boolean) =>
    richiesta<Evento>(`/api/v1/eventi/${evento}/partecipanti/${persona}/partecipa`, {
      metodo: 'POST',
      corpo: { partecipa },
    }),
  confermaCapo: (evento: number, persona: number, conferma: boolean) =>
    richiesta<DettaglioEvento>(`/api/v1/eventi/${evento}/capi/${persona}/conferma`, {
      metodo: 'PUT',
      corpo: { conferma },
    }),
  nonInvitare: (evento: number, persona: number, motivo: string) =>
    richiesta<DettaglioEvento>(`/api/v1/eventi/${evento}/partecipanti/${persona}/non-invitare`, {
      metodo: 'POST',
      corpo: { motivo },
    }),
  reinvita: (evento: number, persona: number) =>
    richiesta<DettaglioEvento>(`/api/v1/eventi/${evento}/partecipanti/${persona}/reinvita`, {
      metodo: 'POST',
    }),
  riunioni: (filtri: { dal?: string; al?: string } = {}) => {
    const parametri = new URLSearchParams({ riunioni: 'true' })
    if (filtri.dal) parametri.set('dal', filtri.dal)
    if (filtri.al) parametri.set('al', filtri.al)
    return richiesta<Evento[]>(`/api/v1/eventi?${parametri}`)
  },
  cercaIndirizzi: (testo: string) =>
    richiesta<PropostaIndirizzo[]>(`/api/v1/localita/cerca?testo=${encodeURIComponent(testo)}`),
  creaRiunioni: (dati: RiunioneIn) =>
    richiesta<Evento[]>('/api/v1/riunioni', { metodo: 'POST', corpo: dati }),
  casseEvento: () => richiesta<{ id: number; nome: string }[]>('/api/v1/eventi/casse'),
  personeSelezionabili: () =>
    richiesta<{ id: number; nome: string; cognome: string; unita: string }[]>(
      '/api/v1/riunioni/selezionabili',
    ),
  scegliPartecipanti: (id: number, dati: { persone: number[]; avvisa: boolean }) =>
    richiesta<DettaglioEvento>(`/api/v1/riunioni/${id}/partecipanti`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  serieRiunioni: () => richiesta<SerieRiunioni[]>('/api/v1/riunioni/serie'),
  modificaSerie: (
    id: number,
    dati: {
      uniforme: boolean
      anticamera?: boolean
      localita_id: number | null
      nuova_localita: LocalitaIn | null
      modalita?: ModalitaRiunione
      link?: string
    },
  ) => richiesta<SerieRiunioni>(`/api/v1/riunioni/serie/${id}`, { metodo: 'PUT', corpo: dati }),
  togliSerie: (id: number) =>
    richiesta<SerieRiunioni>(`/api/v1/riunioni/serie/${id}`, { metodo: 'DELETE' }),
  modificaRiunione: (id: number, dati: ModificaRiunione) =>
    richiesta<Evento>(`/api/v1/riunioni/${id}`, { metodo: 'PUT', corpo: dati }),
  turniUnita: (unita: number) => richiesta<TurniUnita>(`/api/v1/unita/${unita}/turni`),
  turniGruppo: () => richiesta<TurniGruppo>('/api/v1/turni-gruppo'),
  creaTurnoGruppo: (dati: TurnoGruppoIn) =>
    richiesta<TurniGruppo>('/api/v1/turni-gruppo', { metodo: 'POST', corpo: dati }),
  modificaTurnoGruppo: (id: number, dati: TurnoGruppoIn) =>
    richiesta<TurniGruppo>(`/api/v1/turni-gruppo/${id}`, { metodo: 'PUT', corpo: dati }),
  eliminaTurnoGruppo: (id: number) =>
    richiesta<TurniGruppo>(`/api/v1/turni-gruppo/${id}`, { metodo: 'DELETE' }),
  cambiaPeriodo: (id: number, indice: number, unita_id: number | null) =>
    richiesta<TurniGruppo>(`/api/v1/turni-gruppo/${id}/periodi/${indice}`, {
      metodo: 'PUT',
      corpo: { unita_id },
    }),
  impostaTurni: (
    unita: number,
    dati: { nomi: string[]; rotazione: Rotazione; dal: string; con_collegata: boolean },
  ) => richiesta<TurniUnita>(`/api/v1/unita/${unita}/turni`, { metodo: 'PUT', corpo: dati }),
  cambiaTurno: (
    riunione: number,
    dati: { turno: string; squadriglia_id: number | null; sestiglia_id: number | null },
  ) => richiesta<Evento>(`/api/v1/riunioni/${riunione}/turni`, { metodo: 'PUT', corpo: dati }),
  sestiglie: (unita: number) => richiesta<Sestiglie>(`/api/v1/unita/${unita}/sestiglie`),
  creaSestiglia: (unita: number, nome: string) =>
    richiesta<Sestiglie>(`/api/v1/unita/${unita}/sestiglie`, { metodo: 'POST', corpo: { nome } }),
  chiudiSestiglia: (id: number) =>
    richiesta<Sestiglie>(`/api/v1/sestiglie/${id}`, { metodo: 'DELETE' }),
  mettiInSestiglia: (sestiglia: number, persona: number) =>
    richiesta<Sestiglie>(`/api/v1/sestiglie/${sestiglia}/membri`, {
      metodo: 'POST',
      corpo: { persona_id: persona },
    }),
  togliDaSestiglia: (membro: number) =>
    richiesta<Sestiglie>(`/api/v1/sestiglie/membri/${membro}`, { metodo: 'DELETE' }),
  localita: () => richiesta<Localita[]>('/api/v1/localita'),
  creaLocalita: (dati: LocalitaIn) =>
    richiesta<Localita>('/api/v1/localita', { metodo: 'POST', corpo: dati }),
  modificaLocalita: (id: number, dati: LocalitaIn) =>
    richiesta<Localita>(`/api/v1/localita/${id}`, { metodo: 'PUT', corpo: dati }),
  togliLocalita: (id: number) => richiesta<null>(`/api/v1/localita/${id}`, { metodo: 'DELETE' }),
  fissaQuotaEvento: (
    evento: number,
    dati: {
      nome: string
      rate: RataEvento[]
      sconto_famiglia: string
      importo_capi?: string | null
      provvisoria?: boolean
    },
  ) => richiesta<Evento>(`/api/v1/eventi/${evento}/quota`, { metodo: 'PUT', corpo: dati }),
  confermaPannello: () => richiesta<ConfermaPannello>('/api/v1/amministrazione/conferma'),
  mandaCodiceConferma: () =>
    richiesta<void>('/api/v1/amministrazione/conferma/codice', { metodo: 'POST' }),
  confermaConCodice: (codice: string) =>
    richiesta<ConfermaPannello>('/api/v1/amministrazione/conferma', {
      metodo: 'POST',
      corpo: { codice },
    }),
  aggiornamenti: () => richiesta<Aggiornamenti>('/api/v1/aggiornamenti'),
  controllaAggiornamenti: () =>
    richiesta<Aggiornamenti>('/api/v1/aggiornamenti/controlla', { metodo: 'POST' }),
  richiediAggiornamento: (versione: string) =>
    richiesta<RichiestaAggiornamento>('/api/v1/aggiornamenti/richiesta', {
      metodo: 'POST',
      corpo: { versione },
    }),
  annullaAggiornamento: () =>
    richiesta<Aggiornamenti>('/api/v1/aggiornamenti/richiesta/annulla', { metodo: 'POST' }),
  togliQuotaEvento: (evento: number) =>
    richiesta<Evento>(`/api/v1/eventi/${evento}/quota`, { metodo: 'DELETE' }),
  rendicontoEvento: (evento: number) =>
    richiesta<RendicontoEvento>(`/api/v1/eventi/${evento}/rendiconto`),
  fissaBudget: (
    evento: number,
    dati: {
      quota: string | null
      contributo: string | null
      totale: string | null
      quota_staff: string
    },
  ) =>
    richiesta<RendicontoEvento>(`/api/v1/eventi/${evento}/budget`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  quoteEvento: (evento: number) =>
    richiesta<SituazioneQuoteEvento[]>(`/api/v1/eventi/${evento}/quote`),
  importoPartecipante: (evento: number, quota: number, importo: string) =>
    richiesta<QuotaPartecipante>(`/api/v1/eventi/${evento}/quote/${quota}`, {
      metodo: 'PUT',
      corpo: { importo },
    }),
  preferenzeEmail: () => richiesta<PreferenzeEmail>('/api/v1/io/email'),
  cartaClan: (unita: number) => richiesta<CartaClan>(`/api/v1/unita/${unita}/carta-clan`),
  caricaCartaClan: (unita: number, file: File, nota: string, in_vigore_dal: string) =>
    richiesta<CartaClan>(`/api/v1/unita/${unita}/carta-clan`, {
      metodo: 'POST',
      corpo: conFile(in_vigore_dal ? { nota, in_vigore_dal } : { nota }, file),
    }),
  approvaCartaClan: (id: number, in_vigore_dal: string) =>
    richiesta<CartaClan>(`/api/v1/carta-clan/${id}/approva`, {
      metodo: 'POST',
      corpo: { in_vigore_dal },
    }),
  togliCartaClan: (id: number) =>
    richiesta<CartaClan>(`/api/v1/carta-clan/${id}`, { metodo: 'DELETE' }),
  bacheca: (scaduti = false) =>
    richiesta<Bacheca>(`/api/v1/avvisi${scaduti ? '?scaduti=true' : ''}`),
  /** A draft, or a scheduled notice with `pubblica_il`. */
  creaAvviso: (dati: AvvisoIn) =>
    richiesta<Avviso>('/api/v1/avvisi', { metodo: 'POST', corpo: { ...dati, bozza: true } }),
  pubblicaAvviso: (id: number) =>
    richiesta<Avviso>(`/api/v1/avvisi/${id}/pubblica`, { metodo: 'POST' }),
  anteprimaAvviso: (dati: { testo: string; video: string }) =>
    richiesta<Pick<Avviso, 'testo' | 'video' | 'video_riquadro'>>('/api/v1/avvisi/anteprima', {
      metodo: 'POST',
      corpo: dati,
    }),
  caricaImmagineAvviso: (id: number, file: File) =>
    richiesta<{ url: string }>(`/api/v1/avvisi/${id}/immagini`, {
      metodo: 'POST',
      corpo: conFile({}, file),
    }),
  modificaAvviso: (id: number, dati: AvvisoIn) =>
    richiesta<Avviso>(`/api/v1/avvisi/${id}`, { metodo: 'PUT', corpo: dati }),
  togliAvviso: (id: number) => richiesta<null>(`/api/v1/avvisi/${id}`, { metodo: 'DELETE' }),
  caricaAllegatoAvviso: (id: number, titolo: string, file: File) =>
    richiesta<Avviso>(`/api/v1/avvisi/${id}/allegati`, {
      metodo: 'POST',
      corpo: conFile({ titolo }, file),
    }),
  togliAllegatoAvviso: (id: number) => richiesta<Avviso>(allegatoAvviso(id), { metodo: 'DELETE' }),
  scegliPreferenzeEmail: (dati: PreferenzeEmail) =>
    richiesta<PreferenzeEmail>('/api/v1/io/email', { metodo: 'PUT', corpo: dati }),
  /** A vCard file of the chosen people, as text (DEC-302). */
  rubrica: (persone: number[]) =>
    richiesta<string>(`/api/v1/rubrica?persone=${persone.join(',')}`, {
      intestazioni: { Accept: 'text/vcard' },
    }),
  scegliPulsantiTelefono: (dati: Record<PulsanteTelefono, boolean>) =>
    richiesta<Record<PulsanteTelefono, boolean>>('/api/v1/io/telefono', {
      metodo: 'PUT',
      corpo: dati,
    }),
  calendario: () => richiesta<Calendario>('/api/v1/calendario'),
  eventiDelCalendario: (vista: string, dal?: string, al?: string, archiviati = false) => {
    const parametri = new URLSearchParams()
    if (vista) parametri.set('vista', vista)
    if (dal) parametri.set('dal', dal)
    if (al) parametri.set('al', al)
    if (archiviati) parametri.set('archiviati', 'true')
    return richiesta<EventoCalendario[]>(`/api/v1/calendario/eventi?${parametri}`)
  },
  compleanniDelCalendario: (dal?: string, al?: string) => {
    const parametri = new URLSearchParams()
    if (dal) parametri.set('dal', dal)
    if (al) parametri.set('al', al)
    return richiesta<Compleanno[]>(`/api/v1/calendario/compleanni?${parametri}`)
  },
  rigeneraCalendario: () =>
    richiesta<Calendario>('/api/v1/calendario/rigenera', { metodo: 'POST' }),
  fuoriPrimaNota: () =>
    richiesta<{ pagamenti: number; importo: string }>('/api/v1/pagamenti-fuori-prima-nota'),
  riportaInPrimaNota: (cassa_id: number | null) =>
    richiesta<{ riportati: number }>('/api/v1/pagamenti-fuori-prima-nota', {
      metodo: 'POST',
      corpo: { cassa_id },
    }),
  delega: (squadriglia: number) => richiesta<Delega>(`/api/v1/squadriglie/${squadriglia}/delega`),
  delegaA: (squadriglia: number, persona_id: number) =>
    richiesta<Delega>(`/api/v1/squadriglie/${squadriglia}/delega`, {
      metodo: 'PUT',
      corpo: { persona_id },
    }),
  revocaDelega: (squadriglia: number) =>
    richiesta<Delega>(`/api/v1/squadriglie/${squadriglia}/delega`, { metodo: 'DELETE' }),
  altaSquadriglia: (reparto: number) =>
    richiesta<AltaSquadriglia>(`/api/v1/unita/${reparto}/alta-squadriglia`),
  creaAlta: (reparto: number, nome: string, copia: number[]) =>
    richiesta<AltaSquadriglia>(`/api/v1/unita/${reparto}/alta-squadriglia`, {
      metodo: 'POST',
      corpo: { nome, copia },
    }),
  rinominaAlta: (reparto: number, nome: string) =>
    richiesta<AltaSquadriglia>(`/api/v1/unita/${reparto}/alta-squadriglia`, {
      metodo: 'PUT',
      corpo: { nome },
    }),
  chiudiAlta: (reparto: number) =>
    richiesta<AltaSquadriglia>(`/api/v1/unita/${reparto}/alta-squadriglia/chiudi`, {
      metodo: 'POST',
    }),
  mettiInAnticamera: (reparto: number, persone: number[]) =>
    richiesta<AltaSquadriglia>(`/api/v1/unita/${reparto}/alta-squadriglia/anticamera`, {
      metodo: 'POST',
      corpo: { persone },
    }),
  faiEntrareInAlta: (reparto: number, persone: number[], data: string) =>
    richiesta<AltaSquadriglia>(`/api/v1/unita/${reparto}/alta-squadriglia/ingresso`, {
      metodo: 'POST',
      corpo: { persone, data },
    }),
  rimettiInAnticamera: (reparto: number, membro: number) =>
    richiesta<AltaSquadriglia>(`/api/v1/unita/${reparto}/alta-squadriglia/${membro}/anticamera`, {
      metodo: 'POST',
    }),
  togliDallAlta: (reparto: number, membro: number) =>
    richiesta<AltaSquadriglia>(`/api/v1/unita/${reparto}/alta-squadriglia/${membro}`, {
      metodo: 'DELETE',
    }),
  // The categories of a balance year (DEC-467): the end year of the associative year.
  vociModelloD: (anno?: number) =>
    richiesta<VoceModelloD[]>(`/api/v1/voci-modello-d${anno ? `?anno=${anno}` : ''}`),
  casse: () => richiesta<Cassa[]>('/api/v1/casse'),
  carteUnita: () => richiesta<CarteUnita>('/api/v1/banca/carte'),
  nuovaCarta: (unita_id: number, ultime_cifre: string) =>
    richiesta<CarteUnita>('/api/v1/banca/carte', {
      metodo: 'POST',
      corpo: { unita_id, ultime_cifre },
    }),
  togliCarta: (id: number) =>
    richiesta<CarteUnita>(`/api/v1/banca/carte/${id}`, { metodo: 'DELETE' }),
  caricaEstratto: (cassa: number, file: File, saldi: Record<string, string> = {}) =>
    richiesta<EsitoEstratto>(`/api/v1/banca/${cassa}/estratti`, {
      metodo: 'POST',
      corpo: conFile(saldi, file),
    }),
  formatoConto: (cassa: number) => richiesta<FormatoConto>(`/api/v1/banca/${cassa}/formato`),
  salvaFormatoConto: (cassa: number, formato: FormatoEstratto) =>
    richiesta<FormatoConto>(`/api/v1/banca/${cassa}/formato`, { metodo: 'PUT', corpo: formato }),
  togliFormatoConto: (cassa: number) =>
    richiesta<FormatoConto>(`/api/v1/banca/${cassa}/formato`, { metodo: 'DELETE' }),
  anteprimaFormato: (cassa: number, file: File, formato: FormatoEstratto | null) =>
    richiesta<AnteprimaFormato>(`/api/v1/banca/${cassa}/formato/anteprima`, {
      metodo: 'POST',
      corpo: conFile(
        formato ? Object.fromEntries(Object.entries(formato).map(([k, v]) => [k, String(v)])) : {},
        file,
      ),
    }),
  proponiFormato: (cassa: number, file: File) =>
    richiesta<AnteprimaFormato>(`/api/v1/banca/${cassa}/formato/proposta`, {
      metodo: 'POST',
      corpo: conFile({}, file),
    }),
  servizioIA: () => richiesta<ServizioIA>('/api/v1/impostazioni/ia'),
  salvaServizioIA: (dati: {
    servizio: string
    indirizzo: string
    modello: string
    chiave: string
  }) => richiesta<ServizioIA>('/api/v1/impostazioni/ia', { metodo: 'PUT', corpo: dati }),
  righeBanca: (cassa: number) => richiesta<RigheBanca>(`/api/v1/banca/${cassa}/righe`),
  proposteIaBanca: (cassa: number) =>
    richiesta<{ proposte: { riga_id: number; voce_id: string }[] }>(
      `/api/v1/banca/${cassa}/righe/proposte-ia`,
      { metodo: 'POST' },
    ),
  cambiaPosRiga: (id: number, transazioni: number[]) =>
    richiesta<RigaBanca>(`/api/v1/banca/righe/${id}/pos`, {
      metodo: 'POST',
      corpo: { transazioni },
    }),
  confermaRigaBanca: (id: number, dati: ConfermaRiga) =>
    richiesta<{ id: number; avviso?: string | null }>(`/api/v1/banca/righe/${id}/conferma`, {
      metodo: 'POST',
      corpo: dati,
    }),
  creaCassa: (dati: CassaIn) => richiesta<Cassa>('/api/v1/casse', { metodo: 'POST', corpo: dati }),
  modificaCassa: (id: number, dati: CassaIn) =>
    richiesta<Cassa>(`/api/v1/casse/${id}`, { metodo: 'PUT', corpo: dati }),
  movimenti: (filtri: { cassa?: number; anno?: number; unita?: number } = {}) => {
    const parametri = new URLSearchParams(
      Object.entries(filtri)
        .filter(([, v]) => v !== undefined)
        .map(([k, v]) => [k, String(v)]),
    )
    return richiesta<Movimento[]>(`/api/v1/movimenti?${parametri}`)
  },
  spostaMovimenti: (corpo: SpostaMovimenti) =>
    richiesta<{ spostati: number; movimenti: Movimento[] }>('/api/v1/movimenti/sposta', {
      metodo: 'POST',
      corpo,
    }),
  pagamento: (id: number) => richiesta<Pagamento>(`/api/v1/pagamenti/${id}`),
  modificaMovimento: (
    id: number,
    dati: {
      motivo: string
      data: string
      descrizione: string
      voce_id: string
      unita_id: number | null
      evento_id: number | null
      cassa_id: number | null
    },
  ) => richiesta<Movimento>(`/api/v1/movimenti/${id}`, { metodo: 'PUT', corpo: dati }),
  cancellaMovimento: (id: number, motivo: string) =>
    richiesta<null>(`/api/v1/movimenti/${id}/cancella`, { metodo: 'POST', corpo: { motivo } }),
  storna: (id: number, motivo: string) =>
    richiesta<Movimento>(`/api/v1/movimenti/${id}/storno`, { metodo: 'POST', corpo: { motivo } }),
  aggiungiGiustificativo: (id: number, giustificativo: string) =>
    richiesta<Movimento>(`/api/v1/movimenti/${id}/giustificativo`, {
      metodo: 'POST',
      corpo: { giustificativo },
    }),
  verifiche: (cassa: number) => richiesta<Verifica[]>(`/api/v1/casse/${cassa}/verifiche`),
  verificaCassa: (cassa: number, dati: { data: string; saldo_contato: string; motivo: string }) =>
    richiesta<Verifica>(`/api/v1/casse/${cassa}/verifiche`, { metodo: 'POST', corpo: dati }),
  soldiPerUnita: () => richiesta<SoldiPerUnita>('/api/v1/soldi-per-unita'),
  assegnaParteDelConto: (corpo: {
    conto_id: number
    unita_id: number
    importo: string
    data: string
    al_unita: boolean
    motivo: string
  }) =>
    richiesta<{ assegnazione: AssegnazioneConto; avviso: string | null }>(
      '/api/v1/assegnazioni-conto',
      { metodo: 'POST', corpo },
    ),
  speseAnticipate: () => richiesta<SpesaAnticipata[]>('/api/v1/spese-anticipate'),
  restituisciQuota: (pagamento: number, dati: RestituzioneIn) =>
    richiesta<Pagamento>(`/api/v1/pagamenti/${pagamento}/restituzioni`, {
      metodo: 'POST',
      corpo: dati,
    }),
  rinuncia: (dati: RinunciaIn) =>
    richiesta<{ ok: boolean }>('/api/v1/quote/rinunce', { metodo: 'POST', corpo: dati }),
  crediti: () => richiesta<Credito[]>('/api/v1/crediti'),
  rimborsaCredito: (id: number, dati: RimborsoCreditoIn) =>
    richiesta<Credito>(`/api/v1/crediti/${id}/rimborsi`, { metodo: 'POST', corpo: dati }),
  censimenti: (anno: number) => richiesta<Censimenti>(`/api/v1/censimenti?anno=${anno}`),
  versaCensimenti: (dati: { livello: string; importo: string; data: string; cassa_id: number }) =>
    richiesta<Censimenti>('/api/v1/censimenti/versamenti', { metodo: 'POST', corpo: dati }),
  rimborsaSpesa: (id: number, cassa_id: number) =>
    richiesta<SpesaAnticipata>(`/api/v1/spese-anticipate/${id}/rimborsa`, {
      metodo: 'POST',
      corpo: { cassa_id },
    }),
  respingiSpesa: (id: number, motivo: string) =>
    richiesta<SpesaAnticipata>(`/api/v1/spese-anticipate/${id}/respingi`, {
      metodo: 'POST',
      corpo: { motivo },
    }),
  scriviAnnoAMano: (
    anno: number,
    dati: { righe: Record<string, string>; cassa: string; depositi: string },
  ) =>
    richiesta<RendicontoCompleto>(`/api/v1/modello-d/anno-a-mano/${anno}`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  catalogoShop: (tutti = false) =>
    richiesta<ArticoloShop[]>(`/api/v1/scoutshop/catalogo${tutti ? '?tutti=true' : ''}`),
  nuovoArticoloShop: (dati: ArticoloShopIn) =>
    richiesta<ArticoloShop>('/api/v1/scoutshop/catalogo', { metodo: 'POST', corpo: dati }),
  correggiArticoloShop: (id: number, dati: ArticoloShopIn) =>
    richiesta<ArticoloShop>(`/api/v1/scoutshop/catalogo/${id}`, { metodo: 'PUT', corpo: dati }),
  aggiornamentoShop: () => richiesta<AggiornamentoShop | null>('/api/v1/scoutshop/aggiornamento'),
  aggiornaShopDalSito: () =>
    richiesta<AggiornamentoShop>('/api/v1/scoutshop/aggiornamento', { metodo: 'POST' }),
  applicaAggiornamentoShop: (id: number) =>
    richiesta<AggiornamentoShop>(`/api/v1/scoutshop/aggiornamento/${id}/applica`, {
      metodo: 'POST',
    }),
  aggiornamentoShopVisto: (id: number) =>
    richiesta<AggiornamentoShop>(`/api/v1/scoutshop/aggiornamento/${id}/visto`, {
      metodo: 'POST',
    }),
  mieRichiesteShop: () => richiesta<MieRichiesteShop>('/api/v1/scoutshop/mie'),
  chiediShop: (dati: {
    persona_id: number
    articolo_id: number
    taglia: string
    quantita: number
    note: string
  }) => richiesta<RichiestaShop>('/api/v1/scoutshop/richieste', { metodo: 'POST', corpo: dati }),
  /** The family's cart: one request per line, all or none (DEC-496). */
  chiediPerUnitaShop: (dati: {
    unita_id: number | null
    articolo_id: number
    taglia: string
    quantita: number
    note: string
    per_deposito: boolean
  }) =>
    richiesta<RichiestaStaffShop>('/api/v1/scoutshop/richieste-unita', {
      metodo: 'POST',
      corpo: dati,
    }),
  elencoShop: (unita_id: number | null) =>
    richiesta<ElencoShop>(`/api/v1/scoutshop/elenco${unita_id ? `?unita_id=${unita_id}` : ''}`),
  kitShop: () => richiesta<KitShop[]>('/api/v1/scoutshop/kit'),
  kitDaGestireShop: () => richiesta<KitShop[]>('/api/v1/scoutshop/kit/gestione'),
  nuovoKitShop: (dati: KitShopIn) =>
    richiesta<KitShop>('/api/v1/scoutshop/kit', { metodo: 'POST', corpo: dati }),
  cambiaKitShop: (id: number, dati: KitShopIn) =>
    richiesta<KitShop>(`/api/v1/scoutshop/kit/${id}`, { metodo: 'PUT', corpo: dati }),
  togliKitShop: (id: number) =>
    richiesta<void>(`/api/v1/scoutshop/kit/${id}`, { metodo: 'DELETE' }),
  inviaCarrelloShop: (
    righe: {
      persona_id: number
      articolo_id: number
      taglia: string
      quantita: number
      note: string
    }[],
  ) =>
    richiesta<RichiestaShop[]>('/api/v1/scoutshop/carrello', {
      metodo: 'POST',
      corpo: { righe },
    }),
  annullaMiaShop: (id: number) =>
    richiesta<RichiestaShop>(`/api/v1/scoutshop/richieste/${id}`, { metodo: 'DELETE' }),
  gestioneShop: (ancheChiuse = false) =>
    richiesta<GestioneShop>(`/api/v1/scoutshop/gestione${ancheChiuse ? '?anche_chiuse=true' : ''}`),
  confermaShop: (
    id: number,
    dati: {
      quando_pagare: string
      scadenza?: string | null
      prezzo?: string | null
      da_dove?: DaDoveShop
    },
  ) =>
    richiesta<RichiestaShop>(`/api/v1/scoutshop/richieste/${id}/conferma`, {
      metodo: 'POST',
      corpo: dati,
    }),
  /** Several at once: one fee per person, one email per family (DEC-534). */
  confermaMolteShop: (dati: {
    richieste: { id: number; prezzo: string; da_dove?: DaDoveShop }[]
    quando_pagare: string
    scadenza: string | null
  }) => richiesta<RichiestaShop[]>('/api/v1/scoutshop/conferme', { metodo: 'POST', corpo: dati }),
  annullaShop: (id: number, motivo: string) =>
    richiesta<RichiestaShop>(`/api/v1/scoutshop/richieste/${id}/annulla`, {
      metodo: 'POST',
      corpo: { motivo },
    }),
  prezzoShop: (id: number, prezzo: string, motivo: string) =>
    richiesta<RichiestaShop>(`/api/v1/scoutshop/richieste/${id}/prezzo`, {
      metodo: 'POST',
      corpo: { prezzo, motivo },
    }),
  vociShop: (tutti = false) =>
    richiesta<VoceShop[]>(`/api/v1/scoutshop/voci${tutti ? '?tutti=true' : ''}`),
  nuovaVoceShop: (dati: {
    nome: string
    categoria: string
    articoli: number[]
    alternativa: string
  }) => richiesta<VoceShop>('/api/v1/scoutshop/voci', { metodo: 'POST', corpo: dati }),
  cambiaVoceShop: (
    id: number,
    dati: { nome: string; categoria: string; articoli: number[]; alternativa: string },
  ) => richiesta<VoceShop>(`/api/v1/scoutshop/voci/${id}`, { metodo: 'PUT', corpo: dati }),
  togliVoceShop: (id: number) =>
    richiesta<void>(`/api/v1/scoutshop/voci/${id}`, { metodo: 'DELETE' }),
  provenienzaShop: (id: number, dati: DaDoveShop) =>
    richiesta<RichiestaStaffShop[]>(`/api/v1/scoutshop/richieste/${id}/provenienza`, {
      metodo: 'POST',
      corpo: dati,
    }),
  depositiShop: () => richiesta<DepositoBreveShop[]>('/api/v1/scoutshop/depositi'),
  depositoShop: (unita_id: number | null) =>
    richiesta<DepositoShop>(`/api/v1/scoutshop/deposito${unita_id ? `?unita_id=${unita_id}` : ''}`),
  contaDepositoShop: (dati: { unita_id: number | null; righe: ConteggioShop[]; motivo: string }) =>
    richiesta<{ cambiate: number }>('/api/v1/scoutshop/deposito/conteggio', {
      metodo: 'POST',
      corpo: dati,
    }),
  spostaDepositoShop: (dati: {
    articolo_id: number
    taglia: string
    da_unita_id: number | null
    a_unita_id: number | null
    quantita: number
  }) =>
    richiesta<DepositoShop>('/api/v1/scoutshop/deposito/sposta', { metodo: 'POST', corpo: dati }),
  movimentiDepositoShop: (articolo_id: number, taglia: string, unita_id: number | null) =>
    richiesta<MovimentoDepositoShop[]>(
      `/api/v1/scoutshop/deposito/movimenti?articolo_id=${articolo_id}&taglia=${encodeURIComponent(taglia)}${
        unita_id ? `&unita_id=${unita_id}` : ''
      }`,
    ),
  anteprimaDepositoShop: (unita_id: number | null, file: File) =>
    richiesta<AnteprimaDepositoShop>('/api/v1/scoutshop/deposito/anteprima', {
      metodo: 'POST',
      corpo: conFile(unita_id ? { unita_id: String(unita_id) } : {}, file),
    }),
  categorieSitoShop: () => richiesta<CategoriaSitoShop[]>('/api/v1/scoutshop/categorie-sito'),
  leggiCategorieSitoShop: () =>
    richiesta<CategoriaSitoShop[]>('/api/v1/scoutshop/categorie-sito/leggi', { metodo: 'POST' }),
  salvaCategoriaSitoShop: (codice: number, attiva: boolean, categoria: CategoriaShop) =>
    richiesta<CategoriaSitoShop[]>(`/api/v1/scoutshop/categorie-sito/${codice}`, {
      metodo: 'PUT',
      corpo: { attiva, categoria },
    }),
  chiusuraShop: () => richiesta<ChiusuraShop>('/api/v1/scoutshop/chiusura'),
  salvaChiusuraShop: (chiuso: boolean, nota = '') =>
    richiesta<ChiusuraShop>('/api/v1/scoutshop/chiusura', {
      metodo: 'PUT',
      corpo: { chiuso, nota },
    }),
  mancanteShop: (id: number) =>
    richiesta<RichiestaShop>(`/api/v1/scoutshop/richieste/${id}/mancante`, { metodo: 'POST' }),
  sceltaShop: (id: number, scelta: 'ASPETTA' | 'ANNULLA') =>
    richiesta<RichiestaShop>(`/api/v1/scoutshop/richieste/${id}/scelta`, {
      metodo: 'POST',
      corpo: { scelta },
    }),
  rimborsoOrdineShop: (id: number, dati: { importo: string; data: string; cassa_id: number }) =>
    richiesta<{ id: number }>(`/api/v1/scoutshop/ordini/${id}/rimborso`, {
      metodo: 'POST',
      corpo: dati,
    }),
  prontaShop: (id: number) =>
    richiesta<RichiestaShop>(`/api/v1/scoutshop/richieste/${id}/pronta`, { metodo: 'POST' }),
  consegnataShop: (id: number) =>
    richiesta<RichiestaShop>(`/api/v1/scoutshop/richieste/${id}/consegnata`, { metodo: 'POST' }),
  /** Several at once, one message per family (DEC-544). */
  pronteShop: (richieste: number[]) =>
    richiesta<RichiestaShop[]>('/api/v1/scoutshop/pronte', {
      metodo: 'POST',
      corpo: { richieste },
    }),
  consegneShop: (richieste: number[]) =>
    richiesta<RichiestaShop[]>('/api/v1/scoutshop/consegne', {
      metodo: 'POST',
      corpo: { richieste },
    }),
  casseShop: (delGruppo: boolean, unita_id: number | null) =>
    richiesta<{ id: number; nome: string }[]>(
      `/api/v1/scoutshop/casse?del_gruppo=${delGruppo}${unita_id ? `&unita_id=${unita_id}` : ''}`,
    ),
  ordinaShop: (dati: OrdineShopIn) =>
    richiesta<{ id: number }>('/api/v1/scoutshop/ordini', { metodo: 'POST', corpo: dati }),
  modelloDCompleto: (anno: number) =>
    richiesta<RendicontoCompleto>(`/api/v1/modello-d/completo?anno=${anno}`),
  modelloD: (anno?: number) =>
    richiesta<ModelloD>(`/api/v1/modello-d${anno ? `?anno=${anno}` : ''}`),
  cercaEventiBC: (cerca: string) =>
    richiesta<EventoBCTrovato[]>(`/api/v1/buonacaccia/eventi?cerca=${encodeURIComponent(cerca)}`),
  creaEventoBC: (dati: EventoBCIn) =>
    richiesta<EventoBCTrovato>('/api/v1/buonacaccia/eventi', { metodo: 'POST', corpo: dati }),
  modificaEventoBC: (id: number, dati: EventoBCIn) =>
    richiesta<EventoBCTrovato>(`/api/v1/buonacaccia/eventi/${id}`, { metodo: 'PUT', corpo: dati }),
  eventoBC: (id: number) => richiesta<DettaglioBC>(`/api/v1/buonacaccia/eventi/${id}`),
  sociBC: () => richiesta<SocioBC[]>('/api/v1/buonacaccia/soci'),
  tipologieBC: (tutte = false) =>
    richiesta<TipologiaBC[]>(`/api/v1/buonacaccia/tipologie${tutte ? '?tutte=true' : ''}`),
  creaTipologiaBC: (dati: TipologiaBCIn) =>
    richiesta<TipologiaBC>('/api/v1/buonacaccia/tipologie', { metodo: 'POST', corpo: dati }),
  modificaTipologiaBC: (id: number, dati: TipologiaBCIn) =>
    richiesta<TipologiaBC>(`/api/v1/buonacaccia/tipologie/${id}`, { metodo: 'PUT', corpo: dati }),
  eliminaTipologiaBC: (id: number) =>
    richiesta<null>(`/api/v1/buonacaccia/tipologie/${id}`, { metodo: 'DELETE' }),
  schedaEventoBC: (id: number, versione_id: number | null) =>
    richiesta<DettaglioBC>(`/api/v1/buonacaccia/eventi/${id}/scheda`, {
      metodo: 'PUT',
      corpo: { versione_id },
    }),
  partecipanteBC: (
    evento: number,
    dati: {
      persona_id: number
      partecipa: boolean
      quota_versata: string | null
      pagata_dal_gruppo?: boolean | null
      cassa_id?: number | null
    },
  ) =>
    richiesta<DettaglioBC>(`/api/v1/buonacaccia/eventi/${evento}/partecipanti`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  daIscrivereBC: () => richiesta<EventoDaIscrivere[]>('/api/v1/buonacaccia/da-iscrivere'),
  candidatiBC: (evento: number) =>
    richiesta<CandidatoBC[]>(`/api/v1/buonacaccia/eventi/${evento}/da-iscrivere/candidati`),
  esclusiBC: (evento: number) =>
    richiesta<EsclusoBC[]>(`/api/v1/buonacaccia/eventi/${evento}/da-iscrivere/esclusi`),
  aggiungiDaIscrivere: (
    evento: number,
    persone: { persona_id: number; capo_unita_id: number | null }[],
  ) =>
    richiesta<DettaglioBC>(`/api/v1/buonacaccia/eventi/${evento}/da-iscrivere`, {
      metodo: 'POST',
      corpo: { persone },
    }),
  cambiaCapoUnitaBC: (voce: number, capo_unita_id: number) =>
    richiesta<DettaglioBC>(`/api/v1/buonacaccia/da-iscrivere/${voce}`, {
      metodo: 'PUT',
      corpo: { capo_unita_id },
    }),
  togliDaIscrivere: (voce: number) =>
    richiesta<null>(`/api/v1/buonacaccia/da-iscrivere/${voce}`, { metodo: 'DELETE' }),
  archiviaEventoBC: (evento: number, archivia: boolean) =>
    richiesta<DettaglioBC>(
      `/api/v1/buonacaccia/eventi/${evento}/${archivia ? 'archivia' : 'rimetti'}`,
      { metodo: 'POST' },
    ),
  esitoDaIscrivere: (voce: number, esito: EsitoBC, il: string, nota = '') =>
    richiesta<DettaglioBC>(`/api/v1/buonacaccia/da-iscrivere/${voce}/esito`, {
      metodo: 'POST',
      corpo: { esito, il, nota },
    }),
  destinatariPromemoriaBC: (evento: number, persone: number[]) =>
    richiesta<DettaglioBC>(`/api/v1/buonacaccia/eventi/${evento}/destinatari-promemoria`, {
      metodo: 'PUT',
      corpo: { persone },
    }),
  iscrivibiliBC: (evento: number) =>
    richiesta<PersonaElenco[]>(`/api/v1/buonacaccia/eventi/${evento}/iscrivibili`),
  iscriviInsiemeBC: (evento: number, dati: IscrizioniBCIn) =>
    richiesta<IscrizioneBC[]>(`/api/v1/buonacaccia/eventi/${evento}/iscrizioni-insieme`, {
      metodo: 'POST',
      corpo: dati,
    }),
  iscriviBC: (evento: number, dati: IscrizioneBCIn) =>
    richiesta<IscrizioneBC>(`/api/v1/buonacaccia/eventi/${evento}/iscrizioni`, {
      metodo: 'POST',
      corpo: dati,
    }),
  iscrizioniBC: (tutte = false) =>
    richiesta<IscrizioneBC[]>(`/api/v1/buonacaccia/iscrizioni${tutte ? '?tutte=true' : ''}`),
  aggiornaIscrizioneBC: (
    id: number,
    dati: Partial<{
      iscritto_il: string
      stato: StatoIscrizioneBC
      link_gestione: string
      modo_liberatoria: ModoLiberatoria
      scadenza_liberatoria: string | null
      scadenza_liberatoria_predefinita: boolean
    }>,
  ) => richiesta<IscrizioneBC>(bc(id), { metodo: 'PUT', corpo: dati }),
  chiudiIscrizioneBC: (id: number, stato: 'CANCELLATA' | 'NON_AMMESSO', il: string) =>
    richiesta<IscrizioneBC>(bc(id, '/chiudi'), { metodo: 'POST', corpo: { stato, il } }),
  quotaIscrizioneBC: (id: number, importo: string, scadenza: string) =>
    richiesta<IscrizioneBC>(bc(id, '/quota'), { metodo: 'PUT', corpo: { importo, scadenza } }),
  togliQuotaBC: (id: number) => richiesta<IscrizioneBC>(bc(id, '/togli-quota'), { metodo: 'POST' }),
  passiBC: (id: number, passi: PassiBC) =>
    richiesta<IscrizioneBC>(bc(id, '/passi'), { metodo: 'PUT', corpo: passi }),
  esitoLiberatoriaBC: (id: number, esito: 'VALIDATA' | 'RIGETTATA', motivo = '') =>
    richiesta<IscrizioneBC>(bc(id, '/esito-liberatoria'), {
      metodo: 'POST',
      corpo: { esito, motivo },
    }),
  caricaLiberatoriaBC: (id: number, file: File) =>
    richiesta<IscrizioneBC>(bc(id, '/liberatoria'), { metodo: 'POST', corpo: conFile({}, file) }),
  caricaLiberatoriaFirmataBC: (id: number, file: File) =>
    richiesta<IscrizioneBC>(bc(id, '/liberatoria-firmata'), {
      metodo: 'POST',
      corpo: conFile({}, file),
    }),
  risposteBC: (id: number, risposte: Record<string, RispostaScheda>) =>
    richiesta<IscrizioneBC>(bc(id, '/risposte'), { metodo: 'PUT', corpo: { risposte } }),
  caricaSchedaPdfBC: (id: number, file: File) =>
    richiesta<IscrizioneBC>(bc(id, '/scheda-pdf'), { metodo: 'POST', corpo: conFile({}, file) }),
  togliSchedaPdfBC: (id: number) =>
    richiesta<IscrizioneBC>(bc(id, '/scheda-pdf'), { metodo: 'DELETE' }),
  caricaFotoBC: (id: number, file: File) =>
    richiesta<IscrizioneBC>(bc(id, '/foto'), { metodo: 'POST', corpo: conFile({}, file) }),
  usaFotoProfiloBC: (id: number) =>
    richiesta<IscrizioneBC>(bc(id, '/foto-profilo'), { metodo: 'POST' }),
  caricaFotoProfilo: (persona: number, file: Blob) => {
    const corpo = new FormData()
    corpo.append('file', file, 'foto.jpg')
    return richiesta<PersonaDettaglio>(fotoProfilo(persona), { metodo: 'POST', corpo })
  },
  caricaAllegatoPP: (tipo: TipoVoceAllegato, voce: number, titolo: string, file: File) =>
    richiesta<SchedaProgressione>(`/api/v1/allegati-pp/${tipo}/${voce}`, {
      metodo: 'POST',
      corpo: conFile({ titolo }, file),
    }),
  togliAllegatoPP: (id: number) =>
    richiesta<SchedaProgressione>(allegatoPP(id), { metodo: 'DELETE' }),
  anniGruppo: () => richiesta<AnniGruppo>('/api/v1/gruppo/anni'),
  chiudiAnno: (anno: number) =>
    richiesta<AnniGruppo>(`/api/v1/gruppo/anni/${anno}/chiudi`, { metodo: 'POST' }),
  riapriAnno: (anno: number, fino_al: string, motivo: string) =>
    richiesta<AnniGruppo>(`/api/v1/gruppo/anni/${anno}/riapri`, {
      metodo: 'POST',
      corpo: { fino_al, motivo },
    }),
  archivio: () => richiesta<ArchivioGruppo>('/api/v1/archivio'),
  archivia: (persona: number) =>
    richiesta<ArchivioGruppo>(`/api/v1/archivio/${persona}`, { metodo: 'POST' }),
  archiviaUnita: (unita: number) =>
    richiesta<ArchivioGruppo>(`/api/v1/archivio/unita/${unita}`, { metodo: 'POST' }),
  ripristinaUnita: (unita: number) =>
    richiesta<ArchivioGruppo>(`/api/v1/archivio/unita/${unita}/ripristina`, { metodo: 'POST' }),
  importaTrasferimento: (file: File) =>
    richiesta<EsitoImportazione>('/api/v1/trasferimenti', {
      metodo: 'POST',
      corpo: conFile({}, file),
    }),
  fascicoloCapo: (persona: number) =>
    richiesta<FascicoloCapo>(`/api/v1/persone/${persona}/fascicolo-capo`),
  percorso: (persona: number) => richiesta<Percorso>(`/api/v1/persone/${persona}/percorso`),
  nuovoPeriodoPercorso: (persona: number, dati: PeriodoPercorsoIn) =>
    richiesta<Percorso>(`/api/v1/persone/${persona}/percorso`, { metodo: 'POST', corpo: dati }),
  togliPeriodoPercorso: (periodo: number) =>
    richiesta<Percorso>(`/api/v1/percorso/${periodo}`, { metodo: 'DELETE' }),
  nuovoServizioPassato: (persona: number, dati: ServizioPassatoIn) =>
    richiesta<FascicoloCapo>(`/api/v1/persone/${persona}/fascicolo-capo/servizi`, {
      metodo: 'POST',
      corpo: dati,
    }),
  togliServizioPassato: (id: number) =>
    richiesta<FascicoloCapo>(`/api/v1/servizi-passati/${id}`, { metodo: 'DELETE' }),
  nuovaFormazione: (persona: number, dati: FormazioneIn) =>
    richiesta<FascicoloCapo>(`/api/v1/persone/${persona}/fascicolo-capo/formazione`, {
      metodo: 'POST',
      corpo: dati,
    }),
  modificaFormazione: (id: number, dati: FormazioneIn) =>
    richiesta<FascicoloCapo>(`/api/v1/formazione-capi/${id}`, { metodo: 'PUT', corpo: dati }),
  togliFormazione: (id: number) =>
    richiesta<FascicoloCapo>(`/api/v1/formazione-capi/${id}`, { metodo: 'DELETE' }),
  fascicoloAnno: (persona: number, anno?: number) =>
    richiesta<FascicoloAnno>(
      `/api/v1/persone/${persona}/fascicolo-anno${anno ? `?anno=${anno}` : ''}`,
    ),
  presentazioneBC: (id: number, testo: string) =>
    richiesta<IscrizioneBC>(bc(id, '/presentazione'), { metodo: 'PUT', corpo: { testo } }),
  riepilogoBC: (id: number) => richiesta<RiepilogoBC>(bc(id, '/riepilogo')),
  schedeBC: () => richiesta<SchedaBC[]>('/api/v1/buonacaccia/schede'),
  creaSchedaBC: (dati: { nome: string; domande: Domanda[] }) =>
    richiesta<SchedaBC>('/api/v1/buonacaccia/schede', { metodo: 'POST', corpo: dati }),
  nuovaVersioneSchedaBC: (id: number, dati: { nome: string; domande: Domanda[] }) =>
    richiesta<SchedaBC>(`/api/v1/buonacaccia/schede/${id}`, { metodo: 'PUT', corpo: dati }),
  formazioneCapi: (anno: number) =>
    richiesta<FormazioneCapo[]>(`/api/v1/buonacaccia/formazione?anno=${anno}`),
  candidatiImpersonazione: (cerca: string) =>
    richiesta<CandidatoImpersonazione[]>(
      `/api/v1/impersonazione/candidati?cerca=${encodeURIComponent(cerca)}`,
    ),
  senzaAccountImpersonazione: (cerca: string) =>
    richiesta<SenzaAccountImpersonazione[]>(
      `/api/v1/impersonazione/senza-account?cerca=${encodeURIComponent(cerca)}`,
    ),
  impersonabile: (persona: number) =>
    richiesta<{ puo: boolean }>(`/api/v1/persone/${persona}/impersonabile`),
  iniziaImpersonazione: (dati: { utente_id?: number; persona_id?: number; motivo: string }) =>
    richiesta<Impersonazione>('/api/v1/impersonazione', { metodo: 'POST', corpo: dati }),
  fineImpersonazione: () =>
    richiesta<{ ok: boolean }>('/api/v1/impersonazione/fine', { metodo: 'POST' }),
  impersonazioniMie: () => richiesta<Impersonazione[]>('/api/v1/impersonazioni/mie'),
  impersonazioni: () => richiesta<Impersonazione[]>('/api/v1/impersonazioni'),
  chiVedeCosa: () => richiesta<SezioneChiVede[]>('/api/v1/chi-vede-cosa'),
  ruoliVisione: () => richiesta<RuoloVista[]>('/api/v1/visione/ruoli'),
  personeVisione: (cerca: string) =>
    richiesta<PersonaVista[]>(`/api/v1/visione/persone?cerca=${encodeURIComponent(cerca)}`),
  iniziaVisione: (dati: { persona_id: number; ruolo: string }) =>
    richiesta<Visione>('/api/v1/visione', { metodo: 'POST', corpo: dati }),
  visioni: () => richiesta<Visione[]>('/api/v1/visioni'),
  progressione: (persona: number) =>
    richiesta<SchedaProgressione>(`/api/v1/persone/${persona}/progressione`),
  apriSentiero: (persona: number, quando: DataParziale) =>
    richiesta<SchedaProgressione>(`/api/v1/persone/${persona}/progressione/sentiero`, {
      metodo: 'POST',
      corpo: quando,
    }),
  promessa: (periodo: number, quando: DataParziale, comunicato: boolean) =>
    richiesta<SchedaProgressione>(`/api/v1/progressione/periodi/${periodo}/promessa`, {
      metodo: 'POST',
      corpo: { ...quando, comunicato },
    }),
  rettificaPromessa: (periodo: number, quando: DataParziale, motivo: string) =>
    richiesta<SchedaProgressione>(`/api/v1/progressione/periodi/${periodo}/promessa`, {
      metodo: 'PUT',
      corpo: { ...quando, motivo },
    }),
  firmaCarta: (periodo: number, quando: DataParziale) =>
    richiesta<SchedaProgressione>(`/api/v1/progressione/periodi/${periodo}/carta`, {
      metodo: 'POST',
      corpo: quando,
    }),
  rettificaCarta: (periodo: number, quando: DataParziale, motivo: string) =>
    richiesta<SchedaProgressione>(`/api/v1/progressione/periodi/${periodo}/carta`, {
      metodo: 'PUT',
      corpo: { ...quando, motivo },
    }),
  avviaResponsabilita: (tappa: number, quando: DataParziale) =>
    richiesta<SchedaProgressione>(`/api/v1/progressione/tappe/${tappa}/responsabilita`, {
      metodo: 'POST',
      corpo: quando,
    }),
  concludi: (periodo: number, dati: DataParziale & { tipo: TipoConclusione; nota: string }) =>
    richiesta<SchedaProgressione>(`/api/v1/progressione/periodi/${periodo}/conclusione`, {
      metodo: 'POST',
      corpo: dati,
    }),
  nuovoPuntoStrada: (periodo: number, dati: PuntoStradaIn) =>
    richiesta<SchedaProgressione>(`/api/v1/progressione/periodi/${periodo}/punti-strada`, {
      metodo: 'POST',
      corpo: dati,
    }),
  vocePuntoStrada: (id: number, testo: string) =>
    richiesta<SchedaProgressione>(`/api/v1/punti-strada/${id}/voce`, {
      metodo: 'PUT',
      corpo: { testo },
    }),
  consiglioImpresa: (impresa: number, persone: number[]) =>
    richiesta<ImpreseReparto>(`/api/v1/imprese/${impresa}/consiglio`, {
      metodo: 'PUT',
      corpo: { persone },
    }),
  modificaPuntoStrada: (id: number, dati: PuntoStradaIn) =>
    richiesta<SchedaProgressione>(`/api/v1/punti-strada/${id}`, { metodo: 'PUT', corpo: dati }),
  riconosciTappa: (tappa: number, quando: DataParziale, storico: boolean, comunicato: boolean) =>
    richiesta<SchedaProgressione>(`/api/v1/progressione/tappe/${tappa}/riconosci`, {
      metodo: 'POST',
      corpo: { ...quando, storico, comunicato },
    }),
  stagioni: (unita: number) => richiesta<StagioniUnita>(`/api/v1/unita/${unita}/stagioni`),
  nuovaStagione: (unita: number, dati: StagioneIn) =>
    richiesta<StagioniUnita>(`/api/v1/unita/${unita}/stagioni`, { metodo: 'POST', corpo: dati }),
  modificaStagione: (id: number, dati: StagioneIn) =>
    richiesta<StagioniUnita>(`/api/v1/stagioni/${id}`, { metodo: 'PUT', corpo: dati }),
  passoStagione: (id: number, azione: 'lancia' | 'chiudi' | 'annulla', il: string | null) =>
    richiesta<StagioniUnita>(`/api/v1/stagioni/${id}/${azione}`, {
      metodo: 'POST',
      corpo: { il },
    }),
  collocaTappa: (
    tappa: number,
    dati: DataParziale & { fase: FaseProgressione; motivazione: string; comunicato: boolean },
  ) =>
    richiesta<SchedaProgressione>(`/api/v1/progressione/tappe/${tappa}/colloca`, {
      metodo: 'POST',
      corpo: dati,
    }),
  distintiviUnita: (unita: number) =>
    richiesta<DistintiviUnita>(`/api/v1/unita/${unita}/distintivi`),
  distintiviDaConsegnare: () => richiesta<DistintiviUnita[]>('/api/v1/distintivi-da-consegnare'),
  distintiviSquadriglia: () =>
    richiesta<DistintiviSquadriglia[]>('/api/v1/squadriglie-guidate/distintivi'),
  consegnaDistintivo: (
    { tipo, id }: Pick<DistintivoPP, 'tipo' | 'id'>,
    modo: ModoConsegna,
    quando: DataParziale,
  ) =>
    richiesta<SchedaProgressione>(`/api/v1/distintivi/${tipo}/${id}/consegna`, {
      metodo: 'POST',
      corpo: { ...quando, modo },
    }),
  annullaConsegna: ({ tipo, id }: Pick<DistintivoPP, 'tipo' | 'id'>) =>
    richiesta<SchedaProgressione>(`/api/v1/distintivi/${tipo}/${id}/annulla`, { metodo: 'POST' }),
  comunicaDistintivo: ({ tipo, id }: Pick<DistintivoPP, 'tipo' | 'id'>, comunicato: boolean) =>
    richiesta<SchedaProgressione>(`/api/v1/distintivi/${tipo}/${id}/comunica`, {
      metodo: 'POST',
      corpo: { comunicato },
    }),
  rettificaTappa: (
    tappa: number,
    campo: 'inizio' | 'completata' | 'distintivo',
    quando: DataParziale,
    motivo: string,
  ) =>
    richiesta<SchedaProgressione>(`/api/v1/progressione/tappe/${tappa}`, {
      metodo: 'PUT',
      corpo: { ...quando, campo, motivo },
    }),
  nuovaMeta: (
    persona: number,
    dati: { testo: string; termine: string | null; riservata: boolean },
  ) =>
    richiesta<SchedaProgressione>(`/api/v1/persone/${persona}/progressione/mete`, {
      metodo: 'POST',
      corpo: dati,
    }),
  riformula: (
    tipo: 'mete' | 'impegni',
    id: number,
    dati: {
      testo: string
      termine: string | null
      criterio_verifica?: string
      riservata?: boolean
      mete?: number[]
    },
  ) =>
    richiesta<SchedaProgressione>(`/api/v1/progressione/${tipo}/${id}`, {
      metodo: 'PUT',
      corpo: dati,
    }),
  sentieroUnita: (unita: number) => richiesta<SentieroUnita>(`/api/v1/unita/${unita}/progressione`),
  sentieroSquadriglia: () =>
    richiesta<SentieroSquadriglia[]>('/api/v1/squadriglie-guidate/sentiero'),
  immaginiPP: () => richiesta<ImmaginiPP>('/api/v1/progressione/distintivi/lettura'),
  leggiImmaginiPP: () =>
    richiesta<ImmaginiPP>('/api/v1/progressione/distintivi/lettura', { metodo: 'POST' }),
  applicaImmaginiPP: (id: number, scelte: SceltaImmagine[], tutte: boolean) =>
    richiesta<ImmaginiPP>(`/api/v1/progressione/distintivi/lettura/${id}/applica`, {
      metodo: 'POST',
      corpo: { scelte, tutte },
    }),
  cataloghiPP: () => richiesta<CataloghiPP>('/api/v1/progressione/cataloghi'),
  nuovaCompetenza: (
    persona: number,
    dati: {
      tipo: TipoCompetenza
      codice: string
      carta: string
      maestro: string
      conquistata: DataParziale | null
      comunicato: boolean
    },
  ) =>
    richiesta<SchedaProgressione>(`/api/v1/persone/${persona}/progressione/competenze`, {
      metodo: 'POST',
      corpo: dati,
    }),
  modificaCompetenza: (
    id: number,
    dati: { carta: string; maestro: string; confronto: string; collegati: number[] },
  ) => richiesta<unknown>(`/api/v1/competenze/${id}`, { metodo: 'PUT', corpo: dati }),
  confermaCompetenza: (id: number) =>
    richiesta<SchedaProgressione>(`/api/v1/competenze/${id}/conferma`, { metodo: 'POST' }),
  scartaCompetenza: (id: number) =>
    richiesta<SchedaProgressione>(`/api/v1/competenze/${id}/scarta`, { metodo: 'POST' }),
  impreseReparto: (unita: number) => richiesta<ImpreseReparto>(`/api/v1/unita/${unita}/imprese`),
  nuovaImpresa: (
    unita: number,
    dati: {
      livello: LivelloImpresa
      squadriglia_id: number | null
      titolo: string
      descrizione: string
      dal: string
      al: string | null
    },
  ) => richiesta<ImpreseReparto>(`/api/v1/unita/${unita}/imprese`, { metodo: 'POST', corpo: dati }),
  nuovoPosto: (impresa: number, dati: { persona_id: number; ruolo: string }) =>
    richiesta<ImpreseReparto>(`/api/v1/imprese/${impresa}/posti`, { metodo: 'POST', corpo: dati }),
  verificaPosto: (posto: number, dati: { il: string; sede: string; sede_descrizione: string }) =>
    richiesta<ImpreseReparto>(`/api/v1/posti-azione/${posto}/verifica`, {
      metodo: 'POST',
      corpo: dati,
    }),
  nuovaSpecialitaSquadriglia: (
    squadriglia: number,
    dati: { codice: string; carta: string; conquistata: DataParziale | null },
  ) =>
    richiesta<ImpreseReparto>(`/api/v1/squadriglie/${squadriglia}/competenze`, {
      metodo: 'POST',
      corpo: dati,
    }),
  passaggiUnita: (unita: number) => richiesta<PassaggiUnita>(`/api/v1/unita/${unita}/passaggi`),
  preparaPassaggio: (unita: number, dati: PassaggioIn) =>
    richiesta<PassaggiUnita>(`/api/v1/unita/${unita}/passaggi`, { metodo: 'POST', corpo: dati }),
  modificaPassaggio: (id: number, dati: PassaggioIn) =>
    richiesta<PassaggiUnita>(`/api/v1/passaggi/${id}`, { metodo: 'PUT', corpo: dati }),
  eseguiPassaggio: (id: number) =>
    richiesta<PassaggiUnita>(`/api/v1/passaggi/${id}/esegui`, { metodo: 'POST' }),
  annullaEsecuzione: (id: number, motivo: string, persone: number[] | null) =>
    richiesta<PassaggiUnita>(`/api/v1/passaggi/${id}/annulla-esecuzione`, {
      metodo: 'POST',
      corpo: { motivo, persone },
    }),
  correggiDataPassaggio: (id: number, data: string, motivo: string) =>
    richiesta<PassaggiUnita>(`/api/v1/passaggi/${id}/correggi-data`, {
      metodo: 'POST',
      corpo: { data, motivo },
    }),
  annullaPassaggio: (id: number, motivo: string) =>
    richiesta<PassaggiUnita>(`/api/v1/passaggi/${id}/annulla`, {
      metodo: 'POST',
      corpo: { motivo },
    }),
  applicaImportazione: (id: number, scelte: Record<string, Lato>) =>
    richiesta<EsitoImportazione>(`/api/v1/importazioni/${id}/applica`, {
      metodo: 'POST',
      corpo: { scelte },
    }),
}
