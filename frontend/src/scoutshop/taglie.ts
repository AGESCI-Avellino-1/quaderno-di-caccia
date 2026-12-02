// Sizes and prices of a ScoutShop item, readable (DEC-496): in order (numbers growing, then
// XXS…XXXL, then the rest), sizes with the same price joined in a range.
import { euro, type TagliaShop } from '@/api/qdc'

const LETTERE = ['XXS', 'XS', 'S', 'M', 'L', 'XL', 'XXL', '2XL', 'XXXL', '3XL', '4XL']

function chiave(taglia: string): [number, number, string] {
  const testo = taglia.trim().toUpperCase()
  const numero = /^\d+([.,]\d+)?/.exec(testo)
  if (numero) return [0, Number(numero[0].replace(',', '.')), testo]
  const lettera = LETTERE.indexOf(testo)
  if (lettera >= 0) return [1, lettera, testo]
  return [2, 0, testo]
}

export function ordinaTaglie<T extends { taglia: string }>(taglie: T[]): T[] {
  return [...taglie].sort((a, b) => {
    const [ga, na, ta] = chiave(a.taglia)
    const [gb, nb, tb] = chiave(b.taglia)
    return ga - gb || na - nb || ta.localeCompare(tb, 'it')
  })
}

/** «42–48: 37,80 € · 50–54: 38,50 € (52 esaurita)». */
export function descriviTaglie(taglie: TagliaShop[]): string {
  const gruppi: TagliaShop[][] = []
  for (const t of ordinaTaglie(taglie)) {
    const ultimo = gruppi.at(-1)
    if (ultimo && Number(ultimo[0]!.prezzo) === Number(t.prezzo)) ultimo.push(t)
    else gruppi.push([t])
  }
  return gruppi
    .map((g) => {
      const nomi = g.length > 1 ? `${g[0]!.taglia}–${g.at(-1)!.taglia}` : g[0]!.taglia
      const esaurite = g.filter((t) => !t.disponibile).map((t) => t.taglia)
      const nota = esaurite.length
        ? ` (${esaurite.join(', ')} ${esaurite.length > 1 ? 'esaurite' : 'esaurita'})`
        : ''
      return `${nomi}: ${euro(g[0]!.prezzo)}${nota}`
    })
    .join(' · ')
}

/** The price on a card: one price, or «da 37,80 €» when sizes cost differently. */
export function prezzoDa(articolo: { prezzo: string | null; taglie: TagliaShop[] }): string {
  if (!articolo.taglie.length) return euro(articolo.prezzo ?? '0')
  const prezzi = articolo.taglie.map((t) => Number(t.prezzo))
  const minimo = Math.min(...prezzi)
  return minimo === Math.max(...prezzi) ? euro(minimo) : `da ${euro(minimo)}`
}
