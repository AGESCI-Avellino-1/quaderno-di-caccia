/**
 * Updates the app while it is locked (DEC-609): on a phone it may stay open in the background for
 * days and never start again. Not on the login page, where a code may be on its way by email.
 * Says to the other tabs when the app is in use here.
 */
import { onScopeDispose, watch } from 'vue'
import type { Router } from 'vue-router'

import { aggiornaDaSola, segnaInUso } from '@/pwa/aggiornamentoAutomatico'
import { stato } from '@/sicurezza/cassaforte'
import { useSessioneStore } from '@/stores/sessione'

export function useAggiornamentoAutomatico(router: Router): void {
  const sessione = useSessioneStore()
  const bloccata = () => stato.value === 'bloccata' && router.currentRoute.value.name === 'sblocco'
  const controlla = () => {
    if (bloccata() && document.visibilityState === 'visible') void aggiornaDaSola(bloccata)
  }
  watch(() => router.currentRoute.value.name, controlla)
  document.addEventListener('visibilitychange', controlla)
  watch(
    () => sessione.autenticato && stato.value !== 'bloccata',
    (inUso) => segnaInUso(inUso),
    { immediate: true },
  )
  onScopeDispose(() => document.removeEventListener('visibilitychange', controlla))
}
