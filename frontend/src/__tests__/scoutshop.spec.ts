import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import ScoutShopView from '@/views/ScoutShopView.vue'

import { risposta } from './aiuti'

// ScoutShop orders (DEC-483…DEC-489, DEC-496): the family's shop with its cart, and its
// requests.
type Chiamata = { url: string; metodo: string; corpo: unknown }

const CAMICIA = {
  id: 7,
  categoria: 'UNIFORME',
  nome: 'Camicia uniforme',
  link: 'https://www.scoutshopcampania.it/prodotto/camicia/',
  prezzo: null,
  disponibile: true,
  taglie: [{ id: 1, taglia: 'XS', prezzo: '25.90', disponibile: true }],
  attivo: true,
  corretto_a_mano: false,
}
const RICHIESTA = {
  id: 3,
  persona_id: 9,
  persona: 'Giulia Rossi',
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
  puo_annullare: true,
}

function stubFetch(): Chiamata[] {
  const chiamate: Chiamata[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, opzioni?: RequestInit) => {
      const metodo = opzioni?.method ?? 'GET'
      if (metodo !== 'GET') {
        chiamate.push({ url, metodo, corpo: JSON.parse((opzioni?.body as string) ?? 'null') })
      }
      if (url.startsWith('/api/v1/scoutshop/catalogo')) return risposta(200, [CAMICIA])
      if (url === '/api/v1/scoutshop/mie')
        return risposta(200, {
          richieste: [RICHIESTA],
          per_chi: [{ id: 9, nome: 'Giulia Rossi', branca: 'EG' }],
          gestisce: false,
        })
      return risposta(201, url.endsWith('/carrello') ? [RICHIESTA] : RICHIESTA)
    }),
  )
  return chiamate
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

describe('ScoutShopView', () => {
  it('shows the requests', async () => {
    stubFetch()
    const vista = mount(ScoutShopView, {
      props: { vista: 'mie' },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await flushPromises()
    expect(vista.text()).toContain('Camicia uniforme S')
    expect(vista.text()).toContain('Annulla la richiesta')
  })

  it('puts an item in the cart and sends it', async () => {
    const chiamate = stubFetch()
    const vista = mount(ScoutShopView, {
      props: { vista: 'negozio' },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await flushPromises()
    expect(vista.text()).toContain('Camicia uniforme')
    expect(vista.text()).toContain('25,90 €')
    const scegli = vista.findAll('button').find((b) => b.text() === 'Scegli')!
    await scegli.trigger('click')
    await vista.get('#taglia-7').setValue('XS')
    await vista.get('#quantita-7').setValue(2)
    await vista.get('article form').trigger('submit')
    expect(vista.text()).toContain('Il carrello')
    expect(vista.text()).toContain('51,80 €')
    expect(chiamate).toEqual([]) // nothing sent until the cart is
    const invia = vista.findAll('button').find((b) => b.text() === 'Invia la richiesta')!
    await invia.trigger('click')
    await flushPromises()
    expect(chiamate[0]).toEqual({
      url: '/api/v1/scoutshop/carrello',
      metodo: 'POST',
      corpo: {
        righe: [{ persona_id: 9, articolo_id: 7, taglia: 'XS', quantita: 2, note: '' }],
      },
    })
    expect(vista.text()).toContain('Richiesta inviata')
  })
})
