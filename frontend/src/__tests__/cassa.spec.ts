import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { Cassa, Movimento } from '@/api/qdc'
import CassaView from '@/views/CassaView.vue'

import { risposta } from './aiuti'

const contanti: Cassa = {
  id: 3,
  nome: 'Contanti reparto',
  tipo: 'CONTANTI',
  unita_id: 1,
  saldo_iniziale: '50.00',
  data_saldo_iniziale: '2025-10-01',
  attiva: true,
  saldo: '30.00',
  puo_registrare: true,
  senza_giustificativo: 1,
}

const uscita: Movimento = {
  id: 9,
  cassa_id: 3,
  cassa: 'Contanti reparto',
  tipo: 'USCITA',
  tipo_nome: 'Uscita',
  data: '2026-01-15',
  importo: '20.00',
  effetto: '-20.00',
  descrizione: 'Cancelleria',
  voce_riga: 'A.1',
  voce_nome: 'Uscite per acquisto materiale vario',
  unita_id: 1,
  cassa_destinazione: null,
  ha_giustificativo: false,
  senza_giustificativo: true,
  storno_di: null,
  stornato: false,
  motivo_storno: '',
  da_quote: false,
  pagamento_id: null,
  ricevuta: null,
  metodo_nome: null,
  puo_vedere_pagamento: false,
  motivo_spostamento: '',
  spostabile: false,
  evento_id: null,
  evento: null,
  registrato_da: 'Anna Capo',
  creato_il: '2026-01-15T10:00:00Z',
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

describe('CassaView', () => {
  it('shows balances, flags missing receipts and records an outflow', async () => {
    const corpi: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'POST') {
          corpi.push(JSON.parse(opzioni.body as string))
          return risposta(201, uscita)
        }
        if (url.startsWith('/api/v1/casse/')) return risposta(200, [])
        if (url.startsWith('/api/v1/casse')) return risposta(200, [contanti])
        if (url.startsWith('/api/v1/voci-modello-d'))
          return risposta(200, [
            { id: 'U:A.1:0', lato: 'U', riga: 'A.1', titolo_riga: 'Materie', nome: 'Materiale' },
            { id: 'E:A.1:0', lato: 'E', riga: 'A.1', titolo_riga: 'Quote', nome: 'Quota' },
          ])
        if (url.startsWith('/api/v1/movimenti')) return risposta(200, [uscita])
        if (url.startsWith('/api/v1/modello-d')) return risposta(403, {})
        return risposta(200, [])
      }),
    )
    const pagina = mount(CassaView)
    await flushPromises()
    expect(pagina.text()).toContain('Saldo 30,00 €')
    expect(pagina.text()).toContain('1 uscita senza giustificativo')
    expect(pagina.text()).toContain('Senza giustificativo')
    expect(pagina.text()).not.toContain('Rendiconto') // the Co.Ca. only

    const pulsante = pagina.findAll('button').find((b) => b.text() === 'Registra un movimento')!
    await pulsante.trigger('click')
    const voci = pagina
      .get('#mov-voce')
      .findAll('option')
      .map((o) => o.text())
    expect(voci).toEqual(['Scegli…', 'A.1 · Materiale']) // outflow categories only
    await pagina.get('#mov-importo').setValue('12.5')
    await pagina.get('#mov-descrizione').setValue('Nastro')
    await pagina.get('#mov-voce').setValue('U:A.1:0')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(corpi).toEqual([
      expect.objectContaining({
        cassa_id: 3,
        tipo: 'USCITA',
        importo: '12.50',
        voce_id: 'U:A.1:0',
        giustificativo: '',
      }),
    ])
    expect(pagina.text()).toContain('Movimento registrato.')
  })

  it('chiede una nuova verifica finché il saldo non torna con quella fatta', async () => {
    let superata: string | null = null
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'POST') {
          superata = url.endsWith('/verifiche') ? null : '2026-02-01'
          return risposta(201, uscita)
        }
        if (url.startsWith('/api/v1/casse/')) return risposta(200, [])
        if (url.startsWith('/api/v1/casse'))
          return risposta(200, [{ ...contanti, verifica_superata: superata }])
        if (url.startsWith('/api/v1/voci-modello-d'))
          return risposta(200, [
            { id: 'U:A.1:0', lato: 'U', riga: 'A.1', titolo_riga: 'Materie', nome: 'Materiale' },
          ])
        if (url.startsWith('/api/v1/movimenti')) return risposta(200, [uscita])
        if (url.startsWith('/api/v1/modello-d')) return risposta(403, {})
        return risposta(200, [])
      }),
    )
    const pagina = mount(CassaView)
    await flushPromises()
    const pulsante = (testo: string) => pagina.findAll('button').find((b) => b.text() === testo)!
    expect(pagina.text()).not.toContain('Da verificare di nuovo')

    await pulsante('Registra un movimento').trigger('click')
    await pagina.get('#mov-importo').setValue('12.5')
    await pagina.get('#mov-descrizione').setValue('Nastro')
    await pagina.get('#mov-voce').setValue('U:A.1:0')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(pagina.text()).toContain('Movimento registrato.')
    expect(pagina.text()).toContain('Da verificare di nuovo')
    expect(pagina.text()).toContain('contati nella verifica del 01/02/2026')

    await pulsante('Verifica di cassa').trigger('click')
    await pagina.get('#ver-contato').setValue('17.5')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(pagina.text()).not.toContain('Da verificare di nuovo')
  })

  it('moves chosen movements to another box with the way the fees were paid', async () => {
    const banca: Cassa = {
      ...contanti,
      id: 4,
      nome: 'Conto bancario',
      tipo: 'BANCA',
      unita_id: null,
    }
    const incasso: Movimento = {
      ...uscita,
      id: 11,
      tipo: 'ENTRATA',
      tipo_nome: 'Entrata',
      effetto: '40.00',
      importo: '40.00',
      descrizione: 'Quote, ricevuta n. 2025-26/001',
      da_quote: true,
      senza_giustificativo: false,
      pagamento_id: 5,
      ricevuta: '2025-26/001',
      metodo_nome: 'Contanti',
      puo_vedere_pagamento: true,
      spostabile: true,
    }
    const corpi: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (url === '/api/v1/movimenti/sposta') {
          corpi.push(JSON.parse(opzioni!.body as string))
          return risposta(200, { spostati: 1, movimenti: [] })
        }
        if (url === '/api/v1/pagamenti/5')
          return risposta(200, {
            id: 5,
            versato_da: 'Mario Genitore',
            righe: [
              { quota_id: 1, persona: 'Lia Rossi', descrizione: 'Censimento', importo: '40.00' },
            ],
          })
        if (url.startsWith('/api/v1/casse/')) return risposta(200, [])
        if (url.startsWith('/api/v1/casse')) return risposta(200, [contanti, banca])
        if (url.startsWith('/api/v1/movimenti')) return risposta(200, [incasso, uscita])
        if (url.startsWith('/api/v1/modello-d')) return risposta(403, {})
        return risposta(200, [])
      }),
    )
    const pagina = mount(CassaView)
    await flushPromises()
    expect(pagina.text()).toContain('Ricevuta n. 2025-26/001 · Contanti')
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Dettaglio')!
      .trigger('click')
    await flushPromises()
    expect(pagina.text()).toContain('Ha pagato Mario Genitore')
    expect(pagina.text()).toContain('Lia Rossi: Censimento')

    expect(pagina.find('#scegli-9').exists()).toBe(false) // not movable
    await pagina.get('#scegli-11').setValue(true)
    await pagina
      .findAll('button')
      .find((b) => b.text().startsWith('Sposta in'))!
      .trigger('click')
    await pagina.get('#sposta-cassa').setValue(4)
    await pagina.get('#sposta-unita').setValue('gruppo')
    await pagina.get('#sposta-metodo').setValue('CARTA')
    await pagina.get('#sposta-motivo').setValue('Pagato con il POS')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(corpi).toEqual([
      {
        movimenti: [11],
        cassa_id: 4,
        motivo: 'Pagato con il POS',
        unita_proposta: false,
        unita_id: null,
        metodo: 'CARTA',
      },
    ])
    expect(pagina.text()).toContain('Movimento spostato.')
  })

  it('shows each unit money and warns after an outflow below zero', async () => {
    let sottoZero = false
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'POST') {
          sottoZero = true
          return risposta(201, uscita)
        }
        if (url === '/api/v1/soldi-per-unita')
          return risposta(200, {
            dal: '2026-10-01',
            righe: [
              {
                unita_ids: [1],
                conto: '10.00',
                paypal: '0.00',
                cassa: sottoZero ? '-25.00' : '30.00',
                totale: sottoZero ? '-15.00' : '40.00',
                sotto_zero: sottoZero,
              },
              {
                unita_ids: [],
                conto: '900.00',
                paypal: '0.00',
                cassa: '0.00',
                totale: '900.00',
                sotto_zero: false,
              },
            ],
            assegnazioni: [],
            puo_assegnare: false,
          })
        if (url.startsWith('/api/v1/unita'))
          return risposta(200, [{ id: 1, nome: 'Antares', tipo: 'REPARTO', codice: 'N1' }])
        if (url.startsWith('/api/v1/casse/')) return risposta(200, [])
        if (url.startsWith('/api/v1/casse')) return risposta(200, [contanti])
        if (url.startsWith('/api/v1/voci-modello-d'))
          return risposta(200, [
            { id: 'U:A.1:0', lato: 'U', riga: 'A.1', titolo_riga: 'Materie', nome: 'Materiale' },
          ])
        if (url.startsWith('/api/v1/movimenti')) return risposta(200, [uscita])
        if (url.startsWith('/api/v1/modello-d')) return risposta(403, {})
        return risposta(200, [])
      }),
    )
    const pagina = mount(CassaView)
    await flushPromises()
    expect(pagina.text()).toContain('Soldi di')
    expect(pagina.text()).toContain('40,00 €')

    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Registra un movimento')!
      .trigger('click')
    await pagina.get('#mov-importo').setValue('55')
    await pagina.get('#mov-descrizione').setValue('Tende')
    await pagina.get('#mov-voce').setValue('U:A.1:0')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(pagina.text()).toContain('spende più di quanto ha')
    expect(pagina.text()).toContain('Sotto zero')

    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Per unità')!
      .trigger('click')
    const righe = pagina.findAll('tbody tr').map((r) => r.text())
    expect(righe).toHaveLength(2)
    expect(righe[1]).toContain('Gruppo')
    expect(righe[1]).toContain('900,00 €')
  })

  // DEC-586: an R/S treasurer has no balance of the group's account, nor the refund's details.
  it('shows no balance nor details when the server hides them', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => {
        if (url.endsWith('/casse'))
          return risposta(200, [
            { ...contanti, tipo: 'BANCA', unita_id: null, saldo: null, saldo_iniziale: null },
          ])
        if (url.includes('/movimenti'))
          return risposta(200, [
            {
              ...uscita,
              descrizione: 'Storno: Rimborso di una spesa',
              senza_giustificativo: false,
              storno_di: 8,
              registrato_da: null,
            },
          ])
        if (url.includes('/verifiche')) return risposta(403, { detail: 'No' })
        return risposta(200, [])
      }),
    )
    const pagina = mount(CassaView)
    await flushPromises()
    expect(pagina.text()).toContain('Storno: Rimborso di una spesa')
    expect(pagina.text()).not.toContain('Saldo')
    expect(pagina.text()).not.toContain('Storno: Rimborso di una spesa:')
    expect(pagina.text()).not.toContain('NaN')
    pagina.unmount()
  })

  it('gives a part of the account to a unit', async () => {
    const banca: Cassa = {
      ...contanti,
      id: 4,
      nome: 'Conto bancario',
      tipo: 'BANCA',
      unita_id: null,
    }
    const corpi: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (url === '/api/v1/assegnazioni-conto') {
          corpi.push(JSON.parse(opzioni!.body as string))
          return risposta(201, {
            assegnazione: {},
            avviso: 'Con questa assegnazione il gruppo va sotto zero',
          })
        }
        if (url === '/api/v1/soldi-per-unita')
          return risposta(200, {
            dal: '2026-10-01',
            righe: [
              {
                unita_ids: [1],
                conto: '0.00',
                paypal: '0.00',
                cassa: '30.00',
                totale: '30.00',
                sotto_zero: false,
              },
              {
                unita_ids: [],
                conto: '900.00',
                paypal: '0.00',
                cassa: '0.00',
                totale: '900.00',
                sotto_zero: false,
              },
            ],
            assegnazioni: [
              {
                id: 1,
                conto_id: 4,
                conto: 'Conto bancario',
                data: '2026-11-15',
                importo: '50.00',
                unita_id: 1,
                al_unita: true,
                motivo: 'Fondo campo',
                registrata_da: 'Gino Tesoriere',
              },
            ],
            puo_assegnare: true,
          })
        if (url.startsWith('/api/v1/unita'))
          return risposta(200, [{ id: 1, nome: 'Antares', tipo: 'REPARTO', codice: 'N1' }])
        if (url.startsWith('/api/v1/casse/')) return risposta(200, [])
        if (url.startsWith('/api/v1/casse')) return risposta(200, [banca, contanti])
        if (url.startsWith('/api/v1/movimenti')) return risposta(200, [])
        if (url.startsWith('/api/v1/modello-d')) return risposta(403, {})
        return risposta(200, [])
      }),
    )
    const pagina = mount(CassaView)
    await flushPromises()
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Per unità')!
      .trigger('click')
    expect(pagina.text()).toContain('Fondo campo')
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Assegna una parte del conto')!
      .trigger('click')
    await pagina.get('#ass-unita').setValue(1)
    await pagina.get('#ass-importo').setValue('100')
    await pagina.get('#ass-motivo').setValue('Route estiva')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(corpi).toEqual([
      {
        conto_id: 4,
        unita_id: 1,
        importo: '100.00',
        data: new Date().toLocaleDateString('sv'),
        al_unita: true,
        motivo: 'Route estiva',
      },
    ])
    expect(pagina.text()).toContain('Assegnazione registrata.')
    expect(pagina.text()).toContain('il gruppo va sotto zero')
  })

  it('changes the cash box from the edit form, not for a transfer or a fee', async () => {
    const banca: Cassa = {
      ...contanti,
      id: 4,
      nome: 'Conto bancario',
      tipo: 'BANCA',
      unita_id: null,
    }
    const inviati: Record<string, unknown>[] = []
    const righe: Movimento[] = [
      { ...uscita, voce_id: 'U:A.1:0', modificabile: true },
      { ...uscita, id: 10, tipo: 'GIROCONTO', modificabile: true },
      { ...uscita, id: 11, tipo: 'ENTRATA', da_quote: true, modificabile: true },
    ]
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (opzioni?.method === 'PUT') {
          inviati.push(JSON.parse(opzioni.body as string))
          return risposta(200, righe[0])
        }
        if (url.startsWith('/api/v1/casse/')) return risposta(200, [])
        if (url.startsWith('/api/v1/casse')) return risposta(200, [contanti, banca])
        if (url.startsWith('/api/v1/voci-modello-d'))
          return risposta(200, [
            { id: 'U:A.1:0', lato: 'U', riga: 'A.1', titolo_riga: 'Materie', nome: 'Materiale' },
          ])
        if (url.startsWith('/api/v1/movimenti')) return risposta(200, righe)
        if (url.startsWith('/api/v1/modello-d')) return risposta(403, {})
        return risposta(200, [])
      }),
    )
    const pagina = mount(CassaView)
    await flushPromises()
    const modifica = async (n: number) => {
      await pagina
        .findAll('button')
        .filter((b) => b.text() === 'Modifica…')
        [n]!.trigger('click')
      await flushPromises()
    }
    await modifica(1)
    expect(pagina.find('#mod-cassa-10').exists()).toBe(false)
    await modifica(2)
    expect(pagina.find('#mod-cassa-11').exists()).toBe(false)
    await modifica(0)
    expect(pagina.find('#mod-unita-9').exists()).toBe(false) // cash is its unit's
    await pagina.get('#mod-cassa-9').setValue('4')
    expect(pagina.find('#mod-unita-9').exists()).toBe(true)
    await pagina.get('#mod-motivo-9').setValue('Pagata con la carta')
    await pagina.get('#mod-motivo-9').element.closest('form')!.dispatchEvent(new Event('submit'))
    await flushPromises()
    expect(inviati[0]).toMatchObject({ cassa_id: 4, motivo: 'Pagata con la carta' })
    expect(pagina.text()).toContain('ora è in Conto bancario')
  })
})
