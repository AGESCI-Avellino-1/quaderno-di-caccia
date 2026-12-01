import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { api } from '@/api/qdc'
import ARivolgersiView from '@/views/ARivolgersiView.vue'

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.restoreAllMocks())

// DEC-457: whom to turn to, the group's text, the national address and the policy.
describe('A chi rivolgersi', () => {
  it('shows the people with email and mobile, the text and the policy', async () => {
    vi.spyOn(api, 'aChiRivolgersi').mockResolvedValue({
      riferimenti: [
        {
          persona_id: 1,
          nome: 'Anna',
          cognome: 'Capo',
          ruolo: 'Capo unità',
          unita: 'Reparto Antares (N1)',
          email: 'anna@example.invalid',
          cellulare: '3331234567',
        },
        {
          persona_id: 2,
          nome: 'Bruno',
          cognome: 'Gruppo',
          ruolo: 'Capogruppo',
          unita: null,
          email: null,
          cellulare: null,
        },
      ],
      testo: 'Prima riga.\n\nSeconda riga.',
      indirizzo_nazionale: 'crescereprotetti@agesci.it',
      documento: { id: 5, titolo: 'Crescere protetti' },
    })
    const pagina = mount(ARivolgersiView, { global: { stubs: { RouterLink: true } } })
    await flushPromises()
    const righe = pagina.findAll('[data-riferimenti] li').map((r) => r.text())
    expect(righe[0]).toContain('Anna Capo')
    expect(righe[0]).toContain('Capo unità, Reparto Antares (N1)')
    expect(righe[0]).toContain('anna@example.invalid')
    expect(righe[0]).toContain('3331234567')
    expect(righe[1]).toContain('Capogruppo')
    expect(pagina.findAll('p').map((p) => p.text())).toContain('Seconda riga.')
    expect(pagina.find('a[href="/api/v1/documenti/5/file"]').text()).toBe('Crescere protetti')
    expect(pagina.find('a[href="mailto:crescereprotetti@agesci.it"]').exists()).toBe(true)
  })
})
