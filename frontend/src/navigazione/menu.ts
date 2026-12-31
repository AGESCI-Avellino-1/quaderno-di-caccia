/**
 * The menu (DEC-241…DEC-243): groups and entries for the side menu, the Home and the
 * breadcrumb, from one list. An entry shows only to who may use it, and a group with
 * no entries disappears. The flags come from the profile: they only hide entries, the
 * server decides what each page shows (DEC-09).
 */
import type { RouteLocationRaw } from 'vue-router'

import type { Profilo } from '@/api/qdc'

import { appInstallata } from '@/pwa/installazione'
import { PAGINE } from '@/router/pagine'

import type { NomeIcona } from './icone'

export interface Voce {
  nome: string
  icona: NomeIcona
  /** A page of the app, or an address outside it (the Django admin). */
  to: RouteLocationRaw
  esterna?: boolean
  /** Shown on the Home cards. */
  descrizione?: string
  /** A counter (requests waiting, corrections to forward). */
  contatore?: number
  /** Indented under the entry before it (a section of that page). */
  sottovoce?: boolean
  /**
   * The block it belongs to, a unit served (DEC-303): the Home puts the block in one card
   * titled with it, the side menu under a small heading with it.
   */
  sezione?: string
  /** The name shown inside its block, when it differs (the unit's own entry). */
  nomeInSezione?: string
  /** Where the block's title leads (the unit's page, DEC-404); none = plain text. */
  sezioneTo?: RouteLocationRaw
}

export interface Gruppo {
  chiave: string
  titolo: string
  icona: NomeIcona
  voci: Voce[]
}

/** Counters read apart from the profile (online only). */
export interface Contatori {
  correzioni?: number | null
  /** The email test mode is on: the technical administrator gets Mailpit (DEC-249). */
  email_di_prova?: boolean
}

/** Name of the Progressione personale group for a child (DEC-243). */
export function nomeProgressione(profilo: Profilo): string {
  if (profilo.capo) return 'Progressione personale'
  switch (profilo.branca) {
    case 'lc':
      return profilo.ambiente === 'BOSCO' ? 'Il mio Sentiero' : 'La mia Pista'
    case 'eg':
      return 'Il mio Sentiero'
    case 'rs':
      return 'La mia Strada'
    default:
      return 'Progressione personale'
  }
}

const RAGAZZO = new Set(['lc', 'eg', 'rs'])

/**
 * What a ragazzo calls the Progressione, theirs or a patrol member's: they never read
 * «Progressione Personale» (DEC-564). Null for the capi and the parents, who do.
 */
export function nomeCammino(p: Profilo | null | undefined): string | null {
  if (!p || p.capo || !RAGAZZO.has(p.branca)) return null
  if (p.branca === 'rs') return 'Strada'
  return p.branca === 'lc' && p.ambiente !== 'BOSCO' ? 'Pista' : 'Sentiero'
}

/** The generic name of a page as this user reads it, in the title and in the breadcrumb. */
export function titoloPagina(pagina: string, p: Profilo | null | undefined): string {
  return (pagina === 'sentiero' && nomeCammino(p)) || PAGINE[pagina]?.titolo || ''
}

/** What the child's Progressione holds, in the words of their branch (DEC-185). */
function descrizioneProgressione(p: Profilo): string {
  if (p.branca === 'rs') return 'Passi, obiettivi e impegni'
  if (p.branca === 'lc') {
    return p.ambiente === 'BOSCO'
      ? 'Momenti, voli e specialità'
      : p.ambiente === 'GIUNGLA'
        ? 'Momenti, prede e specialità'
        : 'Momenti, prede o voli e specialità'
  }
  return 'Tappe, mete e impegni'
}

/** The entries that apply: each one is written as `condition && { … }`. */
function solo(voci: (Voce | false | null | undefined | 0)[]): Voce[] {
  return voci.filter((v): v is Voce => !!v)
}

function progressione(p: Profilo): Voce[] {
  const voci: Voce[] = []
  if (p.persona && !p.capo && RAGAZZO.has(p.branca)) {
    voci.push({
      nome: nomeProgressione(p),
      icona: 'compass',
      to: { name: 'sentiero', params: { id: p.persona.id } },
      descrizione: descrizioneProgressione(p),
    })
  }
  // The CSQ, or who is treated as one (DEC-564).
  if (!p.capo && p.squadriglie_guidate?.length) {
    voci.push({
      nome: 'Il Sentiero della mia squadriglia',
      icona: 'signpost-split',
      to: '/squadriglia/sentiero',
      descrizione: 'A che punto sono gli squadriglieri, con il Sentiero di ognuno',
    })
  }
  if (p.imprese_reparto) {
    voci.push({
      nome: 'Imprese',
      icona: 'flag',
      to: { name: 'imprese', params: { id: p.imprese_reparto } },
      descrizione: "Posti d'azione e verifiche delle imprese che guidi",
    })
  }
  // The badges of all the units served, first of all (DEC-559); a clan has none of its own.
  if (
    typeof p.distintivi_da_consegnare === 'number' &&
    (p.distintivi_da_consegnare > 0 || p.unita_servizio?.some((u) => u.branca !== 'RS'))
  ) {
    voci.push({
      nome: 'Distintivi da consegnare',
      icona: 'award',
      to: '/distintivi',
      descrizione: 'Chi aspetta un distintivo nelle tue unità, con il foglio da stampare',
      contatore: p.distintivi_da_consegnare || undefined,
    })
  }
  // One block per unit served (DEC-303): with two parallel reparti it is clear whose
  // Imprese and Passaggi are which.
  for (const u of p.unita_servizio ?? []) {
    const sezione = u.nome
    voci.push({
      nome: u.nome,
      nomeInSezione: 'Progressione',
      icona: 'compass',
      to: { name: 'sentiero-unita', params: { id: u.id } },
      descrizione: "La progressione dell'unità",
      sezione,
      // The unit's page is for the capi: the server says who is one (DEC-404).
      sezioneTo: p.capo ? { name: 'unita-dettaglio', params: { id: u.id } } : undefined,
    })
    if (u.tipo === 'REPARTO') {
      voci.push({
        nome: 'Imprese',
        icona: 'flag',
        to: { name: 'imprese', params: { id: u.id } },
        sottovoce: true,
        sezione,
      })
    }
    if (u.tipo === 'CLAN_FUOCO') {
      voci.push({
        nome: 'Carta di clan',
        icona: 'file-earmark-text',
        to: { name: 'carta-clan', params: { id: u.id } },
        sottovoce: true,
        sezione,
      })
    }
    voci.push({
      nome: 'Passaggi',
      icona: 'signpost-split',
      to: { name: 'passaggi', params: { id: u.id } },
      sottovoce: true,
      sezione,
    })
  }
  if (p.altre_unita?.length) {
    voci.push({
      nome: 'Altre unità',
      icona: 'collection',
      to: '/progressione/altre-unita',
      descrizione: 'La progressione delle unità in cui non servi, da guardare',
    })
  }
  return voci
}

export function gruppiMenu(p: Profilo, contatori: Contatori = {}): Gruppo[] {
  const membro = !!p.persona || p.tutelati.length > 0
  const decide = (p.iscrizioni_da_decidere ?? 0) + (p.iscrizioni_da_verificare ?? 0)
  const gruppi: Gruppo[] = [
    {
      chiave: 'bacheca',
      titolo: 'Bacheca',
      icona: 'megaphone',
      voci: membro
        ? [
            {
              nome: 'Bacheca',
              icona: 'megaphone',
              to: '/bacheca',
              descrizione: 'Avvisi dei capi per la tua unità e per il gruppo',
            },
            {
              nome: 'Download',
              icona: 'download',
              to: '/download',
              descrizione: 'I documenti del gruppo e il Progetto Educativo di Gruppo',
            },
          ]
        : [],
    },
    {
      chiave: 'famiglia',
      titolo: 'La mia famiglia',
      icona: 'people',
      voci: p.tutelati.map((t) => ({
        nome: `${t.nome} ${t.cognome}`,
        icona: 'person-heart' as const,
        to: { name: 'persona', params: { id: t.id } },
        descrizione: 'Scheda, progressione e fascicolo',
      })),
    },
    {
      chiave: 'gruppo',
      titolo: 'Il mio gruppo',
      icona: 'diagram-3',
      // In this order, the group's structure first (DEC-383).
      voci: solo([
        (p.capo || p.amministratore_tecnico) && {
          // Organigramma since DEC-299 (was «Incarichi di gruppo»).
          nome: 'Organigramma',
          icona: 'person-badge',
          to: '/gruppo',
          descrizione: p.capo
            ? 'Capigruppo, tesorieri, staff delle unità e servizi di supporto'
            : 'Nomina il primo capogruppo del gruppo',
        },
        p.capo && {
          nome: 'Unità',
          icona: 'collection',
          to: '/unita',
          descrizione: 'Branchi, cerchi, reparti, clan e Comunità capi',
        },
        // DEC-406
        p.capo && {
          nome: 'Turni del gruppo',
          icona: 'calendar-week',
          to: '/turni-gruppo',
          descrizione: 'A quale unità tocca, per esempio, la pulizia della sede',
        },
        p.capo && {
          nome: 'Genitori',
          icona: 'people',
          to: '/genitori',
          descrizione: 'Chi ha la responsabilità genitoriale dei ragazzi/e',
        },
        p.capo && {
          nome: 'Soci',
          icona: 'person-vcard',
          to: '/soci',
          descrizione: 'Capi e ragazzi/e censiti',
        },
        // DEC-447: the staff and the capigruppo follow the members' privacy forms.
        (p.capogruppo || (p.unita_servizio?.length ?? 0) > 0) &&
          !p.capo_in_attesa && {
            nome: 'Privacy dei soci',
            icona: 'shield-check',
            to: '/privacy-soci',
            descrizione: 'Chi non ha ancora il modulo privacy a posto',
          },
        // DEC-516: privacy forms and medical scans to check, one after the other.
        ((p.documenti_da_verificare ?? 0) > 0 ||
          ((p.capogruppo || (p.unita_servizio?.length ?? 0) > 0) && !p.capo_in_attesa)) && {
          nome: 'Documenti da verificare',
          icona: 'check2-square',
          to: '/documenti-da-verificare',
          descrizione: 'Moduli privacy firmati e documenti della scheda medica',
          contatore: p.documenti_da_verificare || undefined,
        },
        (decide > 0 || p.capogruppo || (p.unita_servizio?.length ?? 0) > 0) && {
          nome: 'Richieste di iscrizione',
          icona: 'person-plus',
          to: '/iscrizioni',
          descrizione: 'Nuovi soci da accogliere e moduli da verificare',
          contatore: p.iscrizioni_da_decidere || undefined,
        },
        p.vede_lista_attesa && {
          nome: "Lista d'attesa",
          icona: 'hourglass-split',
          to: '/attesa',
          descrizione: 'Chi vuole entrare nel gruppo, per età e unità consigliata',
        },
        p.formazione_capi && {
          nome: 'Formazione capi',
          icona: 'award',
          to: '/buonacaccia/formazione',
          descrizione: 'I campi di formazione dei capi, per la Zona',
        },
      ]),
    },
    {
      chiave: 'attivita',
      titolo: 'Attività',
      icona: 'calendar-event',
      voci: solo([
        membro && {
          nome: 'Eventi',
          icona: 'calendar3',
          to: '/eventi',
          descrizione: 'Uscite e campi; partecipazione e presenze',
        },
        // Under Eventi, also in the breadcrumb (DEC-390).
        p.eventi_buonacaccia && {
          nome: 'Eventi su BuonaCaccia',
          icona: 'calendar-event',
          to: '/buonacaccia',
          descrizione: 'Piccole Orme, campetti, formazione: iscrizioni e liberatorie',
          sottovoce: true,
        },
        // DEC-565: every capo, for any unit.
        !!p.da_iscrivere_buonacaccia && {
          nome: 'Da iscrivere',
          icona: 'person-plus',
          to: '/buonacaccia/da-iscrivere',
          descrizione: "Chi iscrivere quando si aprono le iscrizioni, e com'è andata",
          sottovoce: true,
        },
        // On the Home next to the Bacheca (DEC-286, HomeView).
        membro && {
          nome: 'Riunioni',
          icona: 'calendar-event',
          to: '/riunioni',
          descrizione: 'Le riunioni di unità e di squadriglia',
        },
        membro && {
          nome: 'Calendario',
          icona: 'calendar-week',
          to: '/calendario',
          descrizione: 'I prossimi eventi tuoi e dei tuoi figli, da aggiungere al telefono',
          sottovoce: true,
        },
        // DEC-460, after the Riunioni and their Calendario: who reads at least one set of minutes.
        !!p.verbali && {
          nome: 'Verbali',
          icona: 'journal-text',
          to: '/verbali',
          descrizione: 'I verbali delle riunioni, per tipo e per anno',
        },
        p.capo && {
          nome: 'Al campo',
          icona: 'backpack',
          to: '/campo',
          descrizione: "Contatti, farmaci e allergie dell'unità, anche senza rete",
        },
        p.squadriglie.length > 0 && {
          nome: 'La mia squadriglia',
          icona: 'flag',
          to: '/squadriglia',
          descrizione: 'I numeri di telefono della squadriglia',
        },
        // DEC-410
        !!p.bozza_squadriglie && {
          nome: 'Le squadriglie future',
          icona: 'flag',
          to: `/bozze-squadriglie/${p.bozza_squadriglie}`,
          descrizione: 'Come saranno le squadriglie, decise dallo staff',
        },
        // DEC-416: the capi and who has a totem name; the capi count the images to approve.
        p.tribu && {
          nome: 'La mia tribù',
          icona: 'fire',
          to: '/tribu',
          descrizione: 'I nomi di totem del gruppo',
          contatore: p.immagini_totem_da_approvare || undefined,
        },
        // DEC-437, only while the group keeps it switched on (DEC-421).
        !!p.cerimonie && {
          nome: 'Cerimonie e tradizioni',
          icona: 'book',
          to: '/cerimonie',
          descrizione: 'Il libro delle cerimonie e delle tradizioni del gruppo',
        },
        // DEC-422, only while the group keeps it switched on (DEC-421).
        !!p.babbo_natale && {
          nome: 'Babbo Natale segreto',
          icona: 'gift',
          to: '/babbo-natale',
          descrizione: 'Gli scambi di regali: a chi fai il regalo',
        },
        // DEC-407
        p.storia_squadriglie && {
          nome: 'Storia delle squadriglie',
          icona: 'journal-text',
          to: '/storia-squadriglie',
          descrizione: 'Le squadriglie del reparto, di oggi e del passato',
        },
      ]),
    },
    {
      chiave: 'progressione',
      titolo: nomeProgressione(p),
      icona: 'compass',
      voci: progressione(p),
    },
    {
      chiave: 'economia',
      titolo: 'Gestione economica',
      icona: 'cash-coin',
      voci: solo([
        (p.gestisce_quote || p.unita_quote.length > 0) && {
          nome: 'Quote',
          icona: 'receipt',
          to: '/quote',
          descrizione: p.gestisce_quote
            ? 'Tipi di quota, emissione e chi ha pagato'
            : 'Chi ha pagato nelle unità',
        },
        ((p.pagamenti_da_verificare ?? 0) > 0 || p.gestisce_quote) && {
          nome: 'Pagamenti da verificare',
          icona: 'check2-square',
          to: '/pagamenti-da-verificare',
          descrizione: 'PayPal e bonifici segnalati dalle famiglie',
          contatore: p.pagamenti_da_verificare || undefined,
        },
        p.rimborsa_spese && {
          nome: 'Spese da rimborsare',
          icona: 'receipt-cutoff',
          to: '/spese-da-rimborsare',
          descrizione: 'Quello che i capi hanno pagato per il gruppo',
          contatore: p.spese_da_rimborsare || undefined,
        },
        p.vede_cassa && {
          nome: 'Prima nota',
          icona: 'journal-text',
          to: '/cassa',
          descrizione: 'Casse, movimenti, rimborsi e rendiconto',
        },
        p.gestisce_quote && {
          nome: 'Estratto conto',
          icona: 'bank',
          to: '/banca',
          descrizione: 'I movimenti della banca, da abbinare a quote e versamenti',
        },
      ]),
    },
    {
      // DEC-483, a group of its own (DEC-496), only while the group keeps it on (DEC-421).
      chiave: 'scoutshop',
      titolo: 'ScoutShop',
      icona: 'bag',
      voci: solo([
        !!p.scoutshop && {
          nome: 'Negozio',
          icona: 'bag',
          to: '/scoutshop',
          descrizione:
            "Un capo dell'uniforme o un distintivo da ricomprare, da chiedere allo staff",
        },
        !!p.scoutshop && {
          nome: 'Le mie richieste',
          icona: 'list-check',
          to: '/scoutshop/richieste',
          descrizione: 'Cosa hai chiesto, a che punto è e cosa resta da pagare',
        },
        !!p.scoutshop_gestisce && {
          nome: 'Richieste da gestire',
          icona: 'inbox',
          to: '/scoutshop/gestione',
          descrizione: 'Le richieste delle famiglie, gli ordini e le consegne',
          contatore: p.scoutshop_da_confermare || undefined,
        },
        !!p.scoutshop_deposito && {
          nome: 'Deposito',
          icona: 'archive',
          to: '/scoutshop/deposito',
          descrizione: 'I pezzi già comprati, del gruppo e delle unità',
        },
        !!p.scoutshop_gestisce && {
          nome: 'Catalogo',
          icona: 'card-list',
          to: '/scoutshop/catalogo',
          descrizione: 'Gli articoli dal sito dello ScoutShop, aggiornati e corretti',
          contatore: p.scoutshop_catalogo_da_vedere || undefined,
        },
        !!p.scoutshop_gestisce && {
          nome: 'Kit',
          icona: 'box-seam',
          to: '/scoutshop/kit',
          descrizione: 'Cosa serve, per esempio a chi entra: le famiglie scelgono dal kit',
        },
      ]),
    },
    {
      chiave: 'buonastrada',
      titolo: 'BuonaStrada',
      icona: 'arrow-left-right',
      voci: solo([
        (p.censimento || p.vede_censimento) && {
          nome: 'Censimento',
          icona: 'clipboard-check',
          to: '/censimento',
          descrizione: "Privacy, quota di censimento e scheda medica di ogni socio, per l'anno",
        },
        (p.capogruppo || p.amministratore_tecnico || p.delegato_censimenti) && {
          nome: 'Importa da BuonaStrada',
          icona: 'upload',
          to: '/importazione',
          descrizione: 'Carica l\'export "Ricerca soci" (CSV)',
        },
        (p.capogruppo || p.delegato_censimenti) && {
          nome: 'Iscrizioni da inserire',
          icona: 'person-lines-fill',
          to: '/iscrizioni-buonastrada',
          descrizione: 'Nuovi soci completi, da copiare in BuonaStrada',
          contatore: p.iscrizioni_da_inserire || undefined,
        },
        (p.capogruppo || p.amministratore_tecnico) && {
          nome: 'Correzioni da inoltrare',
          icona: 'pencil-square',
          to: '/correzioni',
          descrizione: "Dati corretti nell'app, da mandare alla segreteria",
          contatore: contatori.correzioni || undefined,
        },
      ]),
    },
    {
      chiave: 'amministrazione',
      titolo: 'Amministrazione',
      icona: 'gear',
      voci: solo([
        p.vede_impostazioni && {
          nome: 'Impostazioni',
          icona: 'sliders',
          to: '/impostazioni',
          // Each one sees only the sections they may change (ImpostazioniView).
          descrizione: p.capogruppo
            ? 'Sito, stampe, pagamenti, modelli delle email, privacy policy'
            : p.amministratore_tecnico
              ? 'Sito, modelli delle email, privacy policy, email di prova'
              : 'Come le famiglie possono pagare le quote',
        },
        p.capogruppo && {
          nome: 'Modulistica',
          icona: 'file-earmark-text',
          to: '/modulistica',
          descrizione: 'Moduli da firmare per le iscrizioni',
        },
        p.capogruppo && {
          nome: 'Richieste privacy',
          icona: 'shield-lock',
          to: '/diritti',
          descrizione: 'Accesso, copia e cancellazione dei dati',
        },
        p.vede_chi_vede_cosa && {
          nome: 'Chi vede cosa',
          icona: 'eye',
          to: '/chi-vede-cosa',
          descrizione: "Chi legge e chi cambia i dati nell'app",
        },
        p.gruppi_google && {
          nome: 'Mailing list',
          icona: 'envelope-at',
          to: '/mailing-list',
          descrizione: 'I gruppi Google di staff, genitori, R/S e Comunità capi',
        },
        // For all who read the list, the ragazzi of the reparto too (DEC-350, DEC-383).
        p.vede_animali && {
          nome: 'Animali di squadriglia',
          icona: 'feather',
          to: '/animali-squadriglia',
          descrizione: 'Gli animali tra cui scegliere, con i colori e i loro significati',
        },
        // Any capo already in BuonaStrada, whatever their role (DEC-398, DEC-574).
        p.capo &&
          !p.capo_in_attesa && {
            nome: 'Tipi di evento su BuonaCaccia',
            icona: 'list-ul',
            to: '/buonacaccia/tipologie',
            descrizione: 'I tipi tra cui scegliere, con chi può iscriversi',
          },
        p.amministratore_tecnico &&
          contatori.email_di_prova && {
            nome: 'Mailpit',
            icona: 'envelope-open',
            to: '/mailpit/',
            esterna: true,
            descrizione: 'Le email trattenute dalla modalità di prova',
          },
        p.amministratore_tecnico && {
          nome: 'Account',
          icona: 'people',
          to: '/amministrazione/account',
          descrizione: 'Tutti gli account: accessi, dispositivi, blocchi',
        },
        // Updating the server (DEC-446): as the admin, only in a browser tab.
        p.amministratore_tecnico &&
          !appInstallata() && {
            nome: 'Aggiornamenti',
            icona: 'cloud-upload',
            to: '/aggiornamenti',
            descrizione: 'La versione del server e il suo aggiornamento',
          },
        // Only in a browser tab, never in the installed app (DEC-436): the admin is for the
        // technical administrators and delicate accesses, not something done from the app.
        p.amministratore_tecnico &&
          !appInstallata() && {
            nome: 'Pannello di amministrazione',
            icona: 'tools',
            to: '/admin/',
            esterna: true,
            descrizione: 'Il pannello tecnico di Django',
          },
      ]),
    },
  ]
  return gruppi.filter((g) => g.voci.length > 0)
}

/** The profile menu under the avatar (DEC-242); lock and logout are buttons apart. */
export function vociProfilo(p: Profilo): Voce[] {
  const membro = !!p.persona || p.tutelati.length > 0
  return solo([
    p.persona && {
      nome: 'Il mio profilo',
      icona: 'person-circle',
      to: { name: 'persona', params: { id: p.persona.id } },
      descrizione: 'La tua scheda',
    },
    {
      nome: 'A chi rivolgersi',
      icona: 'life-preserver',
      to: { name: 'a-chi-rivolgersi' },
      descrizione: 'Chi ascolta per la tutela di ragazzi e ragazze: capi unità, capigruppo, AE',
    },
    {
      nome: 'Privacy e preferenze',
      icona: 'shield-check',
      to: '/email',
      descrizione: 'Chi vede i tuoi dati, quali email ricevere, i pulsanti accanto ai telefoni',
    },
    {
      nome: 'Password e sicurezza',
      icona: 'key',
      to: '/dispositivi',
      descrizione: 'Password, passkey, dispositivi e protezione del dispositivo',
    },
    membro && {
      nome: 'Le mie quote',
      icona: 'wallet2',
      to: '/mie-quote',
      descrizione: 'Quote da pagare, pagamenti e ricevute',
    },
    p.capo &&
      !p.capo_in_attesa && {
        nome: 'Le mie spese',
        icona: 'receipt-cutoff',
        to: '/spese',
        descrizione: 'Quello che hai pagato per il gruppo, da farti rimborsare',
      },
    p.mie_iscrizioni > 0 && {
      nome: 'La mia iscrizione',
      icona: 'person-lines-fill',
      to: '/mia-iscrizione',
      descrizione: 'Stato delle richieste, dati e moduli da completare',
    },
    // Anyone with an account, parents and ragazzi too (DEC-304, DEC-383).
    {
      nome: 'Invita nel gruppo',
      icona: 'qr-code',
      to: '/invita',
      descrizione: "Link, QR code e volantino della lista d'attesa",
    },
    p.puo_vedere_come &&
      !p.impersonazione && {
        nome: "Guarda l'app come…",
        icona: 'eye',
        to: '/guarda-come',
        descrizione: 'Come la vede un altro ruolo o una persona, senza toccare niente',
      },
    p.puo_impersonare &&
      !p.impersonazione && {
        nome: 'Impersona',
        icona: 'incognito',
        to: '/impersonazioni',
        descrizione: "Usa l'app come un'altra persona, per aiutarla",
      },
    {
      nome: 'Informazioni',
      icona: 'info-circle',
      to: '/informazioni',
      descrizione: 'I dati tecnici da copiare quando segnali un problema',
    },
  ])
}
