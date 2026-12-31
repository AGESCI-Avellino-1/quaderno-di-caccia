import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { salvaInCache } from '@/offline/cache'
import { DatabaseQdc, SESSIONE_DA_CHIUDERE } from '@/offline/db'

import { ITERAZIONI_TEST, PIN } from './aiuti'

// The app open in several tabs: each has its own copy of the vault's module, all of them the
// same database. Invented accounts.
const PRIMA = 'capo@example.invalid'
const DOPO = 'genitore@example.invalid'
let database: DatabaseQdc

beforeEach(() => {
  database = new DatabaseQdc(`test-${crypto.randomUUID()}`)
})
afterEach(async () => {
  vi.unstubAllGlobals()
  await database.delete()
})

async function scheda() {
  vi.resetModules()
  const cassaforte = await import('@/sicurezza/cassaforte')
  cassaforte.usaDatabase(database)
  await cassaforte.inizializza()
  return cassaforte
}
type Scheda = Awaited<ReturnType<typeof scheda>>
const configurata = async (email = PRIMA) => {
  const qui = await scheda()
  await qui.configura(email, PIN, ITERAZIONI_TEST)
  return qui
}
const sbaglia = (qui: Scheda) => qui.sbloccaConPin('000000').catch((e: Error) => e)
const tentativi = async () => (await database.protezione.get('config'))?.tentativiFalliti
const segnata = async () => !!(await database.meta.get(SESSIONE_DA_CHIUDERE))

describe('i tentativi di PIN', () => {
  it('sono cinque in tutto, non per scheda', async () => {
    await configurata()
    const [a, b] = [await scheda(), await scheda()]
    for (const qui of [a, b, a, b]) await sbaglia(qui)
    expect(await tentativi()).toBe(4)
    expect(await sbaglia(a)).toMatchObject({ motivo: 'tentativi' })
    expect(await database.protezione.count()).toBe(0)
    expect(await segnata()).toBe(true)
  })

  it('anche provati nello stesso momento', async () => {
    await configurata()
    const schede = [await scheda(), await scheda(), await scheda()]
    await Promise.all(schede.flatMap((qui) => [sbaglia(qui), sbaglia(qui)]))
    expect(await database.protezione.count()).toBe(0)
  })

  it('chiudere l’app durante la verifica vale un tentativo, uno solo', async () => {
    await configurata()
    const qui = await scheda()
    const derivata = vi.spyOn(crypto.subtle, 'deriveKey').mockReturnValue(new Promise(() => {}))
    void qui.sbloccaConPin(PIN)
    await vi.waitFor(() => expect(derivata).toHaveBeenCalled())
    derivata.mockRestore()
    const riaperta = await scheda()
    expect(await tentativi()).toBe(1)
    await riaperta.sbloccaConPin(PIN)
    expect(await tentativi()).toBe(0)
  })

  it('il quinto, se è giusto, apre', async () => {
    await configurata()
    const qui = await scheda()
    for (let i = 0; i < 4; i++) await sbaglia(qui)
    await qui.sbloccaConPin(PIN)
    expect(qui.stato.value).toBe('sbloccata')
    expect(await tentativi()).toBe(0)
  })
})

describe('una scheda ferma da giorni', () => {
  /** An old tab; meanwhile, in another, that account left and another one came in. */
  async function vecchiaENuova() {
    const vecchia = await configurata()
    const altra = await scheda()
    await vecchia.aggiornaScadenza('2026-12-01T00:00:00Z')
    await altra.cancella('uscita')
    await database.meta.clear()
    await altra.configura(DOPO, '654321', ITERAZIONI_TEST)
    await altra.aggiornaScadenza('2099-01-01T00:00:00Z')
    return { vecchia, altra }
  }
  const intatta = async () => {
    expect((await database.protezione.get('config'))?.proprietario).toBe(DOPO)
    expect(await segnata()).toBe(false)
    await (await scheda()).sbloccaConPin('654321')
  }

  it('non cancella per scadenza i dati di chi è entrato dopo', async () => {
    const { vecchia } = await vecchiaENuova()
    await vecchia.verificaScadenza(new Date('2026-12-20T00:00:00Z'))
    await intatta()
  })

  it('né conta lì i suoi PIN sbagliati', async () => {
    const { vecchia } = await vecchiaENuova()
    vecchia.blocca()
    expect(await sbaglia(vecchia)).toBeInstanceOf(vecchia.ProtezioneCambiata)
    expect(await tentativi()).toBe(0)
    await intatta()
  })

  it('né riscrive la sua configurazione quando il server risponde', async () => {
    const { vecchia } = await vecchiaENuova()
    const avvisi = vi.fn()
    window.addEventListener(vecchia.EVENTO_PROTEZIONE_CAMBIATA, avvisi)
    await vecchia.aggiornaScadenza('2027-01-10T00:00:00Z')
    window.removeEventListener(vecchia.EVENTO_PROTEZIONE_CAMBIATA, avvisi)
    expect(avvisi).toHaveBeenCalledOnce()
    // Its key opens nothing any more.
    expect(vecchia.sbloccata()).toBe(false)
    await intatta()
  })

  it('né sceglie un nuovo PIN sopra il loro', async () => {
    const { vecchia } = await vecchiaENuova()
    await expect(vecchia.configura(PRIMA, PIN, ITERAZIONI_TEST)).rejects.toBeInstanceOf(
      vecchia.ProtezioneCambiata,
    )
    await intatta()
  })

  it('usa la scadenza rinnovata da un’altra scheda', async () => {
    const vecchia = await configurata()
    await vecchia.aggiornaScadenza('2026-12-01T00:00:00Z')
    const config = (await database.protezione.get('config'))!
    await database.protezione.put({ ...config, offlineFinoAl: '2099-01-01T00:00:00Z' })
    await vecchia.verificaScadenza(new Date('2026-12-20T00:00:00Z'))
    expect(await database.protezione.count()).toBe(1)
    expect(vecchia.sbloccata()).toBe(true)
  })
})

describe('l’orologio del dispositivo', () => {
  const GIORNO = 24 * 60 * 60 * 1000
  const OGGI = Date.parse('2026-12-14T10:00:00Z')
  const LIMITE = new Date(OGGI + 5 * GIORNO).toISOString()
  /** What the server says the time is; null without the network. */
  let ora: number | null

  beforeEach(async () => {
    ora = null
    vi.useFakeTimers({ toFake: ['Date'], now: OGGI })
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        if (ora === null) throw new TypeError('Failed to fetch')
        const headers = { Date: new Date(ora).toUTCString(), 'Cache-Control': 'no-store' }
        return new Response('{}', { headers })
      }),
    )
    const qui = await configurata()
    await qui.aggiornaScadenza(LIMITE)
    await salvaInCache('k', { v: 1 }, database)
    await database.coda.add({
      chiave: 'a',
      metodo: 'POST',
      percorso: '/api/v1/prova',
      descrizione: 'Presenze',
      creata_il: LIMITE,
      stato: 'in_attesa',
      tentativi: 0,
    })
    await scheda() // seen today
  })
  afterEach(() => vi.useRealTimers())

  const inCoda = () => database.coda.count()

  it('portato indietro senza rete: i dati restano, ma non si aprono', async () => {
    vi.setSystemTime(OGGI - 30 * GIORNO)
    const qui = await scheda()
    expect(qui.orologioIndietro.value).toBe(true)
    expect(await qui.sbloccaConPin(PIN).catch((e) => e)).toBeInstanceOf(qui.OrologioIndietro)
    expect(await tentativi()).toBe(0)
    expect(await inCoda()).toBe(1)
  })

  it('il server dice che il termine è passato: i dati si cancellano', async () => {
    vi.setSystemTime(OGGI - 30 * GIORNO)
    ora = OGGI + 6 * GIORNO
    await scheda()
    expect(await database.protezione.count()).toBe(0)
    expect(await inCoda()).toBe(0)
  })

  it('il server dice che non è passato: si apre, anche con la data ancora sbagliata', async () => {
    vi.setSystemTime(OGGI - 30 * GIORNO)
    const qui = await scheda()
    ora = OGGI + GIORNO
    await qui.sbloccaConPin(PIN)
    await qui.verificaScadenza()
    expect(qui.stato.value).toBe('sbloccata')
    expect(await inCoda()).toBe(1)
  })

  it('era avanti per errore e torna giusto: si riapre senza perdere niente', async () => {
    vi.setSystemTime(OGGI + 4 * GIORNO)
    await scheda()
    vi.setSystemTime(OGGI)
    expect((await scheda()).orologioIndietro.value).toBe(true)
    expect(await inCoda()).toBe(1)
    ora = OGGI
    const qui = await scheda()
    expect(qui.orologioIndietro.value).toBe(false)
    await qui.sbloccaConPin(PIN)
    // Forgotten for good: also with no network now.
    ora = null
    expect((await scheda()).orologioIndietro.value).toBe(false)
  })

  it('avanti oltre il termine, ma con la rete: decide l’ora del server', async () => {
    vi.setSystemTime(OGGI + 60 * GIORNO)
    ora = OGGI
    const qui = await scheda()
    await qui.sbloccaConPin(PIN)
    await qui.verificaScadenza()
    expect(await inCoda()).toBe(1)
  })

  it('oltre il termine senza rete: come prima, i dati si cancellano', async () => {
    vi.setSystemTime(OGGI + 6 * GIORNO)
    await scheda()
    expect(await database.protezione.count()).toBe(0)
  })

  it('un giorno di differenza non conta', async () => {
    vi.setSystemTime(OGGI - GIORNO + 60_000)
    const qui = await scheda()
    await qui.sbloccaConPin(PIN)
    expect(qui.stato.value).toBe('sbloccata')
  })

  it('le buste seguono la stessa regola', async () => {
    const valore = { iv: new Uint8Array(12), dati: new ArrayBuffer(4) }
    const busta = (scade: number) => ({
      evento: 7,
      valore,
      scaricata_il: LIMITE,
      scade_il: new Date(scade).toISOString(),
    })
    const passata = async () => {
      await scheda()
      const { eliminaScadute } = await import('@/offline/buste')
      await eliminaScadute(database)
      return (await database.buste.count()) === 0
    }
    await database.buste.put(busta(OGGI + 2 * GIORNO))
    vi.setSystemTime(OGGI + 3 * GIORNO)
    ora = OGGI
    expect(await passata()).toBe(false) // ahead by mistake
    vi.setSystemTime(OGGI - 30 * GIORNO)
    ora = OGGI + 3 * GIORNO
    expect(await passata()).toBe(true) // put back
    await database.buste.put(busta(OGGI + 2 * GIORNO))
    vi.setSystemTime(OGGI + 3 * GIORNO)
    ora = null
    expect(await passata()).toBe(true) // its day is over, no network needed
  })
})
