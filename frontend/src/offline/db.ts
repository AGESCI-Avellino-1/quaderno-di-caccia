/**
 * Local database (IndexedDB via Dexie) for offline use (DEC-93..DEC-97).
 *
 * - `coda`: writes made offline, replayed in order with their Idempotency-Key.
 * - `cache`: last server answer per read, shown when the network is missing.
 * - `protezione`: the vault configuration (wrapped keys, attempts, offline expiry).
 * - `meta`: non-personal facts about this device (its id on the server, whether its session is
 *   still to be closed).
 * - `buste`, `scansioni`: the envelopes for the hospital, with the moment they go, and their
 *   scans (DEC-595, offline/buste.ts).
 *
 * Every payload in `coda`, `cache`, `buste` and `scansioni` is encrypted with the vault key
 * (src/sicurezza/cassaforte.ts): without the PIN or the fingerprint they are unreadable.
 */
import Dexie, { type EntityTable } from 'dexie'

import { svuotaImmaginiTotem } from '@/pwa/totem'
import type { ChiaveAvvolta, Cifrato } from '@/sicurezza/cripto'

export type StatoOperazione = 'in_attesa' | 'errore'

export interface OperazioneInCoda {
  id?: number
  /** UUID sent as Idempotency-Key: created once, when the user acted. */
  chiave: string
  metodo: 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  percorso: string
  /** The request body, encrypted (context: the Idempotency-Key). */
  corpo?: Cifrato
  /** Short text shown to the user in the list of pending changes. Never personal data. */
  descrizione: string
  creata_il: string
  stato: StatoOperazione
  tentativi: number
  errore?: { stato: number; dati: unknown }
}

export interface VoceCache {
  chiave: string
  /** Encrypted value (context: `chiave`). */
  valore: Cifrato
  aggiornata_il: string
}

export interface ConfigurazioneProtezione {
  id: 'config'
  /** "solo_online": the user chose to keep nothing on this device. */
  modalita: 'protetto' | 'solo_online'
  /** Email of the account the data belongs to: another login wipes it. */
  proprietario: string
  pin?: ChiaveAvvolta & { sale: Uint8Array<ArrayBuffer>; iterazioni: number }
  biometria?: ChiaveAvvolta & {
    sale: Uint8Array<ArrayBuffer>
    idCredenziale: ArrayBuffer
    /** The login passkey of this device (DEC-295); missing: an old local unlock passkey. */
    accesso?: boolean
  }
  tentativiFalliti: number
  /** ISO date sent by the server (X-QdC-Offline-Fino-Al); past it, data is wiped. */
  offlineFinoAl?: string
}

export interface VoceMeta {
  chiave: string
  valore: string
}

/** The forms of an envelope. In clear only the event's number and the dates, to delete it
 * without the key. */
export interface VoceBusta {
  evento: number
  valore: Cifrato
  scaricata_il: string
  scade_il: string
}

/** A scan of an envelope, apart: they are big, and read one at a time. */
export interface VoceScansione {
  /** `busta:{event}:{file}`, numbers only: also the context of the encryption. */
  chiave: string
  evento: number
  valore: Cifrato
}

export class DatabaseQdc extends Dexie {
  coda!: EntityTable<OperazioneInCoda, 'id'>
  cache!: EntityTable<VoceCache, 'chiave'>
  protezione!: EntityTable<ConfigurazioneProtezione, 'id'>
  meta!: EntityTable<VoceMeta, 'chiave'>
  buste!: EntityTable<VoceBusta, 'evento', VoceBusta>
  scansioni!: EntityTable<VoceScansione, 'chiave'>

  constructor(nome = 'qdc') {
    super(nome)
    this.version(1).stores({ coda: '++id, &chiave, stato', cache: 'chiave' })
    // v2: encrypted payloads. Version 1 only ever held unencrypted development data.
    this.version(2)
      .stores({ coda: '++id, &chiave, stato', cache: 'chiave', protezione: 'id', meta: 'chiave' })
      .upgrade(async (tx) => {
        await tx.table('coda').clear()
        await tx.table('cache').clear()
      })
    // v3: the envelopes; the whole medical forms are no longer kept (DEC-594).
    this.version(3)
      .stores({ buste: 'evento', scansioni: 'chiave, evento' })
      .upgrade((tx) => tx.table('cache').where('chiave').startsWith('sanitarie:').delete())
  }
}

export const db = new DatabaseQdc()

/** In `meta`: the server session of who left this device has to be closed (DEC-97,
 * sicurezza/sessioneDaChiudere.ts). */
export const SESSIONE_DA_CHIUDERE = 'sessione_da_chiudere'

/** Data and mark in one transaction: closing the app halfway never leaves one without the other. */
async function svuota(
  database: DatabaseQdc,
  { ancheMeta = false, chiudiSessione = false },
): Promise<void> {
  const { coda, cache, buste, scansioni, protezione, meta } = database
  await Promise.all([
    database.transaction('rw', [coda, cache, buste, scansioni, protezione, meta], async () => {
      await Promise.all([coda, cache, buste, scansioni, protezione].map((t) => t.clear()))
      if (ancheMeta) await meta.clear()
      if (chiudiSessione) await meta.put({ chiave: SESSIONE_DA_CHIUDERE, valore: '1' })
    }),
    svuotaImmaginiTotem(),
  ])
}

/** Logout: forget the data and the vault, keep the device id (same phone, same device). The
 * totem images kept on the device go too (DEC-453). */
export async function svuotaDatiLocali(
  database: DatabaseQdc = db,
  chiudiSessione = false,
): Promise<void> {
  await svuota(database, { chiudiSessione })
}

/** Revocation or expiry: nothing of this account must remain. */
export async function cancellaTutto(
  database: DatabaseQdc = db,
  chiudiSessione = false,
): Promise<void> {
  await svuota(database, { ancheMeta: true, chiudiSessione })
}
