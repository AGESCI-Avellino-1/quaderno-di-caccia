import { createRouter, createWebHistory } from 'vue-router'

import { titoloPagina } from '@/navigazione/menu'
import { eliminaScadute } from '@/offline/buste'
import * as cassaforte from '@/sicurezza/cassaforte'
import { chiudiSessione, daChiudere } from '@/sicurezza/sessioneDaChiudere'
import { controllaRevoca } from '@/sicurezza/dispositivo'
import { useSessioneStore } from '@/stores/sessione'
import { useSitoStore } from '@/stores/sito'

declare module 'vue-router' {
  interface RouteMeta {
    /** Reachable without login. */
    pubblica?: boolean
    /** Menu guard only: the API enforces the real permission. */
    richiede?: 'capo' | 'importazione'
  }
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'home', component: () => import('@/views/HomeView.vue') },
    {
      // A group of the menu with only its entries, from the breadcrumb (DEC-382).
      path: '/sezione/:chiave',
      name: 'sezione',
      component: () => import('@/views/SezioneView.vue'),
      props: true,
    },
    {
      path: '/accesso',
      name: 'accesso',
      component: () => import('@/views/AccessoView.vue'),
      meta: { pubblica: true },
    },
    {
      path: '/sblocco',
      name: 'sblocco',
      component: () => import('@/views/SbloccoView.vue'),
      meta: { pubblica: true },
    },
    {
      path: '/protezione',
      name: 'protezione',
      component: () => import('@/views/ProtezioneView.vue'),
    },
    {
      // A ragazzo's personal link (DEC-309).
      path: '/attiva/:codice/:segreto',
      name: 'attiva',
      component: () => import('@/views/AttivaView.vue'),
      meta: { pubblica: true },
      props: true,
    },
    {
      path: '/invito/:token',
      name: 'invito',
      component: () => import('@/views/InvitoView.vue'),
      meta: { pubblica: true },
      props: true,
    },
    {
      path: '/account/verifica-email/:chiave',
      name: 'verifica-email',
      component: () => import('@/views/VerificaEmailView.vue'),
      meta: { pubblica: true },
      props: true,
    },
    {
      path: '/account/reimposta-password/:chiave?',
      name: 'reimposta-password',
      component: () => import('@/views/ReimpostaPasswordView.vue'),
      meta: { pubblica: true },
      props: true,
    },
    // Members and parents apart, two pages of the same view; the old address is the members.
    {
      path: '/soci',
      name: 'persone',
      component: () => import('@/views/PersoneView.vue'),
      props: { tipo: 'soci' },
    },
    {
      path: '/genitori',
      name: 'genitori',
      component: () => import('@/views/PersoneView.vue'),
      props: { tipo: 'genitori' },
    },
    { path: '/persone', redirect: (to) => ({ name: 'persone', query: to.query }) },
    {
      path: '/persone/:id(\\d+)',
      name: 'persona',
      component: () => import('@/views/PersonaView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      // The members without the privacy in order, for the staff and the capigruppo (DEC-447).
      path: '/privacy-soci',
      name: 'privacy-soci',
      component: () => import('@/views/PrivacySociView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // The privacy form of a member (DEC-447).
      path: '/persone/:id(\\d+)/privacy',
      name: 'privacy-socio',
      component: () => import('@/views/PrivacyView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      path: '/persone/:id(\\d+)/sanitarie',
      name: 'sanitarie',
      component: () => import('@/views/SanitarieView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      path: '/campo',
      name: 'campo',
      component: () => import('@/views/CampoView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      path: '/unita',
      name: 'unita',
      component: () => import('@/views/UnitaView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      path: '/unita/:id(\\d+)',
      name: 'unita-dettaglio',
      component: () => import('@/views/UnitaDettaglioView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
      meta: { richiede: 'capo' },
    },
    {
      // Turns that go round the units (DEC-406): every capo reads them, the API decides who
      // changes them.
      path: '/turni-gruppo',
      name: 'turni-gruppo',
      component: () => import('@/views/TurniGruppoView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // The draft of the future patrols (DEC-410): the reparto staff and the capigruppo.
      path: '/unita/:id(\\d+)/riorganizzazione',
      name: 'riorganizzazione',
      component: () => import('@/views/RiorganizzazioneView.vue'),
      props: (rotta) => ({ unita: Number(rotta.params.id) }),
      meta: { richiede: 'capo' },
    },
    {
      // The same draft, read only, for the future CSQ and VCSQ: the API decides (DEC-410).
      path: '/bozze-squadriglie/:id(\\d+)',
      name: 'bozza-squadriglie',
      component: () => import('@/views/RiorganizzazioneView.vue'),
      props: (rotta) => ({ bozza: Number(rotta.params.id) }),
    },
    {
      // Kept as a memory, reached only from the unit's page (DEC-403).
      path: '/unita/:id(\\d+)/squadriglie-archiviate',
      name: 'squadriglie-archiviate',
      component: () => import('@/views/SquadriglieArchiviateView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
      meta: { richiede: 'capo' },
    },
    {
      // Capi, and the technical administrator for the first capogruppo: the API decides.
      path: '/gruppo',
      name: 'gruppo',
      component: () => import('@/views/GruppoView.vue'),
    },
    {
      // Capigruppo: the API decides (DEC-355).
      path: '/criteri-ammissione',
      name: 'criteri-ammissione',
      component: () => import('@/views/CriteriAmmissioneView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // Not /animali: that is the folder of the images, which nginx would answer for.
      // Ragazzi and staff of the reparti, capigruppo: the API decides (DEC-350).
      path: '/animali-squadriglia',
      name: 'animali-squadriglia',
      component: () => import('@/views/AnimaliSquadrigliaView.vue'),
    },
    {
      // Any capo reads it, the capigruppo change it: the API decides (DEC-347).
      path: '/gruppo/scheda-incarichi',
      name: 'scheda-incarichi',
      component: () => import('@/views/SchedaIncarichiView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // The technical data for a report (DEC-387), public: also with the app locked.
      path: '/informazioni',
      name: 'informazioni',
      component: () => import('@/views/InformazioniView.vue'),
      meta: { pubblica: true },
    },
    {
      // Privacy policy and terms, public (DEC-266).
      path: '/privacy',
      name: 'privacy',
      component: () => import('@/views/PaginaLegaleView.vue'),
      meta: { pubblica: true },
      props: { chiave: 'privacy' },
    },
    {
      path: '/termini',
      name: 'termini',
      component: () => import('@/views/PaginaLegaleView.vue'),
      meta: { pubblica: true },
      props: { chiave: 'termini' },
    },
    {
      path: '/impostazioni/pagine/:chiave(privacy|termini)',
      name: 'pagina-legale-modifica',
      component: () => import('@/views/PaginaLegaleModificaView.vue'),
      props: true,
    },
    {
      // The waiting list, public: no account (DEC-256); the personal link (DEC-257).
      path: '/lista-attesa',
      name: 'lista-attesa',
      component: () => import('@/views/ListaAttesaView.vue'),
      meta: { pubblica: true },
    },
    {
      path: '/lista-attesa/:token',
      name: 'mia-attesa',
      component: () => import('@/views/MiaAttesaView.vue'),
      meta: { pubblica: true },
      props: true,
    },
    {
      // The link sent to a new address for the mailing lists: also without an account.
      path: '/mailing-list/conferma/:segreto',
      name: 'mailing-list-conferma',
      component: () => import('@/views/ConfermaMailingListView.vue'),
      meta: { pubblica: true },
      props: true,
    },
    {
      // «Invita nel gruppo» (DEC-304): anyone with an account, also offline.
      path: '/invita',
      name: 'invita',
      component: () => import('@/views/InvitaView.vue'),
    },
    {
      // The waiting list for the capi (DEC-259): the API decides.
      path: '/attesa',
      name: 'attesa',
      component: () => import('@/views/AttesaView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // Joining from the app with a registration code: reachable without an account.
      path: '/iscrizione/:codice',
      name: 'iscrizione',
      component: () => import('@/views/IscrizioneView.vue'),
      meta: { pubblica: true },
      props: true,
    },
    {
      path: '/mia-iscrizione',
      name: 'mia-iscrizione',
      component: () => import('@/views/MiaIscrizioneView.vue'),
    },
    {
      // The census table (DEC-458): capigruppo and the census delegate; a staff reads its units'
      // rows (DEC-516). The API decides.
      path: '/censimento',
      name: 'censimento',
      component: () => import('@/views/CensimentoView.vue'),
    },
    {
      // Capigruppo and the census delegate: the API decides.
      path: '/iscrizioni-buonastrada',
      name: 'iscrizioni-buonastrada',
      component: () => import('@/views/IscrizioniBuonaStradaView.vue'),
    },
    {
      // Capigruppo: the API decides.
      path: '/modulistica',
      name: 'modulistica',
      component: () => import('@/views/ModulisticaView.vue'),
    },
    {
      // Unit staff and capigruppo: the API lists only what this user decides.
      path: '/iscrizioni',
      name: 'iscrizioni',
      component: () => import('@/views/IscrizioniView.vue'),
    },
    {
      // Capigruppo: the API decides (DEC-102).
      path: '/diritti',
      name: 'diritti',
      component: () => import('@/views/DirittiView.vue'),
    },
    {
      // Capigruppo and administrators who are capi: the API decides (DEC-596).
      path: '/chi-vede-cosa',
      name: 'chi-vede-cosa',
      component: () => import('@/views/ChiVedeCosaView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      path: '/persone/:id(\\d+)/fascicolo',
      name: 'fascicolo',
      component: () => import('@/views/FascicoloView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      // Patrol members: the API decides (DEC-13).
      path: '/squadriglia',
      name: 'squadriglia',
      component: () => import('@/views/SquadrigliaView.vue'),
    },
    {
      // The totem names (DEC-416): the API decides who sees them.
      path: '/tribu',
      name: 'tribu',
      component: () => import('@/views/TribuView.vue'),
    },
    {
      // The book of ceremonies (DEC-437): the API decides, and answers 404 while the feature
      // is off (DEC-421).
      path: '/cerimonie',
      name: 'cerimonie',
      component: () => import('@/views/CerimonieView.vue'),
    },
    {
      path: '/cerimonie/nuova',
      name: 'nuova-voce-libro',
      component: () => import('@/views/VoceLibroView.vue'),
    },
    {
      path: '/cerimonie/:id(\\d+)',
      name: 'voce-libro',
      component: () => import('@/views/VoceLibroView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      // ScoutShop orders (DEC-483): the API answers 404 while the feature is off (DEC-421).
      // One page, one view per entry of the ScoutShop menu (DEC-496): the shop, the family's
      // requests, the staff's requests, the catalog.
      path: '/scoutshop',
      name: 'scoutshop',
      component: () => import('@/views/ScoutShopView.vue'),
      props: { vista: 'negozio' },
    },
    {
      path: '/scoutshop/richieste',
      name: 'scoutshop-richieste',
      component: () => import('@/views/ScoutShopView.vue'),
      props: { vista: 'mie' },
    },
    {
      path: '/scoutshop/gestione',
      name: 'scoutshop-gestione',
      component: () => import('@/views/ScoutShopView.vue'),
      props: { vista: 'gestione' },
    },
    {
      // The stocks, for every capo (DEC-543).
      path: '/scoutshop/deposito',
      name: 'scoutshop-deposito',
      component: () => import('@/views/ScoutShopView.vue'),
      props: { vista: 'deposito' },
    },
    {
      path: '/scoutshop/catalogo',
      name: 'scoutshop-catalogo',
      component: () => import('@/views/ScoutShopView.vue'),
      props: { vista: 'catalogo' },
    },
    {
      path: '/scoutshop/kit',
      name: 'scoutshop-kit',
      component: () => import('@/views/ScoutShopView.vue'),
      props: { vista: 'kit' },
    },
    {
      path: '/scoutshop/elenco',
      name: 'scoutshop-elenco',
      component: () => import('@/views/ScoutShopView.vue'),
      props: { vista: 'elenco' },
    },
    {
      // Babbo Natale segreto (DEC-422): the API decides, and answers 404 while the feature is
      // off (DEC-421).
      path: '/babbo-natale',
      name: 'babbo-natale',
      component: () => import('@/views/BabboNataleView.vue'),
    },
    {
      path: '/babbo-natale/:id(\\d+)',
      name: 'scambio-regali',
      component: () => import('@/views/ScambioRegaliView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      // Esploratori and guide: the API decides (DEC-407).
      path: '/storia-squadriglie',
      name: 'storia-squadriglie',
      component: () => import('@/views/StoriaSquadriglieView.vue'),
    },
    {
      // Capigruppo: the API decides (DEC-31).
      path: '/correzioni',
      name: 'correzioni',
      component: () => import('@/views/CorrezioniView.vue'),
    },
    {
      // Group, Co.Ca. and unit treasurers: the API decides (DEC-80…DEC-84, DEC-92).
      path: '/quote',
      name: 'quote',
      component: () => import('@/views/QuoteView.vue'),
    },
    {
      // Signed privacy forms and medical scans, one after the other (DEC-516; the API decides).
      path: '/documenti-da-verificare',
      name: 'documenti-da-verificare',
      component: () => import('@/views/DocumentiDaVerificareView.vue'),
    },
    {
      // Payments the families reported: who records payments checks them (DEC-255).
      path: '/pagamenti-da-verificare',
      name: 'pagamenti-da-verificare',
      component: () => import('@/views/PagamentiDaVerificareView.vue'),
    },
    {
      // Expenses of capi still to refund, for who may refund them (DEC-379, the API decides).
      path: '/spese-da-rimborsare',
      name: 'spese-da-rimborsare',
      component: () => import('@/views/SpeseDaRimborsareView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // The bank statement: group treasurer and capigruppo; the API decides (DEC-221).
      path: '/banca',
      name: 'banca',
      component: () => import('@/views/BancaView.vue'),
    },
    {
      // Notices for the user's units and the group; the API decides (DEC-218).
      path: '/bacheca',
      name: 'bacheca',
      component: () => import('@/views/BachecaView.vue'),
    },
    {
      // Documents and the Progetto Educativo di Gruppo: the API decides (DEC-341, DEC-343).
      path: '/download',
      name: 'download',
      component: () => import('@/views/DownloadView.vue'),
    },
    {
      // The Progetto Educativo di Gruppo in force, for anyone (DEC-344).
      path: '/peg',
      name: 'peg',
      component: () => import('@/views/PegPubblicoView.vue'),
      meta: { pubblica: true },
    },
    {
      // The family's own fees: the API decides (DEC-16).
      path: '/mie-quote',
      name: 'mie-quote',
      component: () => import('@/views/MieQuoteView.vue'),
    },
    {
      // Where PayPal sends the family back (DEC-533).
      path: '/mie-quote/paypal/:riferimento([0-9a-f-]{36})',
      name: 'paypal',
      component: () => import('@/views/PaypalView.vue'),
      props: true,
    },
    {
      // Events of the user and their children; every event for the capi (DEC-75).
      path: '/eventi',
      name: 'eventi',
      component: () => import('@/views/EventiView.vue'),
    },
    {
      // Month or list of the user's events, files and subscription (DEC-286).
      path: '/calendario',
      name: 'calendario',
      component: () => import('@/views/CalendarioView.vue'),
    },
    {
      path: '/eventi/:id(\\d+)',
      name: 'evento',
      component: () => import('@/views/EventoView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      // The envelope for the hospital kept on this device, read also offline (DEC-595).
      path: '/eventi/:id(\\d+)/busta',
      name: 'busta-ospedale',
      component: () => import('@/views/BustaOspedaleView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
      meta: { richiede: 'capo' },
    },
    {
      // The capi's file: the capo and the whole Co.Ca. (DEC-206, the API decides).
      path: '/persone/:id(\\d+)/fascicolo-capo',
      name: 'fascicolo-capo',
      component: () => import('@/views/FascicoloCapoView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      // The file of a year: capi, the person, the parents; each section as allowed
      // (DEC-38, the API decides).
      path: '/persone/:id(\\d+)/fascicolo-anno',
      name: 'fascicolo-anno',
      component: () => import('@/views/FascicoloAnnoView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      // The sentiero of one E/G: staff, the ragazzo, parents, CSQ (the API decides).
      path: '/persone/:id(\\d+)/sentiero',
      name: 'sentiero',
      component: () => import('@/views/SentieroView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      // The Sentiero of the members, for their CSQ; the API decides (DEC-564).
      path: '/squadriglia/sentiero',
      name: 'sentiero-squadriglia',
      component: () => import('@/views/SentieroSquadrigliaView.vue'),
    },
    {
      // The Carta di clan: clan, novices, parents and capi; the API decides (DEC-228).
      path: '/unita/:id(\\d+)/carta-clan',
      name: 'carta-clan',
      component: () => import('@/views/CartaClanView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      // The units a capo does not serve, to read their progression (DEC-381).
      path: '/progressione/altre-unita',
      name: 'altre-unita',
      component: () => import('@/views/AltreUnitaView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // The reparto at a glance: capi (DEC-72).
      path: '/unita/:id(\\d+)/sentiero',
      name: 'sentiero-unita',
      component: () => import('@/views/SentieroUnitaView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
      meta: { richiede: 'capo' },
    },
    {
      // The badges to hand over in all the units the capo serves (DEC-559).
      path: '/distintivi',
      name: 'distintivi',
      component: () => import('@/views/DistintiviUnitaView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // The badges to hand over: capi (DEC-556).
      path: '/unita/:id(\\d+)/distintivi',
      name: 'distintivi-unita',
      component: () => import('@/views/DistintiviUnitaView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
      meta: { richiede: 'capo' },
    },
    {
      // Imprese, posti d'azione, specialità di squadriglia: capi (DEC-64, DEC-65); also
      // the CSQ and the Consiglio d'impresa, for what they run (DEC-187, the API decides).
      path: '/unita/:id(\\d+)/imprese',
      name: 'imprese',
      component: () => import('@/views/ImpreseView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      // Passages to the next branch: capi see, unit staff and capigruppo act (DEC-69).
      path: '/unita/:id(\\d+)/passaggi',
      name: 'passaggi',
      component: () => import('@/views/PassaggiView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
      meta: { richiede: 'capo' },
    },
    {
      // Using the app as another user: capigruppo, administrators who are capi, unit
      // staff (the API decides).
      path: '/impersonazioni',
      name: 'impersonazioni',
      component: () => import('@/views/ImpersonazioniView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // Looking at the app as someone else, view only: the capigruppo (DEC-528).
      path: '/guarda-come',
      name: 'guarda-come',
      component: () => import('@/views/GuardaComeView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // Events on BuonaCaccia: the capi's registrations to follow; adults add their own
      // events (DEC-158, DEC-164). The API decides.
      path: '/buonacaccia',
      name: 'buonacaccia',
      component: () => import('@/views/BuonaCacciaView.vue'),
    },
    {
      // Who is to be registered on BuonaCaccia, for every event (DEC-565).
      path: '/buonacaccia/da-iscrivere',
      name: 'da-iscrivere-bc',
      component: () => import('@/views/DaIscrivereView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // The types of BuonaCaccia events and their constraints, for any capo (DEC-398).
      path: '/buonacaccia/tipologie',
      name: 'tipologie-buonacaccia',
      component: () => import('@/views/TipologieBCView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // Event forms, reusable over the years (DEC-161).
      path: '/buonacaccia/schede',
      name: 'schede-buonacaccia',
      component: () => import('@/views/SchedeBuonaCacciaView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // Capi training camps for the Zona: the capigruppo (DEC-164).
      path: '/buonacaccia/formazione',
      name: 'formazione-capi',
      component: () => import('@/views/FormazioneCapiView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // The Co.Ca. and the unit treasurers: the API decides (DEC-85…DEC-88).
      path: '/cassa',
      name: 'cassa',
      component: () => import('@/views/CassaView.vue'),
    },
    {
      // Expenses a capo paid out of pocket (DEC-86).
      path: '/spese',
      name: 'spese',
      component: () => import('@/views/SpeseView.vue'),
      meta: { richiede: 'capo' },
    },
    {
      // Whom to turn to about the protection of minors (DEC-457): everyone with an account.
      path: '/a-chi-rivolgersi',
      name: 'a-chi-rivolgersi',
      component: () => import('@/views/ARivolgersiView.vue'),
    },
    {
      path: '/email',
      name: 'email',
      component: () => import('@/views/EmailView.vue'),
    },
    {
      path: '/importazione',
      name: 'importazione',
      component: () => import('@/views/ImportazioneView.vue'),
      meta: { richiede: 'importazione' },
    },
    {
      path: '/dispositivi',
      name: 'dispositivi',
      component: () => import('@/views/DispositiviView.vue'),
    },
    { path: '/modifiche', name: 'modifiche', component: () => import('@/views/CodaView.vue') },
    {
      // Capigruppo, the technical administrator, the group treasurer: the API decides
      // what each one changes (DEC-248).
      path: '/impostazioni',
      name: 'impostazioni',
      component: () => import('@/views/ImpostazioniView.vue'),
    },
    {
      // Meetings, apart from the events (DEC-310); one meeting shows in the event page.
      path: '/riunioni',
      name: 'riunioni',
      component: () => import('@/views/RiunioniView.vue'),
    },
    {
      path: '/riunioni/:id(\\d+)',
      name: 'riunione',
      component: () => import('@/views/EventoView.vue'),
      props: (rotta) => ({ id: Number(rotta.params.id) }),
    },
    {
      // Every set of minutes one reads, by type of meeting and year (DEC-460).
      path: '/verbali',
      name: 'verbali',
      component: () => import('@/views/VerbaliView.vue'),
    },
    {
      // Updating the server, for the technical administrator, from a browser only (DEC-446).
      path: '/aggiornamenti',
      name: 'aggiornamenti',
      component: () => import('@/views/AggiornamentiView.vue'),
    },
    {
      // The mailing lists as Google Groups (DEC-558).
      path: '/mailing-list',
      name: 'mailing-list',
      component: () => import('@/views/MailingListView.vue'),
    },
    {
      path: '/mailing-list/persone',
      name: 'mailing-list-persone',
      component: () => import('@/views/MailingListPersoneView.vue'),
    },
    {
      // Every account, for the technical administrator (DEC-313).
      path: '/amministrazione/account',
      name: 'account',
      component: () => import('@/views/AccountView.vue'),
    },
    {
      // The way into the Django admin, which has no login page of its own.
      path: '/amministrazione/pannello',
      name: 'pannello',
      component: () => import('@/views/PannelloView.vue'),
    },
    {
      // The common footer of the emails (DEC-250).
      path: '/impostazioni/email-piede',
      name: 'piede-email',
      component: () => import('@/views/PiedeEmailView.vue'),
    },
    {
      // The list of the email templates, a page of its own (DEC-300).
      path: '/impostazioni/email',
      name: 'modelli-email',
      component: () => import('@/views/ModelliEmailView.vue'),
    },
    {
      // One email template (DEC-250): capigruppo and the technical administrator.
      path: '/impostazioni/email/:chiave',
      name: 'modello-email',
      component: () => import('@/views/ModelloEmailView.vue'),
      props: true,
    },
    {
      path: '/:percorso(.*)*',
      name: 'non-trovata',
      component: () => import('@/views/NonTrovataView.vue'),
      meta: { pubblica: true },
    },
  ],
})

let inizializzata = false

// Readable while the session of who left this device is still to be closed: nothing of an account.
const SENZA_ACCOUNT = new Set(['accesso', 'informazioni', 'privacy', 'termini'])

router.beforeEach(async (verso) => {
  if (!inizializzata) {
    await cassaforte.inizializza() // also wipes data past the offline expiry (DEC-97)
    await controllaRevoca() // a lost phone wipes itself here, before the PIN is asked
    await eliminaScadute().catch(() => {}) // envelopes past their day, no key needed (DEC-595)
    inizializzata = true
    void useSitoStore().carica() // public: the login page has the title too
  }
  // Data just wiped (revocation, expiry, wrong PINs): to the login page, saying why.
  const motivo = cassaforte.ultimoMotivo.value
  if (motivo) {
    cassaforte.ultimoMotivo.value = null
    useSessioneStore().dimentica()
    if (motivo !== 'uscita' && (verso.name !== 'accesso' || verso.query.motivo !== motivo)) {
      return { name: 'accesso', query: { motivo } }
    }
  }
  // The session of who left this device is still open on the server (no network, for example):
  // nobody is logged in until it is closed. The address asked for is kept, it may be a link
  // from an email. When these lines have just sent here, it is not worth another wait.
  const appenaProvato = verso.name === 'accesso' && !!verso.redirectedFrom && daChiudere.value
  if (appenaProvato || !(await chiudiSessione())) {
    useSessioneStore().dimentica()
    if (SENZA_ACCOUNT.has(String(verso.name))) return true
    return { name: 'accesso', query: { prossima: verso.fullPath } }
  }
  // Locked vault: nothing (not even the cached profile) is readable before unlocking.
  if (cassaforte.stato.value === 'bloccata') {
    // The technical data read nothing protected, and help most when unlocking fails (DEC-387).
    if (verso.name === 'sblocco' || verso.name === 'informazioni') return true
    return { name: 'sblocco', query: { prossima: verso.fullPath } }
  }
  if (verso.name === 'sblocco') return { name: 'home' }

  const sessione = useSessioneStore()
  if (!sessione.pronta) await sessione.carica()
  if (verso.meta.pubblica) return true
  if (!sessione.autenticato) return { name: 'accesso', query: { prossima: verso.fullPath } }
  // First login on this device: choose PIN or "solo online" before anything else.
  // An account still waiting for its registration has no data to protect yet.
  if (
    cassaforte.stato.value === 'da_configurare' &&
    sessione.profilo?.persona &&
    verso.name !== 'protezione'
  ) {
    return { name: 'protezione', query: { prossima: verso.fullPath } }
  }
  if (verso.meta.richiede === 'capo' && !sessione.capo) return { name: 'home' }
  if (verso.meta.richiede === 'importazione' && !sessione.puoImportare) return { name: 'home' }
  return true
})

// The page name for the [Pagina corrente] placeholder of the title (DEC-246).
router.afterEach((verso, da) => {
  // Only the query changed (a group opened, DEC-426; a filter): the same page keeps its name.
  if (verso.path === da.path && da.name) return
  useSitoStore().pagina = titoloPagina(String(verso.name), useSessioneStore().profilo)
})

export default router
