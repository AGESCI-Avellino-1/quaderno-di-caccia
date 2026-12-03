import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import VerbaliCollegati from '@/components/VerbaliCollegati.vue'

const json = (dati: unknown) =>
  new Response(JSON.stringify(dati), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  })

const bilancio = (testo: string) => ({
  tipo: 'BILANCIO',
  nome: 'Verbale di approvazione del bilancio di esercizio',
  stato: 'BOZZA',
  definitivo_il: null,
  testo,
  dati: null,
  mancanti: [],
  puo_gestire: true,
})

afterEach(() => vi.unstubAllGlobals())

describe('VerbaliCollegati', () => {
  it("reads the budget's preview again when the assembly's data are saved", async () => {
    let risultato = '…'
    const chiamate = vi.fn(async (url: string) =>
      url.endsWith('/verbali-collegati')
        ? json({ collegati: [bilancio('')], da_aggiungere: [], candidati_capi_gruppo: [] })
        : json(bilancio(`il risultato ammonta a euro ${risultato}`)),
    )
    vi.stubGlobal('fetch', chiamate)
    const pagina = mount(VerbaliCollegati, { props: { evento: 5, aggiornato: 0 } })
    await flushPromises()
    await pagina.find('button').trigger('click') // «Apri»
    await flushPromises()
    expect(pagina.html()).toContain('euro …')

    risultato = '140,31' // saved in the assembly's minutes, above on the page
    await pagina.setProps({ aggiornato: 1 })
    await flushPromises()
    expect(pagina.html()).toContain('euro 140,31')
  })
})
