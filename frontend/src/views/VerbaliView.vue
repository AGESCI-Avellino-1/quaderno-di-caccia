<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import {
  api,
  verbaleCollegatoPdf,
  verbalePdf,
  type ElencoVerbali,
  type RigaVerbali,
} from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// Every set of minutes the user reads, by type of meeting, one associative year at a time
// (DEC-460). The API chooses what shows; online only, like the minutes (DEC-322).
const { errore, inCorso, esegui } = useErrore()
const dati = ref<ElencoVerbali | null>(null)
const anno = ref<number | undefined>(undefined)

async function carica() {
  dati.value = (await esegui(() => api.verbali(anno.value))) ?? null
  if (dati.value) anno.value = dati.value.anno
}
onMounted(carica)

// The order of the analysis: Co.Ca. first, then the patrols and the reparto councils.
const ORDINE = [
  'COCA',
  'SQUADRIGLIA',
  'ALTA_SQ',
  'CONCA',
  'CONCAVI',
  'GENITORI',
  'SOCI',
  'STAFF',
  'SCELTI',
]

const gruppi = computed(() => {
  const perTipo = new Map<string, { nome: string; righe: RigaVerbali[] }>()
  for (const riga of dati.value?.righe ?? []) {
    const gruppo = perTipo.get(riga.tipo) ?? { nome: riga.tipo_nome, righe: [] }
    gruppo.righe.push(riga)
    perTipo.set(riga.tipo, gruppo)
  }
  const posto = (tipo: string) => {
    const i = ORDINE.indexOf(tipo)
    return i < 0 ? ORDINE.length : i
  }
  return [...perTipo.entries()]
    .sort(([a], [b]) => posto(a) - posto(b))
    .map(([tipo, gruppo]) => ({ tipo, ...gruppo }))
})

const STATI = {
  DEFINITIVO: { testo: 'Definitivo', classe: 'theme-success' },
  BOZZA: { testo: 'Bozza', classe: 'theme-secondary' },
  DA_FARE: { testo: 'Da scrivere', classe: 'theme-warning' },
} as const

const giorno = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
</script>

<template>
  <section style="max-width: 50rem">
    <h1 class="h4 mb-3">Verbali</h1>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <p v-if="inCorso && !dati" class="fg-2">Caricamento…</p>
    <template v-if="dati">
      <div class="mb-5">
        <label class="form-label small" for="anno-verbali">Anno associativo</label>
        <select
          id="anno-verbali"
          v-model="anno"
          class="form-control form-control-sm"
          style="max-width: 12rem"
          @change="carica"
        >
          <option v-for="a in dati.anni" :key="a.anno" :value="a.anno">{{ a.etichetta }}</option>
        </select>
      </div>
      <p v-if="!gruppi.length" class="fg-2">Nessun verbale in quest'anno.</p>
      <section v-for="g in gruppi" :key="g.tipo" class="mb-5">
        <h2 class="h5">{{ g.nome }}</h2>
        <ul class="list-group">
          <li v-for="r in g.righe" :key="r.evento_id" class="list-group-item">
            <div class="d-flex flex-wrap align-items-center gap-3">
              <RouterLink
                :to="{ name: 'riunione', params: { id: r.evento_id } }"
                class="flex-grow-1"
              >
                {{ r.titolo }}
                <span class="fg-2 small">del {{ giorno(r.inizio) }}</span>
              </RouterLink>
              <span v-if="r.stato" class="badge" :class="STATI[r.stato].classe">
                {{ STATI[r.stato].testo }}
              </span>
              <a
                v-if="r.stato === 'DEFINITIVO'"
                :href="verbalePdf(r.evento_id)"
                class="btn btn-sm btn-outline theme-primary"
              >
                PDF
              </a>
            </div>
            <ul v-if="r.collegati.length" class="list-unstyled small mt-3 mb-0 ms-5">
              <li
                v-for="c in r.collegati"
                :key="c.tipo"
                class="d-flex flex-wrap align-items-center gap-3 mb-1"
              >
                <span class="flex-grow-1">{{ c.nome }}</span>
                <span class="badge" :class="STATI[c.stato].classe">{{ STATI[c.stato].testo }}</span>
                <a
                  v-if="c.stato === 'DEFINITIVO'"
                  :href="verbaleCollegatoPdf(r.evento_id, c.tipo)"
                  class="btn btn-sm btn-outline theme-primary"
                >
                  PDF
                </a>
              </li>
            </ul>
          </li>
        </ul>
      </section>
    </template>
  </section>
</template>
