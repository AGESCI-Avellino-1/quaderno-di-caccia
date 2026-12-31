import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { cancellaTutto, db, SESSIONE_DA_CHIUDERE } from '@/offline/db'

import { PIN, risposta } from './aiuti'

// Leaving a device ends the session on the server, now or as soon as it can be reached, and
// never the session of who logs in afterwards. The server is fake; router, session store,
// vault and IndexedDB are the app's own. Invented data.
const PRIMA = 'capo@example.invalid'
const DOPO = 'genitore@example.invalid'
const SESSIONE = '/_allauth/browser/v1/auth/session'

type Guasto = (metodo: string, dove: string, segnale?: AbortSignal) => Promise<Response> | null

function serverFinto() {
  const server = {
    /** Who the cookie of this browser belongs to. */
    utente: PRIMA as string | null,
    inRete: true,
    guasto: null as Guasto | null,
    chiamate: [] as string[],
  }
  const stato = () =>
    server.utente
      ? risposta(200, { status: 200, data: {}, meta: { is_authenticated: true } })
      : risposta(401, { status: 401, data: { flows: [] }, meta: { is_authenticated: false } })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (dove: string, opzioni?: RequestInit) => {
      const metodo = opzioni?.method ?? 'GET'
      if (!server.inRete) throw new TypeError('Failed to fetch')
      server.chiamate.push(`${metodo} ${dove}`)
      const guasto = server.guasto?.(metodo, dove, opzioni?.signal ?? undefined)
      if (guasto) return guasto
      if (dove === SESSIONE) {
        if (metodo === 'DELETE') server.utente = null
        return stato()
      }
      if (dove.startsWith('/_allauth/') && metodo === 'POST') {
        // As allauth: no login on top of a session already open.
        if (server.utente) return risposta(409, { status: 409 })
        if (dove.endsWith('/code/request')) return stato()
        server.utente = DOPO
        return stato()
      }
      if (dove.endsWith('/stato')) return risposta(200, { revocato: false })
      if (dove === '/api/v1/sito') return risposta(200, {})
      if (!server.utente) return risposta(401, { detail: 'Unauthorized' })
      if (dove === '/api/v1/io')
        return risposta(200, { email: server.utente, capo: true, branca: 'eg', persona: { id: 1 } })
      return risposta(200, [])
    }),
  )
  return server
}

/** The app opened from scratch: new modules, the same IndexedDB and the same server. */
async function apriApp() {
  vi.resetModules()
  const pinia = createPinia()
  ;(await import('pinia')).setActivePinia(pinia)
  setActivePinia(pinia)
  const cassaforte = await import('@/sicurezza/cassaforte')
  const { chiudiSessione } = await import('@/sicurezza/sessioneDaChiudere')
  const { allauth } = await import('@/api/allauth')
  const { default: router } = await import('@/router')
  const { useSessioneStore } = await import('@/stores/sessione')
  return { pinia, cassaforte, chiudiSessione, allauth, router, sessione: useSessioneStore() }
}

const segnata = async () => !!(await db.meta.get(SESSIONE_DA_CHIUDERE))
const chiusure = () => server.chiamate.filter((c) => c === `DELETE ${SESSIONE}`).length

/** Who was using the app left while the network was missing; then the app is opened again. */
async function uscitoSenzaRete() {
  const app = await apriApp()
  await app.router.push('/')
  server.inRete = false
  await app.sessione.esci()
  await app.chiudiSessione()
  return apriApp()
}

let server: ReturnType<typeof serverFinto>
beforeEach(async () => {
  await cancellaTutto()
  server = serverFinto()
  const { cassaforte } = await apriApp()
  await cassaforte.inizializza()
  await cassaforte.sceltaSoloOnline(PRIMA)
})
afterEach(async () => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  await cancellaTutto()
})

describe('quando la sessione si chiude', () => {
  it.each(['uscita', 'tentativi', 'scaduto'] as const)('%s: subito', async (motivo) => {
    const { cassaforte, chiudiSessione } = await apriApp()
    await cassaforte.cancella(motivo)
    expect(await chiudiSessione()).toBe(true)
    expect(server.utente).toBeNull()
    expect(await segnata()).toBe(false)
  })

  it.each(['altro_account', 'revocato'] as const)('%s: mai', async (motivo) => {
    const { cassaforte, chiudiSessione } = await apriApp()
    await cassaforte.cancella(motivo)
    expect(await segnata()).toBe(false)
    expect(await chiudiSessione()).toBe(true)
    expect(chiusure()).toBe(0)
    expect(server.utente).toBe(PRIMA)
  })

  it('un altro account sullo stesso dispositivo resta dentro', async () => {
    server.utente = DOPO
    const { router, sessione } = await apriApp()
    await router.push('/')
    expect(sessione.profilo?.email).toBe(DOPO)
    expect(chiusure()).toBe(0)
    expect(server.utente).toBe(DOPO)
  })

  it('chi esce non resta nella memoria dell’app', async () => {
    const { cassaforte, router, sessione } = await apriApp()
    await router.push('/')
    expect(sessione.profilo?.email).toBe(PRIMA)
    await cassaforte.cancella('uscita')
    await router.push('/privacy')
    expect(sessione.profilo).toBeNull()
  })

  it('bloccare l’app non chiude niente', async () => {
    const { cassaforte, router } = await apriApp()
    await cassaforte.inizializza()
    await cassaforte.configura(PRIMA, PIN, 1_000)
    cassaforte.blocca()
    await router.push('/')
    expect(router.currentRoute.value.name).toBe('sblocco')
    expect(chiusure()).toBe(0)
  })
})

describe('se il server non risponde', () => {
  it('resta da chiudere anche riaprendo l’app, poi si chiude', async () => {
    let app = await uscitoSenzaRete()
    await app.router.push('/')
    expect(app.router.currentRoute.value.name).toBe('accesso')
    expect(await segnata()).toBe(true)

    // Reopened with the network: closed before anything of the account is read.
    server.inRete = true
    server.chiamate = []
    app = await apriApp()
    await app.router.push('/')
    expect(app.router.currentRoute.value.name).toBe('accesso')
    expect(app.sessione.profilo).toBeNull()
    expect(server.utente).toBeNull()
    expect(server.chiamate).not.toContain('GET /api/v1/io')
    expect(await segnata()).toBe(false)
  })

  it('le altre pagine portano all’accesso senza perdere l’indirizzo', async () => {
    const { router } = await uscitoSenzaRete()
    await router.push('/invito/abc')
    expect(router.currentRoute.value).toMatchObject({
      name: 'accesso',
      query: { prossima: '/invito/abc' },
    })
    await router.push('/privacy')
    expect(router.currentRoute.value.name).toBe('privacy')
  })

  it('anche rileggendo il profilo nessuno risulta entrato', async () => {
    const { sessione } = await uscitoSenzaRete()
    server.inRete = true
    server.guasto = (metodo) => (metodo === 'DELETE' ? Promise.resolve(risposta(503)) : null)
    await sessione.carica()
    expect(sessione.profilo).toBeNull()
  })

  it.each([
    ['un errore del server', () => risposta(503)],
    ['una pagina che non è dell’app', () => new Response('<html></html>', { status: 200 })],
    ['un 401 che non dice nulla', () => new Response('no', { status: 401 })],
  ])('%s non vale come chiusura', async (_, corpo) => {
    const { cassaforte, chiudiSessione } = await apriApp()
    server.guasto = (metodo) => (metodo === 'DELETE' ? Promise.resolve(corpo()) : null)
    await cassaforte.cancella('tentativi')
    expect(await chiudiSessione()).toBe(false)
    expect(await segnata()).toBe(true)
  })

  it('una risposta che non arriva non ferma la cancellazione, e la richiesta si annulla', async () => {
    const limite = new AbortController()
    vi.spyOn(AbortSignal, 'timeout').mockReturnValue(limite.signal)
    const { cassaforte, chiudiSessione } = await apriApp()
    server.guasto = (metodo, _, segnale) =>
      metodo === 'DELETE'
        ? new Promise((_ok, no) => segnale!.addEventListener('abort', () => no(segnale!.reason)))
        : null
    await cassaforte.cancella('tentativi')
    expect(await db.protezione.count()).toBe(0)
    const esito = chiudiSessione()
    await vi.waitFor(() => expect(chiusure()).toBe(1))
    limite.abort()
    expect(await esito).toBe(false)
  })

  it('senza il cookie di sicurezza lo richiede e riprova', async () => {
    const { cassaforte, chiudiSessione } = await apriApp()
    let conCookie = false
    server.guasto = (metodo, dove) => {
      if (dove !== SESSIONE) return null
      if (metodo === 'GET') conCookie = true
      return metodo === 'DELETE' && !conCookie ? Promise.resolve(risposta(403)) : null
    }
    await cassaforte.cancella('uscita')
    expect(await chiudiSessione()).toBe(true)
    expect(server.utente).toBeNull()
  })

  it('un’altra scheda aperta non resta dentro', async () => {
    const { router, sessione } = await apriApp()
    await router.push('/')
    expect(sessione.autenticato).toBe(true)
    // The other tab left, and its request has not reached the server.
    await cancellaTutto(db, true)
    server.inRete = false
    await router.push('/persone')
    expect(router.currentRoute.value.name).toBe('accesso')
    expect(sessione.autenticato).toBe(false)
  })
})

describe('un nuovo accesso', () => {
  type App = Awaited<ReturnType<typeof apriApp>>
  const modi: [string, (a: App['allauth']) => Promise<unknown>][] = [
    ['password', (a) => a.accedi(DOPO, 'prova')],
    ['codice via email', (a) => a.richiediCodice(DOPO).then(() => a.confermaCodice('ABCD1234'))],
    ['secondo fattore', (a) => a.confermaSecondoFattore('123456')],
    ['invito o iscrizione', (a) => a.registrati(DOPO, 'prova')],
    ['email confermata', (a) => a.verificaEmail('chiave')],
    ['password nuova', (a) => a.reimpostaPassword('chiave', 'prova')],
  ]

  it.each(modi)('%s: prima si chiude la vecchia sessione, la nuova resta', async (_, entra) => {
    // The login page is already open when the network comes back.
    const { allauth } = await uscitoSenzaRete()
    server.inRete = true
    await entra(allauth)
    expect(chiusure()).toBe(1)
    expect(server.utente).toBe(DOPO)

    const { router, sessione } = await apriApp()
    await router.push('/')
    expect(sessione.profilo?.email).toBe(DOPO)
    expect(server.utente).toBe(DOPO)
    expect(chiusure()).toBe(1)
  })

  it.each(modi)('%s: non parte se la vecchia sessione non si chiude', async (_, entra) => {
    const { allauth } = await uscitoSenzaRete()
    server.inRete = true
    server.guasto = (metodo) => (metodo === 'DELETE' ? Promise.resolve(risposta(503)) : null)
    server.chiamate = []
    await expect(entra(allauth)).rejects.toThrow()
    expect(server.chiamate.filter((c) => c.startsWith('POST'))).toEqual([])
  })

  it('passkey: la vecchia sessione si chiude prima di chiedere le opzioni', async () => {
    const { allauth } = await uscitoSenzaRete()
    server.inRete = true
    server.chiamate = []
    await allauth.accediConPasskey().catch(() => {}) // no passkeys in the tests' browser
    expect(server.chiamate.slice(0, 2)).toEqual([
      `DELETE ${SESSIONE}`,
      'GET /_allauth/browser/v1/auth/webauthn/login',
    ])
  })

  it('Google e Apple: al ritorno, con la pagina ricaricata, la sessione resta', async () => {
    const { allauth } = await uscitoSenzaRete()
    const parte = vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(() => {})
    await expect(allauth.accediConProvider('google', '/')).rejects.toThrow()
    expect(parte).not.toHaveBeenCalled()

    server.inRete = true
    await allauth.accediConProvider('google', '/')
    expect(parte).toHaveBeenCalledOnce()
    expect(server.utente).toBeNull()
    server.utente = DOPO
    const { router, sessione } = await apriApp()
    await router.push('/')
    expect(sessione.profilo?.email).toBe(DOPO)
    expect(server.utente).toBe(DOPO)
  })

  it('la pagina di accesso lo spiega, e con «Riprova» va avanti', async () => {
    const { router, pinia } = await uscitoSenzaRete()
    await router.push('/')
    const { default: AccessoView } = await import('@/views/AccessoView.vue')
    const pagina = mount(AccessoView, { global: { plugins: [router, pinia] } })
    expect(pagina.text()).toContain('Controlla di avere internet')
    expect(pagina.find('form').exists()).toBe(false)

    server.inRete = true
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Riprova')!
      .trigger('click')
    await vi.waitFor(() => expect(pagina.find('form').exists()).toBe(true))
    await flushPromises()
    expect(server.utente).toBeNull()
    pagina.unmount()
  })
})

describe('le notifiche', () => {
  it('chi esce non le riceve più su questo browser, anche senza rete', async () => {
    const unsubscribe = vi.fn(async () => true)
    vi.stubGlobal('PushManager', class {})
    vi.stubGlobal('Notification', { permission: 'granted' })
    Object.defineProperty(navigator, 'serviceWorker', {
      configurable: true,
      value: {
        getRegistration: async () => ({
          pushManager: { getSubscription: async () => ({ unsubscribe }) },
        }),
      },
    })
    try {
      const { cassaforte } = await apriApp()
      server.inRete = false
      await cassaforte.cancella('tentativi')
      await vi.waitFor(() => expect(unsubscribe).toHaveBeenCalledOnce())
    } finally {
      Reflect.deleteProperty(navigator, 'serviceWorker')
    }
  })
})
