import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import VoceDistintivo from '@/components/VoceDistintivo.vue'
import type { DistintivoPP } from '@/api/qdc'
import DistintiviUnitaView from '@/views/DistintiviUnitaView.vue'
import SentieroUnitaView from '@/views/SentieroUnitaView.vue'

import { risposta } from './aiuti'

// The badges to hand over in all the units of the staff, with the sheet (DEC-559).
const voce = (id: number, persona: string) => ({
  tipo: 'TAPPA',
  id,
  persona_id: id,
  persona,
  gruppo: 'Tappa',
  nome: 'Competenza',
  immagine: '',
  conquistato: null,
  da_comunicare: false,
  simbolica: null,
  consegnato: null,
  disponibili: null,
  dal_deposito: '',
})
const unita = (id: number, nome: string, persona: string) => ({
  unita_id: id,
  unita: nome,
  branca: 'EG',
  puo_gestire: true,
  con_deposito: false,
  ragazzi: [{ id, nome: persona }],
  comunicati: [voce(id, persona)],
  da_comunicare: [],
  consegnati: [],
})
const opzioni = { global: { stubs: { RouterLink: RouterLinkStub } } }
beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

it('le due unità insieme o una alla volta, e il PDF segue la scelta', async () => {
  const dati = [unita(1, 'Reparto Uno', 'Verdi Ada'), unita(2, 'Reparto Due', 'Abete Ugo')]
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => risposta(200, dati)),
  )
  const w = mount(DistintiviUnitaView, opzioni)
  await flushPromises()
  expect(w.text().indexOf('Abete Ugo')).toBeLessThan(w.text().indexOf('Verdi Ada'))
  const pdf = () => w.find('a[href*=".pdf"]').attributes('href')
  expect(pdf()).toBe('/api/v1/distintivi-da-consegnare.pdf')
  // A new window stays blank in Safari's web apps on a Mac.
  const link = w.find('a[href*=".pdf"]')
  expect([link.attributes('download'), link.attributes('target')]).toEqual(['', undefined])
  await w
    .findAll('button')
    .find((b) => b.text() === 'Reparto Due')!
    .trigger('click')
  expect(w.text()).not.toContain('Verdi Ada')
  expect(pdf()).toBe('/api/v1/distintivi-da-consegnare.pdf?unita=2')
})

it('le immagini nel PDF sono una scelta, solo se ce ne sono', async () => {
  const con = unita(1, 'Reparto Uno', 'Verdi Ada')
  con.comunicati[0]!.immagine = '/api/v1/progressione/immagini/a.webp'
  let dati = [unita(1, 'Reparto Uno', 'Verdi Ada')]
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => risposta(200, dati)),
  )
  const senza = mount(DistintiviUnitaView, opzioni)
  await flushPromises()
  expect(senza.find('#pdf-immagini').exists()).toBe(false)
  dati = [con]
  const w = mount(DistintiviUnitaView, opzioni)
  await flushPromises()
  const pdf = () => w.find('a[href*=".pdf"]').attributes('href')
  expect(pdf()).toBe('/api/v1/distintivi-da-consegnare.pdf')
  await w.get('#pdf-immagini').setValue(true)
  expect(pdf()).toBe('/api/v1/distintivi-da-consegnare.pdf?immagini=true')
})

it('il distintivo della tappa solo se è stato caricato', async () => {
  const ragazzo = { persona_id: 1, persona: 'Verdi Ada', sentiero_aperto: true, tappa: 'Scoperta' }
  const ragazzi = [
    { ...ragazzo, immagine: '/api/v1/progressione/immagini/a.png' },
    { ...ragazzo, persona_id: 2, immagine: '' },
  ]
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => risposta(200, { unita: 'Reparto', branca: 'EG', ragazzi })),
  )
  const w = mount(SentieroUnitaView, { props: { id: 1 }, ...opzioni })
  await flushPromises()
  expect(w.findAll('.distintivo')).toHaveLength(1)
  expect(w.find('.distintivo img').attributes('src')).toContain('a.png')
})

it('la barretta del capo squadriglia propone oggi e non ha niente da comunicare', async () => {
  const conquistato = { data: '2026-10-01', precisione: 'GIORNO' }
  const barretta = { ...voce(1, 'Verdi Ada'), tipo: 'CSQ', nome: 'Capo squadriglia', conquistato }
  const w = mount(VoceDistintivo, {
    props: { voce: barretta as unknown as DistintivoPP, gestisce: true },
    ...opzioni,
  })
  expect(w.text()).toContain('Incarico iniziato')
  expect(w.text()).not.toContain('Non lo sa ancora')
  await w.find('button').trigger('click')
  const giorno = w.find<HTMLInputElement>('input[type="date"]').element.value
  expect(giorno).toBe(new Date().toLocaleDateString('sv'))
})
