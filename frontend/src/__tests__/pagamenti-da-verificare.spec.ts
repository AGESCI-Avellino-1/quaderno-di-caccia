import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { Quota, Segnalazione } from '@/api/qdc'
import PagamentiDaVerificareView from '@/views/PagamentiDaVerificareView.vue'

import { risposta } from './aiuti'

const quota: Quota = {
  id: 5,
  persona_id: 2,
  persona: 'Giulia Rossi',
  descrizione: 'Quota censimento 2026/27',
  categoria: 'CENSIMENTO',
  periodo: '2026/27',
  scadenza: '2026-12-31',
  importo: '40.00',
  sconto: '0.00',
  agevolazione: null,
  dovuto: '40.00',
  pagato: '40.00',
  residuo: '0.00',
  annullata: false,
  motivo_annullamento: '',
  arretrata: false,
}

const segnalazione: Segnalazione = {
  id: 7,
  metodo: 'BONIFICO',
  metodo_nome: 'Bonifico',
  quote: [quota],
  importo: '40.00',
  maggiorazione: '0.00',
  data: '2026-12-01',
  segnalata_da: 'Mario Rossi',
  ricevuta: false,
  creata_il: '2026-12-01T10:00:00Z',
  puo_modificare: false,
  puo_verificare: true,
  da_pagare: '0.00',
  ricevute_registrate: [
    {
      id: 30,
      numero: '2026-27/021',
      data: '2026-12-01',
      metodo: 'PAYPAL',
      metodo_nome: 'PayPal',
      importo: '40.00',
    },
  ],
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

describe('PagamentiDaVerificareView', () => {
  it('links a report to the receipt already recorded, correcting the way', async () => {
    const corpi: { url: string; corpo: unknown }[] = []
    let elenco = [segnalazione]
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'POST') {
          corpi.push({ url, corpo: JSON.parse(opzioni.body as string) })
          elenco = []
          return risposta(200, { ...segnalazione, puo_verificare: false })
        }
        if (url.startsWith('/api/v1/segnalazioni')) return risposta(200, elenco)
        return risposta(200, {})
      }),
    )
    const pagina = mount(PagamentiDaVerificareView, {
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()
    expect(pagina.text()).toContain('già pagata')
    expect(pagina.text()).toContain('ricevuta n. 2026-27/021')
    // All paid: no confirmation, which would be refused.
    expect(pagina.findAll('button').map((b) => b.text())).not.toContain('Conferma')
    expect(pagina.text()).toContain('Correggi il modo in bonifico')
    expect(pagina.findAll('button').map((b) => b.text())).toContain('Collega')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(corpi).toEqual([
      {
        url: '/api/v1/segnalazioni/7/collega',
        corpo: { correggi_modo: true, accreditato: null },
      },
    ])
    expect(pagina.text()).toContain('collegata alla ricevuta n. 2026-27/021')
  })
})
