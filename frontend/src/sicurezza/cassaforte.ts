/**
 * The vault (DEC-97): encryption of local data, unlock with PIN or biometrics, wrong-PIN
 * limit, remote revocation and offline expiry.
 *
 * States:
 *   da_configurare → the user has not chosen yet (after the first login)
 *   solo_online    → nothing is kept on this device
 *   bloccata       → data exists, the key is not in memory
 *   sbloccata      → the key is in memory (never written anywhere)
 *
 * The data key lives only in this module's memory while unlocked. It is stored wrapped
 * twice at most: by a key derived from the PIN, and by a key derived from the passkey
 * PRF secret. Logout, revocation, expiry and too many wrong PINs delete everything.
 *
 * The app may be open in more than one tab, and one may stay open for days: the configuration
 * in memory is only a copy. Every change, count or automatic wipe reads the stored one first,
 * in the same transaction, and leaves alone a vault that another tab has made since then.
 */
import { ref } from 'vue'

import {
  avvolgi,
  casuali,
  chiaveDaPin,
  chiaveDaSegreto,
  cifra,
  decifra,
  ITERAZIONI_PIN,
  nuovaChiaveDati,
  svolgi,
  type Cifrato,
} from './cripto'
import { creaPasskeyDiSblocco, dimenticaCredenziale, leggiSegreto } from './biometria'
import { TOLLERANZA, adesso, chiediOra, oraSentita } from './orologio'
import { chiudiSessione } from './sessioneDaChiudere'
import {
  cancellaTutto,
  db as dbPredefinito,
  svuotaDatiLocali,
  type ConfigurazioneProtezione,
  type DatabaseQdc,
} from '@/offline/db'
import { dimenticaIscrizione } from '@/pwa/notifiche'

export type StatoCassaforte = 'da_configurare' | 'solo_online' | 'bloccata' | 'sbloccata'
export type MotivoCancellazione = 'revocato' | 'scaduto' | 'tentativi' | 'altro_account' | 'uscita'

export const TENTATIVI_MASSIMI = 5
// Exactly 6 digits since DEC-298 (before: at least 6). A longer PIN set before still
// unlocks, and the unlock page then asks for a new one.
export const LUNGHEZZA_PIN = 6

/** True for a PIN that can be chosen now. */
export function pinValido(pin: string): boolean {
  return new RegExp(`^\\d{${LUNGHEZZA_PIN}}$`).test(pin)
}

export class PinErrato extends Error {
  constructor(public readonly rimasti: number) {
    super(
      `PIN errato: ancora ${rimasti} tentativi, poi i dati su questo dispositivo verranno cancellati.`,
    )
  }
}

export class DatiCancellati extends Error {
  constructor(public readonly motivo: MotivoCancellazione) {
    super(MESSAGGI_CANCELLAZIONE[motivo])
  }
}

/** Another tab logged out, changed the PIN or belongs to another account by now. */
export class ProtezioneCambiata extends Error {
  constructor() {
    super('La protezione di questo dispositivo è cambiata in un’altra scheda: riprova.')
  }
}

export class OrologioIndietro extends Error {
  constructor() {
    super('Prima di sbloccare l’app serve la rete, per controllare la data.')
  }
}

export const MESSAGGI_CANCELLAZIONE: Record<MotivoCancellazione, string> = {
  revocato: 'Questo dispositivo è stato scollegato: i dati salvati qui sono stati cancellati.',
  scaduto:
    'Il dispositivo non si collega da troppi giorni: per sicurezza i dati salvati qui sono stati cancellati.',
  tentativi: 'Troppi PIN errati: i dati salvati su questo dispositivo sono stati cancellati.',
  altro_account:
    "Hai effettuato l'accesso con un altro account: i dati del precedente sono stati cancellati.",
  uscita: 'Sei uscito: i dati salvati su questo dispositivo sono stati cancellati.',
}

/** Who leaves this device leaves the server too. Not `revocato` (already closed there) nor
 * `altro_account` (the session is the one of who has just logged in). */
const CHIUDONO_LA_SESSIONE = new Set<MotivoCancellazione>(['uscita', 'tentativi', 'scaduto'])

export const EVENTO_CANCELLAZIONE = 'qdc:dati-cancellati'
export const EVENTO_PROTEZIONE_CAMBIATA = 'qdc:protezione-cambiata'

let chiaveDati: CryptoKey | null = null
let configurazione: ConfigurazioneProtezione | undefined
let database: DatabaseQdc = dbPredefinito
/** This tab is replacing or deleting the configuration: what it reads meanwhile says nothing. */
let inSostituzione = false

/** Reactive state for the UI and the router. */
export const stato = ref<StatoCassaforte>('da_configurare')
export const biometriaAttiva = ref(false)
/** Why the data was last wiped: the router shows it on the login page, then clears it. */
export const ultimoMotivo = ref<MotivoCancellazione | null>(null)

/** The clock is behind the latest moment seen here: nothing opens until the server says the
 * time. Nothing is deleted either, the clock may have been ahead by mistake before. */
export const orologioIndietro = ref(false)

function aggiornaStato() {
  biometriaAttiva.value = !!configurazione?.biometria
  if (!configurazione) stato.value = 'da_configurare'
  else if (configurazione.modalita === 'solo_online') stato.value = 'solo_online'
  else stato.value = chiaveDati ? 'sbloccata' : 'bloccata'
}

/** Tests only: use another database. */
export function usaDatabase(altro: DatabaseQdc) {
  database = altro
  chiaveDati = null
  configurazione = undefined
  orologioIndietro.value = false
}

const uguali = (a?: Uint8Array, b?: Uint8Array) =>
  a?.length === b?.length && (a ?? []).every((byte, i) => byte === b![i])

/** The same vault: its PIN has a random salt, new every time a PIN is chosen. */
function stessa(a?: ConfigurazioneProtezione, b?: ConfigurazioneProtezione): boolean {
  return (
    a?.modalita === b?.modalita &&
    a?.proprietario === b?.proprietario &&
    uguali(a?.pin?.sale, b?.pin?.sale)
  )
}

/** Takes the stored configuration just read. False when it is not the one this tab knew: its
 * key is of no use any more, and the app starts again (composables/useDatiCancellati.ts). */
function adotta(
  letta: ConfigurazioneProtezione | undefined,
  prima: ConfigurazioneProtezione | undefined,
  invariata: boolean,
): boolean {
  // Meanwhile this tab has changed it by itself: only an answer that agrees is of use.
  if (inSostituzione) return false
  if (configurazione !== prima) {
    if (stessa(configurazione, letta)) configurazione = letta
    aggiornaStato()
    return invariata
  }
  if (!invariata) chiaveDati = null
  configurazione = letta
  aggiornaStato()
  if (!invariata) avvisa(EVENTO_PROTEZIONE_CAMBIATA)
  return invariata
}

function avvisa(evento: string, detail?: unknown) {
  if (typeof window !== 'undefined') window.dispatchEvent(new CustomEvent(evento, { detail }))
}

let fila: Promise<unknown> = Promise.resolve()

/** One at a time in this tab: a reading halfway through a change would keep the old one. */
function inFila<T>(lavoro: () => Promise<T>): Promise<T> {
  const esito = fila.then(lavoro)
  fila = esito.catch(() => {})
  return esito
}

/** The configuration as it is on the device now. */
export function rileggi(): Promise<ConfigurazioneProtezione | undefined> {
  return inFila(async () => {
    const prima = configurazione
    const letta = await database.protezione.get('config')
    adotta(letta, prima, stessa(letta, prima))
    return configurazione
  })
}

/** Changes the stored configuration, on top of what other tabs wrote; false if it is no longer
 * the same vault, and then nothing is written. `nota` is the one the change was prepared for,
 * when something was awaited in between. */
function modifica(
  cambia: (c: ConfigurazioneProtezione) => void,
  nota = configurazione,
): Promise<boolean> {
  return inFila(async () => {
    const prima = configurazione
    let invariata = false
    let scritta = false
    const letta = await database.transaction('rw', database.protezione, async () => {
      const attuale = await database.protezione.get('config')
      invariata = stessa(attuale, prima)
      if (attuale && invariata && stessa(attuale, nota)) {
        cambia(attuale)
        await database.protezione.put(attuale)
        scritta = true
      }
      return attuale
    })
    return adotta(letta, prima, invariata) && scritta
  })
}

export async function inizializza(): Promise<void> {
  configurazione = await database.protezione.get('config')
  aggiornaStato()
  await verificaScadenza()
}

export function protetta(): boolean {
  return configurazione?.modalita === 'protetto'
}

export function sbloccata(): boolean {
  return chiaveDati !== null
}

/** A new configuration in place of the old one and of its data. */
async function sostituisci(nuova: ConfigurazioneProtezione, chiave: CryptoKey | null) {
  const nostra = configurazione
  inSostituzione = true
  let fatto: boolean
  try {
    const se = (attuale?: ConfigurazioneProtezione) => stessa(attuale, nostra)
    fatto = await svuotaDatiLocali(database, false, { se, nuova })
    if (fatto) {
      configurazione = nuova
      chiaveDati = chiave
      orologioIndietro.value = false
    }
  } finally {
    inSostituzione = false
  }
  aggiornaStato()
  if (fatto) return
  await rileggi()
  throw new ProtezioneCambiata()
}

/** Deletes every local trace and tells the app, which starts again with nothing in memory
 * (composables/useDatiCancellati.ts). Who wipes by itself says with `se` when: asked about the
 * configuration stored now, no other tab's newer one is ever deleted. */
export async function cancella(
  motivo: MotivoCancellazione,
  se?: (attuale?: ConfigurazioneProtezione) => boolean,
): Promise<boolean> {
  const passkey = vecchiaPasskey()
  const conSessione = CHIUDONO_LA_SESSIONE.has(motivo)
  const svuota = motivo === 'uscita' ? svuotaDatiLocali : cancellaTutto
  inSostituzione = true
  let fatto: boolean
  try {
    fatto = await svuota(database, conSessione, { se })
    if (fatto) {
      chiaveDati = null
      configurazione = undefined
      orologioIndietro.value = false
    }
  } finally {
    inSostituzione = false
  }
  if (!fatto) {
    await rileggi()
    return false
  }
  if (conSessione) {
    // Not awaited: the wipe is done, and the router waits for the answer.
    void chiudiSessione(database)
    // On this device only, quick: awaited, or starting again would cut it off.
    await Promise.race([dimenticaIscrizione(), new Promise((poi) => setTimeout(poi, 1000))])
  }
  aggiornaStato()
  ultimoMotivo.value = motivo
  // An old unlock passkey would stay in the manager; a login passkey still lets you in.
  if (passkey) void dimenticaCredenziale(passkey)
  avvisa(EVENTO_CANCELLAZIONE, motivo)
  return true
}

/**
 * Wipes the data past the offline window. The device's clock alone is not enough for a doubt:
 * past the window, or behind a moment already seen, the server is asked first. Without the
 * network, past the window the data go; with the clock put back they stay, closed.
 */
export async function verificaScadenza(momento?: Date): Promise<void> {
  if ((await rileggi())?.modalita !== 'protetto') return
  const oltre = (ora: number, c = configurazione) =>
    !!c?.offlineFinoAl && Date.parse(c.offlineFinoAl) < ora
  const indietro = (ora: number) => ora < (configurazione?.ultimoIstante ?? 0) - TOLLERANZA
  let ora = momento?.getTime() ?? adesso()
  let dalServer = false
  if (oltre(ora) || indietro(ora)) {
    dalServer = await chiediOra()
    if (dalServer) ora = adesso()
  }
  if (oltre(ora)) {
    // Another tab may have heard from the server meanwhile, and renewed it.
    if (await cancella('scaduto', (c) => c?.modalita === 'protetto' && oltre(ora, c))) return
  }
  if (!dalServer && indietro(ora)) {
    chiaveDati = null
    orologioIndietro.value = true
    aggiornaStato()
    return
  }
  orologioIndietro.value = false
  await modifica((c) => {
    // The server's time counts also when it is earlier: the clock was ahead by mistake.
    c.ultimoIstante = dalServer ? ora : Math.max(c.ultimoIstante ?? 0, ora)
  })
}

/** Called for every server answer carrying X-QdC-Offline-Fino-Al. */
export async function aggiornaScadenza(valore: string): Promise<void> {
  if (!configurazione || configurazione.modalita !== 'protetto') return
  if (configurazione.offlineFinoAl === valore) return
  await modifica((c) => {
    c.offlineFinoAl = valore
    if (oraSentita()) c.ultimoIstante = adesso()
  })
}

export async function sceltaSoloOnline(email: string): Promise<void> {
  await sostituisci(
    { id: 'config', modalita: 'solo_online', proprietario: email, tentativiFalliti: 0 },
    null,
  )
}

export async function configura(
  email: string,
  pin: string,
  iterazioni = ITERAZIONI_PIN,
): Promise<void> {
  if (!pinValido(pin)) throw new Error(`Il PIN deve avere ${LUNGHEZZA_PIN} cifre.`)
  const nuova = await nuovaChiaveDati()
  const sale = casuali(16)
  const avvolta = await avvolgi(nuova, await chiaveDaPin(pin, sale, iterazioni))
  await sostituisci(
    {
      id: 'config',
      modalita: 'protetto',
      proprietario: email,
      pin: { ...avvolta, sale, iterazioni },
      tentativiFalliti: 0,
    },
    nuova,
  )
}

/** Before opening: with the clock put back, only after the server has said the time. */
async function controllaOrologio(): Promise<void> {
  if (!orologioIndietro.value) return
  await verificaScadenza()
  if (orologioIndietro.value) throw new OrologioIndietro()
}

/** The vault is open: the attempts start again. */
async function apri(chiave: CryptoKey, nota: ConfigurazioneProtezione): Promise<void> {
  if (!(await modifica((c) => (c.tentativiFalliti = 0), nota))) throw new ProtezioneCambiata()
  chiaveDati = chiave
  aggiornaStato()
}

/** One tab at a time: a right PIN is never wiped by a wrong one tried next to it. */
export function sbloccaConPin(pin: string): Promise<void> {
  return navigator.locks
    ? (navigator.locks.request('qdc-pin', () => provaPin(pin)) as Promise<void>)
    : provaPin(pin)
}

async function provaPin(pin: string): Promise<void> {
  await controllaOrologio()
  if (!configurazione?.pin) throw new Error('Protezione non configurata.')
  // Counted before trying: closing the app during the check does not give the attempt back.
  let finiti = false
  const contato = await modifica((c) => {
    finiti = c.tentativiFalliti >= TENTATIVI_MASSIMI
    if (!finiti) c.tentativiFalliti += 1
  })
  if (!contato) throw new ProtezioneCambiata()
  if (!finiti) {
    const nota = configurazione
    const { sale, iterazioni } = configurazione.pin
    const chiave = await chiaveDaPin(pin, sale, iterazioni)
      .then((kek) => svolgi(nota.pin!, kek))
      .catch(() => null)
    if (chiave) return apri(chiave, nota)
  }
  const nostra = configurazione
  const rimasti = TENTATIVI_MASSIMI - nostra.tentativiFalliti
  if (rimasti > 0) throw new PinErrato(rimasti)
  const esauriti = (c?: ConfigurazioneProtezione) =>
    stessa(c, nostra) && c!.tentativiFalliti >= TENTATIVI_MASSIMI
  if (await cancella('tentativi', esauriti)) throw new DatiCancellati('tentativi')
  throw new ProtezioneCambiata()
}

/**
 * A new PIN for the unlocked vault (DEC-298: after unlocking with a PIN longer than 6
 * digits): the data key is wrapped again, the data on the device stay.
 */
export async function cambiaPin(pin: string, iterazioni = ITERAZIONI_PIN): Promise<void> {
  if (!pinValido(pin)) throw new Error(`Il PIN deve avere ${LUNGHEZZA_PIN} cifre.`)
  if (!chiaveDati || !configurazione?.pin) throw new CassaforteBloccata()
  const nota = configurazione
  const sale = casuali(16)
  const avvolta = await avvolgi(chiaveDati, await chiaveDaPin(pin, sale, iterazioni))
  const fatto = await modifica((c) => {
    c.pin = { ...avvolta, sale, iterazioni }
    c.tentativiFalliti = 0
  }, nota)
  if (!fatto) throw new ProtezioneCambiata()
}

/** The old local unlock passkey, if the fingerprint still uses one (before DEC-295). */
function vecchiaPasskey(): ArrayBuffer | undefined {
  const bio = configurazione?.biometria
  return bio && !bio.accesso ? bio.idCredenziale : undefined
}

/** The credential that unlocks this device, to match it against the login passkeys. */
export function credenzialeDiSblocco(): ArrayBuffer | undefined {
  return configurazione?.biometria?.idCredenziale
}

/** True while the fingerprint still uses an old local unlock passkey. */
export function conVecchiaPasskey(): boolean {
  return vecchiaPasskey() !== undefined
}

/**
 * Creates the login passkey of this device, named after it, and lets it unlock the data
 * too (DEC-295); a device that already has one, synced, uses that (DEC-388): the answer says
 * so. The secret source is injectable for tests; in the app it is the PRF of the passkey.
 */
export async function attivaBiometria(
  crea: typeof creaPasskeyDiSblocco = creaPasskeyDiSblocco,
  nomePasskey?: string,
): Promise<boolean> {
  if (!configurazione || !chiaveDati) throw new Error('Sblocca prima con il PIN.')
  const nota = configurazione
  const sale = casuali(32)
  const nome =
    nomePasskey ?? (await database.meta.get('dispositivo_nome'))?.valore ?? 'Questo dispositivo'
  const { idCredenziale, segreto, esistente } = await crea(nome, sale)
  const kek = await chiaveDaSegreto(segreto, sale)
  const vecchia = vecchiaPasskey()
  const biometria = { ...(await avvolgi(chiaveDati, kek)), sale, idCredenziale, accesso: true }
  if (!(await modifica((c) => (c.biometria = biometria), nota))) throw new ProtezioneCambiata()
  if (vecchia) void dimenticaCredenziale(vecchia)
  return !!esistente
}

/** The login passkey stays (it still lets you in); an old unlock passkey goes. */
export async function disattivaBiometria(): Promise<void> {
  if (!configurazione) return
  const vecchia = vecchiaPasskey()
  if (!(await modifica((c) => delete c.biometria))) return
  if (vecchia) void dimenticaCredenziale(vecchia)
}

export async function sbloccaConBiometria(
  leggi: typeof leggiSegreto = leggiSegreto,
): Promise<void> {
  await controllaOrologio()
  const nota = configurazione
  const bio = nota?.biometria
  if (!nota || !bio) throw new Error('Impronta o volto non attivati.')
  const segreto = await leggi(bio.idCredenziale, bio.sale)
  await apri(await svolgi(bio, await chiaveDaSegreto(segreto, bio.sale)), nota)
}

export function blocca(): void {
  chiaveDati = null
  aggiornaStato()
}

export class CassaforteBloccata extends Error {
  constructor() {
    super('Sblocca l’app per leggere i dati salvati su questo dispositivo.')
  }
}

export async function cifraValore(valore: unknown, contesto: string): Promise<Cifrato> {
  if (!chiaveDati) throw new CassaforteBloccata()
  return cifra(chiaveDati, valore, contesto)
}

export async function decifraValore<T>(cifrato: Cifrato, contesto: string): Promise<T> {
  if (!chiaveDati) throw new CassaforteBloccata()
  return decifra<T>(chiaveDati, cifrato, contesto)
}
