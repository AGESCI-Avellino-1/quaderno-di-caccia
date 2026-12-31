<script setup lang="ts">
import { ref } from 'vue'

import { api } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// The page of the link sent to a new address for the mailing lists: opening it does nothing,
// only the button confirms.
const props = defineProps<{ segreto: string }>()
const { errore, inCorso, esegui } = useErrore()
const fatto = ref(false)

async function conferma() {
  await esegui(async () => {
    await api.confermaIndirizzoListe(props.segreto)
    fatto.value = true
  })
}
</script>

<template>
  <section class="mx-auto" style="max-width: 32rem">
    <h1 class="h4">Mailing list del gruppo</h1>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <div v-if="fatto" class="alert theme-success" role="status">
      <div>
        Indirizzo confermato: da ora le mailing list usano questo. I gruppi si aggiornano entro
        qualche minuto.
      </div>
    </div>
    <template v-else>
      <p>
        L'indirizzo email su cui hai ricevuto il link è stato indicato per le mailing list del
        gruppo scout. Confermi di volerle ricevere lì?
      </p>
      <p class="small fg-2">Se non ne sai niente chiudi la pagina: l'indirizzo non sarà usato.</p>
      <button
        type="button"
        class="btn btn-solid theme-primary"
        :disabled="inCorso"
        @click="conferma"
      >
        Conferma
      </button>
    </template>
  </section>
</template>
