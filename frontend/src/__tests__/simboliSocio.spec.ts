import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import SimboliSocio from '@/components/SimboliSocio.vue'

// DEC-526: flame, CSQ and VCSQ by the names, named for screen readers.
describe('simboli accanto al nome', () => {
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
