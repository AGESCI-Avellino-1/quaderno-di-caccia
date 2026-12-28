<script setup lang="ts">
import { ref } from 'vue'

import { api, type DettaglioBC, type EsitoBC, type VoceDaIscrivere } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// How the registration on BuonaCaccia went (DEC-565): for a minor admitted or on the waiting
// list it becomes a registration, and the family is told at once.
const props = defineProps<{ voce: VoceDaIscrivere }>()
const emit = defineEmits<{ fatto: [dettaglio: DettaglioBC]; annulla: [] }>()
const { errore, inCorso, esegui } = useErrore()
const oggi = () => new Date().toLocaleDateString('sv')
const esito = ref<EsitoBC>(props.voce.esito || 'AMMESSO')
const il = ref(oggi())

async function salva() {
  const dettaglio = await esegui(() => api.esitoDaIscrivere(props.voce.id, esito.value, il.value))
  if (dettaglio) emit('fatto', dettaglio)
}
</script>

<template>
  <form class="card card-body mt-3" @submit.prevent="salva">
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div class="row g-3">
      <div class="col-12 md:col-6">
        <label class="form-label small" :for="`esito-${voce.id}`">Com'è andata</label>
        <select :id="`esito-${voce.id}`" v-model="esito" class="form-control form-control-sm">
          <option value="AMMESSO">Ammesso</option>
          <option value="IN_ATTESA">In lista d'attesa</option>
          <option value="NON_AMMESSO">Non ammesso</option>
        </select>
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" :for="`esito-il-${voce.id}`">Giorno</label>
        <input
          :id="`esito-il-${voce.id}`"
          v-model="il"
          type="date"
          :max="oggi()"
          class="form-control form-control-sm"
          required
        />
      </div>
    </div>
    <p v-if="voce.minorenne && esito !== 'NON_AMMESSO'" class="small fg-2 mt-3 mb-0">
      L'app registra l'iscrizione e avvisa subito la famiglia con un'email. Il resto (link di
      gestione, liberatoria, quota) lo segue lo staff della sua unità.
    </p>
    <div class="d-flex gap-3 mt-3">
      <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
        Salva l'esito
      </button>
      <button type="button" class="btn btn-sm btn-link" @click="emit('annulla')">Annulla</button>
    </div>
  </form>
</template>
