import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { api, type ImmaginiPP, type VoceImmagine } from '@/api/qdc'
import GrigliaDistintivi from '@/components/GrigliaDistintivi.vue'
import ImmaginiProgressione from '@/components/ImmaginiProgressione.vue'

const VOCI = [
  { codice: 'A', nome: 'Allevatore', immagine: '/api/v1/progressione/immagini/a.webp' },
  { codice: 'B', nome: 'Città del mondo', immagine: '' },
  { codice: 'C', nome: 'Cuoco', immagine: '' },
]

describe('griglia dei distintivi', () => {
  it('cerca senza accenti, dice lo stato e non fa scegliere un percorso aperto', async () => {
    const pagina = mount(GrigliaDistintivi, {
      props: {
        id: 'g',
        etichetta: 'Quale',
        voci: VOCI,
        stati: { A: 'Conquistata', C: 'In corso' },
        bloccate: ['C'],
        modelValue: null,
      },
    })
    expect(pagina.text()).toContain('Conquistata')
    const pulsanti = pagina.findAll('button')
    expect(pulsanti.map((b) => b.attributes('disabled') !== undefined)).toEqual([
      false,
      false,
      true,
    ])
    await pagina.find('input').setValue('citta')
    expect(pagina.findAll('button')).toHaveLength(1)
    await pagina.find('button').trigger('click')
    expect(pagina.emitted('update:modelValue')).toEqual([['B']])
  })

  it('di sola lettura non ha pulsanti', () => {
    const pagina = mount(GrigliaDistintivi, {
      props: { id: 'g', etichetta: 'Specialità', voci: VOCI, solaLettura: true },
    })
    expect(pagina.findAll('button')).toHaveLength(0)
    expect(pagina.text()).toContain('Cuoco')
  })
})

const voce = (chiave: string, stato: VoceImmagine['stato'], codice: number | null) => ({
  chiave,
  gruppo: 'Specialità E/G',
  nome: chiave,
  stato,
  codice_sito: codice,
  nome_sito: codice ? `Sito ${codice}` : '',
  origine: codice ? `https://sito/${codice}.png` : '',
  a_mano: false,
  attuale: '',
})
const anteprima = (): ImmaginiPP => ({
  con_immagine: 0,
  totale: 2,
  lettura: {
    id: 4,
    avviata_il: '2026-12-27T10:00:00Z',
    finita: true,
    errore: '',
    in_applicazione: false,
    da_scaricare: 0,
    scaricate: 0,
    non_scaricate: [],
    applicata: false,
    voci: [voce('Cuoco', 'nuova', 1), voce('Guida', 'manca', null)],
    distintivi: [1, 2].map((n) => ({
      codice_sito: n,
      nome: `Sito ${n}`,
      immagini: [{ origine: `https://sito/${n}.png`, piccola: `https://sito/p${n}.png` }],
    })),
  },
})

describe('immagini della Progressione nelle impostazioni', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.restoreAllMocks())

  it('completa a mano quella che manca e la applica', async () => {
    vi.spyOn(api, 'immaginiPP').mockResolvedValue(anteprima())
    const applica = vi.spyOn(api, 'applicaImmaginiPP').mockResolvedValue({
      ...anteprima(),
      lettura: { ...anteprima().lettura!, voci: [], distintivi: [], applicata: true, scaricate: 2 },
    })
    const pagina = mount(ImmaginiProgressione)
    await flushPromises()
    expect(pagina.text()).toContain('Senza immagine, da completare (1)')
    const premi = async (testo: string) => {
      await pagina
        .findAll('button')
        .find((b) => b.text().startsWith(testo))!
        .trigger('click')
      await flushPromises()
    }
    await premi('Scegli')
    await premi('Sito 2')
    expect(pagina.text()).toContain('Scelte da te adesso (1)')
    await premi('Applica (2)')
    expect(applica).toHaveBeenCalledWith(
      4,
      [{ chiave: 'Guida', codice_sito: 2, origine: 'https://sito/2.png' }],
      false,
    )
    expect(pagina.text()).toContain('Immagini aggiornate: 2 scaricate.')
  })
})
