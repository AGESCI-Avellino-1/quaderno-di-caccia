import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import ScoutShopView from '@/views/ScoutShopView.vue'

import { risposta } from './aiuti'

// ScoutShop orders (DEC-483…DEC-489): the family asks and sees its requests.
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
          per_chi: [{ id: 9, nome: 'Giulia Rossi' }],
          gestisce: false,
        })
      return risposta(201, RICHIESTA)
    }),
  )
  return chiamate
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

describe('ScoutShopView', () => {
  it('shows the requests and sends a new one', async () => {
    const chiamate = stubFetch()
    const vista = mount(ScoutShopView, { global: { stubs: { RouterLink: RouterLinkStub } } })
    await flushPromises()
    expect(vista.text()).toContain('Camicia uniforme S')
    expect(vista.text()).toContain('Annulla la richiesta')
    expect(vista.find('nav').exists()).toBe(false) // not the staff
    await vista.get('#shop-articolo').setValue(7)
    await vista.get('#shop-taglia').setValue('XS')
    await vista.get('form').trigger('submit')
    await flushPromises()
    expect(chiamate[0]).toEqual({
      url: '/api/v1/scoutshop/richieste',
      metodo: 'POST',
      corpo: { persona_id: 9, articolo_id: 7, taglia: 'XS', quantita: 1, note: '' },
    })
  })
})
