import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api, type Unita } from '@/api/qdc'
import EccezioneUnita from '@/components/EccezioneUnita.vue'

afterEach(() => vi.restoreAllMocks())

const unita = (id: number, tipo: string, nome: string, attiva = true) =>
  ({ id, tipo, nome, codice: `X${id}`, attiva, ambiente: 'NESSUNO' }) as unknown as Unita

// DEC-549: registered on BuonaStrada in another unit, on purpose.
describe('EccezioneUnita', () => {
  it('records the unit and the reason', async () => {
    vi.spyOn(api, 'unita').mockResolvedValue([
      unita(1, 'REPARTO', 'Antares'),
      unita(2, 'REPARTO', 'Chiuso', false),
      unita(3, 'COMUNITA_CAPI', ''),
    ])
    const registra = vi.spyOn(api, 'registraEccezioneUnita').mockResolvedValue(null)
    const riquadro = mount(EccezioneUnita, {
      props: { persona: 7, nome: 'Giulia', unitaAttuali: [], eccezione: null },
    })
    await riquadro.get('button').trigger('click')
    await flushPromises()
    // Only the active units, never the Co.Ca.
    expect(riquadro.findAll('option').map((o) => o.attributes('value'))).toEqual(['', '1'])
    expect(riquadro.text()).toContain('i suoi genitori')
    await riquadro.get('#eccezione-unita').setValue(1)
    await riquadro.get('#eccezione-motivo').setValue('Passaggio anticipato')
    await riquadro.get('form').trigger('submit')
    await flushPromises()
    expect(registra).toHaveBeenCalledWith(7, 1, 'Passaggio anticipato')
    expect(riquadro.emitted('cambiato')).toHaveLength(1)
  })

  it('shows the open one and takes it away', async () => {
    const togli = vi.spyOn(api, 'togliEccezioneUnita').mockResolvedValue(null)
    const riquadro = mount(EccezioneUnita, {
      props: {
        persona: 7,
        nome: 'Giulia',
        unitaAttuali: [],
        eccezione: {
          unita_id: 1,
          unita: 'Reparto Antares (N1)',
          motivo: 'Passaggio anticipato',
          dal: '2026-12-24',
        },
      },
    })
    expect(riquadro.text()).toContain('Reparto Antares (N1)')
    await riquadro.findAll('button')[1]!.trigger('click')
    await flushPromises()
    expect(togli).toHaveBeenCalledWith(7)
    expect(riquadro.emitted('cambiato')).toHaveLength(1)
  })
})
