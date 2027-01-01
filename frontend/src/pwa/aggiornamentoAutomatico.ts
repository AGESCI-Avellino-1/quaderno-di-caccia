/**
 * The app updates itself (DEC-609) when nothing is open yet: at start, before the login, the PIN
 * or the page, and while it is locked. Never while someone is using it, here or in another tab:
 * there the notice with «Aggiorna» stays (components/AggiornamentoApp.vue).
 *
 * The service worker stays in "prompt" mode: this module only says yes in the user's place. It
 * never stands between the app and its user: no network, a slow server or a failed download end
 * with the version already here.
 */
import { createApp, reactive, type App } from 'vue'

import { api } from '@/api/qdc'
import SchermataAggiornamento from '@/components/SchermataAggiornamento.vue'

/** How long the app waits at start to know whether there is a new version. */
export const ATTESA_CONTROLLO_MS = 2_500
/** After this the user may go on without updating. */
export const ATTESA_SCELTA_MS = 10_000
/** The same when the update is required (DEC-611): only if the download does not move. */
export const ATTESA_FERMO_MS = 30_000
/** The new version takes over within this, or the page loads again anyway. */
const ATTESA_CAMBIO_MS = 5_000
/** After an update the next one waits, so that no fault makes the page load again for ever. */
const PAUSA_MS = 60_000
const SEGNO = 'qdc-aggiornato-alle'
/** Who went on without updating is not stopped again for the same slow download. */
const PAUSA_RINUNCIA_MS = 10 * 60_000
const SEGNO_RINUNCIA = 'qdc-aggiornamento-rimandato-alle'
const LUCCHETTO = 'qdc-in-uso'

export interface StatoAggiornamento {
  /** 0–100, null while it is not known. */
  percento: number | null
  puoContinuare: boolean
}

const attesa = (ms: number) => new Promise<void>((risolvi) => setTimeout(risolvi, ms))

function recente(segno: string, pausa: number): boolean {
  try {
    return Math.abs(Date.now() - Number(sessionStorage.getItem(segno) ?? 0)) < pausa
  } catch {
    return false
  }
}

function segna(segno: string): boolean {
  try {
    sessionStorage.setItem(segno, String(Date.now()))
    return true
  } catch {
    return false // with no mark nothing would stop a loop: left to the button
  }
}

let rilascia: (() => void) | null = null
/** Tells the other tabs whether the app is in use here: updating reloads them all. */
export function segnaInUso(inUso: boolean): void {
  if (!navigator.locks || inUso === !!rilascia) return
  if (!inUso) {
    rilascia?.()
    rilascia = null
    return
  }
  const finoAlRilascio = new Promise<void>((risolvi) => (rilascia = risolvi))
  navigator.locks.request(LUCCHETTO, { mode: 'shared' }, () => finoAlRilascio).catch(() => {})
}

async function inUsoAltrove(): Promise<boolean> {
  try {
    const { held } = await navigator.locks.query()
    return !!held?.some((l) => l.name === LUCCHETTO)
  } catch {
    return false
  }
}

/** The files of the version in `testo` (sw.js), as the keys Workbox gives them in its cache. */
export function chiaviPrecache(testo: string, origine: string): string[] {
  const voci = testo.matchAll(/\{url:"([^"]+)",revision:(?:"([^"]+)"|null)\}/g)
  return [...voci].map(([, url, revisione]) => {
    const chiave = new URL(url!, origine)
    if (revisione) chiave.searchParams.set('__WB_REVISION__', revisione)
    return chiave.href
  })
}

/** Keeps `stato.percento` up to date until `finito`. Unknown stays null: the bar just moves. */
async function segui(stato: StatoAggiornamento, finito: () => boolean): Promise<void> {
  try {
    const risposta = await fetch('/sw.js', { cache: 'no-store' })
    const chiavi = chiaviPrecache(await risposta.text(), location.origin)
    const nome = (await caches.keys()).find((c) => c.startsWith('workbox-precache-'))
    if (!risposta.ok || !chiavi.length || !nome) return
    const cache = await caches.open(nome)
    const mancanti = async () => {
      const presenti = new Set((await cache.keys()).map((r) => r.url))
      return chiavi.filter((c) => !presenti.has(c)).length
    }
    // What did not change is already here: only the rest counts.
    const daScaricare = await mancanti()
    while (!finito()) {
      const restano = daScaricare ? await mancanti() : 0
      stato.percento = daScaricare ? Math.round((1 - restano / daScaricare) * 100) : 100
      await attesa(250)
    }
  } catch {
    // The bar without a number is enough.
  }
}

/** True once `nuova` is ready to take over, false when its installation failed. */
function installata(nuova: ServiceWorker): Promise<boolean> {
  return new Promise((risolvi) => {
    const controlla = () => {
      if (nuova.state === 'installing') return
      nuova.removeEventListener('statechange', controlla)
      risolvi(nuova.state !== 'redundant')
    }
    nuova.addEventListener('statechange', controlla)
    controlla()
  })
}

/** Becomes true when the user may go on with this version. */
function sceltaPossibile(stato: StatoAggiornamento, finito: () => boolean): void {
  let obbligatorio = false
  void api
    .sito()
    .then((sito) => (obbligatorio = !!sito.da_aggiornare))
    .catch(() => {})
  const inizio = Date.now()
  let mossa = inizio
  let ultimo = stato.percento
  const timer = setInterval(() => {
    if (finito()) return clearInterval(timer)
    if (stato.percento !== ultimo) {
      ultimo = stato.percento
      mossa = Date.now()
    }
    const fermo = Date.now() - mossa > ATTESA_FERMO_MS
    stato.puoContinuare =
      !navigator.onLine ||
      (obbligatorio ? fermo : Date.now() - inizio >= ATTESA_SCELTA_MS) ||
      stato.puoContinuare
  }, 500)
}

/** The new version takes over and the page loads again: nothing after this. */
async function passa(registrazione: ServiceWorkerRegistration): Promise<void> {
  const cambiata = new Promise<void>((risolvi) =>
    navigator.serviceWorker.addEventListener('controllerchange', () => risolvi(), { once: true }),
  )
  registrazione.waiting?.postMessage({ type: 'SKIP_WAITING' })
  await Promise.race([cambiata, attesa(ATTESA_CAMBIO_MS)])
  window.location.reload()
  // The page is going away: the app must not start meanwhile.
  await new Promise(() => {})
}

async function conSchermata(registrazione: ServiceWorkerRegistration): Promise<void> {
  const stato = reactive<StatoAggiornamento>({ percento: null, puoContinuare: false })
  let finito = false
  let schermata: App | null = null
  const posto = document.createElement('div')
  const rinuncia = new Promise<'rinuncia'>((risolvi) => {
    schermata = createApp(SchermataAggiornamento, { stato, onContinua: () => risolvi('rinuncia') })
  })
  document.body.append(posto)
  schermata!.mount(posto)
  try {
    const nuova = registrazione.installing
    if (nuova) {
      void segui(stato, () => finito)
      sceltaPossibile(stato, () => finito)
      const esito = await Promise.race([installata(nuova), rinuncia])
      if (esito === 'rinuncia') segna(SEGNO_RINUNCIA)
      if (esito !== true) return
    }
    stato.percento = 100
    stato.puoContinuare = false
    finito = true
    if (segna(SEGNO)) await passa(registrazione)
  } finally {
    finito = true
    schermata!.unmount()
    posto.remove()
  }
}

let inCorso: Promise<void> | null = null

/**
 * Looks for a new version and, if there is one, installs it behind a screen that says so; the
 * page then loads again and the promise never ends. In any other case it ends, within
 * ATTESA_CONTROLLO_MS when there is nothing new. `ancora` is asked after the check: false when
 * meanwhile someone started using the app.
 */
export function aggiornaDaSola(ancora: () => boolean = () => true): Promise<void> {
  inCorso ??= prova(ancora)
    .catch(() => {})
    .finally(() => (inCorso = null))
  return inCorso
}

async function prova(ancora: () => boolean): Promise<void> {
  // No worker in charge: a first visit, or development. Nothing to update.
  if (!navigator.serviceWorker?.controller || recente(SEGNO, PAUSA_MS)) return
  const registrazione = await navigator.serviceWorker.getRegistration()
  if (!registrazione) return
  // One already downloaded goes in at once, without the network too; one still to download waits
  // for the network, and for who has just chosen to go on.
  if (!registrazione.waiting) {
    if (!navigator.onLine || recente(SEGNO_RINUNCIA, PAUSA_RINUNCIA_MS)) return
  }
  if (!registrazione.waiting && !registrazione.installing) {
    await Promise.race([registrazione.update(), attesa(ATTESA_CONTROLLO_MS)])
  }
  if (!registrazione.waiting && !registrazione.installing) return
  if (!ancora() || (await inUsoAltrove())) return
  await conSchermata(registrazione)
}
