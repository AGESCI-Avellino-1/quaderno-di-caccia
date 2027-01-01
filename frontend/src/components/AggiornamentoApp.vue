<script setup lang="ts">
// While the app is in use a new version is installed only when the user agrees, so nobody loses
// a half-filled form at camp; otherwise it updates itself (DEC-609). A version below the minimum
// (DEC-611) keeps the notice until it is updated.
import { computed, ref } from 'vue'

import { aggiornaOra, needRefresh } from '@/pwa/aggiornamento'
import { useSitoStore } from '@/stores/sito'

const sito = useSitoStore()
const troppoVecchia = computed(() => !!sito.sito.da_aggiornare)
const inCorso = ref(false)

async function aggiorna() {
  inCorso.value = true
  try {
    await aggiornaOra()
  } finally {
    inCorso.value = false
  }
}
</script>

<template>
  <div
    v-if="needRefresh || troppoVecchia"
    class="toast show position-fixed bottom-0 end-0 m-5"
    role="alert"
    aria-live="assertive"
  >
    <div class="toast-body d-flex align-items-center gap-3">
      <span v-if="troppoVecchia">
        Questa versione dell'app non va più bene: finisci quello che stai facendo e aggiorna.
      </span>
      <span v-else>È disponibile una nuova versione.</span>
      <button
        type="button"
        class="btn btn-sm btn-solid theme-primary"
        :disabled="inCorso"
        @click="aggiorna"
      >
        Aggiorna
      </button>
      <button
        v-if="!troppoVecchia"
        type="button"
        class="btn btn-sm btn-link"
        @click="needRefresh = false"
      >
        Più tardi
      </button>
    </div>
  </div>
</template>
