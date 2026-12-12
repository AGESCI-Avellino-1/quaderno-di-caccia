import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { api, type Profilo } from '@/api/qdc'
import BarraImpersonazione from '@/components/BarraImpersonazione.vue'
import { useSessioneStore } from '@/stores/sessione'
import GuardaComeView from '@/views/GuardaComeView.vue'

// DEC-528: a capogruppo looks at the app as a role or a person, view only.
describe('guarda l’app come', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.restoreAllMocks())

  it('la barra dice che è solo visione', () => {
    const sessione = useSessioneStore()
    sessione.profilo = {
      impersonazione: {
        impersonato: 'Giulia Rossi (genitore)',
        email: '',
        scade_il: new Date(Date.now() + 60_000).toISOString(),
        solo_visione: true,
      },
    } as unknown as Profilo
    const barra = mount(BarraImpersonazione)
    expect(barra.text()).toContain('Stai guardando l')
    expect(barra.text()).toContain('Giulia Rossi (genitore)')
    expect(barra.text()).toContain('Solo visione')
    expect(barra.text()).toContain('Torna a te')
  })

  it('per un ruolo propone la prima persona di esempio', async () => {
    vi.spyOn(api, 'ruoliVisione').mockResolvedValue([
      {
        chiave: 'genitore',
        nome: 'Genitore di un ragazzo/a',
        esempi: [
          { persona_id: 4, nome: 'Rossi Mario', account: true },
          { persona_id: 5, nome: 'Bianchi Lia', account: false },
        ],
      },
      { chiave: 'csq', nome: 'Capo squadriglia', esempi: [] },
    ])
    const sessione = useSessioneStore()
    const guarda = vi.spyOn(sessione, 'guardaCome').mockResolvedValue()
    const pagina = mount(GuardaComeView)
    await flushPromises()
    expect(pagina.text()).toContain('Bianchi Lia (senza account)')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(guarda).toHaveBeenCalledWith({ persona_id: 4, ruolo: 'Genitore di un ragazzo/a' })
    await pagina.find('#guarda-ruolo').setValue('csq')
    expect(pagina.text()).toContain('Oggi nessuno ha questo ruolo.')
  })
})
