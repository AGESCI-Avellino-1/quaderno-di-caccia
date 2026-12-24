<script setup lang="ts">
import { computed, ref } from 'vue'

import { api, nomeUnita, type PersonaDettaglio, type Unita } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// Registered on BuonaStrada in another unit than the app's, on purpose (DEC-549): the import
// leaves the app's unit and says nothing, until the two agree. The capigruppo and the census
// delegate only.
const props = defineProps<{
  persona: number
  nome: string
  unitaAttuali: string[]
  eccezione: PersonaDettaglio['eccezione_unita']
}>()
const emit = defineEmits<{ cambiato: [] }>()
const { errore, inCorso, esegui } = useErrore()
const aperto = ref(false)
const tutte = ref<Unita[]>([])
const scelta = ref<number | ''>('')
const motivo = ref('')
const unita = computed(() =>
  tutte.value.filter(
    (u) =>
      u.attiva && u.tipo !== 'COMUNITA_CAPI' && !props.unitaAttuali.some((a) => a === nomeUnita(u)),
  ),
)

async function apri() {
  const lette = await esegui(() => api.unita())
  if (!lette) return
  tutte.value = lette
  scelta.value = props.eccezione?.unita_id ?? ''
  motivo.value = props.eccezione?.motivo ?? ''
  aperto.value = true
}
async function salva() {
  await esegui(() => api.registraEccezioneUnita(props.persona, Number(scelta.value), motivo.value))
  if (errore.value) return
  aperto.value = false
  emit('cambiato')
}
async function togli() {
  await esegui(() => api.togliEccezioneUnita(props.persona))
  if (!errore.value) emit('cambiato')
}
</script>

<template>
  <section class="card card-body mb-5" data-eccezione>
    <h2 class="h5">Censito/a in un'altra unità</h2>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <p v-if="eccezione" class="small mb-3">
      Su BuonaStrada {{ nome }} è in <strong>{{ eccezione.unita }}</strong>: {{ eccezione.motivo }}.
      L'importazione lascia l'unità dell'app e non segnala la differenza. L'eccezione finisce da
      sola quando BuonaStrada riporta la stessa unità dell'app.
    </p>
    <p v-else class="small fg-2">
      Se {{ nome }} su BuonaStrada resta in un'unità diversa da quella in cui vive le attività,
      registralo qui: l'importazione lascia l'unità dell'app e non segnala più la differenza.
    </p>
    <div v-if="!aperto" class="d-flex flex-wrap gap-3">
      <button
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        :disabled="inCorso"
        @click="apri"
      >
        {{ eccezione ? 'Modifica' : "Registra l'eccezione" }}
      </button>
      <button
        v-if="eccezione"
        type="button"
        class="btn btn-sm btn-outline theme-danger"
        :disabled="inCorso"
        @click="togli"
      >
        Togli l'eccezione
      </button>
    </div>
    <form v-else @submit.prevent="salva">
      <div class="mb-3">
        <label class="form-label small" for="eccezione-unita">Unità su BuonaStrada</label>
        <select id="eccezione-unita" v-model="scelta" class="form-control form-control-sm" required>
          <option value="" disabled>Scegli</option>
          <option v-for="u in unita" :key="u.id" :value="u.id">{{ nomeUnita(u) }}</option>
        </select>
      </div>
      <div class="mb-3">
        <label class="form-label small" for="eccezione-motivo">Motivo</label>
        <input
          id="eccezione-motivo"
          v-model="motivo"
          class="form-control form-control-sm"
          maxlength="300"
          required
        />
        <div class="form-text">
          Lo leggono i capi, {{ nome }} e i suoi genitori. Gli altri non vedono l'eccezione.
        </div>
      </div>
      <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
        Salva
      </button>
      <button type="button" class="btn btn-sm btn-link" @click="aperto = false">Annulla</button>
    </form>
  </section>
</template>
