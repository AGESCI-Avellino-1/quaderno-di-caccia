import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { Profilo } from '@/api/qdc'
import { useSessioneStore } from '@/stores/sessione'
import PersoneView from '@/views/PersoneView.vue'

import { nuovoDatabase, risposta } from './aiuti'

// DEC-532
const ETA = {
  anni: ['2026/27', '2027/28', '2028/29', '2029/30', '2030/31'],
  eta_massime: { LC: 11, EG: 15, RS: 21 },
  righe: [
    {
      id: 7,
      nome: 'Luca',
      cognome: 'Verdi',
      unita: 'Branco Seeonee (L1)',
      anno_nascita: 2016,
      eta: [10, 11, 12, 13, 14].map((eta) => ({ eta, branca: eta <= 11 ? 'LC' : 'EG' })),
    },
  ],
}

async function monta(profilo: Partial<Profilo>) {
  await nuovoDatabase()
  setActivePinia(createPinia())
  useSessioneStore().profilo = { tutelati: [], ...profilo } as unknown as Profilo
  const chiamate: string[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      chiamate.push(String(url))
      if (String(url).includes('/soci/eta-future')) return risposta(200, ETA)
      return risposta(200, [])
    }),
  )
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/soci', name: 'persone', component: PersoneView, props: { tipo: 'soci' } }],
  })
  await router.push('/soci')
  const pagina = mount(PersoneView, { props: { tipo: 'soci' }, global: { plugins: [router] } })
  await flushPromises()
  return { pagina, chiamate, router }
}

describe('ages in the next years', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('opens the table with each cell in the colour of its branch', async () => {
    const { pagina, router } = await monta({ capo: true })
    const pulsante = pagina.findAll('button').find((b) => b.text() === 'Età nei prossimi anni')!
    await pulsante.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.eta).toBe('1')
    const tabella = pagina.get('[data-eta-future] table')
    expect(tabella.text()).toContain('2026/27')
    expect(tabella.text()).toContain('Luca Verdi')
    const celle = tabella.findAll('td.cella-eta')
    expect(celle.map((c) => c.attributes('data-branca'))).toEqual(['lc', 'lc', 'eg', 'eg', 'eg'])
    expect(celle[0]!.text()).toBe('10')
    // The search by name gives way to the table.
    expect(pagina.find('input[type="search"]').exists()).toBe(false)
  })

  it('is not there for a capo «in attesa» nor for who is not a capo', async () => {
    for (const profilo of [{ capo: true, capo_in_attesa: true }, { capo: false }]) {
      const { pagina } = await monta(profilo)
      expect(pagina.findAll('button').some((b) => b.text() === 'Età nei prossimi anni')).toBe(false)
      pagina.unmount()
    }
  })
})
