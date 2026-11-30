import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { SituazioneQuoteEvento } from '@/api/qdc'
import PagaQuoteEvento from '@/components/PagaQuoteEvento.vue'

import { risposta } from './aiuti'

afterEach(() => vi.unstubAllGlobals())

const quota = (quota_id: number, descrizione: string, residuo: string) => ({
  quota_id,
  descrizione,
  scadenza: '2026-05-01',
  importo: residuo,
  dovuto: residuo,
  pagato: '0.00',
  residuo,
  annullata: false,
})

const SITUAZIONE: SituazioneQuoteEvento[] = [
  {
    persona_id: 1,
    persona: 'Rossi Giulia',
    quote: [quota(11, 'Campo, Acconto', '50.00'), quota(12, 'Campo, Saldo', '80.00')],
    famiglia: 1,
    versato_da: 'Mario Rossi',
    puo_pagare: true,
  },
  {
    persona_id: 2,
    persona: 'Bianchi Luca',
    quote: [quota(21, 'Campo, Acconto', '50.00')],
    famiglia: 2,
    versato_da: 'Anna Bianchi',
    puo_pagare: false,
  },
]

// DEC-442
describe('PagaQuoteEvento', () => {
  it('marks every fee still to pay, with its own data, in one request', async () => {
    const corpi: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'POST') {
          corpi.push({ url, corpo: JSON.parse(opzioni.body as string) })
          return risposta(201, { ricevute: ['2025-26/001'] })
        }
        return risposta(200, [])
      }),
    )
    const pannello = mount(PagaQuoteEvento, { props: { evento: 5, situazione: SITUAZIONE } })
    await pannello.get('button').trigger('click')
    await flushPromises()
    // Who may not record it is listed without a tick.
    expect(pannello.findAll('input.check')).toHaveLength(2)
    expect(pannello.text()).toContain('lo segna lo staff della sua unità')
    await pannello
      .findAll('button')
      .find((b) => b.text() === 'Seleziona tutte da pagare')!
      .trigger('click')
    await pannello.get('#paga-importo-12').setValue('30')
    await pannello.get('#paga-metodo-12').setValue('BONIFICO')
    await pannello.get('form').trigger('submit')
    await flushPromises()
    expect(corpi).toHaveLength(1)
    const { url, corpo } = corpi[0] as { url: string; corpo: { righe: unknown[] } }
    expect(url).toBe('/api/v1/eventi/5/pagamenti')
    expect(corpo.righe).toEqual([
      expect.objectContaining({
        quota_id: 11,
        importo: '50.00',
        metodo: 'CONTANTI',
        versato_da: 'Mario Rossi',
        cassa_id: null,
      }),
      expect.objectContaining({ quota_id: 12, importo: '30.00', metodo: 'BONIFICO' }),
    ])
    expect(pannello.emitted('pagate')).toHaveLength(1)
    expect(pannello.text()).toContain('le ricevute sono partite per email')
  })

  it('starts a new tick from the data of the last one', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => risposta(200, [])),
    )
    const pannello = mount(PagaQuoteEvento, { props: { evento: 5, situazione: SITUAZIONE } })
    await pannello.get('button').trigger('click')
    await flushPromises()
    await pannello.get('#paga-evento-11').setValue(true)
    await pannello.get('#paga-data-11').setValue('2026-03-02')
    await pannello.get('#paga-metodo-11').setValue('PAYPAL')
    await pannello.get('#paga-evento-12').setValue(true)
    expect((pannello.get('#paga-data-12').element as HTMLInputElement).value).toBe('2026-03-02')
    expect((pannello.get('#paga-metodo-12').element as HTMLSelectElement).value).toBe('PAYPAL')
  })
})
