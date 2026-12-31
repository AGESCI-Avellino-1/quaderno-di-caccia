import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { api, type DettaglioEvento, type Profilo } from '@/api/qdc'
import ConfermeCapi from '@/components/ConfermeCapi.vue'
import MiaConferma from '@/components/MiaConferma.vue'
import { useSessioneStore } from '@/stores/sessione'

// Who goes to a camp among the capi: each confirms, or a capogruppo for them.
const domani = new Date(Date.now() + 86_400_000).toISOString()
const evento = (altro: Partial<DettaglioEvento>) =>
  ({ id: 7, fine: domani, ...altro }) as DettaglioEvento
const capo = (persona_id: number, confermato: boolean, puo_confermare = false) => ({
  persona_id,
  nome: 'Carlo',
  cognome: `Capo${persona_id}`,
  confermato,
  puo_confermare,
})

beforeEach(() => {
  setActivePinia(createPinia())
  vi.restoreAllMocks()
})

describe('ConfermeCapi', () => {
  it('says whose confirmation is missing and confirms where one may', async () => {
    const dopo = evento({ capi: [capo(1, true), capo(2, true, true)] })
    const chiamata = vi.spyOn(api, 'confermaCapo').mockResolvedValue(dopo)
    const vista = mount(ConfermeCapi, {
      props: { evento: evento({ capi: [capo(1, true), capo(2, false, true)] }) },
    })
    expect(vista.text()).toContain('Manca la conferma di un capo')
    expect(vista.findAll('button')).toHaveLength(1)
    await vista.get('button').trigger('click')
    await flushPromises()
    expect(chiamata).toHaveBeenCalledWith(7, 2, true)
    expect(vista.emitted('aggiornato')).toEqual([[dopo]])
  })

  it('is not there with no capi, or after the event', () => {
    for (const altro of [{ capi: [] }, { capi: [capo(1, false)], fine: '2020-01-01T10:00:00Z' }]) {
      const vista = mount(ConfermeCapi, { props: { evento: evento(altro) } })
      expect(vista.text()).toBe('')
    }
  })
})

describe('MiaConferma', () => {
  it('lets a capo confirm, and only who is expected', async () => {
    useSessioneStore().profilo = { persona: { id: 5 } } as Profilo
    const chiamata = vi.spyOn(api, 'confermaCapo').mockResolvedValue(evento({ mia_conferma: true }))
    const vista = mount(MiaConferma, { props: { evento: evento({ mia_conferma: false }) } })
    await vista.get('button').trigger('click')
    await flushPromises()
    expect(chiamata).toHaveBeenCalledWith(7, 5, true)
    await vista.setProps({ evento: evento({ mia_conferma: null }) })
    expect(vista.find('button').exists()).toBe(false)
  })
})
