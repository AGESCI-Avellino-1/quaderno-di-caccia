import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { api, type Competenza, type SchedaProgressione } from '@/api/qdc'
import CompetenzaEG from '@/components/CompetenzaEG.vue'

// DEC-524: a specialità inserted by the E/G or their CSQ waits for the reparto staff.
const VOCE: Competenza = {
  id: 7,
  tipo: 'SPECIALITA',
  tipo_nome: 'Specialità',
  codice: 'EGSP001',
  nome: 'Allevatore',
  stato: 'PROPOSTO',
  stato_nome: 'Proposto',
  carta: '',
  maestro: '',
  confronto: '',
  collegati: [],
  avviato_il: null,
  verifica_proposta: false,
  riconosciuto: null,
  storico: false,
  distintivo: null,
  interrotto_il: null,
  motivo_interruzione: '',
  allegati: [],
  da_confermare: true,
  proposta_da: 'Sara Csq',
}

function monta(gestisce: boolean, propone: boolean) {
  return mount(CompetenzaEG, {
    props: { voce: VOCE, gestisce, proponeVerifica: true, collegabili: [], propone },
  })
}

const pulsanti = (pagina: ReturnType<typeof monta>) => pagina.findAll('button').map((b) => b.text())

describe('specialità da confermare', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.restoreAllMocks())

  it('lo staff conferma o scarta, senza i passi del percorso', async () => {
    const conferma = vi.spyOn(api, 'confermaCompetenza').mockResolvedValue({} as SchedaProgressione)
    const pagina = monta(true, false)
    expect(pagina.text()).toContain('Da confermare')
    expect(pagina.text()).toContain('Inserita da Sara Csq')
    expect(pulsanti(pagina)).toEqual(['Conferma', 'Carta e maestro', 'Scarta'])
    await pagina.findAll('button')[0]!.trigger('click')
    await flushPromises()
    expect(conferma).toHaveBeenCalledWith(7)
    expect(pagina.emitted('cambiata')).toEqual([[false]])
  })

  it('chi l’ha inserita la corregge o la toglie, ma non la conferma', async () => {
    const scarta = vi.spyOn(api, 'scartaCompetenza').mockResolvedValue({} as SchedaProgressione)
    const pagina = monta(false, true)
    expect(pulsanti(pagina)).toEqual(['Carta e maestro', 'Togli'])
    // Asked first: «Lascia stare» does nothing.
    await pagina.findAll('button')[1]!.trigger('click')
    expect(pagina.text()).toContain('Sei sicuro?')
    expect(scarta).not.toHaveBeenCalled()
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Lascia stare')!
      .trigger('click')
    expect(pagina.text()).not.toContain('Sei sicuro?')
    await pagina.findAll('button')[1]!.trigger('click')
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Sì, togli')!
      .trigger('click')
    await flushPromises()
    expect(scarta).toHaveBeenCalledWith(7)
  })

  it('chi legge soltanto non vede pulsanti', () => {
    expect(pulsanti(monta(false, false))).toEqual([])
  })
})
