import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { useSessioneStore } from '@/stores/sessione'
import DispositiviView from '@/views/DispositiviView.vue'
import InvitoView from '@/views/InvitoView.vue'

import { risposta } from './aiuti'

vi.mock('vue-router', async (originale) => ({
  ...(await originale<typeof import('vue-router')>()),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}))
const stubs = {
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
  PasskeyAccesso: true,
  ImpersonazioniMie: true,
}
const INVITO = { email: 'lucia@example.invalid', persona: 'Verdi Lucia' }

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

async function apri(invito: object) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => risposta(200, invito)),
  )
  const pagina = mount(InvitoView, { props: { token: 'abc' }, global: { stubs } })
  await flushPromises()
  return pagina
}

// An account with the invited address is already there, without a person (DEC-575).
describe('InvitoView with an existing account', () => {
  it('a new person chooses a password, as always', async () => {
    const pagina = await apri(INVITO)
    expect(pagina.find('#nuova-password').exists()).toBe(true)
  })

  it('sends to the login page, with no form for a new account', async () => {
    const pagina = await apri({ ...INVITO, account_esistente: true, collegato: false })
    expect(pagina.text()).toContain('ha già un account')
    expect(pagina.find('form').exists()).toBe(false)
    expect(pagina.get('a').text()).toBe('Entra')
  })

  it('says to log out first to who is in with another account', async () => {
    const sessione = useSessioneStore()
    sessione.profilo = { email: 'altro@example.invalid' } as typeof sessione.profilo
    const pagina = await apri({ ...INVITO, account_esistente: true, collegato: false })
    expect(pagina.text()).toContain('altro@example.invalid')
    expect(pagina.find('a').exists()).toBe(false)
  })

  it('who was already in is linked, and the profile is read again', async () => {
    const carica = vi.spyOn(useSessioneStore(), 'carica').mockResolvedValue(undefined as never)
    const pagina = await apri({ ...INVITO, account_esistente: true, collegato: true })
    expect(carica).toHaveBeenCalled()
    expect(pagina.get('[role="status"]').text()).toContain('ora è collegato a Verdi Lucia')
    expect(pagina.find('form').exists()).toBe(false)
  })
})

describe('DispositiviView', () => {
  it('logs out everywhere else, after a confirmation', async () => {
    const chiamate: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        chiamate.push(`${opzioni?.method ?? 'GET'} ${url}`)
        return risposta(200, [])
      }),
    )
    const pagina = mount(DispositiviView, { global: { stubs } })
    await flushPromises()
    const tocca = (testo: string) =>
      pagina
        .findAll('button')
        .find((b) => b.text() === testo)!
        .trigger('click')
    await tocca('Esci da tutti gli altri dispositivi…')
    expect(chiamate).not.toContain('POST /api/v1/dispositivi/esci-dagli-altri')
    await tocca('Esci dagli altri')
    await flushPromises()
    expect(chiamate).toContain('POST /api/v1/dispositivi/esci-dagli-altri')
    expect(pagina.text()).toContain('Sei uscito da tutti gli altri dispositivi')
  })
})
