import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api, type ModuloPrivacy } from '@/api/qdc'
import ModuliPrivacy from '@/components/ModuliPrivacy.vue'

afterEach(() => vi.restoreAllMocks())

const MODULI: ModuloPrivacy[] = [
  { tipo: 'MAGGIORENNI', nome: 'Soci maggiorenni', del_gruppo: false, caricato_il: null },
  { tipo: 'MINORI', nome: 'Soci minorenni', del_gruppo: true, caricato_il: '2026-12-01T10:00:00Z' },
]

// DEC-447
describe('ModuliPrivacy', () => {
  it('dice da dove viene ogni modulo e lascia cambiarli solo ai capigruppo', async () => {
    vi.spyOn(api, 'moduliPrivacy').mockResolvedValue(MODULI)
    const torna = vi.spyOn(api, 'moduloPrivacyDellApp').mockResolvedValue(MODULI[1]!)
    const capo = mount(ModuliPrivacy, { props: { capogruppo: false } })
    await flushPromises()
    expect(capo.text()).toContain("dell'app (AGESCI, revisione del 10/11/2023)")
    expect(capo.text()).toContain('caricato dal gruppo il 01/12/2026, dato vuoto')
    expect(capo.text()).not.toContain('Carica una revisione nuova')
    const capogruppo = mount(ModuliPrivacy, { props: { capogruppo: true } })
    await flushPromises()
    await capogruppo
      .findAll('button')
      .find((b) => b.text() === "Torna a quello dell'app")!
      .trigger('click')
    expect(torna).toHaveBeenCalledWith('MINORI')
  })
})
