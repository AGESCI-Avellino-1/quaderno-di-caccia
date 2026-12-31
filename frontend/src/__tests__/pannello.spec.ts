import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { passkey } from '@/api/allauth'
import { api, type ConfermaPannello } from '@/api/qdc'
import PannelloView from '@/views/PannelloView.vue'

const query = vi.hoisted(() => ({ valore: {} as Record<string, string> }))
vi.mock('vue-router', () => ({ useRoute: () => ({ query: query.valore }) }))

const vai = vi.fn()
beforeEach(() => {
  query.valore = {}
  vi.stubGlobal('matchMedia', () => ({ matches: false }))
  vi.stubGlobal('location', { ...window.location, assign: vai })
})
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  vai.mockReset()
})

const CHIUSO: ConfermaPannello = { confermata: false, flussi: [], codice_via_email: true }
const APERTO: ConfermaPannello = { ...CHIUSO, confermata: true }

async function apri(...risposte: ConfermaPannello[]) {
  const stato = vi.spyOn(api, 'confermaPannello')
  for (const r of risposte) stato.mockResolvedValueOnce(r)
  const pagina = mount(PannelloView)
  await flushPromises()
  return pagina
}

describe('la via per il pannello di amministrazione', () => {
  it('appena confermato, ci va subito, alla pagina chiesta', async () => {
    query.valore = { prossima: '/admin/organizzazione/unita/' }
    await apri(APERTO)
    expect(vai).toHaveBeenCalledExactlyOnceWith('/admin/organizzazione/unita/')
  })

  it.each(['https://altro.example.invalid/', '//altro.example.invalid', '/mailpit/'])(
    'mai altrove: %s',
    async (altrove) => {
      query.valore = { prossima: altrove }
      await apri(APERTO)
      expect(vai).toHaveBeenCalledExactlyOnceWith('/admin/')
    },
  )

  it('altrimenti chiede la password, poi ci va', async () => {
    const conPassword = vi.spyOn(passkey, 'riautenticaConPassword').mockResolvedValue(null)
    const pagina = await apri({ ...CHIUSO, flussi: [{ id: 'reauthenticate' }] }, APERTO)
    expect(vai).not.toHaveBeenCalled()
    expect(pagina.text()).toContain('Conferma che sei tu')
    await pagina.get('#pannello-password').setValue('segreta')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(conPassword).toHaveBeenCalledWith('segreta')
    expect(vai).toHaveBeenCalledExactlyOnceWith('/admin/')
  })

  it('chi entra solo con il codice lo riceve senza uscire', async () => {
    const manda = vi.spyOn(api, 'mandaCodiceConferma').mockResolvedValue(undefined)
    const usa = vi.spyOn(api, 'confermaConCodice').mockResolvedValue(APERTO)
    const pagina = await apri(CHIUSO, APERTO)
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Mandami un codice via email')!
      .trigger('click')
    await flushPromises()
    expect(manda).toHaveBeenCalledOnce()
    await pagina.get('#pannello-email').setValue('ABCDEFGH')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(usa).toHaveBeenCalled()
    expect(vai).toHaveBeenCalledOnce()
  })

  it('con l’app di autenticazione il codice via email non si offre', async () => {
    const pagina = await apri({
      confermata: false,
      flussi: [{ id: 'mfa_reauthenticate', types: ['totp', 'recovery_codes'] }],
      codice_via_email: false,
    })
    expect(pagina.find('#pannello-codice').exists()).toBe(true)
    expect(pagina.text()).not.toContain('codice via email')
  })
})
