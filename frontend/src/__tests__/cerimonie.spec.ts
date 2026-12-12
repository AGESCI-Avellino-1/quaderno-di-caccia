import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { defineComponent, h, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { api, type CondizioneVoce, type LibroCerimonie, type VoceLibro } from '@/api/qdc'
import AllegatiVoce from '@/components/AllegatiVoce.vue'
import CondizioniVoce from '@/components/CondizioniVoce.vue'
import RegistroVoce from '@/components/RegistroVoce.vue'
import CerimonieView from '@/views/CerimonieView.vue'
import VoceLibroView from '@/views/VoceLibroView.vue'

const stubs = {
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
  // The editor is loaded apart: a plain textarea is enough here.
  EditorTesto: {
    props: ['modelValue', 'etichetta'],
    emits: ['update:modelValue'],
    template: '<textarea :value="modelValue" />',
  },
}
// The real reads, which a test may replace once with a copy from the device.
vi.mock('@/offline/cerimonie', async (originale) => {
  const vero = await originale<typeof import('@/offline/cerimonie')>()
  return { ...vero, leggiVoce: vi.fn(vero.leggiVoce) }
})
const sostituisci = vi.fn()
vi.mock('vue-router', async (originale) => ({
  ...(await originale<typeof import('vue-router')>()),
  useRouter: () => ({ push: vi.fn(), replace: sostituisci }),
}))

const LIBRO: LibroCerimonie = {
  voci: [
    {
      id: 1,
      titolo: 'Cerimonia del totem',
      tipo: 'CERIMONIA',
      ambito: 'GRUPPO',
      unita: 'Tutto il gruppo',
      cerimonia_del_totem: true,
    },
    {
      id: 2,
      titolo: 'Passaggio dal branco',
      tipo: 'TRADIZIONE',
      ambito: 'UNITA',
      unita: 'Branco (L1)',
      cerimonia_del_totem: false,
    },
  ],
  puo_scrivere: false,
  unita: [],
  squadriglie: [],
  puo_tutto_il_gruppo: false,
  unita_condizioni: [],
  squadriglie_condizioni: [],
  incarichi: [],
}

const VOCE: VoceLibro = {
  ...LIBRO.voci[1]!,
  unita_ids: [5],
  squadriglie_ids: [],
  testo: '<p>Il ponte</p>',
  allegati: [],
  puo_modificare: false,
  aggiunti: [],
  condizioni: [],
  vede_registro: false,
  partecipanti: [],
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.restoreAllMocks())

describe('libro delle cerimonie', () => {
  it('divide cerimonie e tradizioni, senza «Nuova voce» per chi legge', async () => {
    vi.spyOn(api, 'libroCerimonie').mockResolvedValue(LIBRO)
    const pagina = mount(CerimonieView, { global: { stubs } })
    await flushPromises()
    expect(pagina.findAll('h2').map((h) => h.text())).toEqual(['Cerimonie', 'Tradizioni'])
    expect(pagina.text()).toContain('Passaggio dal branco')
    expect(pagina.text()).not.toContain('Nuova voce')
  })

  it('mostra il testo e il PDF, senza modifica per chi legge', async () => {
    vi.spyOn(api, 'voceLibro').mockResolvedValue(VOCE)
    const pagina = mount(VoceLibroView, { props: { id: 2 }, global: { stubs } })
    await flushPromises()
    expect(pagina.html()).toContain('<p>Il ponte</p>')
    expect(pagina.find('a[download]').attributes('href')).toBe('/api/v1/cerimonie/2/pdf')
    expect(pagina.text()).not.toContain('Modifica')
    expect(pagina.text()).not.toContain('Elimina')
  })

  it('senza rete mostra solo il testo salvato sul dispositivo', async () => {
    const offline = await import('@/offline/cerimonie')
    vi.mocked(offline.leggiVoce).mockResolvedValueOnce({
      dati: { ...VOCE, puo_modificare: false },
      copiaDel: '2026-11-20T10:00:00Z',
    })
    const pagina = mount(VoceLibroView, { props: { id: 2 }, global: { stubs } })
    await flushPromises()
    expect(pagina.html()).toContain('<p>Il ponte</p>')
    expect(pagina.text()).toContain('Copia salvata sul dispositivo')
    expect(pagina.find('[data-senza-rete]').exists()).toBe(true)
    expect(pagina.find('a[download]').exists()).toBe(false)
    expect(pagina.find('[data-allegati]').exists()).toBe(false)
  })

  it('lo staff modifica la voce e sceglie chi la legge', async () => {
    vi.spyOn(api, 'voceLibro').mockResolvedValue({ ...VOCE, puo_modificare: true, aggiunti: [9] })
    vi.spyOn(api, 'libroCerimonie').mockResolvedValue({
      ...LIBRO,
      puo_scrivere: true,
      unita: [{ id: 5, nome: 'Branco (L1)', tipo: 'BRANCO' }],
    })
    vi.spyOn(api, 'aggiungibiliVoci').mockResolvedValue([
      { id: 9, nome: 'Giulia', cognome: 'Rossi', unita: 'Branco (L1)' },
    ])
    const salva = vi
      .spyOn(api, 'modificaVoceLibro')
      .mockResolvedValue({ ...VOCE, puo_modificare: true })
    const pagina = mount(VoceLibroView, { props: { id: 2 }, global: { stubs } })
    await flushPromises()
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Modifica')!
      .trigger('click')
    await flushPromises()
    // The group's and the Co.Ca.'s only for the capigruppo.
    expect(pagina.findAll('#voce-ambito option').map((o) => o.text())).toEqual([
      'Una o più unità',
      'Consiglio degli Anziani',
    ])
    expect(pagina.text()).toContain('Scelti a mano (1)')
    await pagina.find('#voce-titolo').setValue('Il ponte')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(salva).toHaveBeenCalledWith(2, {
      titolo: 'Il ponte',
      tipo: 'TRADIZIONE',
      ambito: 'UNITA',
      unita_ids: [5],
      squadriglie_ids: [],
      alta_id: null,
      testo: '<p>Il ponte</p>',
      aggiunti: [9],
      condizioni: [],
      cerimonia_del_totem: false,
      cerimonia_ingresso_alta: false,
    })
    expect(pagina.text()).toContain('Voce salvata.')
  })

  it('una voce nuova del capogruppo parte da «Tutto il gruppo»', async () => {
    vi.spyOn(api, 'libroCerimonie').mockResolvedValue({
      ...LIBRO,
      puo_scrivere: true,
      puo_tutto_il_gruppo: true,
      unita: [{ id: 5, nome: 'Branco (L1)', tipo: 'BRANCO' }],
    })
    vi.spyOn(api, 'aggiungibiliVoci').mockResolvedValue([])
    const crea = vi.spyOn(api, 'creaVoceLibro').mockResolvedValue({ ...VOCE, id: 3 })
    const pagina = mount(VoceLibroView, { global: { stubs } })
    await flushPromises()
    await pagina.find('#voce-titolo').setValue('Promessa')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(crea.mock.calls[0]![0]).toMatchObject({ titolo: 'Promessa', ambito: 'GRUPPO' })
    expect(sostituisci).toHaveBeenCalledWith({ name: 'voce-libro', params: { id: 3 } })
  })

  it('due reparti collegati sono una scelta sola per il Consiglio capi', async () => {
    const reparti = [
      {
        id: 6,
        nome: 'Reparto Millenium (M1)',
        tipo: 'REPARTO',
        collegata_id: 8,
        collegata: 'Reparto Orsa (M2)',
      },
      {
        id: 8,
        nome: 'Reparto Orsa (M2)',
        tipo: 'REPARTO',
        collegata_id: 6,
        collegata: 'Reparto Millenium (M1)',
      },
    ]
    vi.spyOn(api, 'libroCerimonie').mockResolvedValue({
      ...LIBRO,
      puo_scrivere: true,
      unita: reparti,
      unita_condizioni: reparti,
    })
    vi.spyOn(api, 'aggiungibiliVoci').mockResolvedValue([])
    // Kept on the second of the two.
    vi.spyOn(api, 'voceLibro').mockResolvedValue({
      ...VOCE,
      ambito: 'CONSIGLIO_CAPI',
      unita_ids: [8],
      puo_modificare: true,
    })
    const pagina = mount(VoceLibroView, { props: { id: 2 }, global: { stubs } })
    await flushPromises()
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Modifica')!
      .trigger('click')
    await flushPromises()
    const opzioni = pagina.findAll('#voce-unita option')
    expect(opzioni.map((o) => o.text())).toEqual(['Reparto Millenium (M1) e Reparto Orsa (M2)'])
    expect((pagina.find('#voce-unita').element as HTMLSelectElement).value).toBe('6')
  })

  it('scegliendo di chi è la voce propone le condizioni, finché non le cambi', async () => {
    vi.spyOn(api, 'libroCerimonie').mockResolvedValue({
      ...LIBRO,
      puo_scrivere: true,
      unita: [
        { id: 5, nome: 'Branco (L1)', tipo: 'BRANCO' },
        { id: 6, nome: 'Reparto (G1)', tipo: 'REPARTO' },
      ],
      squadriglie: [{ id: 7, nome: 'Sq. Aquile', unita_id: 6 }],
      unita_condizioni: [
        { id: 5, nome: 'Branco (L1)', tipo: 'BRANCO' },
        { id: 6, nome: 'Reparto (G1)', tipo: 'REPARTO' },
      ],
      squadriglie_condizioni: [{ id: 7, nome: 'Sq. Aquile', unita_id: 6 }],
      alte: [{ id: 9, nome: 'Alta Squadriglia «Orsa» · Reparto (G1)' }],
      alte_condizioni: [{ id: 9, nome: 'Alta Squadriglia «Orsa» · Reparto (G1)' }],
    })
    vi.spyOn(api, 'aggiungibiliVoci').mockResolvedValue([])
    const crea = vi.spyOn(api, 'creaVoceLibro').mockResolvedValue({ ...VOCE, id: 3 })
    const pagina = mount(VoceLibroView, { global: { stubs } })
    await flushPromises()
    expect(pagina.findAll('#voce-ambito option').map((o) => o.text())).toEqual([
      'Una o più unità',
      'Alta Squadriglia',
      'Consiglio capi',
      'Una o più squadriglie',
      'Consiglio degli Anziani',
    ])
    // The Alta Squadriglia by its name (DEC-440), with its condition.
    await pagina.find('#voce-ambito').setValue('ALTA_SQ')
    await flushPromises()
    expect(pagina.findAll('#voce-alta option').map((o) => o.text())).toEqual([
      'Alta Squadriglia «Orsa» · Reparto (G1)',
    ])
    expect(pagina.findComponent(CondizioniVoce).props('modelValue')).toEqual([
      [{ tipo: 'alta_squadriglia', alta: 9 }],
    ])
    await pagina.find('#voce-ambito').setValue('SQUADRIGLIE')
    await pagina.find('#voce-sq-7').setValue(true)
    await flushPromises()
    await pagina.find('#voce-titolo').setValue('Fuoco')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(crea.mock.calls[0]![0]).toMatchObject({
      ambito: 'SQUADRIGLIE',
      unita_ids: [],
      squadriglie_ids: [7],
      condizioni: [[{ tipo: 'squadriglia', squadriglia: 7 }]],
    })
  })

  describe('condizioni', () => {
    const libro: LibroCerimonie = {
      ...LIBRO,
      puo_scrivere: true,
      unita_condizioni: [{ id: 5, nome: 'Branco (L1)', tipo: 'BRANCO' }],
      incarichi: [{ valore: 'CSQ', nome: 'Capo squadriglia' }],
    }

    function monta(iniziali: CondizioneVoce[][]) {
      // A real parent with v-model, so every change goes back in as the prop.
      const modello = ref(iniziali)
      const pagina = mount(
        defineComponent({
          setup: () => () =>
            h(CondizioniVoce, {
              libro,
              modelValue: modello.value,
              'onUpdate:modelValue': (v: CondizioneVoce[][]) => (modello.value = v),
            }),
        }),
      )
      return {
        pagina,
        gruppi: {
          get valore() {
            return modello.value
          },
        },
      }
    }

    const pulsante = (pagina: ReturnType<typeof mount>, testo: string) =>
      pagina.findAll('button').find((b) => b.text() === testo)!

    it('aggiunge gruppi in alternativa e condizioni con le prime scelte', async () => {
      const { pagina, gruppi } = monta([])
      expect(pagina.text()).toContain('Nessuna condizione')
      await pulsante(pagina, 'Aggiungi una condizione').trigger('click')
      expect(gruppi.valore).toEqual([[{ tipo: 'unita', unita: 5 }]])
      await pulsante(pagina, 'Aggiungi un altro gruppo, in alternativa').trigger('click')
      expect(gruppi.valore).toHaveLength(2)
      expect(pagina.text()).toContain('oppure')
      // A different kind brings its own choices.
      await pagina.find('[data-condizione] select').setValue('tappa')
      expect(gruppi.valore[0]).toEqual([{ tipo: 'tappa', branca: 'EG', fase: 'SCOPERTA' }])
      await pagina.find('[data-condizione] select').setValue('incarico')
      expect(gruppi.valore[0]).toEqual([{ tipo: 'incarico', ruolo: 'CSQ' }])
    })

    it("togliendo l'ultima condizione toglie il gruppo", async () => {
      const { pagina, gruppi } = monta([[{ tipo: 'totem' }, { tipo: 'promessa' }]])
      expect(pagina.text()).toContain('Valgono tutte insieme')
      await pagina.find('[aria-label="Togli la condizione 1"]').trigger('click')
      expect(gruppi.valore).toEqual([[{ tipo: 'promessa' }]])
      await pagina.find('[aria-label="Togli la condizione 1"]').trigger('click')
      expect(gruppi.valore).toEqual([])
    })
  })

  it('mostra chi la legge oggi con le condizioni scritte', async () => {
    vi.spyOn(api, 'voceLibro').mockResolvedValue({
      ...VOCE,
      puo_modificare: true,
      condizioni: [[{ tipo: 'consiglio_capi' }]],
    })
    vi.spyOn(api, 'libroCerimonie').mockResolvedValue({ ...LIBRO, puo_scrivere: true })
    vi.spyOn(api, 'aggiungibiliVoci').mockResolvedValue([])
    const anteprima = vi
      .spyOn(api, 'anteprimaLettori')
      .mockResolvedValue([{ id: 3, nome: 'Sara', cognome: 'Verdi', unita: 'Reparto (N1)' }])
    const pagina = mount(VoceLibroView, { props: { id: 2 }, global: { stubs } })
    await flushPromises()
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Modifica')!
      .trigger('click')
    await flushPromises()
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Chi la legge oggi')!
      .trigger('click')
    await flushPromises()
    expect(anteprima).toHaveBeenCalledWith([[{ tipo: 'consiglio_capi' }]], [], 2, {
      alta_id: null,
    })
    expect(pagina.find('[data-anteprima]').text()).toContain('Verdi Sara')
  })

  describe('registro', () => {
    const PARTECIPANTI = [
      { id: 3, nome: 'Sara', cognome: 'Verdi', unita: 'Reparto (N1)', data: '2025-06-14' },
    ]

    it('chi ha partecipato vede gli altri, senza poter cambiare', () => {
      const pagina = mount(RegistroVoce, {
        props: { voce: { ...VOCE, vede_registro: true, partecipanti: PARTECIPANTI } },
      })
      expect(pagina.text()).toContain('Verdi Sara')
      expect(pagina.text()).toContain(new Date('2025-06-14T00:00:00').toLocaleDateString('it-IT'))
      expect(pagina.text()).not.toContain('Segna')
      expect(pagina.text()).not.toContain('Togli')
    })

    it('la tribù è nel registro della cerimonia del totem, senza giorno né «Togli»', () => {
      const pagina = mount(RegistroVoce, {
        props: {
          voce: {
            ...VOCE,
            puo_modificare: true,
            vede_registro: true,
            partecipanti: [
              { id: 4, nome: 'Luca', cognome: 'Bianchi', unita: '', data: null, tribu: true },
            ],
          },
        },
      })
      expect(pagina.text()).toContain('nella tribù')
      expect(pagina.find('[aria-label^="Togli"]').exists()).toBe(false)
    })

    it('chi scrive la voce segna e toglie', async () => {
      const voce = { ...VOCE, puo_modificare: true, vede_registro: true, partecipanti: [] }
      vi.spyOn(api, 'segnabiliRegistro').mockResolvedValue([
        { id: 3, nome: 'Sara', cognome: 'Verdi', unita: 'Reparto (N1)' },
      ])
      const segna = vi
        .spyOn(api, 'segnaPartecipanti')
        .mockResolvedValue({ ...voce, partecipanti: PARTECIPANTI })
      const togli = vi.spyOn(api, 'togliPartecipante').mockResolvedValue(voce)
      const pagina = mount(RegistroVoce, { props: { voce } })
      expect(pagina.text()).toContain('Nessuno, per ora.')
      await pagina
        .findAll('button')
        .find((b) => b.text() === "Segna chi l'ha vissuta")!
        .trigger('click')
      await flushPromises()
      await pagina.find('#registro-giorno').setValue('2025-06-14')
      await pagina.find('#registro-3').setValue(true)
      await pagina.find('form').trigger('submit')
      await flushPromises()
      expect(segna).toHaveBeenCalledWith(2, [3], '2025-06-14')
      const aggiornata = pagina.emitted('aggiornata')![0]![0] as VoceLibro
      await pagina.setProps({ voce: aggiornata })
      await pagina.find('[aria-label="Togli Verdi Sara dal registro"]').trigger('click')
      await flushPromises()
      expect(togli).toHaveBeenCalledWith(2, 3)
    })
  })

  describe('allegati', () => {
    const ALLEGATO = { id: 7, titolo: 'Testo del canto', tipo_file: 'application/pdf' }

    it('chi legge apre gli allegati, senza caricarne', () => {
      const pagina = mount(AllegatiVoce, { props: { voce: { ...VOCE, allegati: [ALLEGATO] } } })
      expect(pagina.find('a').attributes('href')).toBe('/api/v1/allegati-voce/7')
      expect(pagina.text()).not.toContain('Aggiungi un allegato')
      expect(pagina.text()).not.toContain('Togli')
    })

    it('senza allegati, chi legge non vede la sezione', () => {
      expect(
        mount(AllegatiVoce, { props: { voce: VOCE } })
          .find('[data-allegati]')
          .exists(),
      ).toBe(false)
    })

    it('chi scrive la voce carica e toglie', async () => {
      const voce = { ...VOCE, puo_modificare: true }
      const carica = vi
        .spyOn(api, 'caricaAllegatoVoce')
        .mockResolvedValue({ ...voce, allegati: [ALLEGATO] })
      const togli = vi.spyOn(api, 'togliAllegatoVoce').mockResolvedValue(voce)
      const pagina = mount(AllegatiVoce, { props: { voce } })
      expect(pagina.text()).toContain('Nessun allegato.')
      await pagina
        .findAll('button')
        .find((b) => b.text() === 'Aggiungi un allegato')!
        .trigger('click')
      await pagina.find('#allegato-titolo').setValue('Testo del canto')
      const file = new File(['%PDF-1.4'], 'canto.pdf', { type: 'application/pdf' })
      const campo = pagina.find('#allegato-file')
      Object.defineProperty(campo.element, 'files', { value: [file] })
      await campo.trigger('change')
      await pagina.find('form').trigger('submit')
      await flushPromises()
      expect(carica).toHaveBeenCalledWith(2, 'Testo del canto', file)
      const aggiornata = pagina.emitted('aggiornata')![0]![0] as VoceLibro
      await pagina.setProps({ voce: aggiornata })
      await pagina.find('[aria-label="Togli l\'allegato Testo del canto"]').trigger('click')
      await flushPromises()
      expect(togli).toHaveBeenCalledWith(7)
    })
  })
})
