import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { api, type Profilo } from '@/api/qdc'
import VersioniDispositivi from '@/components/VersioniDispositivi.vue'
import { useSessioneStore } from '@/stores/sessione'
import AggiornamentiView from '@/views/AggiornamentiView.vue'

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const VERSIONI = {
  giorni: 30,
  versione_server: '2.40.0',
  voci: [
    { versione: '2.40.0', dispositivi: 5 },
    { versione: '2.39.0', dispositivi: 12 },
    { versione: '', dispositivi: 3 },
  ],
}

// DEC-611
describe('Versioni dei dispositivi', () => {
  it('segna quelle rimaste indietro', async () => {
    vi.spyOn(api, 'versioniDispositivi').mockResolvedValue(VERSIONI)
    const scheda = mount(VersioniDispositivi)
    await flushPromises()
    const righe = scheda.findAll('tbody tr')
    expect(righe.map((r) => r.find('[data-indietro]').exists())).toEqual([false, true, true])
    expect(righe[2]!.text()).toContain('prima della 2.39')
    expect(scheda.text()).toContain('negli ultimi 30 giorni')
  })

  it("nella pagina degli aggiornamenti c'è solo per l'amministratore tecnico", async () => {
    // The installed app: the update itself is not offered there, the count is.
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: q.includes('standalone') }))
    const leggi = vi.spyOn(api, 'versioniDispositivi').mockResolvedValue(VERSIONI)
    const sessione = useSessioneStore()
    sessione.profilo = { amministratore_tecnico: false } as Profilo
    const pagina = mount(AggiornamentiView)
    await flushPromises()
    expect(pagina.find('[data-versioni-dispositivi]').exists()).toBe(false)
    expect(leggi).not.toHaveBeenCalled()
    sessione.profilo = { amministratore_tecnico: true } as Profilo
    await flushPromises()
    expect(pagina.find('[data-versioni-dispositivi]').exists()).toBe(true)
    expect(pagina.find('[data-solo-browser]').exists()).toBe(true)
  })
})
