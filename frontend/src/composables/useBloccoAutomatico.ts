/**
 * Locks the vault after a few minutes without use, or when the app comes back after
 * being in the background for that long (DEC-97).
 */
import { onScopeDispose } from 'vue'
import { useRouter } from 'vue-router'

import { eliminaScadute } from '@/offline/buste'
import { blocca, stato, verificaScadenza } from '@/sicurezza/cassaforte'

export const MINUTI_BLOCCO = 5

export function useBloccoAutomatico() {
  const router = useRouter()
  let ultimaAttivita = Date.now()

  const segna = () => {
    ultimaAttivita = Date.now()
  }
  const controlla = () => {
    if (stato.value !== 'sbloccata') return
    if (Date.now() - ultimaAttivita < MINUTI_BLOCCO * 60_000) return
    blocca()
    alloSblocco()
  }
  const alloSblocco = () => {
    void router.push({ name: 'sblocco', query: { prossima: router.currentRoute.value.fullPath } })
  }
  const visibilita = () => {
    if (document.visibilityState !== 'visible') return
    controlla()
    const aperta = stato.value === 'sbloccata'
    // Left open for days, or with the clock put back meanwhile.
    void verificaScadenza()
      .then(() => {
        if (aperta && stato.value === 'bloccata') alloSblocco()
      })
      .catch(() => {})
    // Left open past the last day of an outing: the envelope goes all the same (DEC-595).
    void eliminaScadute().catch(() => {})
  }

  const eventi = ['pointerdown', 'keydown', 'scroll'] as const
  for (const evento of eventi) window.addEventListener(evento, segna, { passive: true })
  document.addEventListener('visibilitychange', visibilita)
  const timer = window.setInterval(controlla, 15_000)

  onScopeDispose(() => {
    for (const evento of eventi) window.removeEventListener(evento, segna)
    document.removeEventListener('visibilitychange', visibilita)
    window.clearInterval(timer)
  })
}
