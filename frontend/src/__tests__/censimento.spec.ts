import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api, type Censimento, type RigaCensimento } from '@/api/qdc'
import CensimentoView from '@/views/CensimentoView.vue'

afterEach(() => vi.restoreAllMocks())

const riga = (dati: Partial<RigaCensimento>): RigaCensimento => ({
  persona_id: 1,
  nome: 'Giulia',
  cognome: 'Rossi',
  unita: 'Reparto Antares (N1)',
  capo: false,
  codice_socio: '1234567',
  provvisorio: false,
  privacy_a_posto: false,
  privacy_testo: 'manca il modulo firmato',
  modo: '',
  digitale_completata: false,
  digitale_da_export: false,
  modulo: null,
  caricato_su_buonastrada: false,
  quota: 'DA_PAGARE',
  scheda: { compilata: false, firmata_il: null },
  da_completare: true,
  ...dati,
})

// DEC-458: the census table, switches and one save.
describe('Censimento', () => {
  it('changes rows and saves them together', async () => {
    const dati: Censimento = {
      anno: '2026/27',
      righe: [
        riga({}),
        riga({
          persona_id: 2,
          nome: 'Anna',
          cognome: 'Capo',
          unita: 'Comunità Capi (G1)',
          capo: true,
          modo: 'DIGITALE',
          privacy_a_posto: true,
          quota: 'PAGATA',
          scheda: { compilata: true, firmata_il: '2026-10-15' },
          da_completare: false,
        }),
      ],
    }
    vi.spyOn(api, 'censimento').mockResolvedValue(dati)
    const salva = vi.spyOn(api, 'salvaCensimento').mockResolvedValue(dati)
    const pagina = mount(CensimentoView, { global: { stubs: { RouterLink: true } } })
    await flushPromises()
    expect(pagina.find('h1').text()).toBe('Censimento 2026/27')
    // A capo: the digital way only.
    expect((pagina.get('#modo-2').element as HTMLSelectElement).disabled).toBe(true)
    expect(pagina.get('[data-persona="2"]').text()).toContain('firmata il 15/10/2026')
    await pagina.get('#modo-1').setValue('DIGITALE')
    await pagina.get('#completata-1').setValue(true)
    const bottone = pagina.findAll('button').find((b) => b.text().startsWith('Salva'))!
    expect(bottone.text()).toBe('Salva (1)')
    await bottone.trigger('click')
    await flushPromises()
    expect(salva).toHaveBeenCalledWith([
      {
        persona_id: 1,
        modo: 'DIGITALE',
        digitale_completata: true,
        caricato_su_buonastrada: false,
      },
    ])
    expect(pagina.text()).toContain('Censimento salvato.')
    // Only who is to complete.
    await pagina.get('#censimento-da-completare').setValue(true)
    expect(pagina.findAll('tbody tr')).toHaveLength(1)
  })
})
