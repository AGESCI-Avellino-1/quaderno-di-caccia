import { describe, expect, it } from 'vitest'

import { descriviTaglie, ordinaTaglie, prezzoDa } from '@/scoutshop/taglie'

const t = (taglia: string, prezzo: string, disponibile = true) => ({ taglia, prezzo, disponibile })

describe('taglie dello ScoutShop', () => {
  it('ordina numeri, poi lettere, poi il resto', () => {
    const ordinate = ordinaTaglie([
      t('62', '1'),
      t('L', '1'),
      t('42', '1'),
      t('Unica', '1'),
      t('XS', '1'),
    ])
    expect(ordinate.map((x) => x.taglia)).toEqual(['42', '62', 'XS', 'L', 'Unica'])
  })

  it('raggruppa le taglie con lo stesso prezzo', () => {
    const testo = descriviTaglie([
      t('50', '38.50'),
      t('62', '39.80'),
      t('42', '37.80'),
      t('52', '38.50', false),
      t('44', '37.80'),
    ])
    expect(testo).toBe('42–44: 37,80 € · 50–52: 38,50 € (52 esaurita) · 62: 39,80 €')
  })

  it('il prezzo di una card', () => {
    expect(prezzoDa({ prezzo: '1.60', taglie: [] })).toBe('1,60 €')
    expect(prezzoDa({ prezzo: null, taglie: [t('S', '25'), t('M', '25')] })).toBe('25,00 €')
    expect(prezzoDa({ prezzo: null, taglie: [t('S', '25'), t('M', '27')] })).toBe('da 25,00 €')
  })
})
