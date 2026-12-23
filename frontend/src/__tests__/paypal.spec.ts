import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { OrdinePaypal, Quota } from '@/api/qdc'
import CollegaPaypal from '@/components/CollegaPaypal.vue'
import PagaConPaypal from '@/components/PagaConPaypal.vue'
import { maggiorazionePaypal, quotaPaypal } from '@/quote/paypal'
import PaypalView from '@/views/PaypalView.vue'

import { risposta } from './aiuti'

const RIFERIMENTO = '7b0d3f0e-5b1c-4c53-9f0a-1f0c2b7a9d11'

function ordine(campi: Partial<OrdinePaypal>): OrdinePaypal {
  return {
    riferimento: RIFERIMENTO,
    stato: 'CREATO',
    stato_nome: '',
    importo: '35.00',
    quota_paypal: '1.60',
    totale: '36.60',
    pagina: '',
    problema: '',
    ricevuta: '',
    prova: false,
    ...campi,
  }
}

const quota = (id: number, residuo: string) =>
  ({ id, persona: `Persona ${id}`, descrizione: 'Censimento', residuo }) as Quota

afterEach(() => vi.unstubAllGlobals())

describe('the exact fee', () => {
  // The same amounts as the server's test, which has the last word.
  it.each([
    [35, 1.6],
    [50, 2.13],
    [70, 2.83],
    [0, 0],
  ])('adds to %d what PayPal keeps', (importo, atteso) => {
    expect(quotaPaypal(importo, '3.40', '0.35')).toBe(atteso)
  })

  it('adds nothing without a fee', () => {
    expect(quotaPaypal(100, '0', '0')).toBe(0)
  })
})

describe("the group's rule", () => {
  // As the server's modi_pagamento.maggiorazione_paypal (DEC-539).
  it('adds what the group chose', () => {
    expect(maggiorazionePaypal(35, { tipo: 'NESSUNA' })).toBe(0)
    expect(maggiorazionePaypal(35, { tipo: 'FISSA', valore: '1.50' })).toBe(1.5)
    expect(maggiorazionePaypal(35, { tipo: 'PERCENTUALE', valore: '3.50' })).toBe(1.23)
    const fasce = [
      { fino_a: '20.00', quota: '0.50' },
      { fino_a: null, quota: '1.00' },
    ]
    expect(maggiorazionePaypal(20, { tipo: 'FASCE', fasce })).toBe(0.5)
    expect(maggiorazionePaypal(20.01, { tipo: 'FASCE', fasce })).toBe(1)
    expect(maggiorazionePaypal(0, { tipo: 'FISSA', valore: '1.50' })).toBe(0)
  })

  it('shows the rule while choosing', () => {
    const modulo = mount(PagaConPaypal, {
      props: {
        quote: [quota(1, '35.00')],
        percentuale: '3.40',
        fissa: '0.35',
        regola: { tipo: 'NESSUNA' },
      },
    })
    expect(modulo.get('button').text()).toContain('35,00')
  })
})

describe('paying', () => {
  it('sends the chosen fees and goes to PayPal', async () => {
    const assign = vi.fn()
    vi.stubGlobal('location', { assign, origin: 'https://qdc.example.invalid' })
    const corpi: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_: string, opzioni?: RequestInit) => {
        corpi.push(JSON.parse(opzioni!.body as string))
        return risposta(201, ordine({ pagina: 'https://paypal.invalid/1' }))
      }),
    )
    const modulo = mount(PagaConPaypal, {
      props: { quote: [quota(1, '35.00'), quota(2, '15.00')], percentuale: '3.40', fissa: '0.35' },
    })
    expect(modulo.get('button').text()).toContain('52,13')
    await modulo.get('#paypal-2').setValue(false)
    expect(modulo.get('button').text()).toContain('36,60')
    await modulo.get('form').trigger('submit')
    await flushPromises()
    expect(corpi).toEqual([{ quote: [1] }])
    expect(assign).toHaveBeenCalledWith('https://paypal.invalid/1')
  })
})

describe('back from PayPal', () => {
  async function torna(letto: OrdinePaypal, domanda = '') {
    const chiamate: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => {
        chiamate.push(url)
        return risposta(200, letto)
      }),
    )
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/mie-quote', name: 'mie-quote', component: { template: '<i />' } },
        { path: '/p/:riferimento', component: PaypalView, props: true },
      ],
    })
    await router.push(`/p/${RIFERIMENTO}${domanda}`)
    const pagina = mount(PaypalView, {
      props: { riferimento: RIFERIMENTO },
      global: { plugins: [router] },
    })
    await flushPromises()
    return { pagina, chiamate }
  }

  it('takes the payment and shows the receipt', async () => {
    const { pagina, chiamate } = await torna(ordine({ stato: 'COMPLETATO', ricevuta: '12/2026' }))
    expect(chiamate).toEqual([`/api/v1/pagamenti-paypal/${RIFERIMENTO}/cattura`])
    expect(pagina.text()).toContain('Pagamento riuscito')
    expect(pagina.text()).toContain('12/2026')
  })

  it('cancels when the family gave up', async () => {
    const { pagina, chiamate } = await torna(ordine({ stato: 'ANNULLATO' }), '?annullato=1')
    expect(chiamate).toEqual([`/api/v1/pagamenti-paypal/${RIFERIMENTO}/annulla`])
    expect(pagina.text()).toContain('Non hai pagato niente')
  })

  it('offers another try after a refused card', async () => {
    const { pagina } = await torna(
      ordine({ problema: 'Carta non accettata.', pagina: 'https://paypal.invalid/1' }),
    )
    expect(pagina.text()).toContain('Carta non accettata.')
    expect(pagina.get('a[href="https://paypal.invalid/1"]').text()).toBe('Torna su PayPal')
  })

  it.each(['SOSPESO', 'IN_CORSO', 'DA_SISTEMARE'] as const)(
    'says not to pay again while %s',
    async (stato) => {
      const { pagina } = await torna(ordine({ stato }))
      expect(pagina.text()).toMatch(/non pagar(e|le) di nuovo/)
      pagina.unmount()
    },
  )
})

describe('the group account', () => {
  it('links with the credentials and forgets the secret', async () => {
    const corpi: Record<string, unknown>[] = []
    const slegato = { collegato: false, ambiente: '', client_id: '', prova_consentita: false }
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'PUT') {
          corpi.push(JSON.parse(opzioni.body as string))
          return risposta(200, { ...slegato, collegato: true, ambiente: 'REALE', client_id: 'C' })
        }
        return risposta(200, url.endsWith('/quote/paypal') ? slegato : [])
      }),
    )
    const pannello = mount(CollegaPaypal, { props: { gestisceQuote: true } })
    await flushPromises()
    await pannello.get('button').trigger('click')
    // The sandbox is offered only on a test server.
    expect(pannello.find('#paypal-ambiente').exists()).toBe(false)
    await pannello.get('#paypal-client').setValue('C')
    await pannello.get('#paypal-segreto').setValue('S')
    await pannello.get('form').trigger('submit')
    await flushPromises()
    expect(corpi).toEqual([{ ambiente: 'REALE', client_id: 'C', segreto: 'S' }])
    expect(pannello.text()).toContain('Collegato')
    expect(pannello.emitted('cambiato')).toHaveLength(1)
    await pannello.get('button').trigger('click')
    expect((pannello.get('#paypal-segreto').element as HTMLInputElement).value).toBe('')
  })
})

describe('totale della ricevuta', () => {
  it('somma le quote e i costi di PayPal, al centesimo', async () => {
    const { totaleRicevuta } = await import('@/api/qdc')
    expect(totaleRicevuta({ importo: '7.50', costi_paypal: '0.63' })).toBe('8.13')
    expect(totaleRicevuta({ importo: '0.10', costi_paypal: '0.20' })).toBe('0.30')
    expect(totaleRicevuta({ importo: '40.00' })).toBe('40.00')
  })
})
