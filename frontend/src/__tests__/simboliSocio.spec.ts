import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import type { Profilo } from '@/api/qdc'
import SimboliSocio from '@/components/SimboliSocio.vue'
import { useSessioneStore } from '@/stores/sessione'

// DEC-526: flame, CSQ and VCSQ by the names, named for screen readers.
describe('simboli accanto al nome', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('la barretta al posto della stella, se c’è la sua immagine e si carica', async () => {
    useSessioneStore().profilo = { barrette: { csq: '/a.webp' } } as unknown as Profilo
    const csq = mount(SimboliSocio, { props: { simboli: ['csq'] } })
    expect(csq.find('img').attributes('src')).toBe('/a.webp')
    expect(csq.find('svg').exists()).toBe(false)
    expect(csq.text()).toContain('(capo squadriglia)')
    const vice = mount(SimboliSocio, { props: { simboli: ['vcsq'] } })
    expect(vice.find('svg.bi-star-half').exists()).toBe(true)
    await csq.find('img').trigger('error')
    expect(csq.find('svg.bi-star-fill').exists()).toBe(true)
  })

  it('mostra fiamma e stelle con il loro nome', () => {
    const pagina = mount(SimboliSocio, { props: { simboli: ['fiamma', 'csq'] } })
    const simboli = pagina.findAll('.simbolo-socio')
    expect(simboli.map((s) => s.attributes('title'))).toEqual([
      'fiamma del reparto',
      'capo squadriglia',
    ])
    expect(pagina.text()).toContain('(capo squadriglia)')
    expect(pagina.find('svg.bi-fire').exists()).toBe(true)
    expect(pagina.find('svg.bi-star-fill').exists()).toBe(true)
  })

  it('il vice ha la mezza stella; niente per chi non ha simboli', () => {
    expect(
      mount(SimboliSocio, { props: { simboli: ['vcsq'] } })
        .find('svg.bi-star-half')
        .exists(),
    ).toBe(true)
    expect(mount(SimboliSocio, { props: { simboli: undefined } }).html()).not.toContain('svg')
    expect(mount(SimboliSocio, { props: { simboli: ['altro'] } }).html()).not.toContain('svg')
  })
})
