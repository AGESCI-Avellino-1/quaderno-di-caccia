import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { DettaglioBC, EventoBCIn, TipologiaBC } from '@/api/qdc'
import ModuloEventoBC from '@/components/ModuloEventoBC.vue'
import { useSessioneStore } from '@/stores/sessione'

import { scegliPersona } from './aiuti-scelta'

// The type of a BuonaCaccia event brings its constraints, changed for the event (DEC-398).
const TIPOLOGIE: TipologiaBC[] = [
  {
    id: 3,
    codice: '2010102',
    nome: 'Capi Squadriglia',
    categoria: 'EG',
    categoria_nome: 'E/G',
    attiva: true,
    altro: false,
    branche: ['EG'],
    eta_minima: 13,
    eta_massima: 16,
    livello_minimo: null,
    massimo_per_unita: 4,
    massimo_per_gruppo: null,
    eventi: 0,
  },
]

TIPOLOGIE.unshift({
  ...TIPOLOGIE[0]!,
  id: 1,
  codice: '',
  nome: 'Altro',
  categoria: 'ALTRO',
  categoria_nome: 'Altro',
  altro: true,
  branche: [],
  eta_minima: null,
  eta_massima: null,
  massimo_per_unita: null,
})

const SOCI = [
  { id: 7, nome: 'Giulia', cognome: 'Rossi', unita: 'Reparto (G1)' },
  { id: 8, nome: 'Marco', cognome: 'Bianchi', unita: 'Reparto (G1)' },
]

function risposte() {
  vi.stubGlobal(
    'fetch',
    vi.fn(
      async (url: string) =>
        new Response(JSON.stringify(url.includes('/soci') ? SOCI : TIPOLOGIE), {
          headers: { 'Content-Type': 'application/json' },
        }),
    ),
  )
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

describe('modulo di un evento su BuonaCaccia', () => {
  it('requires a type, copies its constraints, sends them changed', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async () =>
          new Response(JSON.stringify(TIPOLOGIE), {
            headers: { 'Content-Type': 'application/json' },
          }),
      ),
    )
    const w = mount(ModuloEventoBC, { props: { etichetta: 'Aggiungi' }, attachTo: document.body })
    await flushPromises()
    const tipo = w.get<HTMLInputElement>('#bc-tipologia')
    expect(tipo.element.validationMessage).toBe("Scegli il tipo dall'elenco.")
    await scegliPersona(w, '#bc-tipologia', 'capi squ')
    const numeri = w.findAll<HTMLInputElement>('input[type=number]')
    expect(numeri.map((n) => n.element.value)).toEqual(['13', '16', '', '4', ''])
    await numeri[1]!.setValue('15')
    await w.get('#bc-titolo').setValue('Capi Squadriglia di Zona')
    await w.get('#bc-inizio').setValue('2026-12-04')
    await w.get('form').trigger('submit')
    const [dati] = w.emitted('salva')![0] as [EventoBCIn]
    expect(dati).toMatchObject({
      tipologia_id: 3,
      branche: ['EG'],
      eta_minima: 13,
      eta_massima: 15,
      massimo_per_unita: 4,
    })
    w.unmount()
  })

  it('a capo opens it only to some members, with the registration window', async () => {
    risposte()
    useSessioneStore().profilo = { capo: true, capo_in_attesa: false } as ReturnType<
      typeof useSessioneStore
    >['profilo']
    const w = mount(ModuloEventoBC, { props: { etichetta: 'Aggiungi' }, attachTo: document.body })
    await flushPromises()
    await scegliPersona(w, '#bc-tipologia', 'capi squ')
    // By branch the branches show; only some members hides them and lists the group.
    expect(w.findAll('input.check')).toHaveLength(4)
    await w.get('#bc-per-soci').setValue(true)
    await flushPromises()
    expect(w.findAll('input.check').some((c) => c.attributes('id')?.endsWith('-EG'))).toBe(false)
    expect(w.text()).toContain('Nessun socio scelto')
    await w.get('#bc-soci-cerca').setValue('rossi')
    await w.get('#bc-soci-7').setValue(true)
    await w.get('#bc-titolo').setValue('Capi Squadriglia di Zona')
    await w.get('#bc-inizio').setValue('2027-01-10')
    await w.get('#bc-apertura').setValue('2026-12-12')
    await w.get('#bc-chiusura').setValue('2026-12-20')
    await w.get('form').trigger('submit')
    const [dati] = w.emitted('salva')![0] as [EventoBCIn]
    expect(dati).toMatchObject({
      branche: [],
      soci: [7],
      eta_minima: 13,
      apertura_iscrizioni: '2026-12-12',
      chiusura_iscrizioni: '2026-12-20',
    })
    w.unmount()
  })

  it('who is not a capo leaves the members as they are', async () => {
    risposte()
    const w = mount(ModuloEventoBC, { props: { etichetta: 'Aggiungi' }, attachTo: document.body })
    await flushPromises()
    expect(w.find('#bc-per-soci').exists()).toBe(false)
    await scegliPersona(w, '#bc-tipologia', 'capi squ')
    await w.get('#bc-titolo').setValue('Capi Squadriglia di Zona')
    await w.get('#bc-inizio').setValue('2027-01-10')
    await w.get('form').trigger('submit')
    const [dati] = w.emitted('salva')![0] as [EventoBCIn]
    expect(dati).not.toHaveProperty('soci')
    expect(dati.apertura_iscrizioni).toBeNull()
    w.unmount()
  })

  // DEC-585: who created the event and is not a capo.
  it('changes only title, dates and page for who does not manage it', async () => {
    risposte()
    const evento = {
      id: 5,
      titolo: 'Capi Squadriglia',
      tipo: 'CAMPO',
      inizio: '2027-01-10T09:00:00+01:00',
      fine: '2027-01-11T17:00:00+01:00',
      senza_ora_inizio: false,
      senza_ora_fine: false,
      luogo: '',
      descrizione: '',
      link: '',
      tipologia_id: 3,
      tipologia: 'Capi Squadriglia',
      branche: ['EG'],
      eta_minima: 12,
      eta_massima: 16,
      livello_minimo: null,
      massimo_per_unita: 2,
      massimo_per_gruppo: null,
      solo_soci_scelti: false,
      soci: [],
      apertura_iscrizioni: null,
      chiusura_iscrizioni: null,
      puo_gestire: false,
      puo_modificare: true,
    } as Partial<DettaglioBC> as DettaglioBC
    const w = mount(ModuloEventoBC, { props: { etichetta: 'Salva', evento } })
    await flushPromises()
    expect(w.find('#bc-tipologia').exists()).toBe(false)
    expect(w.text()).toContain('li cambiano i capi')
    await w.get('#bc-titolo').setValue('Capi Squadriglia di Zona')
    await w.get('form').trigger('submit')
    const [dati] = w.emitted('salva')![0] as [EventoBCIn]
    // Sent back as they were: the server refuses any change.
    expect(dati).toMatchObject({
      titolo: 'Capi Squadriglia di Zona',
      tipo: 'CAMPO',
      tipologia_id: 3,
      branche: ['EG'],
      eta_minima: 12,
      massimo_per_unita: 2,
    })
    expect(dati).not.toHaveProperty('soci')
  })
})
