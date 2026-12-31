import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import DepositoShop from '@/components/DepositoShop.vue'
import GestioneShop from '@/components/GestioneShop.vue'
import ScoutShopView from '@/views/ScoutShopView.vue'

import { risposta } from './aiuti'

// The stocks of the ScoutShop items (DEC-543): counted, moved, and requests served from them.
type Chiamata = { url: string; metodo: string; corpo: unknown }

function stubFetch(rispondi: (url: string, metodo: string) => unknown): Chiamata[] {
  const chiamate: Chiamata[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, opzioni?: RequestInit) => {
      const metodo = opzioni?.method ?? 'GET'
      if (metodo !== 'GET') {
        const corpo = opzioni?.body
        chiamate.push({
          url,
          metodo,
          corpo: corpo instanceof FormData ? 'file' : JSON.parse((corpo as string) ?? 'null'),
        })
      }
      return risposta(200, rispondi(url, metodo))
    }),
  )
  return chiamate
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

const RIGA = {
  articolo_id: 7,
  nome_articolo: 'Promessa',
  categoria: 'DISTINTIVI',
  taglia: '',
  attivo: true,
  del_gruppo: false,
  pezzi: 5,
  prenotati: 2,
  soglia: 4,
}
const ALTRA = {
  ...RIGA,
  articolo_id: 8,
  nome_articolo: 'Camicia',
  categoria: 'UNIFORME',
  taglia: 'S',
  pezzi: 0,
  prenotati: 0,
  soglia: null,
}
const deposito = (url: string) => {
  if (url.endsWith('/depositi'))
    return [
      { unita_id: null, nome: 'Gruppo', mio: false },
      { unita_id: 2, nome: 'Reparto', mio: true },
    ]
  if (url.endsWith('/conteggio')) return { cambiate: 1 }
  if (url.endsWith('/anteprima'))
    return {
      non_riconosciute: 0,
      differenze: [
        {
          ...ALTRA,
          prima: 0,
          pezzi: 3,
          soglia: null,
          soglia_prima: null,
          al_file: 1,
          cambiato: true,
        },
      ],
    }
  return { unita_id: 2, nome: 'Reparto', righe: [RIGA, ALTRA] }
}

describe('DepositoShop', () => {
  it('opens on the own unit, counts and moves', async () => {
    const chiamate = stubFetch(deposito)
    const vista = mount(DepositoShop)
    await flushPromises()
    expect(vista.get<HTMLSelectElement>('#deposito-quale').element.selectedIndex).toBe(1)
    expect(vista.get('a[download]').attributes('href')).toBe(
      '/api/v1/scoutshop/deposito.xlsx?unita_id=2',
    )
    // Only what is there, until the whole catalog is asked for.
    expect(vista.text()).toContain('Promessa')
    expect(vista.text()).toContain('da ricomprare')
    expect(vista.text()).not.toContain('Camicia')
    await vista.get('#deposito-mostra').setValue('tutto')
    expect(vista.text()).toContain('Camicia')
    await vista.get('#deposito-cerca').setValue('promessa')
    const bottone = (testo: string) => vista.findAll('button').find((b) => b.text() === testo)!
    await bottone('Correggi…').trigger('click')
    await vista.get('#deposito-pezzi').setValue('9')
    await vista.get('li form').trigger('submit')
    await flushPromises()
    await bottone('Sposta…').trigger('click')
    await vista.get('#deposito-quanti').setValue('3')
    await vista.get('#deposito-a').setValue(0)
    await vista.get('li form').trigger('submit')
    await flushPromises()
    expect(chiamate.map((c) => c.corpo)).toEqual([
      {
        unita_id: 2,
        motivo: 'Conteggio in sede',
        righe: [{ articolo_id: 7, taglia: '', prima: 5, pezzi: 9, soglia: 4 }],
      },
      { articolo_id: 7, taglia: '', da_unita_id: 2, a_unita_id: null, quantita: 3 },
    ])
  })

  it('shows what the Excel file changes before saving it', async () => {
    const chiamate = stubFetch(deposito)
    const vista = mount(DepositoShop)
    await flushPromises()
    const campo = vista.get<HTMLInputElement>('#deposito-file')
    Object.defineProperty(campo.element, 'files', { value: [new File(['x'], 'd.xlsx')] })
    await campo.trigger('change')
    await flushPromises()
    expect(vista.text()).toContain('pezzi 0 → 3')
    expect(vista.text()).toContain('il deposito è cambiato (erano 1)')
    expect(chiamate).toHaveLength(1)
    await vista.get('details form').trigger('submit')
    await flushPromises()
    expect(chiamate[1]!.corpo).toEqual({
      unita_id: 2,
      motivo: 'Conteggio con il file Excel',
      righe: [{ articolo_id: 8, taglia: 'S', prima: 0, pezzi: 3, soglia: null }],
    })
    expect(vista.text()).toContain('Un articolo aggiornato.')
  })
})

const RICHIESTA = {
  id: 3,
  persona_id: 9,
  persona: 'Giulia Rossi',
  della_unita: false,
  unita: 'Reparto',
  unita_id: 2,
  nome_articolo: 'Camicia',
  link: '',
  taglia: 'S',
  quantita: 5,
  prezzo: '10.00',
  totale: '50.00',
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

describe('GestioneShop', () => {
  it('proposes the stock, splits the request and leaves it out of the order', async () => {
    const chiamate = stubFetch(() => ({
      richieste: [
        {
          ...RICHIESTA,
          provenienza: {
            nome_unita: 'Reparto',
            liberi_unita: 2,
            liberi_gruppo: 4,
            da_unita: 2,
            da_gruppo: 3,
          },
        },
        {
          ...RICHIESTA,
          id: 4,
          stato: 'CONFERMATA',
          dal_deposito: true,
          nome_deposito: 'Gruppo',
        },
      ],
      soci: [],
      unita: [],
      ordini_da_rimborsare: [],
      puo_ordinare_per_il_gruppo: false,
      puo_aggiornare_catalogo: false,
    }))
    const vista = mount(GestioneShop, {
      props: { catalogo: [] },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await flushPromises()
    expect(vista.text()).toContain('Confermate, dal deposito (1)')
    expect(vista.find('#ordina-4').exists()).toBe(false)
    await vista
      .findAll('button')
      .find((b) => b.text() === 'Conferma…')!
      .trigger('click')
    expect(vista.text()).not.toContain('da ordinare')
    await vista.get('#da-gruppo-3').setValue('1')
    expect(vista.get('fieldset').text()).toContain('2 da ordinare')
    await vista.get('#quando-3').setValue('CONSEGNA')
    await vista.get('li form').trigger('submit')
    await flushPromises()
    expect(chiamate[0]!.corpo).toEqual({
      quando_pagare: 'CONSEGNA',
      scadenza: null,
      prezzo: '10.00',
      da_dove: { unita: 2, gruppo: 1 },
    })
  })
})

describe('Le mie richieste', () => {
  it('shows one request with the pieces already delivered', async () => {
    stubFetch(() => ({
      richieste: [
        {
          ...RICHIESTA,
          stato: 'ORDINATA',
          stato_nome: 'Ordinata',
          consegnati: 3,
          pezzi_mancanti: 0,
        },
      ],
      chiuso: false,
      messaggio_chiusura: '',
      puo_chiudere: false,
      per_chi: [],
      gestisce: false,
    }))
    const vista = mount(ScoutShopView, {
      props: { vista: 'mie' },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await flushPromises()
    expect(vista.text()).toContain('consegnati 3 di 5')
    expect(vista.text().toLowerCase()).not.toContain('deposito')
  })
})

describe('GestioneShop, several at once', () => {
  it('marks the ticked ones ready or delivered with one call', async () => {
    const ordinata = { ...RICHIESTA, stato: 'ORDINATA' }
    const chiamate = stubFetch(() => ({
      richieste: [
        ordinata,
        { ...ordinata, id: 4 },
        { ...ordinata, id: 5, della_unita: true, per_deposito: true },
      ],
      soci: [],
      unita: [],
      ordini_da_rimborsare: [],
      puo_ordinare_per_il_gruppo: false,
      puo_aggiornare_catalogo: false,
    }))
    const vista = mount(GestioneShop, {
      props: { catalogo: [] },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await flushPromises()
    const bottone = (testo: string) =>
      vista.findAll('button').find((b) => b.text().startsWith(testo))!
    expect(bottone('Segna consegnate').attributes('disabled')).toBeDefined()
    await bottone('Tutte').trigger('click')
    // What fills the stock is delivered, never ready to collect.
    expect(bottone('Segna pronte per il ritiro').text()).toContain('(2)')
    expect(bottone('Segna consegnate').text()).toContain('(3)')
    await bottone('Segna pronte per il ritiro').trigger('click')
    await flushPromises()
    expect(vista.text()).toContain('2 richieste segnate pronte: ogni famiglia riceve un solo')
    // The ticks go after the profile is read again, which looks in the local database first.
    await vi.waitFor(() => expect(bottone('Segna consegnate').text()).toContain('(1)'))
    await bottone('Segna consegnate').trigger('click')
    await flushPromises()
    expect(chiamate).toEqual([
      { url: '/api/v1/scoutshop/pronte', metodo: 'POST', corpo: { richieste: [3, 4] } },
      { url: '/api/v1/scoutshop/consegne', metodo: 'POST', corpo: { richieste: [5] } },
    ])
  })
})
