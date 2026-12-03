import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import CategorieSitoShop from '@/components/CategorieSitoShop.vue'

import { risposta } from './aiuti'

// The site's categories the group reads (DEC-509): Uniforme and Distintivi always on, the
// others switched on with their tab.
const ELENCO = [
  { codice: 363, nome: 'Abbigliamento', livello: 0, attiva: true, categoria: 'ABBIGLIAMENTO' },
  { codice: 339, nome: 'Scout', livello: 0, attiva: false, categoria: 'ALTRO' },
  { codice: 340, nome: 'Uniforme Scout AGESCI', livello: 1, attiva: true, categoria: 'UNIFORME' },
  { codice: 355, nome: 'Abbigliamento Scout', livello: 1, attiva: false, categoria: 'ALTRO' },
].map((c) => ({
  codice_sito: c.codice,
  nome: c.nome,
  genitore: null,
  livello: c.livello,
  attiva: c.attiva,
  categoria: c.categoria,
  fissa: c.codice === 340,
  sul_sito: true,
  compresa_in: '',
}))

describe('Categorie lette dal sito', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('keeps the fixed ones on and switches on another with its tab', async () => {
    const chiamate: { url: string; metodo: string; corpo: unknown }[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init?: RequestInit) => {
        chiamate.push({
          url,
          metodo: init?.method ?? 'GET',
          corpo: init?.body ? JSON.parse(String(init.body)) : null,
        })
        return risposta(200, ELENCO)
      }),
    )
    const vista = mount(CategorieSitoShop)
    await flushPromises()
    expect(vista.text()).toContain('Accese: Abbigliamento, Uniforme Scout AGESCI.')
    expect(vista.get('#categoria-sito-340').attributes('disabled')).toBeDefined()
    expect(vista.text()).toContain('sempre letta')
    await vista.get('#categoria-sito-355').setValue(true)
    await flushPromises()
    expect(chiamate.at(-1)).toEqual({
      url: '/api/v1/scoutshop/categorie-sito/355',
      metodo: 'PUT',
      corpo: { attiva: true, categoria: 'ALTRO' },
    })
  })
})
