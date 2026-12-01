<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { api, type ScadenzaPrivacy, type SenzaPrivacy } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// The members without the privacy in order that this capo follows (DEC-447): the unit
// staff their unit's, the capigruppo everyone; a reminder by email to whom they choose
// (the adult member, or the parents of a minor). The year's deadline (DEC-455): set by the
// capigruppo; who is past it is marked «scaduta», the reminders go by themselves.
const { errore, inCorso, esegui } = useErrore()
const elenco = ref<SenzaPrivacy[]>([])
const scadenza = ref<ScadenzaPrivacy | null>(null)
const nuovaData = ref('')
const dataBreve = (iso: string) => iso.split('-').reverse().join('/')
const scelti = ref<number[]>([])
const esito = ref('')

async function carica() {
  elenco.value = (await esegui(() => api.senzaPrivacy())) ?? elenco.value
  scadenza.value = (await esegui(() => api.scadenzaPrivacy())) ?? scadenza.value
  nuovaData.value = scadenza.value?.data ?? ''
  scelti.value = scelti.value.filter((id) => elenco.value.some((r) => r.persona_id === id))
}
onMounted(carica)

const mancanti = computed(() => elenco.value.filter((r) => r.stato === 'MANCANTE'))

function tutti() {
  scelti.value = mancanti.value.map((r) => r.persona_id)
}

async function fissa(data: string | null) {
  const fatto = await esegui(() => api.fissaScadenzaPrivacy(data))
  if (!fatto) return
  esito.value = data ? 'Scadenza salvata.' : 'Scadenza tolta.'
  await carica()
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
      I soci delle tue unità senza la privacy a posto: né censiti su BuonaStrada per l'anno, né con
      il modulo firmato e verificato. Apri un socio per verificare il modulo o per segnare che l'ha
      compilata su BuonaStrada.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="scadenza" class="card card-body mb-5" data-scadenza-privacy>
      <p class="mb-3">
        <template v-if="scadenza.data">
          Scadenza per l'anno {{ scadenza.anno }}: <strong>{{ dataBreve(scadenza.data) }}</strong>.
          Una settimana prima e il giorno stesso chi deve ancora il modulo riceve un promemoria via
          email; dopo, nell'elenco è segnato «scaduta».
        </template>
        <template v-else>Nessuna scadenza per l'anno {{ scadenza.anno }}.</template>
        Chi è censito su BuonaStrada per l'anno ha la privacy a posto.
      </p>
      <form
        v-if="scadenza.puo_fissare"
        class="d-flex flex-wrap align-items-end gap-3"
        @submit.prevent="fissa(nuovaData || null)"
      >
        <div>
          <label class="form-label small" for="scadenza-privacy">Entro il</label>
          <input
            id="scadenza-privacy"
            v-model="nuovaData"
            type="date"
            class="form-control form-control-sm"
            required
          />
        </div>
        <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
          Salva la scadenza
        </button>
        <button
          v-if="scadenza.data"
          type="button"
          class="btn btn-sm btn-link"
          :disabled="inCorso"
          @click="fissa(null)"
        >
          Togli la scadenza
        </button>
      </form>
    </div>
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
            <span v-if="r.scaduta" class="badge theme-danger">scaduta</span>
          </div>
        </li>
      </ul>
    </template>
  </section>
</template>
