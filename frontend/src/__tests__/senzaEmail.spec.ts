import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import AttivaView from '@/views/AttivaView.vue'

// DEC-530: L/C and E/G may go on without an email; a new link gives a new password.
const push = vi.fn()
vi.mock('vue-router', async (originale) => ({
  ...(await originale<typeof import('vue-router')>()),
  useRouter: () => ({ push }),
}))
const stubs = { RouterLink: { props: ['to'], template: '<a><slot /></a>' } }

const json = (dati: unknown) =>
  new Response(JSON.stringify(dati), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  })

afterEach(() => {
  vi.unstubAllGlobals()
  push.mockReset()
})

describe('account senza email', () => {
  it('without an email goes on to the invitation at once', async () => {
    const fetch = vi.fn(async (_url: string, opzioni?: RequestInit) =>
      opzioni?.method === 'POST'
        ? json({ email: '', link: 'https://qdc.esempio.it/invito/tok123' })
        : json({ nome: 'Ada', senza_email: true, nuova_password: false }),
    )
    vi.stubGlobal('fetch', fetch)
    const pagina = mount(AttivaView, {
      props: { codice: '7654321', segreto: 'abc' },
      global: { stubs },
    })
    await flushPromises()
    await pagina.find('#attiva-nascita').setValue('2011-05-04')
    await pagina.find('#attiva-senza-email').setValue(true)
    expect(pagina.find('#attiva-email').exists()).toBe(false)
    expect(pagina.text()).toContain('codice socio 7654321')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    const corpo = JSON.parse(String(fetch.mock.calls.at(-1)![1]!.body))
    expect(corpo).toMatchObject({ senza_email: true, email: '' })
    expect(push).toHaveBeenCalledWith('/invito/tok123')
  })

  it('a new link to an account without an email asks a new password', async () => {
    const fetch = vi.fn(async (_url: string, opzioni?: RequestInit) =>
      opzioni?.method === 'POST'
        ? json({ ok: true })
        : json({ nome: 'Ada', senza_email: false, nuova_password: true }),
    )
    vi.stubGlobal('fetch', fetch)
    const pagina = mount(AttivaView, {
      props: { codice: '7654321', segreto: 'abc' },
      global: { stubs },
    })
    await flushPromises()
    expect(pagina.text()).toContain('Una nuova password')
    await pagina.find('#attiva-nascita').setValue('2011-05-04')
    await pagina.find('#attiva-password').setValue('Nuova-password-7')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(String(fetch.mock.calls.at(-1)![0])).toContain('/api/v1/attivazione/password')
    expect(pagina.text()).toContain('Ora entra con il tuo codice socio')
  })
})
