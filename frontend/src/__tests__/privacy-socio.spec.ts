import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api, type PrivacyPersona } from '@/api/qdc'
import PrivacyView from '@/views/PrivacyView.vue'

afterEach(() => vi.restoreAllMocks())

const BASE: PrivacyPersona = {
  stato: 'MANCANTE',
  a_posto: false,
  testo: 'manca il modulo firmato',
  tipo: 'MINORI',
  tipo_nome: 'Soci minorenni',
  compilato: true,
  firmate: [],
  puo_verificare: false,
}

// DEC-447
describe('Modulo privacy', () => {
  it('il genitore scarica il modulo compilato e carica le foto delle pagine', async () => {
    vi.spyOn(api, 'privacyPersona').mockResolvedValue(BASE)
    const carica = vi
      .spyOn(api, 'caricaPrivacyFirmata')
      .mockResolvedValue({ ...BASE, stato: 'DA_VERIFICARE', testo: 'modulo firmato da verificare' })
    const pagina = mount(PrivacyView, { props: { id: 7 } })
    await flushPromises()
    expect(pagina.get('[data-da-compilare] a').attributes('href')).toBe(
      '/api/v1/persone/7/privacy/modulo',
    )
    expect(pagina.text()).toContain('già compilato con i dati che abbiamo')
    const foto = [
      new File(['a'], 'p1.jpg', { type: 'image/jpeg' }),
      new File(['b'], 'p2.jpg', { type: 'image/jpeg' }),
    ]
    const input = pagina.get('#privacy-file')
    Object.defineProperty(input.element, 'files', { value: foto })
    await input.trigger('change')
    await pagina.get('form').trigger('submit')
    await flushPromises()
    expect(carica).toHaveBeenCalledWith(7, foto)
    expect(pagina.text()).toContain('lo staff lo controllerà')
  })

  it('lo staff lo segna valido con i consensi', async () => {
    const daVerificare: PrivacyPersona = {
      ...BASE,
      stato: 'DA_VERIFICARE',
      puo_verificare: true,
      firmate: [
        {
          id: 3,
          tipo: 'MINORI',
          tipo_nome: 'Soci minorenni',
          stato: 'DA_VERIFICARE',
          stato_nome: 'Da verificare',
          caricata_il: '2026-12-01T10:00:00Z',
          verificata_il: null,
          verificata_da: null,
          motivo_rifiuto: '',
          consenso_foto: null,
          consenso_commerciale: null,
        },
      ],
    }
    vi.spyOn(api, 'privacyPersona').mockResolvedValue(daVerificare)
    const verifica = vi.spyOn(api, 'verificaPrivacy').mockResolvedValue({ ...BASE, a_posto: true })
    const pagina = mount(PrivacyView, { props: { id: 7 } })
    await flushPromises()
    expect(pagina.get('[data-firmate] a').attributes('href')).toBe('/api/v1/privacy/firmate/3/file')
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Verifica')!
      .trigger('click')
    await pagina.get('#foto-si').setValue(true)
    await pagina.get('#comm-no').setValue(true)
    await pagina.get('[data-verifica]').trigger('submit')
    await flushPromises()
    expect(verifica).toHaveBeenCalledWith(3, {
      valida: true,
      consenso_foto: true,
      consenso_commerciale: false,
    })
  })
})

describe('Privacy dei soci', () => {
  it('manda il promemoria a chi deve ancora caricare il modulo', async () => {
    const { default: PrivacySociView } = await import('@/views/PrivacySociView.vue')
    vi.spyOn(api, 'senzaPrivacy').mockResolvedValue([
      {
        persona_id: 1,
        nome: 'Giulia',
        cognome: 'Rossi',
        unita: 'Reparto (N1)',
        stato: 'MANCANTE',
        testo: 'manca il modulo firmato',
      },
      {
        persona_id: 2,
        nome: 'Luca',
        cognome: 'Bianchi',
        unita: 'Reparto (N1)',
        stato: 'DA_VERIFICARE',
        testo: 'modulo firmato da verificare',
      },
    ])
    vi.spyOn(api, 'scadenzaPrivacy').mockResolvedValue({
      anno: '2026/27',
      data: null,
      puo_fissare: false,
    })
    const promemoria = vi
      .spyOn(api, 'promemoriaPrivacy')
      .mockResolvedValue({ inviate: 2, senza_indirizzo: [] })
    const pagina = mount(PrivacySociView, { global: { stubs: { RouterLink: true } } })
    await flushPromises()
    // Who uploaded it already is to be checked, not reminded.
    expect(pagina.findAll('input.check')).toHaveLength(1)
    await pagina
      .findAll('button')
      .find((b) => b.text() === 'Seleziona chi deve ancora caricarlo')!
      .trigger('click')
    await pagina
      .findAll('button')
      .find((b) => b.text().startsWith('Manda il promemoria'))!
      .trigger('click')
    await flushPromises()
    expect(promemoria).toHaveBeenCalledWith([1])
    expect(pagina.text()).toContain('Promemoria inviati: 2.')
  })

  // DEC-455.
  it('i capigruppo fissano la scadenza; chi è in ritardo è segnato', async () => {
    const { default: PrivacySociView } = await import('@/views/PrivacySociView.vue')
    vi.spyOn(api, 'senzaPrivacy').mockResolvedValue([
      {
        persona_id: 1,
        nome: 'Giulia',
        cognome: 'Rossi',
        unita: 'Reparto (N1)',
        stato: 'MANCANTE',
        testo: 'manca il modulo firmato',
        scaduta: true,
      },
    ])
    const letta = vi.spyOn(api, 'scadenzaPrivacy').mockResolvedValue({
      anno: '2026/27',
      data: null,
      puo_fissare: true,
    })
    const fissa = vi.spyOn(api, 'fissaScadenzaPrivacy').mockResolvedValue({
      anno: '2026/27',
      data: '2026-11-30',
      puo_fissare: true,
    })
    const pagina = mount(PrivacySociView, { global: { stubs: { RouterLink: true } } })
    await flushPromises()
    expect(pagina.text()).toContain("Nessuna scadenza per l'anno 2026/27.")
    expect(pagina.find('.badge.theme-danger').text()).toBe('scaduta')
    letta.mockResolvedValue({ anno: '2026/27', data: '2026-11-30', puo_fissare: true })
    await pagina.get('#scadenza-privacy').setValue('2026-11-30')
    await pagina.get('[data-scadenza-privacy] form').trigger('submit')
    await flushPromises()
    expect(fissa).toHaveBeenCalledWith('2026-11-30')
    expect(pagina.text()).toContain("Scadenza per l'anno 2026/27: 30/11/2026.")
  })
})
