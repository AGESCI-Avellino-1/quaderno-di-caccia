/**
 * No field selected by itself when a page opens (DEC-570): on a phone the keyboard would cover
 * the bottom of the page, where the button to update the app is. Nothing in the app asks for the
 * focus, but the phone may give it (seen on an installed app, when it opens or comes back): one
 * that arrives in the first moments, before the person has touched the page or a key, is taken
 * away. Later ones are left alone, also those of a screen reader, which may not touch the screen.
 */
import { onBeforeUnmount, onMounted, type Ref } from 'vue'

export const DURATA_MS = 1500
const GESTI = ['pointerdown', 'touchstart', 'keydown'] as const

export function useNienteTastieraSubito(pagina: Ref<HTMLElement | null>) {
  let fine = 0

  function togli() {
    const attivo = document.activeElement
    if (attivo instanceof HTMLElement && pagina.value?.contains(attivo) && attivo.matches('input'))
      attivo.blur()
  }
  function suFocus() {
    if (Date.now() < fine) togli()
  }
  function suGesto() {
    fine = 0
  }
  function ricomincia() {
    if (document.visibilityState !== 'visible') return
    fine = Date.now() + DURATA_MS
  }

  onMounted(() => {
    ricomincia()
    togli()
    document.addEventListener('focusin', suFocus)
    document.addEventListener('visibilitychange', ricomincia)
    for (const gesto of GESTI) document.addEventListener(gesto, suGesto, true)
  })
  onBeforeUnmount(() => {
    document.removeEventListener('focusin', suFocus)
    document.removeEventListener('visibilitychange', ricomincia)
    for (const gesto of GESTI) document.removeEventListener(gesto, suGesto, true)
  })
}
