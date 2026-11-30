<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { api, type SenzaPrivacy } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// The members without the privacy in order that this capo follows (DEC-447): the unit
// staff their unit's, the capigruppo everyone; a reminder by email to whom they choose
// (the adult member, or the parents of a minor).
const { errore, inCorso, esegui } = useErrore()
const elenco = ref<SenzaPrivacy[]>([])
const scelti = ref<number[]>([])
const esito = ref('')

async function carica() {
  elenco.value = (await esegui(() => api.senzaPrivacy())) ?? elenco.value
  scelti.value = scelti.value.filter((id) => elenco.value.some((r) => r.persona_id === id))
}
onMounted(carica)

const mancanti = computed(() => elenco.value.filter((r) => r.stato === 'MANCANTE'))

function tutti() {
  scelti.value = mancanti.value.map((r) => r.persona_id)
}

async function promemoria() {
  const fatto = await esegui(() => api.promemoriaPrivacy(scelti.value))
  if (!fatto) return
  esito.value = `Promemoria inviati: ${fatto.inviate}.`
  if (fatto.senza_indirizzo.length) {
    esito.value += ` Senza un indirizzo email: ${fatto.senza_indirizzo.join(', ')}.`
  }
  scelti.value = []
}
</script>

<template>
  <section>
    <h1 class="h4 mb-1">Privacy dei soci</h1>
    <p class="fg-2 small">
      I soci delle tue unità senza la privacy a posto: né compilata su BuonaStrada, né con il modulo
      firmato e verificato. Apri un socio per verificare il modulo o per segnare che l'ha compilata
      su BuonaStrada.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <p v-if="esito" class="alert theme-success small" role="status">{{ esito }}</p>
    <p v-if="!inCorso && !elenco.length" class="fg-2">Tutti i soci hanno la privacy a posto.</p>
    <template v-else>
      <div class="d-flex flex-wrap align-items-center gap-3 mb-3">
        <button
          type="button"
          class="btn btn-sm btn-link"
          :disabled="!mancanti.length"
          @click="tutti"
        >
          Seleziona chi deve ancora caricarlo
        </button>
        <button
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="inCorso || !scelti.length"
          @click="promemoria"
        >
          Manda il promemoria ({{ scelti.length }})
        </button>
      </div>
      <ul class="list-group" data-senza-privacy>
        <li v-for="r in elenco" :key="r.persona_id" class="list-group-item">
          <div class="d-flex flex-wrap align-items-center gap-3">
            <div v-if="r.stato === 'MANCANTE'" class="form-field mb-0">
              <input
                :id="`privacy-${r.persona_id}`"
                v-model="scelti"
                type="checkbox"
                class="check"
                :value="r.persona_id"
              />
              <label :for="`privacy-${r.persona_id}`" class="visually-hidden"
                >Promemoria a {{ r.nome }} {{ r.cognome }}</label
              >
            </div>
            <RouterLink :to="{ name: 'privacy-socio', params: { id: r.persona_id } }"
              >{{ r.cognome }} {{ r.nome }}</RouterLink
            >
            <span class="small fg-2">{{ r.unita }}</span>
            <span class="badge" :class="r.stato === 'MANCANTE' ? 'theme-warning' : 'theme-info'">{{
              r.testo
            }}</span>
          </div>
        </li>
      </ul>
    </template>
  </section>
</template>
