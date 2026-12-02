<script setup lang="ts">
import { reactive, ref, watch } from 'vue'

import { api, euro, type Cassa, type Censimenti } from '@/api/qdc'
import CampoImporto from '@/components/CampoImporto.vue'
import { useErrore } from '@/composables/useErrore'

// The national fees sent to the levels of the association (DEC-475): the app proposes for
// the national level what came in on the fees of the year, less what was already sent;
// Zona and Regione are written by hand. Each one is an outflow in A.5. Online only.
const props = defineProps<{ anno: number; casse: Cassa[] }>()
const emit = defineEmits<{ versati: [] }>()
const { errore, inCorso, esegui } = useErrore()
const dati = ref<Censimenti | null>(null)
const esito = ref('')
const oggi = () => new Date().toLocaleDateString('sv')
const modulo = reactive({
  livello: 'nazionale',
  importo: '',
  data: oggi(),
  cassa_id: null as number | null,
})
const LIVELLI = [
  ['nazionale', 'Nazionale'],
  ['zona', 'Zona'],
  ['regione', 'Regione'],
] as const

async function carica() {
  dati.value = (await esegui(() => api.censimenti(props.anno))) ?? null
  modulo.importo = modulo.livello === 'nazionale' && dati.value ? dati.value.proposta : ''
  modulo.cassa_id ??= props.casse.find((c) => c.tipo === 'BANCA')?.id ?? null
}
watch(() => props.anno, carica, { immediate: true })
watch(
  () => modulo.livello,
  (livello) => {
    modulo.importo = livello === 'nazionale' && dati.value ? dati.value.proposta : ''
  },
)

async function versa() {
  if (modulo.cassa_id === null) return
  const fatto = await esegui(() =>
    api.versaCensimenti({
      livello: modulo.livello,
      importo: Number(modulo.importo).toFixed(2),
      data: modulo.data,
      cassa_id: modulo.cassa_id!,
    }),
  )
  if (!fatto) return
  dati.value = fatto
  esito.value = 'Versamento registrato in prima nota.'
  modulo.importo = modulo.livello === 'nazionale' ? fatto.proposta : ''
  emit('versati')
}
</script>

<template>
  <section v-if="dati" class="card card-body mb-5">
    <h2 class="h6">Censimenti da versare ({{ dati.anno_etichetta }})</h2>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <p class="small mb-3">
      Incassati con le quote di censimento: {{ euro(dati.incassato) }}. Già versati: nazionale
      {{ euro(dati.versati.nazionale) }}, Zona {{ euro(dati.versati.zona) }}, Regione
      {{ euro(dati.versati.regione) }}.
    </p>
    <form class="row g-3 align-items-end" @submit.prevent="versa">
      <div class="col-6 md:col-3">
        <label class="form-label small" for="cens-livello">A chi</label>
        <select id="cens-livello" v-model="modulo.livello" class="form-control form-control-sm">
          <option v-for="[chiave, nome] in LIVELLI" :key="chiave" :value="chiave">
            {{ nome }}
          </option>
        </select>
      </div>
      <div class="col-6 md:col-2">
        <label class="form-label small" for="cens-importo">Importo</label>
        <CampoImporto id="cens-importo" v-model="modulo.importo" min="0.01" required />
      </div>
      <div class="col-6 md:col-3">
        <label class="form-label small" for="cens-data">Data</label>
        <input
          id="cens-data"
          v-model="modulo.data"
          type="date"
          :max="oggi()"
          class="form-control form-control-sm"
          required
        />
      </div>
      <div class="col-6 md:col-4">
        <label class="form-label small" for="cens-cassa">Da quale cassa</label>
        <select
          id="cens-cassa"
          v-model="modulo.cassa_id"
          class="form-control form-control-sm"
          required
        >
          <option v-for="c in casse" :key="c.id" :value="c.id">{{ c.nome }}</option>
        </select>
      </div>
      <div class="col-12">
        <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
          Registra il versamento
        </button>
        <div class="form-text">
          Un'uscita alla voce «Censimenti inviati al livello…» del Modello D.
        </div>
      </div>
    </form>
  </section>
</template>
