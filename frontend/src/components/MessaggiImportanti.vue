<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api, type MessaggioImportante } from '@/api/qdc'
import { stato } from '@/sicurezza/cassaforte'
import { useSessioneStore } from '@/stores/sessione'

// The news that ask to do something (DEC-610): all together, once logged in and unlocked,
// until «Ho capito». Online only: without an answer nothing shows.
const SENZA_MESSAGGI = new Set(['accesso', 'sblocco', 'protezione'])

const sessione = useSessioneStore()
const route = useRoute()
const router = useRouter()

const finestra = ref<HTMLDialogElement | null>(null)
const messaggi = ref<MessaggioImportante[]>([])
/** The accounts already asked for since the page was loaded. */
const chiesti = new Set<string>()

const account = computed(() => sessione.profilo?.email ?? null)
const momentoGiusto = computed(
  () =>
    !!sessione.profilo &&
    !sessione.profilo.impersonazione &&
    stato.value !== 'bloccata' &&
    !!route.name &&
    !SENZA_MESSAGGI.has(String(route.name)),
)
const daMostrare = computed(() => momentoGiusto.value && messaggi.value.length > 0)

// Another account: what was read for the previous one is not shown to it.
watch(account, () => (messaggi.value = []))

watch(
  [momentoGiusto, account],
  async ([pronto, email]) => {
    if (!pronto || !email || chiesti.has(email)) return
    chiesti.add(email)
    try {
      const letti = await api.messaggi()
      if (account.value === email) messaggi.value = letti
    } catch {
      // No network or no answer: they come at the next start.
    }
  },
  { immediate: true },
)

function mostra() {
  if (daMostrare.value && !finestra.value?.open) finestra.value?.showModal()
}
// Closed while the app is locked, and opened again after.
watch(
  daMostrare,
  (si) => {
    if (si) mostra()
    else if (finestra.value?.open) finestra.value.close()
  },
  { flush: 'post' },
)

/** Closes at once; a mark that does not arrive brings the message back at the next start. */
function capito() {
  const letti = messaggi.value
  messaggi.value = []
  finestra.value?.close()
  for (const m of letti) void api.messaggioLetto(m.codice).catch(() => {})
}

function vai(link: string) {
  capito()
  void router.push(link)
}
</script>

<template>
  <!-- Esc does not close it; a browser that closes it anyway finds it open again. -->
  <dialog ref="finestra" class="dialog" aria-labelledby="da-sapere" @cancel.prevent @close="mostra">
    <div class="dialog-body">
      <h2 id="da-sapere" class="h5">Da sapere</h2>
      <section v-for="m in messaggi" :key="m.codice" class="mb-5" data-messaggio>
        <h3 class="h6">{{ m.titolo }}</h3>
        <p class="qdc-testo-messaggio mb-3">{{ m.testo }}</p>
        <button
          v-if="m.link"
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          data-collegamento
          @click="vai(m.link)"
        >
          {{ m.testo_link || 'Apri' }}
        </button>
      </section>
      <button type="button" class="btn btn-solid theme-primary" data-capito @click="capito">
        Ho capito
      </button>
    </div>
  </dialog>
</template>

<style scoped>
.qdc-testo-messaggio {
  white-space: pre-line;
}
</style>
