import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { euro, type Quota, type QuotePersona as DatiQuote } from '@/api/qdc'
import QuotePersona from '@/components/QuotePersona.vue'
import MieQuoteView from '@/views/MieQuoteView.vue'

import { risposta } from './aiuti'

function quota(campi: Partial<Quota>): Quota {
  return {
    id: 1,
    persona_id: 1,
    persona: 'Giulia Rossi',
    descrizione: 'Quota di gruppo 2025/26',
    categoria: 'GRUPPO',
    periodo: '2025-10-01',
    scadenza: '2025-11-30',
    importo: '40.00',
    sconto: '5.00',
    agevolazione: null,
    dovuto: '35.00',
    pagato: '0.00',
    residuo: '35.00',
    annullata: false,
    motivo_annullamento: '',
    arretrata: false,
    ...campi,
  }
}

const datiPersona: DatiQuote = {
  quote: [quota({})],
  famiglia: [quota({ id: 2, persona_id: 2, persona: 'Luca Rossi', residuo: '35.00' })],
  puo_registrare: true,
  puo_gestire: false,
  puo_agevolare: false,
  pagatori: ['Mario Rossi', 'Anna Bianchi'],
}

afterEach(() => vi.unstubAllGlobals())

describe('euro', () => {
  it('formats amounts the Italian way', () => {
    expect(euro('12345.5').replace(/\s/g, ' ')).toBe('12.345,50 €')
  })
})

describe('QuotePersona', () => {
  it('stays hidden from who may not see the fees', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => risposta(404, { detail: 'Persona non trovata.' })),
    )
    const pannello = mount(QuotePersona, { props: { id: 1 } })
    await flushPromises()
    expect(pannello.html()).not.toContain('Quote')
  })

  it('records one payment over fees of two siblings, one in part', async () => {
    const corpi: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'POST') {
          corpi.push(JSON.parse(opzioni.body as string))
          return risposta(201, {})
        }
        if (url.includes('/pagamenti')) return risposta(200, [])
        return risposta(200, datiPersona)
      }),
    )
    const pannello = mount(QuotePersona, { props: { id: 1 } })
    await flushPromises()
    expect(pannello.text()).toContain('Sconto famiglia 5,00 €')

    await pannello.get('button.theme-primary').trigger('click')
    await pannello.get('#paga-1').setValue(true)
    await pannello.get('#paga-2').setValue(true)
    const importi = pannello.findAll('input[type="number"]')
    await importi[1]!.setValue('10')
    // The parents proposed in «Chi ha pagato» (DEC-459).
    expect(pannello.findAll('#paga-chi-proposte option').map((o) => o.attributes('value'))).toEqual(
      ['Mario Rossi', 'Anna Bianchi'],
    )
    await pannello.get('#paga-chi').setValue('Mario Rossi')
    await pannello.get('form').trigger('submit')
    await flushPromises()

    expect(corpi).toHaveLength(1)
    expect(corpi[0]).toMatchObject({
      metodo: 'CONTANTI',
      versato_da: 'Mario Rossi',
      righe: [
        { quota_id: 1, importo: '35.00' },
        { quota_id: 2, importo: '10.00' },
      ],
    })
    expect(pannello.text()).toContain('la ricevuta è partita per email')
  })

  // DEC-459: with PayPal, the extra and what PayPal credited, from the estimate if chosen.
  it('records a PayPal payment with the estimate', async () => {
    const corpi: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'POST') {
          corpi.push(JSON.parse(opzioni.body as string))
          return risposta(201, {})
        }
        if (url.includes('/stima-paypal')) {
          return risposta(200, {
            quota_paypal: '2.00',
            totale: '37.00',
            commissione: '1.61',
            accreditato: '35.39',
          })
        }
        if (url.includes('/pagamenti')) return risposta(200, [])
        return risposta(200, datiPersona)
      }),
    )
    const pannello = mount(QuotePersona, { props: { id: 1 } })
    await flushPromises()
    await pannello.get('button.theme-primary').trigger('click')
    await pannello.get('#paga-1').setValue(true)
    await pannello.get('#paga-metodo').setValue('PAYPAL')
    await flushPromises()
    expect(pannello.get('[data-stima-paypal]').text()).toContain('PayPal trattiene')
    expect((pannello.get('#paga-quota-paypal').element as HTMLInputElement).value).toBe('2.00')
    await pannello.get('#paga-usa-stima').setValue(true)
    await pannello.get('#paga-chi').setValue('Mario Rossi')
    await pannello.get('form').trigger('submit')
    await flushPromises()
    expect(corpi[0]).toMatchObject({
      metodo: 'PAYPAL',
      quota_paypal: '2.00',
      accreditato: '35.39',
      righe: [{ quota_id: 1, importo: '35.00' }],
    })
  })
})

// DEC-553: who paid an event and no longer takes part.
// DEC-586: an R/S treasurer never gets the amounts, nor the receipts of people they cannot see.
describe('fees for an R/S treasurer', () => {
  it('shows only what is paid and what is left, and no receipt with other fees', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) =>
        url.includes('/pagamenti')
          ? risposta(200, [
              {
                id: 7,
                numero: '2025-26/001',
                data: '2026-01-15',
                importo: '20.00',
                metodo: 'BONIFICO',
                metodo_nome: 'Bonifico',
                versato_da: 'Mario Rossi',
                note: '',
                righe: [],
                registrato_da: null,
                ricevuta_inviata_il: null,
                annullato: false,
                motivo_annullamento: '',
                puo_annullare: false,
                altre_quote: true,
              },
            ])
          : risposta(200, {
              ...datiPersona,
              quote: [
                quota({
                  importo: null,
                  sconto: null,
                  dovuto: null,
                  pagato: '20.00',
                  residuo: '15.00',
                }),
              ],
            }),
      ),
    )
    const pannello = mount(QuotePersona, { props: { id: 1 } })
    await flushPromises()
    const intestazioni = pannello.findAll('th').map((t) => t.text())
    expect(intestazioni).toEqual(['Quota', 'Scadenza', 'Pagato', 'Resta'])
    expect(pannello.get('tbody').text()).toContain('20,00 €')
    expect(pannello.get('tbody').text()).toContain('15,00 €')
    expect(pannello.text()).not.toContain('Sconto famiglia')
    expect(pannello.text()).toContain('anche quote di altre persone')
    expect(pannello.find('a[href="/api/v1/pagamenti/7/ricevuta.pdf"]').exists()).toBe(false)
    expect(pannello.text()).not.toContain('Invia di nuovo')
  })
})

describe('credits', () => {
  const credito = {
    id: 5,
    persona_id: 1,
    persona: 'Giulia Rossi',
    importo: '50.00',
    residuo: '30.00',
    data: '2026-01-10',
    motivo: 'Avviso per tempo',
    quota: 'Quota Campo invernale',
    ricevuta: '2026/7',
    cassa: 'Conto',
    da_rimborsare: true,
    puo_rimborsare: true,
  }
  const rinuncia = {
    evento_id: 9,
    evento: 'Campo invernale',
    pagato: '100.00',
    su_paypal: '0.00',
    partecipa: true,
    buonacaccia: false,
    anticipata: false,
    puo_rimborsare: true,
  }

  async function apri(dati: Partial<DatiQuote>) {
    const corpi: { url: string; corpo: unknown }[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'POST') {
          corpi.push({ url, corpo: JSON.parse(opzioni.body as string) })
          return risposta(201, { ok: true })
        }
        if (url.includes('/pagamenti') || url.includes('/casse')) return risposta(200, [])
        return risposta(200, { ...datiPersona, ...dati })
      }),
    )
    const pannello = mount(QuotePersona, {
      props: { id: 1 },
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()
    return { pannello, corpi }
  }
  const bottone = (p: Awaited<ReturnType<typeof apri>>['pannello'], testo: string) =>
    p.findAll('button').find((b) => b.text() === testo)!

  it('refunds a part, leaves a part as a credit and says what the group keeps', async () => {
    const { pannello, corpi } = await apri({ rinunce: [rinuncia] })
    await bottone(pannello, 'Rimborsa o lascia a credito').trigger('click')
    expect((pannello.get('#rin-credito-9').element as HTMLInputElement).value).toBe('100.00')
    await pannello.get('#rin-rimborso-9').setValue('30.10')
    // More than what was paid.
    expect(bottone(pannello, 'Conferma').attributes('disabled')).toBeDefined()
    await pannello.get('#rin-credito-9').setValue('50')
    expect(pannello.get('[data-trattenuto]').text()).toContain('19,90')
    await pannello.get('#rin-motivo-9').setValue('Avviso per tempo')
    await bottone(pannello, 'Conferma').trigger('submit')
    await flushPromises()
    expect(corpi[0]!.url).toContain('/quote/rinunce')
    expect(corpi[0]!.corpo).toMatchObject({
      persona_id: 1,
      evento_id: 9,
      rimborso: '30.10',
      credito: '50.00',
      cassa_id: null,
      su_paypal: false,
    })
  })

  it('lets the unit staff leave a credit only, and warns about BuonaCaccia', async () => {
    const { pannello } = await apri({
      rinunce: [{ ...rinuncia, puo_rimborsare: false, buonacaccia: true, anticipata: true }],
    })
    await bottone(pannello, 'Lascia a credito').trigger('click')
    expect(pannello.find('#rin-rimborso-9').exists()).toBe(false)
    expect(pannello.text()).toContain('il gruppo ha già pagato la quota')
    expect(pannello.text()).toContain('non scrivere notizie sulla salute')
  })

  it('gives back what is left of a credit', async () => {
    const { pannello, corpi } = await apri({ crediti: [credito] })
    expect(pannello.text()).toContain('da rimborsare')
    await bottone(pannello, 'Rimborsa').trigger('click')
    await pannello.get('#cred-importo-5').setValue('20')
    await pannello.get('#cred-importo-5').trigger('submit')
    await flushPromises()
    expect(corpi[0]).toMatchObject({
      url: expect.stringContaining('/crediti/5/rimborsi'),
      corpo: { importo: '20.00', motivo: 'Ha lasciato il gruppo', cassa_id: null },
    })
  })

  it('shows the family its credit', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        risposta(200, {
          quote: [],
          pagamenti: [],
          crediti: [{ ...credito, cassa: '', puo_rimborsare: false, da_rimborsare: false }],
        }),
      ),
    )
    const pagina = mount(MieQuoteView)
    await flushPromises()
    expect(pagina.get('[data-crediti]').text()).toContain('30,00')
    expect(pagina.text()).toContain('lo usa da sola')
  })
})

describe('MieQuoteView', () => {
  it('shows what is left to pay, the payment link and the receipts', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        risposta(200, {
          quote: [quota({ agevolazione: { importo: '10.00', decisa_il: '2025-12-01', nota: '' } })],
          pagamenti: [
            {
              id: 7,
              numero: '2025-26/001',
              data: '2026-01-15',
              importo: '20.00',
              metodo: 'BONIFICO',
              metodo_nome: 'Bonifico',
              versato_da: 'Mario Rossi',
              note: '',
              righe: [],
              registrato_da: null,
              ricevuta_inviata_il: null,
              annullato: false,
              motivo_annullamento: '',
              arretrata: false,
            },
          ],
          modi_pagamento: {
            contanti: true,
            carte: true,
            bonifico: { iban: 'IT60X0542811101000000123456', intestatario: 'AGESCI Prova 1' },
            paypal: {
              link: 'https://paypal.me/gruppo/37.00',
              regola: 'Per i costi di PayPal si aggiungono 2,00 €.',
              maggiorazione: '2.00',
              totale: '37.00',
              per_quota: [],
            },
          },
        }),
      ),
    )
    const pagina = mount(MieQuoteView)
    await flushPromises()
    expect(pagina.text()).toContain('Da pagare: 35,00 €')
    expect(pagina.text()).toContain('coperto dal gruppo 10,00 €')
    expect(pagina.get('a[href="https://paypal.me/gruppo/37.00"]').text()).toBe(
      'Paga tutto con PayPal (37,00 €)',
    )
    expect(pagina.text()).toContain('in tutto 37,00 €')
    expect(pagina.text()).toContain('IT60 X054 2811 1010 0000 0123 456')
    expect(pagina.text()).toContain('In contanti o con carta, ai capi.')
    expect(pagina.find('a[href="/api/v1/pagamenti/7/ricevuta.pdf"]').exists()).toBe(true)
  })
})
