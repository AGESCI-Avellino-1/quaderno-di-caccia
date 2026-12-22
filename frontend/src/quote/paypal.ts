/**
 * What is added so that `importo` reaches the group whole after PayPal's fee (DEC-533), in
 * cents: (importo + fixed) / (1 - percentage), up to the next cent. Only to show it while the
 * family chooses the fees: the amount asked for is the server's.
 */
/** The group's rule for the extra, as with the PayPal link (DEC-539). */
export interface RegolaPaypal {
  tipo: string
  valore?: string | null
  fasce?: { fino_a: string | null; quota: string }[]
}

/**
 * The extra of the group's rule on `importo`, as the server computes it
 * (`modi_pagamento.maggiorazione_paypal`): only to show it while the family chooses.
 */
export function maggiorazionePaypal(importo: number, regola: RegolaPaypal): number {
  const centesimi = Math.round(importo * 100)
  if (centesimi <= 0 || regola.tipo === 'NESSUNA') return 0
  const valore = Math.round(Number(regola.valore ?? 0) * 100)
  if (regola.tipo === 'FISSA') return valore / 100
  if (regola.tipo === 'PERCENTUALE') return Math.round((centesimi * valore) / 10_000) / 100
  for (const fascia of regola.fasce ?? []) {
    if (fascia.fino_a === null || centesimi <= Math.round(Number(fascia.fino_a) * 100)) {
      return Math.round(Number(fascia.quota) * 100) / 100
    }
  }
  return 0
}

export function quotaPaypal(importo: number, percentuale: string, fissa: string): number {
  const centesimi = Math.round(importo * 100)
  if (centesimi <= 0) return 0
  // Whole numbers: 0.966 is not exact in floating point, and a cent more would show.
  const base = Math.round(Number(percentuale) * 100) // 3.40 % -> 340 of 10,000
  const dovuti = centesimi + Math.round(Number(fissa) * 100)
  const totale = Math.ceil((dovuti * 10_000) / (10_000 - base))
  return (totale - centesimi) / 100
}
