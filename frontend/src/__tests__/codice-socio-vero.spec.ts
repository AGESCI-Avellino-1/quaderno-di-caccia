import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api } from '@/api/qdc'
import CodiceSocioVero from '@/components/CodiceSocioVero.vue'

afterEach(() => vi.restoreAllMocks())

// DEC-443
describe('CodiceSocioVero', () => {
  it('writes the real code and tells the page', async () => {
    const scrivi = vi.spyOn(api, 'scriviCodiceSocio').mockResolvedValue(null)
    const riquadro = mount(CodiceSocioVero, {
      props: { persona: 7, nome: 'Anna', aMano: false, codice: '9000000001' },
    })
    expect(riquadro.text()).toContain("per un capo, toglie l'attesa")
    await riquadro.get('button').trigger('click')
    // A provisional code is not proposed: the real one is typed.
    expect((riquadro.get('#codice-socio-vero').element as HTMLInputElement).value).toBe('')
    await riquadro.get('#codice-socio-vero').setValue(' 1234567 ')
    await riquadro.get('form').trigger('submit')
    await flushPromises()
    expect(scrivi).toHaveBeenCalledWith(7, '1234567')
    expect(riquadro.emitted('cambiato')).toHaveLength(1)
  })

  it('corrects a code written by hand, starting from it', async () => {
    vi.spyOn(api, 'scriviCodiceSocio').mockResolvedValue(null)
    const riquadro = mount(CodiceSocioVero, {
      props: { persona: 7, nome: 'Anna', aMano: true, codice: '1234567' },
    })
    expect(riquadro.text()).toContain('scritto a mano')
    await riquadro.get('button').trigger('click')
    expect((riquadro.get('#codice-socio-vero').element as HTMLInputElement).value).toBe('1234567')
  })
})
