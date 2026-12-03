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
// A generic item made of two other items: one card «Pantalone», no card for its versions.
const PANTALONE_UOMO = { ...CAMICIA, id: 11, nome: 'Pantalone uomo', link: '' }
const PANTALONE_DONNA = {
  ...CAMICIA,
  id: 12,
  nome: 'Pantalone donna',
  link: '',
  taglie: [{ id: 2, taglia: '42', prezzo: '30.00', disponibile: true }],
}
let VOCI: unknown[] = []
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

function stubFetch(catalogo: unknown[] = [CAMICIA]): Chiamata[] {
  const chiamate: Chiamata[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, opzioni?: RequestInit) => {
      const metodo = opzioni?.method ?? 'GET'
      if (metodo !== 'GET') {
        chiamate.push({ url, metodo, corpo: JSON.parse((opzioni?.body as string) ?? 'null') })
      }
      if (url.startsWith('/api/v1/scoutshop/catalogo')) return risposta(200, catalogo)
      if (url === '/api/v1/scoutshop/kit') return risposta(200, [])
      if (url === '/api/v1/scoutshop/voci') return risposta(200, VOCI)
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

beforeEach(() => {
  setActivePinia(createPinia())
  VOCI = []
})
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
    // The value is «item|size» (DEC-505).
    await vista.get('#taglia-a7').setValue('7|XS')
    await vista.get('#quantita-a7').setValue(2)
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

  it('shows a generic item as one card, its version and size in one menu', async () => {
    VOCI = [
      {
        id: 1,
        nome: 'Pantalone',
        categoria: 'UNIFORME',
        articoli: [PANTALONE_UOMO, PANTALONE_DONNA],
      },
    ]
    stubFetch([CAMICIA, PANTALONE_UOMO, PANTALONE_DONNA])
    const vista = mount(ScoutShopView, {
      props: { vista: 'negozio' },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await flushPromises()
    const titoli = vista.findAll('article h3').map((h) => h.text())
    expect(titoli).toEqual(['Camicia uniforme', 'Pantalone'])
    await vista
      .findAll('button')
      .filter((b) => b.text() === 'Scegli')[1]!
      .trigger('click')
    const gruppi = vista.findAll('#taglia-v1 optgroup').map((g) => g.attributes('label'))
    expect(gruppi).toEqual(['Pantalone uomo', 'Pantalone donna'])
    await vista.get('#taglia-v1').setValue('12|42')
    await vista.get('article form').trigger('submit')
    expect(vista.text()).toContain('Pantalone donna')
    expect(vista.text()).toContain('30,00 €')
  })

  // DEC-508
  it('offers the version of text only, which puts nothing in the cart', async () => {
    VOCI = [
      {
        id: 2,
        nome: 'Maglione',
        categoria: 'UNIFORME',
        articoli: [PANTALONE_UOMO],
        alternativa: 'Maglione di lana blu, comprato altrove',
      },
    ]
    stubFetch([CAMICIA, PANTALONE_UOMO])
    const vista = mount(ScoutShopView, {
      props: { vista: 'negozio' },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await flushPromises()
    const scheda = vista.findAll('article').find((a) => a.text().includes('Maglione'))!
    await scheda
      .findAll('button')
      .find((b) => b.text() === 'Scegli')!
      .trigger('click')
    const opzioni = vista.findAll('#taglia-v2 option').map((o) => o.text())
    expect(opzioni).toContain('Maglione di lana blu, comprato altrove')
    await vista.get('#taglia-v2').setValue('testo|')
    expect(vista.text()).toContain('non va nel carrello')
    await vista.get('article form').trigger('submit')
    expect(vista.text()).not.toContain('Il carrello')
    expect(vista.text()).toContain('lo prendi altrove')
  })
})
