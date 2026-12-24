import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api, type Avviso, type Bacheca } from '@/api/qdc'
import VideoDrive from '@/components/VideoDrive.vue'
import BachecaView from '@/views/BachecaView.vue'

const VIDEO = 'https://drive.google.com/file/d/1aBcDeFgHiJkLmNoP'
const AVVISO: Avviso = {
  id: 7,
  titolo: 'Uscita',
  testo: '<p>Si <strong>parte</strong></p>',
  video: '',
  video_riquadro: '',
  unita_id: 5,
  con_collegata: false,
  dove: 'Reparto (E1)',
  destinatari: 'FAMIGLIE',
  destinatari_nome: 'Famiglie e ragazzi/e',
  scade_il: '2099-01-10',
  stato: 'PUBBLICATO',
  pubblicato_il: '2026-12-24T09:00:00Z',
  pubblica_il: null,
  invia_email: false,
  autore: 'Anna Capo',
  email_inviata: false,
  scaduto: false,
  puo_modificare: true,
  allegati: [],
}
const BOZZA: Avviso = { ...AVVISO, id: 8, titolo: '', stato: 'BOZZA', pubblicato_il: null }

const stubs = {
  EditorTesto: {
    props: ['modelValue', 'etichetta', 'immagini', 'carica'],
    emits: ['update:modelValue'],
    template:
      '<textarea data-testo :value="modelValue" @input="$emit(\'update:modelValue\', $event.target.value)" />',
  },
}

async function monta(avvisi: Avviso[], altro: Partial<Bacheca> = {}) {
  vi.spyOn(api, 'bacheca').mockResolvedValue({
    avvisi,
    pubblica_in: [{ unita_id: 5, nome: 'Reparto (E1)', destinatari: ['FAMIGLIE', 'GENITORI'] }],
    coppie: [],
    vede_archivio: true,
    ...altro,
  })
  const pagina = mount(BachecaView, { global: { stubs } })
  await flushPromises()
  const premi = async (nome: string) => {
    await pagina
      .findAll('button')
      .find((b) => b.text() === nome)!
      .trigger('click')
    await flushPromises()
  }
  return { pagina, premi }
}

async function scrivi(pagina: Awaited<ReturnType<typeof monta>>['pagina']) {
  await vi.waitFor(() => expect(pagina.find('[data-testo]').exists()).toBe(true))
  await pagina.get('#avv-titolo').setValue('Campo')
  await pagina.get('[data-testo]').setValue('<p>Ciao</p>')
}

afterEach(() => vi.restoreAllMocks())

describe('bacheca', () => {
  it('mostra il testo formattato e distingue le bozze', async () => {
    const pianificato: Avviso = {
      ...BOZZA,
      id: 9,
      titolo: 'Domani',
      stato: 'PIANIFICATO',
      pubblica_il: '2099-01-01T10:00:00Z',
    }
    const { pagina } = await monta([BOZZA, pianificato, AVVISO])
    expect(pagina.findAll('.badge').map((b) => b.text())).toEqual(['bozza', 'pianificato'])
    expect(pagina.text()).toContain('Senza titolo')
    expect(pagina.text()).toContain('esce il')
    expect(pagina.html()).toContain('Si <strong>parte</strong>')
  })

  it('chi legge soltanto non può scrivere', async () => {
    const { pagina } = await monta([{ ...AVVISO, puo_modificare: false }], {
      pubblica_in: [],
      vede_archivio: false,
    })
    expect(pagina.findAll('button')).toHaveLength(0)
  })

  it('pubblica subito passando dalla bozza', async () => {
    const crea = vi.spyOn(api, 'creaAvviso').mockResolvedValue(BOZZA)
    const pubblica = vi.spyOn(api, 'pubblicaAvviso').mockResolvedValue(AVVISO)
    const { pagina, premi } = await monta([])
    await premi('Nuovo avviso')
    await scrivi(pagina)
    await pagina.get('#avv-email').setValue(true)
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(crea).toHaveBeenCalledWith(
      expect.objectContaining({ titolo: 'Campo', invia_email: true, pubblica_il: null }),
    )
    expect(pubblica).toHaveBeenCalledWith(8)
    expect(pagina.text()).toContain('Avviso pubblicato.')
  })

  it('se la pubblicazione non riesce riprova sulla stessa bozza', async () => {
    const crea = vi.spyOn(api, 'creaAvviso').mockResolvedValue(BOZZA)
    const modifica = vi.spyOn(api, 'modificaAvviso').mockResolvedValue(BOZZA)
    vi.spyOn(api, 'pubblicaAvviso')
      .mockRejectedValueOnce(new Error('rete'))
      .mockResolvedValue(AVVISO)
    const { pagina, premi } = await monta([])
    await premi('Nuovo avviso')
    await scrivi(pagina)
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(pagina.find('[role="alert"]').exists()).toBe(true)
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(crea).toHaveBeenCalledTimes(1)
    expect(modifica).toHaveBeenCalledWith(8, expect.anything())
    expect(pagina.text()).toContain('Avviso pubblicato.')
  })

  it("pianifica nell'ora del dispositivo", async () => {
    const pubblica = vi.spyOn(api, 'pubblicaAvviso')
    const crea = vi
      .spyOn(api, 'creaAvviso')
      .mockImplementation(async (dati) => ({ ...BOZZA, pubblica_il: dati.pubblica_il }))
    const { pagina, premi } = await monta([])
    await premi('Nuovo avviso')
    await scrivi(pagina)
    await premi('A un giorno e ora')
    await pagina.get('input[type="datetime-local"]').setValue('2099-01-05T18:30')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    const atteso = new Date(2099, 0, 5, 18, 30).toISOString()
    expect(crea).toHaveBeenCalledWith(expect.objectContaining({ pubblica_il: atteso }))
    expect(pubblica).not.toHaveBeenCalled()
    expect(pagina.text()).toContain('Avviso pianificato')
  })

  it('la prima foto crea la bozza a cui appartiene, e la privacy è ricordata', async () => {
    const crea = vi.spyOn(api, 'creaAvviso').mockResolvedValue(BOZZA)
    const carica = vi.spyOn(api, 'caricaImmagineAvviso').mockResolvedValue({ url: '/x' })
    const { pagina, premi } = await monta([])
    await premi('Nuovo avviso')
    await scrivi(pagina)
    expect(pagina.find('[data-foto]').exists()).toBe(false)
    const editor = pagina.findComponent(stubs.EditorTesto as never)
    const file = new File(['x'], 'foto.jpg')
    const caricaFoto = (editor as unknown as VueWrapper<{ carica: (f: File) => Promise<unknown> }>)
      .vm.carica as (f: File) => Promise<unknown>
    await caricaFoto(file)
    await caricaFoto(file)
    expect(crea).toHaveBeenCalledTimes(1)
    expect(carica).toHaveBeenCalledWith(8, file)
    await pagina.get('[data-testo]').setValue('<p><img src="/x"></p>')
    expect(pagina.get('[data-foto]').text()).toContain('minori')
    await premi('Annulla')
    expect(pagina.text()).toContain('La bozza è rimasta')
  })

  it('un avviso va a una unità o alle due collegate insieme', async () => {
    const crea = vi.spyOn(api, 'creaAvviso').mockResolvedValue(BOZZA)
    const { pagina, premi } = await monta([], {
      pubblica_in: [
        { unita_id: null, nome: 'Tutto il gruppo', destinatari: ['CAPI'] },
        { unita_id: 5, nome: 'Reparto (E1)', destinatari: ['FAMIGLIE'] },
        { unita_id: 6, nome: 'Reparto (E2)', destinatari: ['FAMIGLIE'] },
      ],
      coppie: [{ unita_id: 5, nome: 'Reparto (E1) e Reparto (E2)', destinatari: ['FAMIGLIE'] }],
    })
    await premi('Nuovo avviso')
    expect(pagina.findAll('#avv-dove option').map((o) => o.text())).toEqual([
      'Tutto il gruppo',
      'Reparto (E1) e Reparto (E2)',
      'Reparto (E1)',
      'Reparto (E2)',
    ])
    await scrivi(pagina)
    await pagina.get('#avv-dove').setValue('5+')
    await premi('Salva come bozza')
    expect(crea).toHaveBeenLastCalledWith(
      expect.objectContaining({ unita_id: 5, con_collegata: true, destinatari: 'FAMIGLIE' }),
    )
    await premi('Nuovo avviso')
    await scrivi(pagina)
    await pagina.get('#avv-dove').setValue('5')
    await premi('Salva come bozza')
    expect(crea).toHaveBeenLastCalledWith(
      expect.objectContaining({ unita_id: 5, con_collegata: false }),
    )
  })

  it('un avviso può andare a tutti, capi compresi', async () => {
    const crea = vi.spyOn(api, 'creaAvviso').mockResolvedValue(BOZZA)
    const { pagina, premi } = await monta([], {
      pubblica_in: [{ unita_id: 5, nome: 'Reparto (E1)', destinatari: ['FAMIGLIE', 'TUTTI'] }],
    })
    await premi('Nuovo avviso')
    await scrivi(pagina)
    await premi('Tutti, capi compresi')
    await premi('Salva come bozza')
    expect(crea).toHaveBeenCalledWith(expect.objectContaining({ destinatari: 'TUTTI' }))
  })

  it("la modifica ritrova le due unità anche se il collegamento non c'è più", async () => {
    const modifica = vi.spyOn(api, 'modificaAvviso').mockResolvedValue(AVVISO)
    const { pagina, premi } = await monta([
      { ...AVVISO, con_collegata: true, dove: 'Reparto (E1) e Reparto (E2)' },
    ])
    await premi('Modifica')
    await scrivi(pagina)
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(modifica).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ unita_id: 5, con_collegata: true }),
    )
  })

  it("l'anteprima mostra quello che risponde il server, senza salvare", async () => {
    const crea = vi.spyOn(api, 'creaAvviso')
    vi.spyOn(api, 'anteprimaAvviso').mockResolvedValue({
      testo: '<p>Pulito</p>',
      video: `${VIDEO}/view`,
      video_riquadro: `${VIDEO}/preview`,
    })
    const { pagina, premi } = await monta([])
    await premi('Nuovo avviso')
    await scrivi(pagina)
    await pagina.get('#avv-video').setValue(`${VIDEO}/view?usp=sharing`)
    expect(pagina.get('[data-drive]').text()).toContain('fuori dal gruppo')
    await premi('Anteprima')
    const anteprima = pagina.get('[data-anteprima]')
    expect(anteprima.text()).toContain('Campo')
    expect(anteprima.html()).toContain('<p>Pulito</p>')
    expect(anteprima.find('[data-video]').exists()).toBe(true)
    expect(crea).not.toHaveBeenCalled()
  })

  it('un avviso pubblicato si modifica soltanto', async () => {
    const modifica = vi.spyOn(api, 'modificaAvviso').mockResolvedValue(AVVISO)
    const { pagina, premi } = await monta([AVVISO])
    await premi('Modifica')
    await scrivi(pagina)
    expect(pagina.find('#avv-email').exists()).toBe(false)
    expect(pagina.text()).not.toContain('Salva come bozza')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(modifica).toHaveBeenCalledWith(7, expect.objectContaining({ titolo: 'Campo' }))
    expect(pagina.text()).toContain('Avviso modificato.')
  })
})

describe('video di un avviso', () => {
  it('chiede il video a Google solo quando lo si tocca', async () => {
    const video = mount(VideoDrive, {
      props: { link: `${VIDEO}/view`, riquadro: `${VIDEO}/preview` },
    })
    expect(video.find('iframe').exists()).toBe(false)
    expect(video.get('a').attributes('href')).toBe(`${VIDEO}/view`)
    await video.get('button').trigger('click')
    expect(video.get('iframe').attributes('src')).toBe(`${VIDEO}/preview`)
  })
})
