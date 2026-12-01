import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { ElencoVerbali } from '@/api/qdc'
import VerbaliView from '@/views/VerbaliView.vue'

import { risposta } from './aiuti'

// DEC-460
const elenco = (anno: number): ElencoVerbali => ({
  anno,
  anni: [
    { anno: 2027, etichetta: '2026/27' },
    { anno: 2026, etichetta: '2025/26' },
  ],
  righe:
    anno === 2027
      ? [
          {
            evento_id: 3,
            titolo: 'Squadriglia Aquile',
            inizio: '2026-11-20T15:00:00Z',
            tipo: 'SQUADRIGLIA',
            tipo_nome: 'Squadriglia',
            stato: 'BOZZA',
            collegati: [],
          },
          {
            evento_id: 2,
            titolo: 'Assemblea',
            inizio: '2026-11-10T18:00:00Z',
            tipo: 'SOCI',
            tipo_nome: 'Assemblea dei soci',
            stato: 'DEFINITIVO',
            collegati: [{ tipo: 'BILANCIO', nome: 'Bilancio', stato: 'DEFINITIVO' }],
          },
          {
            evento_id: 1,
            titolo: 'Comunità capi',
            inizio: '2026-11-05T19:00:00Z',
            tipo: 'COCA',
            tipo_nome: 'Comunità capi',
            stato: 'DA_FARE',
            collegati: [],
          },
        ]
      : [],
})

afterEach(() => vi.unstubAllGlobals())

describe('the Verbali page', () => {
  it('groups by type of meeting, Co.Ca. first, and changes year', async () => {
    const chiamate: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => {
        chiamate.push(url)
        return risposta(200, elenco(url.includes('anno=2026') ? 2026 : 2027))
      }),
    )
    const pagina = mount(VerbaliView, { global: { stubs: { RouterLink: RouterLinkStub } } })
    await flushPromises()
    expect(chiamate).toEqual(['/api/v1/verbali'])
    expect(pagina.findAll('h2').map((h) => h.text())).toEqual([
      'Comunità capi',
      'Squadriglia',
      'Assemblea dei soci',
    ])
    expect(pagina.text()).toContain('Da scrivere')
    expect(pagina.text()).toContain('Bozza')
    // A PDF only for definitive minutes, the linked ones too.
    const pdf = pagina
      .findAll('a')
      .filter((a) => a.text() === 'PDF')
      .map((a) => a.attributes('href'))
    expect(pdf).toEqual([
      '/api/v1/eventi/2/verbale.pdf',
      '/api/v1/eventi/2/verbali-collegati/BILANCIO.pdf',
    ])
    await pagina.get('select').setValue('2026')
    await flushPromises()
    expect(chiamate.at(-1)).toBe('/api/v1/verbali?anno=2026')
    expect(pagina.text()).toContain("Nessun verbale in quest'anno.")
  })
})
