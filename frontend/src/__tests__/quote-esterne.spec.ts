import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import RendicontoEvento from '@/components/RendicontoEvento.vue'

import { risposta } from './aiuti'

// DEC-461
afterEach(() => vi.unstubAllGlobals())

const conti = {
  budget: null,
  entrate: '25.00',
  uscite: '0.00',
  saldo: '25.00',
  quote_dovute: '25.00',
  quote_incassate: '25.00',
  agevolazioni: '0.00',
  puo_gestire: true,
  esterni: 1,
  puo_quote_esterne: true,
}

const pagamento = {
  id: 9,
  numero: '2026-27/015',
  data: '2026-11-30',
  importo: '25.00',
  metodo: 'CONTANTI',
  metodo_nome: 'Contanti',
  versato_da: 'Paolo Esterno',
  note: '',
  righe: [],
  registrato_da: 'Gino Tesoriere',
  ricevuta_inviata_il: null,
  annullato: false,
  motivo_annullamento: '',
  puo_annullare: true,
}

describe('quote di chi non è in anagrafica', () => {
  it('le elenca con la ricevuta e ne aggiunge una, poi ricarica i conti', async () => {
    const chiamate: { url: string; metodo: string; corpo?: string }[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        const metodo = opzioni?.method ?? 'GET'
        chiamate.push({ url, metodo, corpo: opzioni?.body as string })
        if (url.includes('/quote-esterne'))
          return risposta(
            metodo === 'POST' ? 201 : 200,
            metodo === 'POST' ? pagamento : { quote: [pagamento], puo_gestire: true },
          )
        return risposta(200, conti)
      }),
    )
    const pannello = mount(RendicontoEvento, { props: { evento: 5, campo: false } })
    await flushPromises()
    expect(pannello.text()).toContain('1 persona non in anagrafica')
    expect(pannello.text()).toContain('Paolo Esterno')
    expect(pannello.find('a[href="/api/v1/pagamenti/9/ricevuta.pdf"]').exists()).toBe(true)
    await pannello
      .findAll('button')
      .find((b) => b.text() === 'Aggiungi una quota')!
      .trigger('click')
    await pannello.get('#esterna-nome').setValue('Anna Ospite')
    await pannello.get('#esterna-importo').setValue('30')
    await pannello.get('#esterna-metodo').setValue('BONIFICO')
    await pannello
      .findAll('form')
      .find((f) => f.text().includes('Registra e fai la ricevuta'))!
      .trigger('submit')
    await flushPromises()
    const inviata = chiamate.find((c) => c.metodo === 'POST')!
    expect(inviata.url).toBe('/api/v1/eventi/5/quote-esterne')
    expect(JSON.parse(inviata.corpo!)).toMatchObject({
      nome: 'Anna Ospite',
      importo: '30.00',
      metodo: 'BONIFICO',
    })
    // The accounts come again: the fee counts there.
    expect(chiamate.filter((c) => c.url.endsWith('/rendiconto')).length).toBe(2)
  })

  it('non si vede a chi non le gestisce', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => risposta(200, { ...conti, puo_quote_esterne: false })),
    )
    const pannello = mount(RendicontoEvento, { props: { evento: 5, campo: false } })
    await flushPromises()
    expect(pannello.text()).not.toContain('Quote di chi non è in anagrafica')
  })
})
