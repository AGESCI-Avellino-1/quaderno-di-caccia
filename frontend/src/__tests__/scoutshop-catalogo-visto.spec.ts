import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import CatalogoShop from '@/components/CatalogoShop.vue'
import { useSessioneStore } from '@/stores/sessione'

import { risposta } from './aiuti'

// The news of the nightly reading (DEC-598): «Visto» switches the number off, adding nothing.
const LETTURA = {
  id: 7,
  avviato_il: '2026-12-31T03:10:00Z',
  finito: true,
  errore: '',
  applicato: false,
  automatico: true,
  primo: false,
  da_vedere: 2,
  a_mano: ['Camicia uniforme'],
  nuovi: [{ nome: 'Fischietto', categoria: 'ALTRO', prezzo: '3.00', taglie: [] }],
  prezzi: [],
  esauriti: [],
  tolti: [],
}

describe('Novità del catalogo ScoutShop', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('marks the news as seen and refreshes the menu', async () => {
    const chiamate: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init?: RequestInit) => {
        chiamate.push(`${init?.method ?? 'GET'} ${url}`)
        if (url.endsWith('/visto')) return risposta(200, { ...LETTURA, da_vedere: 0 })
        if (url === '/api/v1/scoutshop/aggiornamento') return risposta(200, LETTURA)
        return risposta(200, [])
      }),
    )
    const carica = vi.spyOn(useSessioneStore(), 'carica').mockResolvedValue(undefined as never)
    const vista = mount(CatalogoShop)
    await flushPromises()
    expect(vista.text()).toContain('Corretti a mano e cambiati sul sito (1)')
    expect(vista.text()).not.toContain('Nulla: il catalogo è già come il sito')
    const visto = () => vista.findAll('button').find((b) => b.text() === 'Visto')
    await visto()!.trigger('click')
    await flushPromises()
    expect(chiamate).toContain('POST /api/v1/scoutshop/aggiornamento/7/visto')
    expect(carica).toHaveBeenCalled()
    expect(visto()).toBeUndefined()
    // Still there to be added later.
    expect(vista.text()).toContain('Articoli nuovi (1)')
    expect(vista.findAll('button').some((b) => b.text() === 'Applica')).toBe(true)
  })
})
