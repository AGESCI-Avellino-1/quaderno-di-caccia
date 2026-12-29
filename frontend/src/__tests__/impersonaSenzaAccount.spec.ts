import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { api } from '@/api/qdc'
import ImpersonazioniView from '@/views/ImpersonazioniView.vue'

// DEC-572: the search says who is missing because they have no account.
describe('impersona, chi non ha un account', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.restoreAllMocks())

  it('lo dice con lo stato dell’invito e il collegamento alla scheda', async () => {
    vi.spyOn(api, 'impersonazioni').mockResolvedValue([])
    vi.spyOn(api, 'visioni').mockResolvedValue([])
    vi.spyOn(api, 'candidatiImpersonazione').mockResolvedValue([])
    const riga = { puo_invitare: true, invito_scadenza: null, invito_valido: false }
    vi.spyOn(api, 'senzaAccountImpersonazione').mockResolvedValue([
      { ...riga, persona_id: 1, nome: 'Rossi Lia' },
      { ...riga, persona_id: 2, nome: 'Rossi Ugo', invito_scadenza: '2026-12-08T09:00:00Z' },
      {
        ...riga,
        persona_id: 3,
        nome: 'Rossi Pia',
        invito_scadenza: '2027-01-08T09:00:00Z',
        invito_valido: true,
      },
      { ...riga, persona_id: 4, nome: 'Rossi Leo', puo_invitare: false },
    ])
    const pagina = mount(ImpersonazioniView, {
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await pagina.find('#cerca-imp').setValue('Rossi')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    const righe = pagina.findAll('li').map((r) => r.text())
    expect(righe[0]).toContain('Mai invitato/a.')
    expect(righe[1]).toContain('Invito scaduto il 08/12/2026.')
    expect(righe[2]).toContain('Invito valido fino al 08/01/2027.')
    expect(righe[3]).toMatch(/Non ha ancora un account\.$/)
    expect(pagina.findComponent(RouterLinkStub).props('to')).toBe('/persone/1')
    expect(pagina.findAll('button')).toHaveLength(0)
  })
})
