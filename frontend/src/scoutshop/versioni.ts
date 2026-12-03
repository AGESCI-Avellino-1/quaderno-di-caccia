import type { ArticoloShop } from '@/api/qdc'

/** What a family chooses of a generic item (DEC-505): one of its versions and, if it has
 * them, a size. The menu's value is «id|taglia». */
export interface Scelta {
  articolo: ArticoloShop
  taglia: string
  prezzo: number
}

export const valoreDi = (articolo: ArticoloShop, taglia = '') => `${articolo.id}|${taglia}`

/** The version of text only of a generic item (DEC-508): bought elsewhere, nothing to ask. */
export const ALTERNATIVA = 'testo|'

export function daValore(versioni: ArticoloShop[], valore: string): Scelta | null {
  const [id, ...resto] = valore.split('|')
  const articolo = versioni.find((a) => String(a.id) === id)
  if (!articolo) return null
  const taglia = resto.join('|')
  const prezzo = articolo.taglie.length
    ? articolo.taglie.find((t) => t.taglia === taglia)?.prezzo
    : articolo.prezzo
  return prezzo ? { articolo, taglia, prezzo: Number(prezzo) } : null
}

/** Sold out or no longer on the catalog: not to choose. */
export const esaurito = (a: ArticoloShop) =>
  !a.attivo || (a.taglie.length ? a.taglie.every((t) => !t.disponibile) : !a.disponibile)

/** The value already chosen when there is nothing to choose: one version without sizes and
 * no version of text only. */
export const sceltaUnica = (versioni: ArticoloShop[], alternativa = '') =>
  !alternativa && versioni.length === 1 && !versioni[0]!.taglie.length ? valoreDi(versioni[0]!) : ''

const prezzi = (versioni: ArticoloShop[]) =>
  versioni.flatMap((a) =>
    a.taglie.length ? a.taglie.map((t) => Number(t.prezzo)) : a.prezzo ? [Number(a.prezzo)] : [],
  )

/** The lowest price among the versions, for «da 25,90 €». */
export function prezzoMinimo(versioni: ArticoloShop[]): number | null {
  const tutti = prezzi(versioni)
  return tutti.length ? Math.min(...tutti) : null
}

/** One price for every version and size: no «da». */
export const prezzoUnico = (versioni: ArticoloShop[]) => new Set(prezzi(versioni)).size <= 1
