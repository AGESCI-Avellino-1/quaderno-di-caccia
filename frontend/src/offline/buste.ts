/**
 * The envelope for the hospital on this device (DEC-595): the complete medical forms of an
 * outing's participants (`buste`) and the scans of their documents (`scansioni`), encrypted
 * with the vault's key (DEC-97). It is deleted by itself after the event (also before the PIN
 * is asked), when the server says that it is not this user's any more, or by hand.
 */
import { ErroreApi } from '@/api/http'
import { api, type BustaOspedale } from '@/api/qdc'
import { cifraValore, decifraValore } from '@/sicurezza/cassaforte'
import { adesso, chiediOra, oraSentita } from '@/sicurezza/orologio'

import { salvabile } from './cache'
import { db as dbPredefinito, type DatabaseQdc } from './db'

export const NON_SCARICATA = 'Non è stata scaricata: riprova con la rete.'
const SENZA_SPAZIO = 'Non c’è spazio su questo dispositivo.'

// The contexts of the encryption and the keys: only numbers, never a name.
const contestoBusta = (evento: number) => `busta:${evento}`
const chiaveScansione = (evento: number, allegato: number) => `busta:${evento}:${allegato}`

export interface BustaSulDispositivo {
  evento: number
  titolo: string
  scaricata_il: string
  scade_il: string
}

class BustaTolta extends Error {}

function comeDataUrl(file: Blob): Promise<string> {
  return new Promise((risolvi, rifiuta) => {
    const lettore = new FileReader()
    lettore.onload = () => risolvi(String(lettore.result))
    lettore.onerror = () => rifiuta(lettore.error)
    lettore.readAsDataURL(file)
  })
}

async function voce(busta: BustaOspedale) {
  return {
    evento: busta.evento_id,
    valore: await cifraValore(busta, contestoBusta(busta.evento_id)),
    scaricata_il: busta.scaricata_il,
    scade_il: busta.scade_il,
  }
}

/** One request for the forms, then one for each scan: a scan that does not come leaves the
 * rest in place, and the envelope says which ones are missing. */
export async function scaricaBusta(
  evento: number,
  avanti: (fatte: number, tutte: number) => void = () => {},
  database: DatabaseQdc = dbPredefinito,
): Promise<BustaOspedale> {
  if (!salvabile()) throw new Error('Serve la protezione con PIN.')
  const busta = await api.busta(evento)
  // A scan already here from an earlier download is not lost if today's does not come.
  const presenti = new Set(await database.scansioni.where('evento').equals(evento).primaryKeys())
  const daScaricare = busta.scansioni.filter((s) => s.id !== null)
  // Missing until it is here: closed halfway, the envelope says the truth.
  for (const s of daScaricare) {
    s.motivo = presenti.has(chiaveScansione(evento, s.id!)) ? '' : NON_SCARICATA
  }
  await database.buste.put(await voce(busta))
  // The scans of who does not take part any more, or replaced by a newer one.
  const utili = new Set(daScaricare.map((s) => chiaveScansione(evento, s.id!)))
  await database.scansioni.bulkDelete([...presenti].filter((c) => !utili.has(c)))

  // Only while the envelope is still here: deleted meanwhile, nothing comes back.
  const seCeAncora = (scrivi: () => PromiseLike<unknown>) =>
    database.transaction('rw', database.buste, database.scansioni, async () => {
      if (!(await database.buste.get(evento))) throw new BustaTolta('La busta è stata eliminata.')
      await scrivi()
    })
  let fatte = 0
  avanti(fatte, daScaricare.length)
  for (const s of daScaricare) {
    const chiave = chiaveScansione(evento, s.id!)
    try {
      const contenuto = await comeDataUrl(await api.scansioneBusta(evento, s.id!))
      const valore = await cifraValore(contenuto, chiave)
      await seCeAncora(() => database.scansioni.put({ chiave, evento, valore }))
      s.motivo = ''
    } catch (errore) {
      // Locked, wiped or deleted meanwhile: nothing more to write.
      if (!salvabile() || errore instanceof BustaTolta) throw errore
      if (!presenti.has(chiave)) s.motivo = perche(errore)
    }
    avanti(++fatte, daScaricare.length)
  }
  const finale = await voce(busta)
  await seCeAncora(() => database.buste.put(finale))
  return busta
}

function perche(errore: unknown): string {
  if (errore instanceof ErroreApi) {
    const dettaglio = (errore.dati as { detail?: unknown } | null)?.detail
    if (errore.stato === 424 && typeof dettaglio === 'string') return dettaglio
  }
  if (errore instanceof Error && errore.name === 'QuotaExceededError') return SENZA_SPAZIO
  return NON_SCARICATA
}

/** The envelope kept on this device, also with no network; null when there is none. */
export async function leggiBusta(
  evento: number,
  database: DatabaseQdc = dbPredefinito,
): Promise<BustaOspedale | null> {
  if (!salvabile()) return null
  await eliminaScadute(database)
  const trovata = await database.buste.get(evento)
  if (!trovata) return null
  const busta = await decifraValore<BustaOspedale>(trovata.valore, contestoBusta(evento))
  return { ...busta, scade_il: trovata.scade_il }
}

/** A scan as a data URL. */
export async function leggiScansione(
  evento: number,
  allegato: number,
  database: DatabaseQdc = dbPredefinito,
): Promise<string | null> {
  if (!salvabile()) return null
  const chiave = chiaveScansione(evento, allegato)
  const trovata = await database.scansioni.get(chiave)
  return trovata ? decifraValore<string>(trovata.valore, chiave) : null
}

export async function busteSulDispositivo(
  database: DatabaseQdc = dbPredefinito,
): Promise<BustaSulDispositivo[]> {
  if (!salvabile()) return []
  await eliminaScadute(database)
  const trovate: BustaSulDispositivo[] = []
  for (const { evento, valore, scaricata_il, scade_il } of await database.buste.toArray()) {
    const { titolo } = await decifraValore<BustaOspedale>(valore, contestoBusta(evento))
    trovate.push({ evento, titolo, scaricata_il, scade_il })
  }
  return trovate
}

export async function eliminaBusta(
  evento: number,
  database: DatabaseQdc = dbPredefinito,
): Promise<void> {
  await database.transaction('rw', database.buste, database.scansioni, async () => {
    await database.buste.delete(evento)
    await database.scansioni.where('evento').equals(evento).delete()
  })
}

/** Past their day: needs neither the key nor the network, so it runs before the PIN. With the
 * clock put back they do not open, as nothing else does, until the server says the time
 * (cassaforte.verificaScadenza): then they go, or stay until their real day. */
export async function eliminaScadute(
  database: DatabaseQdc = dbPredefinito,
  momento?: Date,
): Promise<void> {
  const scadute = async () => {
    const ora = momento?.getTime() ?? adesso()
    return (await database.buste.toArray()).filter((b) => Date.parse(b.scade_il) <= ora)
  }
  // By a clock not yet compared with the server's: it may be ahead by mistake.
  if (!momento && !oraSentita() && (await scadute()).length) await chiediOra()
  for (const { evento } of await scadute()) await eliminaBusta(evento, database)
}

/** Asks the server about the envelopes held: no longer valid (the role ended, the event was
 * cancelled) they go; a moved end moves their day. Only its own answer deletes: an error, or no
 * network at camp, never does. */
export async function controllaBuste(database: DatabaseQdc = dbPredefinito): Promise<void> {
  await eliminaScadute(database)
  if (!salvabile()) return
  for (const evento of await database.buste.toCollection().primaryKeys()) {
    try {
      const { valida, scade_il } = await api.statoBusta(evento)
      if (valida === false) await eliminaBusta(evento, database)
      else if (scade_il) {
        await database.transaction('rw', database.buste, async () => {
          const riga = await database.buste.get(evento)
          if (riga) await database.buste.put({ ...riga, scade_il })
        })
      }
    } catch {
      /* offline or refused: asked again at the next start */
    }
  }
}
