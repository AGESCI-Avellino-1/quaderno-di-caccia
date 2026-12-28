import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import SentieroSquadrigliaView from '@/views/SentieroSquadrigliaView.vue'

import { risposta } from './aiuti'

// The Sentiero of the patrol's members, for their CSQ (DEC-564).
beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

it('ogni nome porta al suo Sentiero, con tappa, impegni e specialità', async () => {
  const riga = { sentiero_aperto: true, tappa: 'Competenza', immagine: '', specialita: 2 }
  const ragazzi = [
    { ...riga, persona_id: 1, persona: 'Ada Verdi', impegni_in_corso: 1 },
    { ...riga, persona_id: 2, persona: 'Ugo Abete', impegni_in_corso: 0, sentiero_aperto: false },
  ]
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => risposta(200, [{ squadriglia_id: 4, squadriglia: 'Pantere', ragazzi }])),
  )
  const w = mount(SentieroSquadrigliaView, {
    global: { stubs: { RouterLink: RouterLinkStub } },
  })
  await flushPromises()
  const link = w.findAllComponents(RouterLinkStub)
  expect(link.map((l) => l.props('to'))).toEqual(['/persone/1/sentiero', '/persone/2/sentiero'])
  expect(link[0]!.text()).toContain('Competenza')
  expect(link[0]!.text()).toContain('1 impegno in corso')
  expect(link[0]!.text()).toContain('2 specialità')
  expect(link[1]!.text()).toContain('percorso da aprire')
  expect(w.text()).not.toMatch(/progressione/i)
})
