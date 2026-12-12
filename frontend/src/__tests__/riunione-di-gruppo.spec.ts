import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { Profilo } from '@/api/qdc'
import { useSessioneStore } from '@/stores/sessione'
import RiunioniView from '@/views/RiunioniView.vue'

import { nuovoDatabase, risposta } from './aiuti'

// A group meeting (DEC-522): every member invited, created by any capo already in BuonaStrada.
afterEach(() => vi.unstubAllGlobals())

async function pagina(capoInAttesa: boolean) {
  await nuovoDatabase()
  setActivePinia(createPinia())
  useSessioneStore().profilo = {
    capo: true,
    capogruppo: false,
    capo_in_attesa: capoInAttesa,
    persona: { id: 1, nome: 'Anna', cognome: 'Bianchi' },
    squadriglie_guidate: [],
    squadriglie_delegate: [],
    squadriglie: [],
  } as unknown as Profilo
  const inviati: Record<string, unknown>[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (_url: string, opzioni?: RequestInit) => {
      if (opzioni?.method === 'POST') inviati.push(JSON.parse(String(opzioni.body)))
      return risposta(200, [])
    }),
  )
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/riunioni', component: RiunioniView },
      { path: '/', component: { template: '<div />' } },
    ],
  })
  await router.push('/riunioni?giorno=2026-11-27')
  const vista = mount(RiunioniView, { global: { plugins: [router] } })
  await flushPromises()
  return { vista, inviati }
}

describe('group meeting', () => {
  it('invites the whole group, with no unit', async () => {
    const { vista, inviati } = await pagina(false)
    await vista.get('#riu-per').setValue('gruppo')
    expect(vista.text()).toContain('Sono invitati tutti i soci')
    expect(vista.find('#riu-unita').exists()).toBe(false)
    await vista.get('#riu-inizio').setValue('17:00')
    await vista.get('form').trigger('submit')
    await flushPromises()
    expect(inviati[0]).toMatchObject({ cerchia: 'GRUPPO', unita: [], squadriglia_id: null })
  })

  it('is not offered to a capo still waiting for BuonaStrada', async () => {
    const { vista } = await pagina(true)
    const scelte = vista.findAll('#riu-per option').map((o) => o.attributes('value'))
    expect(scelte).not.toContain('gruppo')
  })
})
