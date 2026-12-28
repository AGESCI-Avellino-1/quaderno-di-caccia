<script setup lang="ts">
import { onScopeDispose, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

// What was changed on a page and not saved yet (DEC-562): a bar that stays at the bottom, and a
// question before leaving. Put it last in the page, so the bar sticks to the bottom.
const props = defineProps<{
  /** Something is not saved. */
  presenti: boolean
  /** The save button's words. */
  pulsante: string
  /** Saves; false when it did not work, and then the page stays. */
  salva: () => Promise<boolean>
  inCorso?: boolean
  errore?: string | null
}>()

const finestra = ref<HTMLDialogElement | null>(null)
let rispondi: ((esci: boolean) => void) | null = null

// The lock after inactivity, a wiped device and the login never wait for an answer.
const SENZA_CHIEDERE = new Set(['sblocco', 'accesso', 'protezione'])

function chiedi(): Promise<boolean> {
  rispondi?.(false)
  finestra.value?.showModal()
  return new Promise((risolvi) => (rispondi = risolvi))
}
function chiudi(esci: boolean) {
  const risposta = rispondi
  rispondi = null
  finestra.value?.close()
  risposta?.(esci)
}
async function salvaEdEsci() {
  chiudi(await props.salva())
}

const router = useRouter() as ReturnType<typeof useRouter> | undefined
const togli = router?.beforeEach((verso, da) => {
  // Only the query changed (a group opened): the same page.
  if (!props.presenti || verso.path === da.path) return true
  if (SENZA_CHIEDERE.has(String(verso.name))) return true
  return chiedi()
})

// Closing or reloading the page: the browser asks with its own words.
const suChiusura = (evento: Event) => evento.preventDefault()
watch(
  () => props.presenti,
  (presenti) => {
    if (presenti) window.addEventListener('beforeunload', suChiusura)
    else window.removeEventListener('beforeunload', suChiusura)
  },
  { immediate: true },
)
onScopeDispose(() => {
  togli?.()
  window.removeEventListener('beforeunload', suChiusura)
})
</script>

<template>
  <div v-if="presenti" class="qdc-non-salvate" role="status" data-non-salvate>
    <div v-if="errore" class="small fg-danger mb-1">{{ errore }}</div>
    <div class="d-flex flex-wrap align-items-center justify-content-between gap-3">
      <span class="small fw-bold">Modifiche non salvate</span>
      <button
        type="button"
        class="btn btn-sm btn-solid theme-primary"
        :disabled="inCorso"
        @click="salva"
      >
        {{ pulsante }}
      </button>
    </div>
  </div>
  <dialog
    ref="finestra"
    class="dialog"
    aria-labelledby="non-salvate"
    @cancel.prevent="chiudi(false)"
  >
    <div class="dialog-body">
      <h2 id="non-salvate" class="h5">Modifiche non salvate</h2>
      <p>Se esci adesso, quello che hai segnato in questa pagina si perde.</p>
      <div class="d-flex flex-column gap-3">
        <button
          type="button"
          class="btn btn-solid theme-primary"
          :disabled="inCorso"
          @click="salvaEdEsci"
        >
          Salva ed esci
        </button>
        <button type="button" class="btn btn-outline theme-danger" @click="chiudi(true)">
          Esci senza salvare
        </button>
        <button type="button" class="btn btn-outline" @click="chiudi(false)">Resta</button>
      </div>
    </div>
  </dialog>
</template>
