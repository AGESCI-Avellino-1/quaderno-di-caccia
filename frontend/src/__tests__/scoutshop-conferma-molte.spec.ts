import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import GestioneShop from '@/components/GestioneShop.vue'

import { risposta } from './aiuti'

// Several ScoutShop requests confirmed at once (DEC-534): one call with every price.
type Chiamata = { url: string; metodo: string; corpo: unknown }

const RICHIESTA = {
  id: 3,
  persona_id: 9,
  persona: 'Giulia Rossi',
  della_unita: false,
  unita: 'Reparto',
  unita_id: 2,
  nome_articolo: 'Camicia uniforme',
  link: '',
  taglia: 'S',
  quantita: 1,
  prezzo: '26.90',
  totale: '26.90',
  stato: 'INVIATA',
  stato_nome: 'Inviata',
  quando_pagare: '',
  scadenza_quota: null,
  da_pagare: null,
  pagata: false,
  note: '',
  motivo_annullamento: '',
  dallo_staff: false,
  creata_il: '2026-12-01T10:00:00Z',
  ordine_id: null,
  puo_annullare: false,
  mancante_il: null,
  scelta_mancante: '',
}
const FRATELLO = {
  ...RICHIESTA,
  id: 4,
  persona_id: 10,
  persona: 'Marco Rossi',
  nome_articolo: 'Fazzolettone',
  taglia: '',
  quantita: 2,
  prezzo: '7.50',
  totale: '15.00',
}

function stubFetch(): Chiamata[] {
  const chiamate: Chiamata[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, opzioni?: RequestInit) => {
      const metodo = opzioni?.method ?? 'GET'
      if (metodo !== 'GET') {
        chiamate.push({ url, metodo, corpo: JSON.parse((opzioni?.body as string) ?? 'null') })
        return risposta(200, [])
      }
      return risposta(200, {
        richieste: [RICHIESTA, FRATELLO],
        soci: [],
        unita: [],
        ordini_da_rimborsare: [],
        puo_ordinare_per_il_gruppo: false,
        puo_aggiornare_catalogo: false,
      })
    }),
  )
  return chiamate
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

describe('GestioneShop', () => {
  it('confirms the ticked requests together, each with its price', async () => {
    const chiamate = stubFetch()
    const vista = mount(GestioneShop, {
      props: { catalogo: [] },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await flushPromises()
    const bottone = (testo: string) => vista.findAll('button').find((b) => b.text() === testo)!
    await bottone('Tutte').trigger('click')
    await bottone('Conferma le spuntate…').trigger('click')
    expect(vista.text()).toContain('Conferma 2 richieste')
    // Before the list, or with many requests it opens out of sight.
    const pagina = vista.html()
    expect(pagina.indexOf('Conferma 2 richieste')).toBeLessThan(pagina.indexOf('conferma-3'))
    await vista.get('#prezzo-multipla-3').setValue('24')
    expect(vista.text()).toContain('Giulia Rossi: 24,00 €')
    expect(vista.text()).toContain('Marco Rossi: 15,00 €')
    await vista.get('#quando-multipla').setValue('CONSEGNA')
    await vista.get('form.card').trigger('submit')
    await flushPromises()
    expect(chiamate).toEqual([
      {
        url: '/api/v1/scoutshop/conferme',
        metodo: 'POST',
        corpo: {
          richieste: [
            { id: 3, prezzo: '24.00' },
            { id: 4, prezzo: '7.50' },
          ],
          quando_pagare: 'CONSEGNA',
          scadenza: null,
        },
      },
    ])
    expect(vista.text()).toContain('2 richieste confermate')
  })
})
