import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { api, type Profilo } from '@/api/qdc'
import MessaggiImportanti from '@/components/MessaggiImportanti.vue'
import { stato } from '@/sicurezza/cassaforte'
import { useSessioneStore } from '@/stores/sessione'

const MESSAGGI = [
  { codice: 'primo', titolo: 'Primo', testo: 'Fai questo.', link: '', testo_link: '' },
  { codice: 'secondo', titolo: 'Secondo', testo: 'E questo.', link: '/quote', testo_link: 'Vai' },
]

const vuota = { template: '<div />' }

beforeEach(() => {
  setActivePinia(createPinia())
  stato.value = 'solo_online'
  HTMLDialogElement.prototype.showModal = vi.fn(function (this: HTMLDialogElement) {
    this.open = true
  })
  HTMLDialogElement.prototype.close = vi.fn(function (this: HTMLDialogElement) {
    this.open = false
  })
})
afterEach(() => vi.restoreAllMocks())

async function monta(pagina = '/', profilo: Partial<Profilo> = {}) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: ['home', 'quote', 'protezione', 'accesso'].map((name) => ({
      name,
      path: name === 'home' ? '/' : `/${name}`,
      component: vuota,
    })),
  })
  await router.push(pagina)
  const sessione = useSessioneStore()
  sessione.profilo = { email: 'capo@example.invalid', ...profilo } as Profilo
  const finestra = mount(MessaggiImportanti, { global: { plugins: [router] } })
  await flushPromises()
  const aperta = () => (finestra.get('dialog').element as HTMLDialogElement).open
  return { finestra, router, sessione, aperta }
}

// DEC-610
describe('Messaggi importanti', () => {
  it('li mostra insieme e «Ho capito» li segna tutti letti', async () => {
    vi.spyOn(api, 'messaggi').mockResolvedValue(MESSAGGI)
    const letto = vi.spyOn(api, 'messaggioLetto').mockResolvedValue(undefined)
    const { finestra, aperta } = await monta()
    expect(aperta()).toBe(true)
    expect(finestra.text()).toContain('Da sapere')
    expect(finestra.findAll('[data-messaggio]')).toHaveLength(2)
    expect(finestra.findAll('[data-collegamento]')).toHaveLength(1)
    const esc = new Event('cancel', { cancelable: true })
    finestra.get('dialog').element.dispatchEvent(esc)
    expect(esc.defaultPrevented).toBe(true)
    await finestra.get('[data-capito]').trigger('click')
    expect(aperta()).toBe(false)
    expect(letto.mock.calls.map((c) => c[0])).toEqual(['primo', 'secondo'])
  })

  it('il collegamento li segna letti e porta alla pagina', async () => {
    vi.spyOn(api, 'messaggi').mockResolvedValue(MESSAGGI)
    const letto = vi.spyOn(api, 'messaggioLetto').mockResolvedValue(undefined)
    const { finestra, router, aperta } = await monta()
    await finestra.get('[data-collegamento]').trigger('click')
    await flushPromises()
    expect(aperta()).toBe(false)
    expect(letto).toHaveBeenCalledTimes(2)
    expect(router.currentRoute.value.path).toBe('/quote')
  })

  it('si chiude anche se non riesce a segnarli', async () => {
    vi.spyOn(api, 'messaggi').mockResolvedValue(MESSAGGI)
    vi.spyOn(api, 'messaggioLetto').mockRejectedValue(new TypeError('offline'))
    const { finestra, aperta } = await monta()
    await finestra.get('[data-capito]').trigger('click')
    await flushPromises()
    expect(aperta()).toBe(false)
  })

  it('non mostra niente se non riesce a leggerli, e non li richiede cambiando pagina', async () => {
    const leggi = vi.spyOn(api, 'messaggi').mockRejectedValue(new TypeError('offline'))
    const { router, aperta } = await monta()
    await router.push('/quote')
    await flushPromises()
    expect(aperta()).toBe(false)
    expect(leggi).toHaveBeenCalledTimes(1)
  })

  it('aspetta che si esca dalla protezione', async () => {
    const leggi = vi.spyOn(api, 'messaggi').mockResolvedValue(MESSAGGI)
    const { router, aperta } = await monta('/protezione')
    expect(leggi).not.toHaveBeenCalled()
    await router.push('/')
    await flushPromises()
    expect(aperta()).toBe(true)
  })

  it("si chiude con l'app bloccata e torna dopo lo sblocco, senza richiederli", async () => {
    const leggi = vi.spyOn(api, 'messaggi').mockResolvedValue(MESSAGGI)
    const { aperta } = await monta()
    stato.value = 'bloccata'
    await flushPromises()
    expect(aperta()).toBe(false)
    stato.value = 'sbloccata'
    await flushPromises()
    expect(aperta()).toBe(true)
    expect(leggi).toHaveBeenCalledTimes(1)
  })

  it('non li chiede mentre si usa il profilo di un altro', async () => {
    const leggi = vi.spyOn(api, 'messaggi').mockResolvedValue(MESSAGGI)
    await monta('/', { impersonazione: {} as Profilo['impersonazione'] })
    expect(leggi).not.toHaveBeenCalled()
  })
})
