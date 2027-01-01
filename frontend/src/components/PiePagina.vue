<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { aggiornaOra, needRefresh, versioneInferiore } from '@/pwa/aggiornamento'
import { useSitoStore } from '@/stores/sito'

// The group's line (optional, with placeholders) above the fixed one (DEC-247). Above it, for
// everyone once logged in, the button when the server is ahead of this copy (DEC-380).
const sito = useSitoStore()
// One notice at a time (DEC-424): while the browser's own one is shown (AggiornamentoApp), this
// line waits; after «Più tardi» it comes back, the way to update later.
const daAggiornare = computed(
  () =>
    !needRefresh.value &&
    !sito.sito.da_aggiornare &&
    versioneInferiore(__VERSIONE_APP__, sito.versioneServer),
)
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
  <footer class="qdc-piede small fg-2 text-center py-3">
    <div class="container">
      <p v-if="daAggiornare" class="mb-1">
        È disponibile la versione v{{ sito.versioneServer }}.
        <button
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="inCorso"
          @click="aggiorna"
        >
          Aggiorna
        </button>
      </p>
      <p v-if="sito.rigaPiede" class="mb-1">{{ sito.rigaPiede }}</p>
      <p class="mb-0">
        <RouterLink to="/privacy">Privacy policy</RouterLink> ·
        <RouterLink to="/termini">Termini e condizioni</RouterLink> ·
        <RouterLink to="/informazioni">Informazioni</RouterLink> · Sviluppato da
        <a href="https://bruand81.it" target="_blank" rel="noopener">Andrea Bruno</a> e distribuito
        con licenza MIT
      </p>
    </div>
  </footer>
</template>
