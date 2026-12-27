import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  api,
  type DistintivoPP,
  type ImmaginiPP,
  type SchedaProgressione,
  type VoceImmagine,
} from '@/api/qdc'
import AggiungiConquista from '@/components/AggiungiConquista.vue'
import GrigliaDistintivi from '@/components/GrigliaDistintivi.vue'
import ImmaginiProgressione from '@/components/ImmaginiProgressione.vue'
import VoceDistintivo from '@/components/VoceDistintivo.vue'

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

const daConsegnare: DistintivoPP = {
  tipo: 'COMPETENZA',
  id: 9,
  persona_id: 3,
  persona: 'Prova Lia',
  gruppo: 'Specialità',
  nome: 'Cuoco',
  immagine: '',
  conquistato: { data: '2026-12-01', precisione: 'GIORNO' },
  da_comunicare: true,
  simbolica: null,
  consegnato: null,
  disponibili: { unita: 0, gruppo: 2 },
  dal_deposito: '',
}
const montaVoce = (voce: Partial<DistintivoPP>, gestisce = true) =>
  mount(VoceDistintivo, { props: { voce: { ...daConsegnare, ...voce }, gestisce } })
const premi = async (pagina: ReturnType<typeof montaVoce>, testo: string) => {
  await pagina
    .findAll('button')
    .find((b) => b.text().startsWith(testo))!
    .trigger('click')
  await flushPromises()
}

describe('consegna di un distintivo', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.restoreAllMocks())

  it('se è in deposito si scala da lì e la consegna simbolica non si propone', async () => {
    const scheda = { persona_id: 3 } as SchedaProgressione
    const consegna = vi.spyOn(api, 'consegnaDistintivo').mockResolvedValue(scheda)
    const pagina = montaVoce({})
    expect(pagina.text()).toContain('Disponibile: 2 in quello del gruppo')
    expect(pagina.text()).toContain('Non comunicato')
    await premi(pagina, 'Consegna…')
    expect(pagina.text()).not.toContain('Consegna simbolica')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(consegna.mock.calls[0]![1]).toBe('DEPOSITO')
    expect(pagina.emitted('cambiata')![0]).toEqual([scheda, 'Consegna del distintivo registrata.'])
  })

  it('se non c’è la può fare simbolica', async () => {
    const consegna = vi.spyOn(api, 'consegnaDistintivo').mockResolvedValue({} as SchedaProgressione)
    const pagina = montaVoce({ disponibili: { unita: 0, gruppo: 0 } })
    expect(pagina.text()).toContain('Non è in deposito')
    await premi(pagina, 'Consegna…')
    await pagina.find('input[value="SIMBOLICA"]').setValue()
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(consegna.mock.calls[0]![1]).toBe('SIMBOLICA')
  })

  it('propone la data della conquista, oggi dopo una consegna simbolica', async () => {
    const consegna = vi.spyOn(api, 'consegnaDistintivo').mockResolvedValue({} as SchedaProgressione)
    const conquistato = { data: '2025-01-01', precisione: 'ANNO' as const }
    const simbolica = { data: '2025-03-02', precisione: 'GIORNO' as const }
    for (const altro of [{}, { simbolica }]) {
      const pagina = montaVoce({ conquistato, ...altro })
      await premi(pagina, 'Consegna…')
      await pagina.find('form').trigger('submit')
      await flushPromises()
    }
    expect(consegna.mock.calls[0]![2]).toEqual(conquistato)
    expect(consegna.mock.calls[1]![2]).toEqual({
      data: new Date().toLocaleDateString('sv'),
      precisione: 'GIORNO',
    })
  })

  it('l’annullamento chiede conferma e dice dove torna il pezzo', async () => {
    const annulla = vi.spyOn(api, 'annullaConsegna').mockResolvedValue({} as SchedaProgressione)
    const pagina = montaVoce({
      da_comunicare: false,
      consegnato: { data: '2026-12-20', precisione: 'GIORNO' },
      disponibili: null,
      dal_deposito: 'Reparto Prova (G1)',
    })
    await premi(pagina, 'Annulla la consegna')
    expect(annulla).not.toHaveBeenCalled()
    expect(pagina.text()).toContain('torna nel deposito: Reparto Prova (G1)')
    await premi(pagina, 'Sì, annulla')
    expect(annulla).toHaveBeenCalledOnce()
  })

  it('chi legge soltanto non ha pulsanti', () => {
    const pagina = montaVoce({ da_comunicare: false, disponibili: null }, false)
    expect(pagina.findAll('button')).toHaveLength(0)
    expect(pagina.text()).not.toContain('deposito')
  })
})

describe('conquista segnalata dal capo squadriglia', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.restoreAllMocks())

  it('propone solo specialità e brevetti, senza dire chi lo sa', async () => {
    vi.spyOn(api, 'progressione').mockResolvedValue({
      persona_id: 3,
      periodi: [{ id: 1, attivo: true, promessa: null, tappe: [] }],
      competenze: [],
    } as unknown as SchedaProgressione)
    const pagina = mount(AggiungiConquista, {
      props: { id: 's', branca: 'EG', segnala: true, ragazzi: [{ id: 3, nome: 'Lia Prova' }] },
    })
    const cose = pagina.findAll('#s-cosa option').map((o) => o.text())
    expect(cose).toEqual(['—', 'Specialità', 'Brevetto di competenza'])
    expect(pagina.text()).not.toContain('lo sa già')
    expect(pagina.find('button[type="submit"]').attributes('disabled')).toBeDefined()
  })
})
