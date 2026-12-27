import type { PersonaListe } from '@/api/qdc'

/** Where a person stands in a mailing list (DEC-558), in words. */
export const STATI_LISTA: Record<PersonaListe['liste'][number]['stato'], string> = {
  DA_CONFERMARE: 'Mailing list ancora da confermare',
  DENTRO: 'Nel gruppo',
  IN_ARRIVO: 'Entra al prossimo aggiornamento',
  USCITO: 'Fuori per sua scelta',
  RIFIUTATO: 'Google non accetta questo indirizzo',
  SENZA_INDIRIZZO: 'Manca un indirizzo email',
}
