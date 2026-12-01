import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { Impostazioni } from '@/api/qdc'
import TestiTribu from '@/components/TestiTribu.vue'

const json = (dati: unknown) =>
  new Response(JSON.stringify(dati), { headers: { 'Content-Type': 'application/json' } })

afterEach(() => vi.unstubAllGlobals())

// DEC-454: what the ragazzi read next to a totem, chosen by the capigruppo.
describe('TestiTribu', () => {
  it('sends the name chosen with the description', async () => {
    const corpi: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: string, opzioni?: RequestInit) => {
        corpi.push(JSON.parse(opzioni!.body as string))
        return json({ descrizione_tribu: 'Testo', nome_in_tribu: 'NOME' })
      }),
    )
    const impostazioni = {
      descrizione_tribu: 'Testo',
      descrizione_tribu_base: 'Base',
      nome_in_tribu: 'NIENTE',
    } as Impostazioni
    const testi = mount(TestiTribu, { props: { impostazioni } })
    expect((testi.get('#tribu-nome-NIENTE').element as HTMLInputElement).checked).toBe(true)
    await testi.get('#tribu-nome-NOME').setValue(true)
    await testi.get('form').trigger('submit')
    await flushPromises()
    expect(corpi).toEqual([{ descrizione: 'Testo', nome_in_tribu: 'NOME' }])
    expect(testi.text()).toContain('Salvato.')
  })
})
