import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import TabellaPartecipanti from '@/components/TabellaPartecipanti.vue'

const json = (dati: unknown, status = 200) =>
  new Response(JSON.stringify(dati), { status, headers: { 'Content-Type': 'application/json' } })

afterEach(() => vi.unstubAllGlobals())

describe('TabellaPartecipanti', () => {
  // DEC-452.
  it('shows soci and capi with their fees and the totals', async () => {
    const chiamate: string[] = []
    const fetch = vi.fn(async (url: string) => {
      chiamate.push(url)
      return json({
        previsione: false,
        con_quota: true,
        righe: [
          {
            persona_id: 1,
            cognome: 'Bi',
            nome: 'Giulia',
            unita: 'Reparto (E1)',
            capo: false,
            quota: 'DA_PAGARE',
          },
          {
            persona_id: 2,
            cognome: 'Ci',
            nome: 'Elena',
            unita: 'Reparto (E1)',
            capo: true,
            quota: 'NON_PAGA',
          },
        ],
        soci: 1,
        capi: 1,
        pagano: 1,
        non_pagano: 1,
      })
    })
    vi.stubGlobal('fetch', fetch)
    const tabella = mount(TabellaPartecipanti, { props: { evento: 7 } })
    await flushPromises()
    expect(chiamate[0]).toBe('/api/v1/eventi/7/tabella-partecipanti')
    expect(tabella.text()).toContain('1 socio · 1 capo · pagano 1, non pagano 1')
    const righe = tabella.findAll('tbody tr').map((r) => r.text())
    expect(righe[0]).toContain('Bi Giulia')
    expect(righe[0]).toContain('da pagare')
    expect(righe[1]).toContain('Capo')
    expect(righe[1]).toContain('non paga')
    expect(tabella.text()).not.toContain('Previsione')
  })

  it('stays hidden to who may not see it, or offline', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => json({ detail: 'No' }, 403)),
    )
    const tabella = mount(TabellaPartecipanti, { props: { evento: 7 } })
    await flushPromises()
    expect(tabella.find('section').exists()).toBe(false)
  })
})
