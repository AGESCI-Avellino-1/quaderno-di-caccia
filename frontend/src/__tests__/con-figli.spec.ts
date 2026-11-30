import { describe, expect, it } from 'vitest'

import { coincide, conFigli, opzioniDa } from '@/components/sceltaDaElenco'

// DEC-448
describe('conFigli', () => {
  it('mette i figli attivi tra parentesi, e si cercano anche per loro', () => {
    expect(conFigli('Mario Rossi', ['Giulia', 'Luca'])).toBe('Mario Rossi (Giulia, Luca)')
    expect(conFigli('Mario Rossi', [])).toBe('Mario Rossi')
    const [genitore] = opzioniDa([{ id: 1, nome: 'Mario', cognome: 'Rossi', figli: ['Giulia'] }])
    expect(genitore!.nome).toBe('Rossi Mario (Giulia)')
    expect(coincide(genitore!, 'giulia')).toBe(true)
  })
})
