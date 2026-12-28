import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter, RouterView } from 'vue-router'

import EventoView from '@/views/EventoView.vue'

import { risposta } from './aiuti'

vi.mock('@/components/TabellaPartecipanti.vue', () => ({ default: { render: () => null } }))

// The attendance not saved yet: the bar and the question before leaving (DEC-562).
const persona = (id: number, cognome: string) => ({ persona_id: id, cognome, nome: 'Ugo' })
const evento = {
  id: 5,
  titolo: 'Campo',
  tipo: 'CAMPO',
  livello: 'UNITA',
  unita: [1],
  unita_nomi: ['Reparto'],
  inizio: '2026-12-27T15:00:00+01:00',
  fine: '2026-12-29T12:30:00+01:00',
  mie: [],
  quota: null,
  partecipanti: [{ ...persona(1, 'Verdi'), stato: 'INVITATO', motivo: '', presenza: null }],
  staff: [{ ...persona(2, 'Neri'), presenza: null, proposto: true }],
  altri_capi: [persona(3, 'Abete')],
  puo_presenze: true,
  puo_non_invitare: true,
}

describe('presenze non salvate', () => {
  let salvate: unknown[]
  let esito: number
  beforeEach(() => {
    setActivePinia(createPinia())
    salvate = []
    esito = 200
    HTMLDialogElement.prototype.showModal = vi.fn(function (this: HTMLDialogElement) {
      this.open = true
    })
    HTMLDialogElement.prototype.close = vi.fn(function (this: HTMLDialogElement) {
      this.open = false
    })
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: string, opzioni?: RequestInit) => {
        if (opzioni?.method !== 'PUT') return risposta(200, evento)
        salvate.push(JSON.parse(opzioni.body as string).segni)
        return risposta(esito, esito === 200 ? { segnate: 1 } : { detail: 'Non si può.' })
      }),
    )
  })
  afterEach(() => vi.unstubAllGlobals())

  async function apri() {
    const vuota = { render: () => null }
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', name: 'home', component: vuota },
        { path: '/sblocco', name: 'sblocco', component: vuota },
        { path: '/eventi/5', name: 'evento', component: EventoView, props: { id: 5 } },
        { path: '/:tutto(.*)*', component: vuota },
      ],
    })
    await router.push('/eventi/5')
    const w = mount(RouterView, { global: { plugins: [router] } })
    await flushPromises()
    const tocca = async (testo: string) => {
      await w
        .findAll('button')
        .find((b) => b.text() === testo)!
        .trigger('click')
      await flushPromises()
    }
    const aggiungi = async () => {
      await w.get('#aggiungi-capo').setValue(3)
      await w.get('#aggiungi-capo').element.closest('form')!.dispatchEvent(new Event('submit'))
      await flushPromises()
    }
    const qui = () => router.currentRoute.value.path
    return { router, w, tocca, aggiungi, qui }
  }

  it('senza modifiche si esce e basta, con la barra nascosta', async () => {
    const { router, w, qui } = await apri()
    expect(w.find('[data-non-salvate]').exists()).toBe(false)
    await router.push('/')
    expect(qui()).toBe('/')
  })

  it('un capo aggiunto fa comparire la barra; uscendo si resta, o si salva', async () => {
    const { router, w, tocca, aggiungi, qui } = await apri()
    await aggiungi()
    expect(w.get('[data-non-salvate]').text()).toContain('Modifiche non salvate')
    // A group opened changes only the query: no question.
    await router.push('/eventi/5?aperto=partecipanti')
    expect(w.find('dialog').element.open).toBe(false)

    void router.push('/')
    await flushPromises()
    expect(w.find('dialog').element.open).toBe(true)
    await tocca('Resta')
    expect(qui()).toBe('/eventi/5')
    expect(w.text()).toContain('Abete Ugo')

    void router.push('/')
    await flushPromises()
    await tocca('Salva ed esci')
    expect(salvate).toEqual([[{ persona_id: 3, stato: 'PRESENTE' }]])
    expect(qui()).toBe('/')
  })

  it('se il salvataggio non riesce si resta, con i segni al loro posto', async () => {
    const { router, w, tocca, aggiungi, qui } = await apri()
    await aggiungi()
    esito = 400
    void router.push('/')
    await flushPromises()
    await tocca('Salva ed esci')
    expect(qui()).toBe('/eventi/5')
    expect(w.get('[data-non-salvate]').text()).toContain('Non si può.')
  })

  it('si può uscire senza salvare, e il blocco non aspetta', async () => {
    const uno = await apri()
    await uno.aggiungi()
    void uno.router.push('/')
    await flushPromises()
    await uno.tocca('Esci senza salvare')
    expect(uno.qui()).toBe('/')
    const due = await apri()
    await due.aggiungi()
    await due.router.push('/sblocco')
    expect(due.qui()).toBe('/sblocco')
    expect(salvate).toEqual([])
  })

  it('le altre azioni della pagina non cancellano i segni', async () => {
    const { w, tocca, aggiungi } = await apri()
    await aggiungi()
    await tocca('Non invitare…')
    await w.get('#motivo-1').setValue('Motivo')
    await w.get('#motivo-1').element.closest('form')!.dispatchEvent(new Event('submit'))
    await flushPromises()
    expect(w.text()).toContain('Abete Ugo')
    expect(w.find('[data-non-salvate]').exists()).toBe(true)
    await w.get('[data-non-salvate] button').trigger('click')
    await flushPromises()
    expect(w.find('[data-non-salvate]').exists()).toBe(false)
  })
})
