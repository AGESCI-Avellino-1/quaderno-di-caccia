import { describe, expect, it } from 'vitest'

import { misura } from '@/components/allegatiVerbale'

const KB = 1024
const MB = 1024 ** 2
const GB = 1024 ** 3

describe('misura di un file', () => {
  it('zero byte sono 0 KB', () => {
    expect(misura(0)).toBe('0 KB')
  })

  it('i KB si arrotondano per eccesso', () => {
    expect(misura(1)).toBe('1 KB')
    expect(misura(KB)).toBe('1 KB')
    expect(misura(KB + 1)).toBe('2 KB')
  })

  it('i MB si arrotondano per eccesso', () => {
    expect(misura(MB + 1)).toBe('2 MB')
    expect(misura(20 * MB)).toBe('20 MB')
    expect(misura(20 * MB + 1)).toBe('21 MB')
  })

  it('i GB hanno un decimale, con la virgola', () => {
    expect(misura(1.5 * GB)).toBe('1,5 GB')
    expect(misura(2 * GB)).toBe('2,0 GB')
    expect(misura(10.5 * GB)).toBe('10,5 GB')
  })

  // The unit is chosen before rounding: one byte less still reads 1024 of the smaller unit
  it('da 1 MB esatto si passa ai MB, un byte prima no', () => {
    expect(misura(MB - 1)).toBe('1024 KB')
    expect(misura(MB)).toBe('1 MB')
  })

  it('da 1 GB esatto si passa ai GB, un byte prima no', () => {
    expect(misura(GB - 1)).toBe('1024 MB')
    expect(misura(GB)).toBe('1,0 GB')
  })
})
