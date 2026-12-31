/**
 * The time the expiries on this device are measured with (DEC-97, DEC-595). The device's own
 * clock may be wrong or put back: the server's answers carry the real time (their `Date`), and
 * from there the page counts by itself, so changing the clock while it is open does nothing.
 */
const PERCORSO = '/api/v1/salute'
const ATTESA_MASSIMA = 4000

/** A clock this far from the real time is wrong; less is a time zone or a slow clock. */
export const TOLLERANZA = 24 * 60 * 60 * 1000

let sentita: { server: number; da: number; orologioErrato: boolean } | null = null

/** The time from an answer that comes from the server now, not from a cache. */
export function ascoltaOra(risposta: Response): boolean {
  const server = Date.parse(risposta.headers.get('Date') ?? '')
  if (Number.isNaN(server)) return false
  if (!risposta.headers.get('Cache-Control')?.includes('no-store')) return false
  const orologioErrato = Math.abs(Date.now() - server) > TOLLERANZA
  sentita = { server, da: performance.now(), orologioErrato }
  return true
}

/** The server has been heard since this page was opened. */
export const oraSentita = () => sentita !== null

export function adesso(): number {
  if (!sentita) return Date.now()
  const contata = sentita.server + (performance.now() - sentita.da)
  // The count may stand still while the device sleeps: a clock that was right then is better.
  return sentita.orologioErrato ? contata : Math.max(Date.now(), contata)
}

/** Asks the server; false without the network, or if it does not answer in time. */
export async function chiediOra(): Promise<boolean> {
  try {
    const segnale = AbortSignal.timeout(ATTESA_MASSIMA)
    return ascoltaOra(await fetch(PERCORSO, { cache: 'no-store', signal: segnale }))
  } catch {
    return false
  }
}

/** Tests only: as a page just opened. */
export function dimenticaOra(): void {
  sentita = null
}
