/**
 * The data on this device were wiped, or another tab changed whose they are (DEC-97): the page
 * loads again, so that what was already read (stores, open pages) does not stay in memory. By
 * then the wipe and the mark of the session still to be closed are saved (offline/db.ts).
 */
import { liveQuery } from 'dexie'
import { onScopeDispose } from 'vue'
import type { Router } from 'vue-router'

import { db } from '@/offline/db'
import {
  EVENTO_CANCELLAZIONE,
  EVENTO_PROTEZIONE_CAMBIATA,
  rileggi,
  type MotivoCancellazione,
} from '@/sicurezza/cassaforte'
import { paginaInterna, riparti } from '@/sicurezza/ripartenza'
import { useSessioneStore } from '@/stores/sessione'

export function useDatiCancellati(router: Router) {
  const sessione = useSessioneStore()
  let daRicaricare = false

  const ricarica = (indirizzo: string) => {
    daRicaricare = true
    riparti(indirizzo)
  }

  const suCancellazione = (evento: Event) => {
    const motivo = (evento as CustomEvent<MotivoCancellazione>).detail
    const qui = router.currentRoute.value
    const accesso = motivo === 'uscita' ? '/accesso' : `/accesso?motivo=${motivo}`
    if (!qui.matched.length) {
      // Wiped at start-up, before any page: nothing was read. The router says why.
      if (motivo !== 'uscita') void router.push(accesso)
      return
    }
    // Another account has just logged in: on to where it was going, not back to the login.
    ricarica(motivo === 'altro_account' ? paginaInterna(qui.query.prossima) : accesso)
  }

  const suCambio = () => {
    const qui = router.currentRoute.value
    // Nobody in and nothing asked: a login being written is not thrown away.
    if (qui.matched.length && (sessione.autenticato || qui.name === 'sblocco')) {
      ricarica(qui.fullPath)
    }
  }

  // Back to a page kept whole by the browser, memory included.
  const suRitorno = (evento: PageTransitionEvent) => {
    if (evento.persisted && daRicaricare) riparti('/')
  }

  window.addEventListener(EVENTO_CANCELLAZIONE, suCancellazione)
  window.addEventListener(EVENTO_PROTEZIONE_CAMBIATA, suCambio)
  window.addEventListener('pageshow', suRitorno)
  // Dexie tells the changes of the other tabs too.
  const configurazione = liveQuery(() => db.protezione.get('config')).subscribe({
    next: () => void rileggi().catch(() => {}),
    error: () => {},
  })
  onScopeDispose(() => {
    window.removeEventListener(EVENTO_CANCELLAZIONE, suCancellazione)
    window.removeEventListener(EVENTO_PROTEZIONE_CAMBIATA, suCambio)
    window.removeEventListener('pageshow', suRitorno)
    configurazione.unsubscribe()
  })
}
