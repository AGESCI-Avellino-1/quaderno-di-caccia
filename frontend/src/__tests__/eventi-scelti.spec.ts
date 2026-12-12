import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { DettaglioEvento, Profilo } from '@/api/qdc'
import { useSessioneStore } from '@/stores/sessione'
import EventiView from '@/views/EventiView.vue'
import EventoView from '@/views/EventoView.vue'

import { nuovoDatabase, risposta } from './aiuti'

vi.mock('@/components/VerbaliCollegati.vue', () => ({ default: { render: () => null } }))
vi.mock('@/components/VerbaleRiunione.vue', () => ({ default: { template: '<div></div>' } }))

afterEach(() => vi.unstubAllGlobals())

const capo = () =>
  ({
    capo: true,
    capogruppo: false,
    persona: { id: 1, nome: 'Anna', cognome: 'Bianchi' },
    squadriglie_guidate: [],
    squadriglie_delegate: [],
    squadriglie: [],
  }) as unknown as Profilo

describe('event of people chosen one by one', () => {
  it('has the people and the cash chosen, no units', async () => {
    await nuovoDatabase()
    setActivePinia(createPinia())
    useSessioneStore().profilo = capo()
    const inviati: Record<string, unknown>[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        if (String(url).endsWith('/selezionabili'))
          return risposta(200, [
            { id: 1, nome: 'Anna', cognome: 'Bianchi', unita: 'Co.Ca.' },
            { id: 2, nome: 'Luca', cognome: 'Verdi', unita: 'Reparto' },
          ])
        if (String(url).endsWith('/eventi/casse'))
          return risposta(200, [{ id: 7, nome: 'Reparto Millennium (M1)' }])
        if (opzioni?.method === 'POST') inviati.push(JSON.parse(String(opzioni.body)))
        return risposta(200, [])
      }),
    )
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/eventi', component: EventiView },
        { path: '/', component: { template: '<div />' } },
      ],
    })
    await router.push('/eventi?giorno=2027-01-16')
    const pagina = mount(EventiView, { global: { plugins: [router] } })
    await flushPromises()
    await pagina.get('#ev-cerchia').setValue('SCELTI')
    await flushPromises()
    expect(pagina.find('#ev-unita-7').exists()).toBe(false)
    expect((pagina.get('#ev-persone-1').element as HTMLInputElement).checked).toBe(true)
    await pagina.get('#ev-persone-2').setValue(true)
    await pagina.get('#ev-cassa').setValue('7')
    await pagina.get('#ev-titolo').setValue('Uscita di specialità')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(inviati[0]).toMatchObject({
      cerchia: 'SCELTI',
      livello: 'UNITA',
      persone: [1, 2],
      unita: [],
      unita_cassa_id: 7,
    })
  })

  it('shows the cash and changes it only while it may', async () => {
    const dettaglio = (cassa_modificabile: boolean): DettaglioEvento => ({
      id: 5,
      titolo: 'Uscita di specialità',
      tipo: 'USCITA',
      tipo_nome: 'Uscita',
      livello: 'UNITA',
      livello_nome: 'Unità',
      branca: '',
      unita: [],
      unita_nomi: [],
      squadriglia_id: null,
      squadriglia: null,
      inizio: '2027-01-16T09:00:00+01:00',
      fine: '2027-01-17T17:00:00+01:00',
      luogo: '',
      descrizione: '',
      note_genitori: null,
      cerchia: 'SCELTI',
      cerchia_nome: 'Partecipanti selezionati',
      riunione: false,
      annullato: false,
      motivo_annullamento: '',
      mie: [],
      puo_gestire: true,
      quota: null,
      partecipanti: [],
      puo_presenze: false,
      puo_non_invitare: false,
      unita_cassa_id: null,
      cassa: 'Cassa del gruppo',
      cassa_modificabile,
    })
    for (const modificabile of [true, false]) {
      const inviati: Record<string, unknown>[] = []
      vi.stubGlobal(
        'fetch',
        vi.fn(async (url: string, opzioni?: RequestInit) => {
          if (String(url).endsWith('/eventi/casse'))
            return risposta(200, [{ id: 7, nome: 'Reparto Millennium (M1)' }])
          if (opzioni?.method === 'PUT') inviati.push(JSON.parse(String(opzioni.body)))
          return risposta(200, dettaglio(modificabile))
        }),
      )
      const pagina = mount(EventoView, { props: { id: 5 } })
      await flushPromises()
      expect(pagina.text()).toContain('Cassa del gruppo')
      const modifica = pagina.findAll('button').find((b) => b.text() === 'Modifica')!
      await modifica.trigger('click')
      await flushPromises()
      expect(pagina.find('#mod-cassa').exists()).toBe(modificabile)
      if (modificabile) await pagina.get('#mod-cassa').setValue('7')
      await pagina.get('form').trigger('submit')
      await flushPromises()
      if (modificabile) expect(inviati[0]).toMatchObject({ unita_cassa_id: 7 })
      else expect(inviati[0]).not.toHaveProperty('unita_cassa_id')
      pagina.unmount()
    }
  })
})
