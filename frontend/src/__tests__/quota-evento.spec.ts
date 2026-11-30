import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import QuotaEvento from '@/components/QuotaEvento.vue'

import { risposta } from './aiuti'

afterEach(() => vi.unstubAllGlobals())

const quota = {
  nome: 'Campo estivo',
  totale: '180.00',
  sconto_famiglia: '0.00',
  rate: [
    { descrizione: 'Primo acconto', importo: '100.00', scadenza: '2026-05-01' },
    { descrizione: 'Saldo', importo: '80.00', scadenza: '2026-07-15' },
  ],
}

describe('QuotaEvento', () => {
  it('shows the instalments to the family', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => risposta(200, [])),
    )
    const pannello = mount(QuotaEvento, {
      props: { evento: 5, quota, puoGestire: false, inFamiglia: true },
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()
    expect(pannello.text()).toContain('Campo estivo: 180,00 €')
    expect(pannello.text()).toContain('Primo acconto: 100,00 € entro il 01/05/2026')
    expect(pannello.text()).not.toContain('Cambia la quota')
  })

  it('lets the capi set the instalments', async () => {
    const corpi: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'PUT') corpi.push(JSON.parse(opzioni.body as string))
        return risposta(200, [])
      }),
    )
    const pannello = mount(QuotaEvento, {
      props: { evento: 5, quota: null, puoGestire: true, inFamiglia: false },
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()
    await pannello
      .findAll('button')
      .find((b) => b.text() === 'Fissa una quota')!
      .trigger('click')
    await pannello.get('#quota-nome').setValue('Uscita')
    await pannello.get('#rata-importo-0').setValue('25')
    await pannello.get('#rata-scadenza-0').setValue('2026-04-01')
    await pannello.get('form').trigger('submit')
    await flushPromises()
    expect(corpi).toEqual([
      {
        nome: 'Uscita',
        sconto_famiglia: '0.00',
        importo_capi: null,
        rate: [{ descrizione: '', importo: '25.00', scadenza: '2026-04-01' }],
        provvisoria: false,
      },
    ])
  })

  // DEC-428
  it('says what the capi pay, and sends their amount', async () => {
    const corpi: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'PUT') corpi.push(JSON.parse(opzioni.body as string))
        return risposta(200, [])
      }),
    )
    const pannello = mount(QuotaEvento, {
      props: { evento: 5, quota, puoGestire: true, inFamiglia: false },
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()
    expect(pannello.get('[data-quota-capi]').text()).toBe('I capi non pagano.')
    await pannello.setProps({ quota: { ...quota, importo_capi: '30.00' } })
    expect(pannello.get('[data-quota-capi]').text()).toBe('I capi pagano 30,00 €, con il saldo.')
    await pannello
      .findAll('button')
      .find((b) => b.text() === 'Cambia la quota')!
      .trigger('click')
    await pannello.get('#quota-capi').setValue('')
    await pannello.get('form').trigger('submit')
    await flushPromises()
    expect(corpi).toMatchObject([{ importo_capi: null }])
  })

  // DEC-444
  it('shows a provisional fee as to be confirmed, without sending to Le mie quote', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => risposta(200, [])),
    )
    const pannello = mount(QuotaEvento, {
      props: {
        evento: 5,
        quota: { ...quota, provvisoria: true },
        puoGestire: false,
        inFamiglia: true,
      },
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()
    expect(pannello.get('[data-provvisoria]').text()).toContain('da confermare')
    expect(pannello.text()).not.toContain('Le trovi')
  })

  it('sends the provisional choice and takes the fee away after a confirmation', async () => {
    const chiamate: { metodo: string; corpo: unknown }[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: string, opzioni?: RequestInit) => {
        const metodo = opzioni?.method ?? 'GET'
        if (metodo !== 'GET') {
          chiamate.push({
            metodo,
            corpo: opzioni?.body ? JSON.parse(opzioni.body as string) : null,
          })
        }
        return risposta(200, [])
      }),
    )
    const pannello = mount(QuotaEvento, {
      props: { evento: 5, quota, puoGestire: true, inFamiglia: false },
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()
    await pannello
      .findAll('button')
      .find((b) => b.text() === 'Cambia la quota')!
      .trigger('click')
    await pannello.get('#quota-provvisoria').setValue(true)
    await pannello.get('form').trigger('submit')
    await flushPromises()
    expect(chiamate[0]).toMatchObject({ metodo: 'PUT', corpo: { provvisoria: true } })
    await pannello
      .findAll('button')
      .find((b) => b.text() === 'Togli la quota…')!
      .trigger('click')
    await pannello
      .findAll('button')
      .find((b) => b.text() === 'Togli la quota')!
      .trigger('click')
    await flushPromises()
    expect(chiamate[1]).toMatchObject({ metodo: 'DELETE' })
    expect(pannello.emitted('cambiata')).toHaveLength(2)
  })
})
