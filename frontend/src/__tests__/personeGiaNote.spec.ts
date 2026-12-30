import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { api, type PersonaTrovata, type RichiestaIscrizione } from '@/api/qdc'
import PersoneGiaNote from '@/components/PersoneGiaNote.vue'

const trovata: PersonaTrovata = {
  ruolo: 'GENITORE',
  persona_id: 7,
  nome: 'Greta',
  cognome: 'Prova',
  data_nascita: '1990-01-05',
  capo: true,
  unita: ['Comunità Capi'],
  genitori: [],
  dati_diversi: true,
  collegata: false,
  collegabile: false,
}
const monta = (t: Partial<PersonaTrovata>[], stato = 'IN_ATTESA') =>
  mount(PersoneGiaNote, {
    props: {
      richiesta: {
        id: 3,
        stato,
        trovate: t.map((x) => ({ ...trovata, ...x })),
      } as RichiestaIscrizione,
    },
    global: { stubs: { RouterLink: RouterLinkStub } },
  })

beforeEach(() => vi.restoreAllMocks())

describe('people of a registration already in the app', () => {
  it('shows nothing when nobody was found', () => {
    expect(monta([]).find('.alert').exists()).toBe(false)
  })

  it('says who was found and that the written data differ', () => {
    const pagina = monta([{}])
    expect(pagina.text()).toContain('Greta Prova')
    expect(pagina.text()).toContain('capo del gruppo')
    expect(pagina.text()).toContain('sono diversi')
    expect(pagina.find('button').exists()).toBe(false)
  })

  it('links the parent once accepted', async () => {
    const collega = vi
      .spyOn(api, 'collegaGenitoreIscrizione')
      .mockResolvedValue({ id: 3 } as RichiestaIscrizione)
    const pagina = monta([{ collegabile: true }], 'APPROVATA')
    await pagina.find('button').trigger('click')
    await flushPromises()
    expect(collega).toHaveBeenCalledWith(3, 'GENITORE')
    expect(pagina.emitted('cambiata')).toHaveLength(1)
  })
})
