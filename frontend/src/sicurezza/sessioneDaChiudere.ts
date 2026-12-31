/**
 * Leaving this device also ends the session on the server (DEC-97).
 *
 * `cassaforte.cancella` writes a mark in `meta` in the same transaction that deletes the data
 * (offline/db.ts). While the mark is there nobody is logged in for the app: the router and
 * `sessione.carica` ask here first, and it stays until the server confirms that the session is
 * over. A new login starts only without the mark (api/allauth.ts), so a session just started is
 * never the one that gets closed.
 */
import { ref } from 'vue'

import { ErroreApi, richiesta } from '@/api/http'
import { db as dbPredefinito, SESSIONE_DA_CHIUDERE, type DatabaseQdc } from '@/offline/db'

const PERCORSO = '/_allauth/browser/v1/auth/session'
const ATTESA_MASSIMA = 4000

/** The last try did not succeed: the login page says so instead of its forms. */
export const daChiudere = ref(false)

/** True when the server says that nobody is logged in: allauth does it with a 401. */
async function nessunaSessione(metodo: 'DELETE' | 'GET', segnale: AbortSignal): Promise<boolean> {
  try {
    await richiesta(PERCORSO, { metodo, segnale })
    return false
  } catch (errore) {
    if (!(errore instanceof ErroreApi) || errore.stato !== 401) throw errore
    const dati = errore.dati as { meta?: { is_authenticated?: boolean } } | null
    return dati?.meta?.is_authenticated === false
  }
}

async function chiudiSulServer(segnale: AbortSignal): Promise<boolean> {
  try {
    return await nessunaSessione('DELETE', segnale)
  } catch (errore) {
    if (!(errore instanceof ErroreApi) || errore.stato !== 403) throw errore
    // The CSRF cookie is missing or old: reading the session gives a new one.
    return (await nessunaSessione('GET', segnale)) || (await nessunaSessione('DELETE', segnale))
  }
}

async function prova(database: DatabaseQdc): Promise<boolean> {
  const segnata = async () => !!(await database.meta.get(SESSIONE_DA_CHIUDERE))
  try {
    if (!(await segnata())) return true
    // Past the time limit the request is aborted, not just forgotten: its late answer would
    // take away the cookie of a session started in the meantime.
    const segnale = AbortSignal.timeout(ATTESA_MASSIMA)
    const chiudi = async () => {
      // Another tab may have done it, or the server said the device is disconnected.
      if (!(await segnata())) return true
      if (await chiudiSulServer(segnale)) await database.meta.delete(SESSIONE_DA_CHIUDERE)
      return !(await segnata())
    }
    // One tab at a time, for the same reason.
    return navigator.locks
      ? await navigator.locks.request('qdc-chiudi-sessione', { signal: segnale }, chiudi)
      : await chiudi()
  } catch {
    // No network, a server error, too slow: tried again at the next page or start.
    return !(await segnata().catch(() => true))
  }
}

let inCorso: Promise<boolean> | null = null

/** Ends the session if this device was left; false while it may still be open. */
export function chiudiSessione(database: DatabaseQdc = dbPredefinito): Promise<boolean> {
  inCorso ??= prova(database)
    .then((chiusa) => {
      daChiudere.value = !chiusa
      return chiusa
    })
    .finally(() => {
      inCorso = null
    })
  return inCorso
}

/** Before every step of a login: never on top of a session still to be closed. */
export async function primaDiAccedere(): Promise<void> {
  if (!(await chiudiSessione())) throw new Error('La sessione precedente è ancora aperta.')
}
