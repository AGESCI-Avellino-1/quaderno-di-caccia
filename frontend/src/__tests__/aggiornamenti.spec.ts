import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { passkey } from '@/api/allauth'
import { ErroreApi } from '@/api/http'
import { api, type Aggiornamenti } from '@/api/qdc'
import AggiornamentiView from '@/views/AggiornamentiView.vue'

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const browser = () => vi.stubGlobal('matchMedia', () => ({ matches: false }))

const STATO: Aggiornamenti = {
  installata: '1.56.0',
  ultima: {
    versione: 'v1.57.0',
    nome: 'Quaderno di Caccia 1.57.0',
    note: '### Novità',
    pubblicata_il: '2026-12-01T10:00:00Z',
    url: 'https://github.com/x/y/releases/tag/v1.57.0',
    controllata_il: '2026-12-01T11:00:00Z',
    errore: '',
  },
  disponibile: true,
  richiesta: null,
  storico: [],
}

// DEC-446
describe('Aggiornamenti', () => {
  it("dall'app installata rimanda al browser", async () => {
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: q.includes('standalone') }))
    const leggi = vi.spyOn(api, 'aggiornamenti')
    const pagina = mount(AggiornamentiView)
    await flushPromises()
    expect(pagina.find('[data-solo-browser]').exists()).toBe(true)
    expect(leggi).not.toHaveBeenCalled()
  })

  it("chiede di confermare l'identità, poi avvia l'aggiornamento", async () => {
    browser()
    vi.spyOn(api, 'aggiornamenti').mockResolvedValue(STATO)
    const richiedi = vi
      .spyOn(api, 'richiediAggiornamento')
      .mockRejectedValueOnce(
        new ErroreApi(401, {
          detail: 'Conferma',
          riautenticazione_richiesta: true,
          flussi: [{ id: 'reauthenticate' }],
        }),
      )
      .mockResolvedValueOnce({} as never)
    const conPassword = vi.spyOn(passkey, 'riautenticaConPassword').mockResolvedValue(null)
    const pagina = mount(AggiornamentiView)
    await flushPromises()
    expect(pagina.get('[data-versioni]').text()).toContain('v1.56.0')
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Aggiorna a v1.57.0')!
      .trigger('click')
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Sì, aggiorna a v1.57.0')!
      .trigger('click')
    await flushPromises()
    expect(pagina.text()).toContain('Conferma che sei tu')
    await pagina.get('#agg-password').setValue('segreta')
    await pagina.get('[data-conferma] form').trigger('submit')
    await flushPromises()
    expect(conPassword).toHaveBeenCalledWith('segreta')
    expect(richiedi).toHaveBeenCalledTimes(2)
    expect(richiedi).toHaveBeenLastCalledWith('v1.57.0')
  })

  it("segue l'avanzamento e permette di annullare finché il server non l'ha presa", async () => {
    browser()
    const inAttesa = {
      ...STATO,
      disponibile: true,
      richiesta: {
        id: 3,
        versione: 'v1.57.0',
        versione_partenza: '1.56.0',
        richiesta_da: 'tecnico@example.invalid',
        richiesta_il: '2026-12-01T11:00:00Z',
        stato: 'IN_ATTESA' as const,
        stato_nome: 'In attesa',
        fase: '',
        messaggio: 'In attesa che il server lo prenda in carico.',
        percentuale: null,
        log: '',
        concluso_il: null,
        annullabile: true,
      },
    }
    vi.spyOn(api, 'aggiornamenti').mockResolvedValue(inAttesa)
    const annulla = vi
      .spyOn(api, 'annullaAggiornamento')
      .mockResolvedValue({ ...STATO, richiesta: null })
    const pagina = mount(AggiornamentiView)
    await flushPromises()
    expect(pagina.get('[data-avanzamento]').text()).toContain('In attesa che il server')
    // While a request is open the update button is not offered again.
    expect(pagina.findAll('button').some((b) => b.text().startsWith('Aggiorna a'))).toBe(false)
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Annulla la richiesta')!
      .trigger('click')
    await flushPromises()
    expect(annulla).toHaveBeenCalled()
    pagina.unmount()
  })
})
