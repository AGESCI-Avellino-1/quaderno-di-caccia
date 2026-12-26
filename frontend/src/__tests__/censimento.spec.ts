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
  inserito_su_buonastrada: false,
  inserito_da_export: false,
  quota: 'DA_PAGARE',
  scheda: { compilata: false, firmata_il: null, documenti_da_verificare: 0 },
  da_completare: true,
  ...dati,
})

// DEC-458: the census table, switches and one save.
describe('Censimento', () => {
  it('changes rows and saves them together', async () => {
    const dati: Censimento = {
      anno: '2026/27',
      puo_modificare: true,
      riepiloghi: [
        { nome: 'Tutto il gruppo', unita: null, collegata: false, capi: false },
        { nome: 'Reparto Antares (N1)', unita: 7, collegata: false, capi: false },
        {
          nome: 'Reparto Antares (N1) e Reparto Orione (N2)',
          unita: 7,
          collegata: true,
          capi: false,
        },
        { nome: 'Comunità Capi', unita: null, collegata: false, capi: true },
      ],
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
          scheda: { compilata: true, firmata_il: '2026-10-15', documenti_da_verificare: 0 },
          da_completare: false,
          inserito_su_buonastrada: true,
          inserito_da_export: true,
        }),
      ],
    }
    vi.spyOn(api, 'censimento').mockResolvedValue(dati)
    vi.spyOn(api, 'documentiDaVerificare').mockResolvedValue({ documenti: [], drive: false })
    const salva = vi.spyOn(api, 'salvaCensimento').mockResolvedValue(dati)
    const pagina = mount(CensimentoView, { global: { stubs: { RouterLink: true } } })
    await flushPromises()
    expect(pagina.find('h1').text()).toBe('Censimento 2026/27')
    // A capo: the digital way only.
    expect((pagina.get('#modo-2').element as HTMLSelectElement).disabled).toBe(true)
    expect(pagina.get('[data-persona="2"]').text()).toContain('firmata il 15/10/2026')
    // DEC-536: the Excel file, hidden while there are changes to save.
    expect(pagina.findAll('a[download]').map((a) => a.attributes('href'))).toEqual([
      '/api/v1/censimento.xlsx',
      '/api/v1/censimento-buonastrada.xlsx',
      '/api/v1/censimento.pdf',
    ])
    // DEC-551: the summary in PDF, of the group, a unit or two linked ones.
    const pdf = () => pagina.get('[data-riepilogo] a').attributes('href')
    await pagina.get('#censimento-riepilogo').setValue(1)
    expect(pdf()).toBe('/api/v1/censimento.pdf?unita=7')
    await pagina.get('#censimento-riepilogo').setValue(2)
    expect(pdf()).toBe('/api/v1/censimento.pdf?unita=7&collegata=true')
    await pagina.get('#censimento-riepilogo').setValue(3)
    expect(pdf()).toBe('/api/v1/censimento.pdf?capi=true')
    await pagina.get('#modo-1').setValue('DIGITALE')
    expect(pagina.find('a[download]').exists()).toBe(false)
    await pagina.get('#completata-1').setValue(true)
    // DEC-548: the member's data entered on BuonaStrada; from the export it is settled.
    await pagina.get('#inserito-1').setValue(true)
    expect((pagina.get('#inserito-2').element as HTMLInputElement).disabled).toBe(true)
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
        inserito_su_buonastrada: true,
      },
    ])
    expect(pagina.text()).toContain('Censimento salvato.')
    // Only who is to complete.
    await pagina.get('#censimento-da-completare').setValue(true)
    expect(pagina.findAll('tbody tr')).toHaveLength(1)
  })

  // DEC-516: a staff reads its units' rows; what it has to check is on top, with the way in.
  it('shows the staff its rows read only and what to check', async () => {
    vi.spyOn(api, 'censimento').mockResolvedValue({
      anno: '2026/27',
      puo_modificare: false,
      riepiloghi: [{ nome: 'Reparto Antares (N1)', unita: 7, collegata: false, capi: false }],
      righe: [
        riga({
          modo: 'CARTACEA',
          modulo: 'DA_VERIFICARE',
          scheda: { compilata: true, firmata_il: null, documenti_da_verificare: 2 },
        }),
      ],
    })
    const documento = {
      persona_id: 1,
      nome: 'Giulia',
      cognome: 'Rossi',
      unita: 'Reparto Antares (N1)',
      tipo: 'SCHEDA',
      nome_file: 'scheda.pdf',
      tipo_contenuto: 'application/pdf',
      caricato_il: '2026-11-01T10:00:00Z',
    }
    vi.spyOn(api, 'documentiDaVerificare').mockResolvedValue({
      drive: false,
      documenti: [
        { ...documento, genere: 'PRIVACY', id: 1, documento: 'Privacy firmata' },
        { ...documento, genere: 'SANITARIO', id: 2, documento: 'Scheda sanitaria firmata' },
        { ...documento, genere: 'SANITARIO', id: 3, documento: 'Tessera sanitaria' },
      ],
    })
    const pagina = mount(CensimentoView, { global: { stubs: { RouterLink: true } } })
    await flushPromises()
    expect(pagina.get('[data-da-verificare]').text()).toContain(
      'Da verificare da te: 1 modulo privacy, 2 documenti della scheda medica.',
    )
    expect((pagina.get('#modo-1').element as HTMLSelectElement).disabled).toBe(true)
    expect((pagina.get('#caricato-1').element as HTMLInputElement).disabled).toBe(true)
    expect(pagina.findAll('button').some((b) => b.text().startsWith('Salva'))).toBe(false)
    // Not the Excel files, only its unit's PDF (DEC-551).
    expect(pagina.findAll('a[download]').map((a) => a.attributes('href'))).toEqual([
      '/api/v1/censimento.pdf?unita=7',
    ])
    expect(pagina.find('[data-verifica-modulo]').exists()).toBe(true)
    expect(pagina.find('[data-verifica-scheda]').exists()).toBe(true)
  })
})
