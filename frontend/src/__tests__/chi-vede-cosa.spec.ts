import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api, type Profilo } from '@/api/qdc'
import { gruppiMenu } from '@/navigazione/menu'
import ChiVedeCosaView from '@/views/ChiVedeCosaView.vue'

// DEC-596: read only, the answers are the server's.
describe('chi vede cosa', () => {
  afterEach(() => vi.restoreAllMocks())

  it('mostra chi legge e chi cambia ogni dato', async () => {
    vi.spyOn(api, 'chiVedeCosa').mockResolvedValue([
      {
        titolo: 'Il gruppo',
        nota: 'Un esempio.',
        voci: [
          { nome: 'Incarichi', nota: 'Una nota.', legge: ['tutti i capi'], cambia: ['Tizio'] },
          { nome: 'Registro', nota: '', legge: ['tutti i capi'], cambia: [] },
        ],
      },
    ])
    const pagina = mount(ChiVedeCosaView)
    await flushPromises()
    const tabella = pagina.find('table')
    expect(pagina.find(`#${tabella.attributes('aria-labelledby')}`).text()).toBe('Il gruppo')
    const righe = pagina.findAll('tbody tr:nth-child(2)').map((r) => r.findAll('td'))
    expect(righe.map((r) => r.map((c) => c.text()))).toEqual([
      ['tutti i capi', 'Tizio'],
      ['tutti i capi', 'nessuno'],
    ])
  })

  it('dice perché quando il server rifiuta', async () => {
    vi.spyOn(api, 'chiVedeCosa').mockRejectedValue(new Error('no'))
    const pagina = mount(ChiVedeCosaView)
    await flushPromises()
    expect(pagina.find('[role=alert]').exists()).toBe(true)
  })

  it('sta nel menu solo di chi la può aprire', () => {
    const profilo = (vede: boolean) =>
      ({
        persona: { id: 1, nome: 'Mario', cognome: 'Rossi' },
        capo: true,
        capogruppo: true,
        vede_chi_vede_cosa: vede,
        tutelati: [],
        squadriglie: [],
        squadriglie_guidate: [],
        squadriglie_delegate: [],
        unita_quote: [],
        unita_servizio: [],
      }) as unknown as Profilo
    const voci = (p: Profilo) => gruppiMenu(p).flatMap((g) => g.voci.map((v) => v.to))
    expect(voci(profilo(true))).toContain('/chi-vede-cosa')
    expect(voci(profilo(false))).not.toContain('/chi-vede-cosa')
  })
})
