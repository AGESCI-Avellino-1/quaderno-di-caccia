import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/api/qdc', () => ({ api: { sito: vi.fn(async () => ({ da_aggiornare: false })) } }))

class Worker extends EventTarget {
  postMessage = vi.fn()
  constructor(public state: string) {
    super()
  }
  passaA(stato: string) {
    this.state = stato
    this.dispatchEvent(new Event('statechange'))
  }
}

interface Registrazione {
  waiting: Worker | null
  installing: Worker | null
  update: ReturnType<typeof vi.fn>
}

let registrazione: Registrazione
let contenitore: EventTarget & {
  controller: unknown
  getRegistration: () => Promise<Registrazione>
}
let bloccoAltrove = false
const ricarica = vi.fn()

const scritta = () => document.body.textContent ?? ''
const pulsante = () =>
  [...document.querySelectorAll('button')].find((b) => b.textContent?.includes('Continua senza'))

async function modulo() {
  vi.resetModules()
  return import('@/pwa/aggiornamentoAutomatico')
}

// DEC-609: the app updates itself only when nothing is open, and never stands in the way.
describe('aggiornaDaSola', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    sessionStorage.clear()
    document.body.innerHTML = ''
    ricarica.mockClear()
    bloccoAltrove = false
    registrazione = { waiting: null, installing: null, update: vi.fn(async () => {}) }
    contenitore = Object.assign(new EventTarget(), {
      controller: {},
      getRegistration: async () => registrazione,
    })
    const finti = {
      onLine: true,
      serviceWorker: contenitore,
      locks: {
        query: async () => ({ held: bloccoAltrove ? [{ name: 'qdc-in-uso' }] : [] }),
        request: vi.fn(async () => {}),
      },
    }
    for (const [nome, value] of Object.entries(finti)) {
      Object.defineProperty(navigator, nome, { value, configurable: true })
    }
    vi.stubGlobal('location', { origin: 'https://qdc.test', reload: ricarica })
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => Promise.reject(new Error('no'))),
    )
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
    // Back to jsdom's own.
    for (const nome of ['onLine', 'serviceWorker', 'locks']) Reflect.deleteProperty(navigator, nome)
  })

  it('with nothing new the app opens, and nothing is shown', async () => {
    const { aggiornaDaSola } = await modulo()
    await aggiornaDaSola()
    expect(registrazione.update).toHaveBeenCalledOnce()
    expect(scritta()).toBe('')
    expect(ricarica).not.toHaveBeenCalled()
  })

  it('a server that does not answer keeps the app waiting only a little', async () => {
    registrazione.update = vi.fn(() => new Promise(() => {}))
    const { aggiornaDaSola, ATTESA_CONTROLLO_MS } = await modulo()
    let aperta = false
    void aggiornaDaSola().then(() => (aperta = true))
    await vi.advanceTimersByTimeAsync(ATTESA_CONTROLLO_MS - 100)
    expect(aperta).toBe(false)
    await vi.advanceTimersByTimeAsync(200)
    expect(aperta).toBe(true)
  })

  it('without the network it does not even ask', async () => {
    Object.defineProperty(navigator, 'onLine', { value: false, configurable: true })
    const { aggiornaDaSola } = await modulo()
    await aggiornaDaSola()
    expect(registrazione.update).not.toHaveBeenCalled()
  })

  it('a version already downloaded takes over and the page loads again', async () => {
    const pronta = new Worker('installed')
    registrazione.waiting = pronta
    const { aggiornaDaSola } = await modulo()
    void aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(10)
    expect(pronta.postMessage).toHaveBeenCalledWith({ type: 'SKIP_WAITING' })
    contenitore.dispatchEvent(new Event('controllerchange'))
    await vi.advanceTimersByTimeAsync(10)
    expect(ricarica).toHaveBeenCalledOnce()
  })

  it('shows the screen while it downloads, then loads again', async () => {
    const nuova = new Worker('installing')
    registrazione.update = vi.fn(async () => {
      registrazione.installing = nuova
    })
    const { aggiornaDaSola } = await modulo()
    void aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(1_000)
    expect(scritta()).toContain('Sto aggiornando il Quaderno di Caccia')
    expect(pulsante()).toBeUndefined()
    registrazione.waiting = nuova
    nuova.passaA('installed')
    await vi.advanceTimersByTimeAsync(10)
    expect(nuova.postMessage).toHaveBeenCalledWith({ type: 'SKIP_WAITING' })
    await vi.advanceTimersByTimeAsync(6_000)
    expect(ricarica).toHaveBeenCalledOnce()
  })

  it('after ten seconds one may go on with the version already here', async () => {
    registrazione.installing = new Worker('installing')
    const { aggiornaDaSola, ATTESA_SCELTA_MS } = await modulo()
    let aperta = false
    void aggiornaDaSola().then(() => (aperta = true))
    await vi.advanceTimersByTimeAsync(ATTESA_SCELTA_MS + 1_000)
    pulsante()!.click()
    await vi.advanceTimersByTimeAsync(10)
    expect(aperta).toBe(true)
    expect(scritta()).toBe('')
    expect(ricarica).not.toHaveBeenCalled()
    // Not stopped again by the same download; once ready it goes in.
    await aggiornaDaSola()
    expect(scritta()).toBe('')
    registrazione.waiting = new Worker('installed')
    registrazione.installing = null
    void aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(10)
    expect(registrazione.waiting.postMessage).toHaveBeenCalled()
  })

  it('without the network a download left halfway does not stop the app', async () => {
    registrazione.installing = new Worker('installing')
    Object.defineProperty(navigator, 'onLine', { value: false, configurable: true })
    const { aggiornaDaSola } = await modulo()
    await aggiornaDaSola()
    expect(scritta()).toBe('')
  })

  it('a required update offers it only when the download does not move', async () => {
    registrazione.installing = new Worker('installing')
    const { aggiornaDaSola, ATTESA_SCELTA_MS, ATTESA_FERMO_MS } = await modulo()
    const { api: nuova } = await import('@/api/qdc')
    vi.mocked(nuova.sito).mockResolvedValue({ da_aggiornare: true } as never)
    void aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(ATTESA_SCELTA_MS + 2_000)
    expect(pulsante()).toBeUndefined()
    await vi.advanceTimersByTimeAsync(ATTESA_FERMO_MS)
    expect(pulsante()).toBeDefined()
  })

  it('a failed download opens the version already here', async () => {
    const nuova = new Worker('installing')
    registrazione.installing = nuova
    const { aggiornaDaSola } = await modulo()
    const fine = aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(100)
    nuova.passaA('redundant')
    await fine
    expect(scritta()).toBe('')
    expect(ricarica).not.toHaveBeenCalled()
  })

  it('never twice in a row: no fault makes the page load again for ever', async () => {
    sessionStorage.setItem('qdc-aggiornato-alle', String(Date.now()))
    registrazione.waiting = new Worker('installed')
    const { aggiornaDaSola } = await modulo()
    await aggiornaDaSola()
    expect(registrazione.waiting.postMessage).not.toHaveBeenCalled()
  })

  it('not while the app is in use in another tab, nor once unlocked here', async () => {
    registrazione.waiting = new Worker('installed')
    bloccoAltrove = true
    const { aggiornaDaSola } = await modulo()
    await aggiornaDaSola()
    bloccoAltrove = false
    await aggiornaDaSola(() => false)
    expect(registrazione.waiting.postMessage).not.toHaveBeenCalled()
  })
})

describe('chiaviPrecache', () => {
  it('reads the files of a version as Workbox stores them', async () => {
    const { chiaviPrecache } = await modulo()
    const testo =
      's.precacheAndRoute([{url:"assets/a-1.js",revision:null},{url:"index.html",revision:"abc"}],{})'
    expect(chiaviPrecache(testo, 'https://qdc.test')).toEqual([
      'https://qdc.test/assets/a-1.js',
      'https://qdc.test/index.html?__WB_REVISION__=abc',
    ])
    expect(chiaviPrecache('altro', 'https://qdc.test')).toEqual([])
  })
})
