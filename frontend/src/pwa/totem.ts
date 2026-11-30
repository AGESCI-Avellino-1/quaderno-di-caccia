/**
 * The images of the totem names (DEC-453). On a poor connection an <img> shows the part that
 * arrived and stays like that: the app downloads each image itself, checks it arrived whole
 * and tries again. The approved ones are animals or plants, not personal data: once whole
 * they stay on the device in this cache, like the patrols' animals (DEC-353), and their
 * address carries the version, so a new image is a new address. Those waiting for a capo
 * never stay. The cache goes with the device's data (offline/db.ts).
 */
import { inImpersonazione } from '@/sicurezza/impersonazione'

export const CACHE_TOTEM = 'qdc-totem'
/** One download and three more tries. */
export const TENTATIVI = 4

/** The server sends JPEG only (tribu/servizi.py): a whole one ends with the EOI marker. */
async function intera(dati: Blob, risposta: Response): Promise<boolean> {
  const lunghezza = Number(risposta.headers.get('Content-Length'))
  if (lunghezza && dati.size !== lunghezza) return false
  if (dati.size < 4) return false
  const fine = new Uint8Array(await dati.slice(dati.size - 2).arrayBuffer())
  return fine[0] === 0xff && fine[1] === 0xd9
}

/** The same totem's other versions are of no use any more. */
async function togliVersioniVecchie(cache: Cache, indirizzo: string): Promise<void> {
  const percorso = new URL(indirizzo, location.origin).pathname
  for (const richiesta of await cache.keys()) {
    const url = new URL(richiesta.url)
    if (url.pathname === percorso && url.href !== new URL(indirizzo, location.origin).href) {
      await cache.delete(richiesta)
    }
  }
}

const daConservare = (indirizzo: string) =>
  typeof caches !== 'undefined' && !indirizzo.includes('in_attesa=') && !inImpersonazione()

async function dallaCache(indirizzo: string): Promise<Blob | null> {
  if (!daConservare(indirizzo)) return null
  try {
    const trovata = await (await caches.open(CACHE_TOTEM)).match(indirizzo)
    return trovata ? await trovata.blob() : null
  } catch {
    return null
  }
}

async function conserva(indirizzo: string, dati: Blob): Promise<void> {
  if (!daConservare(indirizzo)) return
  try {
    const cache = await caches.open(CACHE_TOTEM)
    const byte = await dati.arrayBuffer()
    await cache.put(indirizzo, new Response(byte, { headers: { 'Content-Type': 'image/jpeg' } }))
    await togliVersioniVecchie(cache, indirizzo)
  } catch {
    // A full storage: the image is shown anyway, downloaded again next time.
  }
}

/** The image whole, from the device or the network; null after every try failed. */
export async function scaricaImmagineTotem(
  indirizzo: string,
  attesa = (ms: number) => new Promise((fatto) => setTimeout(fatto, ms)),
): Promise<Blob | null> {
  const conservata = await dallaCache(indirizzo)
  if (conservata) return conservata
  for (let tentativo = 0; tentativo < TENTATIVI; tentativo++) {
    if (tentativo) await attesa(1000 * tentativo)
    try {
      const risposta = await fetch(indirizzo, { credentials: 'same-origin', cache: 'no-store' })
      if (risposta.status === 404 || risposta.status === 403) return null // no use trying
      if (!risposta.ok) continue
      const dati = await risposta.blob()
      if (!(await intera(dati, risposta))) continue
      await conserva(indirizzo, dati)
      return dati
    } catch {
      // Cut off on the way: try again.
    }
  }
  return null
}

/** Wiping the device's data takes these too (DEC-97). */
export async function svuotaImmaginiTotem(): Promise<void> {
  if (typeof caches === 'undefined') return
  try {
    await caches.delete(CACHE_TOTEM)
  } catch {
    // Nothing to remove.
  }
}
