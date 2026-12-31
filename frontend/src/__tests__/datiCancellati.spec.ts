import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope, type EffectScope } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { Profilo } from '@/api/qdc'
import { useDatiCancellati } from '@/composables/useDatiCancellati'
import { cancellaTutto, db, SESSIONE_DA_CHIUDERE } from '@/offline/db'
import * as cassaforte from '@/sicurezza/cassaforte'
import { paginaInterna, riparti } from '@/sicurezza/ripartenza'
import { useSessioneStore } from '@/stores/sessione'

import { ITERAZIONI_TEST, PIN, risposta } from './aiuti'

vi.mock('@/sicurezza/ripartenza', async (originale) => ({
  ...(await originale<object>()),
  riparti: vi.fn(),
}))

// After a wipe the page starts again: what was read does not stay in memory. Invented data.
const CAPO = 'capo@example.invalid'
const vuota = { template: '<p />' }
let ambito: EffectScope
let router: ReturnType<typeof createRouter>
/** What the server says of this browser. */
let io: Record<string, unknown>
const inviati: unknown[] = []

beforeEach(async () => {
  await cancellaTutto()
  vi.mocked(riparti).mockReset()
  inviati.length = 0
  io = { email: CAPO, persona: { id: 1 }, dispositivo_protetto: true }
  vi.stubGlobal(
    'fetch',
    vi.fn(async (dove: string, opzioni?: RequestInit) => {
      if (dove === '/api/v1/io') return risposta(200, io)
      if (dove === '/api/v1/dispositivi') {
        inviati.push(JSON.parse(String(opzioni?.body)))
        return risposta(201, { id: 'd1', nome: 'Telefono', offline_fino_al: '2099-01-01' })
      }
      return risposta(200, { meta: { is_authenticated: true } })
    }),
  )
  setActivePinia(createPinia())
  router = createRouter({
    history: createMemoryHistory(),
    routes: ['/', '/accesso', '/persone', '/sblocco'].map((path) => ({
      path,
      name: path.slice(1) || 'home',
      component: vuota,
    })),
  })
  cassaforte.usaDatabase(db)
  await cassaforte.inizializza()
  await cassaforte.configura(CAPO, PIN, ITERAZIONI_TEST)
  ambito = effectScope()
  ambito.run(() => useDatiCancellati(router))
})
afterEach(async () => {
  ambito.stop()
  await flushPromises()
  await cancellaTutto()
  vi.unstubAllGlobals()
})

const dentro = async (dove = '/persone') => {
  useSessioneStore().profilo = { email: CAPO } as Profilo
  await router.push(dove)
}

describe('dopo ogni cancellazione la pagina riparte', () => {
  it.each([
    ['uscita', '/accesso'],
    ['tentativi', '/accesso?motivo=tentativi'],
    ['scaduto', '/accesso?motivo=scaduto'],
    ['revocato', '/accesso?motivo=revocato'],
  ] as const)('%s', async (motivo, dove) => {
    await dentro()
    let rimaste: PromiseLike<number> | undefined
    vi.mocked(riparti).mockImplementation(() => {
      rimaste = db.protezione.count()
    })
    await cassaforte.cancella(motivo)
    expect(riparti).toHaveBeenCalledExactlyOnceWith(dove)
    expect(await rimaste).toBe(0) // only once everything is saved
  })

  it('un altro account va dove stava andando, solo dentro l’app', async () => {
    await dentro('/accesso?prossima=/persone')
    await cassaforte.cancella('altro_account')
    expect(riparti).toHaveBeenCalledExactlyOnceWith('/persone')
    expect(paginaInterna('//example.invalid/x')).toBe('/')
    expect(paginaInterna('https://example.invalid')).toBe('/')
    expect(paginaInterna('/\\example.invalid')).toBe('/')
    expect(paginaInterna(undefined)).toBe('/')
    expect(paginaInterna('/a?b=1#c')).toBe('/a?b=1#c')
  })

  it('all’avvio, prima di ogni pagina, non riparte: niente giri a vuoto', async () => {
    await cassaforte.cancella('scaduto')
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toContain('motivo=scaduto'))
    expect(riparti).not.toHaveBeenCalled()
  })

  it('tornando indietro a una pagina tenuta dal browser, riparte anche quella', async () => {
    const torna = () => {
      const evento = new Event('pageshow')
      Object.defineProperty(evento, 'persisted', { value: true })
      window.dispatchEvent(evento)
    }
    await dentro()
    torna()
    expect(riparti).not.toHaveBeenCalled()
    await cassaforte.cancella('uscita')
    torna()
    expect(riparti).toHaveBeenLastCalledWith('/')
  })
})

describe('un’altra scheda', () => {
  it('è uscita: anche questa riparte, e il segno della sessione resta', async () => {
    await dentro()
    await new Promise((poi) => setTimeout(poi, 50))
    expect(riparti).not.toHaveBeenCalled()
    await cancellaTutto(db, true)
    await vi.waitFor(() => expect(riparti).toHaveBeenCalledWith('/persone'))
    expect(cassaforte.sbloccata()).toBe(false)
    expect(await db.meta.get(SESSIONE_DA_CHIUDERE)).toBeDefined()
  })

  it('i cambi di questa scheda non la fanno ripartire', async () => {
    await dentro()
    await cassaforte.aggiornaScadenza('2099-01-01T00:00:00Z')
    await cassaforte.cambiaPin('654321', ITERAZIONI_TEST)
    await cassaforte.sceltaSoloOnline(CAPO)
    await cassaforte.configura(CAPO, PIN, ITERAZIONI_TEST)
    await new Promise((poi) => setTimeout(poi, 50))
    expect(riparti).not.toHaveBeenCalled()
    expect(cassaforte.sbloccata()).toBe(true)
  })

  it('nemmeno se una lettura comincia prima del cambio e finisce dopo', async () => {
    await dentro()
    let cambiata = () => {}
    const attesa = new Promise<void>((fatto) => (cambiata = fatto))
    const get = vi.spyOn(db.protezione, 'get')
    get.mockImplementationOnce((() => attesa.then(() => db.protezione.get('config'))) as never)
    const lettura = cassaforte.rileggi()
    await cassaforte.configura(CAPO, '654321', ITERAZIONI_TEST)
    cambiata()
    await lettura
    expect(riparti).not.toHaveBeenCalled()
    expect(cassaforte.sbloccata()).toBe(true)
  })

  it('una lettura cominciata durante il cambio del PIN non riporta indietro quello vecchio', async () => {
    await dentro()
    const transazione = db.transaction.bind(db) as (...a: unknown[]) => Promise<unknown>
    let salvato = () => {}
    const dopo = new Promise<void>((fatto) => (salvato = fatto))
    let lettura: Promise<unknown> | undefined
    vi.spyOn(db, 'transaction').mockImplementationOnce((async (...argomenti: unknown[]) => {
      // Read before the new PIN is written, told after.
      const get = db.protezione.get.bind(db.protezione) as (c: string) => Promise<unknown>
      vi.spyOn(db.protezione, 'get').mockImplementationOnce((async (chiave: string) => {
        const letta = await get(chiave)
        await dopo
        return letta
      }) as never)
      lettura = cassaforte.rileggi()
      await new Promise((poi) => setTimeout(poi, 20))
      vi.mocked(db.protezione.get).mockRestore()
      const esito = await transazione(...argomenti)
      salvato()
      await new Promise((poi) => setTimeout(poi, 20))
      return esito
    }) as never)
    await cassaforte.cambiaPin('654321', ITERAZIONI_TEST)
    await lettura
    await cassaforte.rileggi()
    expect(riparti).not.toHaveBeenCalled()
    expect(cassaforte.sbloccata()).toBe(true)
  })

  it('ha fatto entrare un altro account: rileggendo il profilo non si cancella il suo', async () => {
    await dentro()
    const altro = 'genitore@example.invalid'
    const config = (await db.protezione.get('config'))!
    config.proprietario = io.email = altro
    config.pin!.sale = crypto.getRandomValues(new Uint8Array(16))
    await db.protezione.put(config)
    await useSessioneStore().carica()
    expect((await db.protezione.get('config'))?.proprietario).toBe(altro)
  })
})

describe('il server sa se qui c’è un PIN', () => {
  it('rientrando con Google con il PIN già scelto, si riprende il dispositivo', async () => {
    io.dispositivo_protetto = false
    await db.meta.put({ chiave: 'dispositivo', valore: 'd1' })
    await useSessioneStore().carica()
    expect(inviati).toMatchObject([{ id: 'd1', solo_online: false }])
  })

  it('passando a «solo online» lo si dice, anche dopo', async () => {
    await cassaforte.sceltaSoloOnline(CAPO)
    await useSessioneStore().carica()
    expect(inviati).toMatchObject([{ solo_online: true }])
  })

  it.each([
    ['è già così', true, null],
    ['si usa l’app come un’altra persona', false, { impersonato: 'X' }],
    ['il server non lo dice ancora', undefined, null],
  ])('niente da dire se %s', async (_, protetto, impersonazione) => {
    io.dispositivo_protetto = protetto
    io.impersonazione = impersonazione
    await useSessioneStore().carica()
    expect(inviati).toEqual([])
  })
})
