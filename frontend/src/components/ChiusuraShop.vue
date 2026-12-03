<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api, type ChiusuraShop } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// Closing the ScoutShop for an update (DEC-504), for who manages it: the staffs and the
// capigruppo keep using it; the families see a message and their own requests. Reopened only
// by hand.
const emit = defineEmits<{ cambiata: [] }>()
const { errore, inCorso, esegui } = useErrore()
const stato = ref<ChiusuraShop | null>(null)
const apri = ref(false)
const nota = ref('')

onMounted(async () => {
  stato.value = (await esegui(() => api.chiusuraShop())) ?? null
})
async function cambia(chiuso: boolean) {
  const fatto = await esegui(() => api.salvaChiusuraShop(chiuso, nota.value))
  if (!fatto) return
  stato.value = fatto
  apri.value = false
  nota.value = ''
  emit('cambiata')
}
const quando = (iso: string) =>
  new Date(iso).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' })
</script>

<template>
  <div v-if="stato" class="mb-5">
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="stato.chiuso" class="alert theme-warning small" role="status">
      <div>
        <strong>Lo ScoutShop è chiuso per le famiglie</strong
        ><template v-if="stato.chiuso_il">
          dal {{ quando(stato.chiuso_il)
          }}<template v-if="stato.chiuso_da"> ({{ stato.chiuso_da }})</template></template
        >: vedono il messaggio e le loro richieste, non possono farne di nuove.
        <template v-if="stato.nota"> Nota: «{{ stato.nota }}».</template>
        <button
          type="button"
          class="btn btn-sm btn-solid theme-primary ms-1"
          :disabled="inCorso"
          @click="cambia(false)"
        >
          Riapri
        </button>
      </div>
    </div>
    <template v-else>
      <button
        v-if="!apri"
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        @click="apri = true"
      >
        Chiudi per aggiornamento…
      </button>
      <form v-else class="card card-body" @submit.prevent="cambia(true)">
        <p class="form-text mt-0">
          Mentre aggiorni il catalogo, prepari i kit o gestisci gli ordini: tu e gli altri dello
          staff continuate a usarlo; le famiglie vedono «Lo ScoutShop è chiuso per aggiornamento:
          riapre a breve.» e le loro richieste. Si riapre a mano.
        </p>
        <label class="form-label small" for="chiusura-nota"
          >Nota per le famiglie (facoltativa)</label
        >
        <input
          id="chiusura-nota"
          v-model="nota"
          maxlength="300"
          class="form-control form-control-sm"
          placeholder="Riapre lunedì: stiamo preparando i kit"
        />
        <div class="d-flex flex-wrap gap-3 mt-3">
          <button type="submit" class="btn btn-sm btn-solid theme-warning" :disabled="inCorso">
            Chiudi lo ScoutShop
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="apri = false">
            Lascia stare
          </button>
        </div>
      </form>
    </template>
  </div>
</template>
