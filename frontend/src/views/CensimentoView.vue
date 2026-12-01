<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api, type Censimento, type ModificaCensimento, type RigaCensimento } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// The census of the year, member by member (DEC-458): how the privacy goes to BuonaStrada
// (digital, completed or not; paper, the form verified and then entered on BuonaStrada), the
// census fee and the medical form (filled in or not, never its data). The capigruppo and the
// census delegate; switches in the table and one save. Online only.
const { errore, inCorso, esegui } = useErrore()
const dati = ref<Censimento | null>(null)
const modifiche = reactive<Record<number, ModificaCensimento>>({})
const unitaScelta = ref('')
const soloDaCompletare = ref(false)
const esito = ref('')

function mostra(nuovi: Censimento) {
  dati.value = nuovi
  for (const k of Object.keys(modifiche)) delete modifiche[Number(k)]
}
onMounted(async () => {
  const letti = await esegui(() => api.censimento())
  if (letti) mostra(letti)
})

const unita = computed(() => [...new Set(dati.value?.righe.map((r) => r.unita) ?? [])].sort())
const righe = computed(() =>
  (dati.value?.righe ?? []).filter(
    (r) =>
      (!unitaScelta.value || r.unita === unitaScelta.value) &&
      (!soloDaCompletare.value || r.da_completare),
  ),
)

/** The row as shown: the saved values with the changes not saved yet. */
function valori(r: RigaCensimento): ModificaCensimento {
  return (
    modifiche[r.persona_id] ?? {
      persona_id: r.persona_id,
      modo: r.modo,
      digitale_completata: r.digitale_completata,
      caricato_su_buonastrada: r.caricato_su_buonastrada,
    }
  )
}
function cambia(r: RigaCensimento, campo: Partial<ModificaCensimento>) {
  modifiche[r.persona_id] = { ...valori(r), ...campo }
}
const daSalvare = computed(() => Object.values(modifiche))

async function salva() {
  esito.value = ''
  const nuovi = await esegui(() => api.salvaCensimento(daSalvare.value))
  if (!nuovi) return
  mostra(nuovi)
  esito.value = 'Censimento salvato.'
}

const MODULO = {
  VALIDA: ['modulo verificato', 'theme-success'],
  DA_VERIFICARE: ['modulo da verificare', 'theme-warning'],
  RIFIUTATA: ['modulo rifiutato', 'theme-danger'],
} as const
const QUOTA = {
  PAGATA: ['pagata', 'theme-success'],
  DA_PAGARE: ['da pagare', 'theme-warning'],
  NESSUNA: ['nessuna quota', 'theme-secondary'],
} as const
const dataBreve = (iso: string) => iso.split('-').reverse().join('/')
</script>

<template>
  <section>
    <h1 class="h4 mb-1">{{ dati ? `Censimento ${dati.anno}` : 'Censimento' }}</h1>
    <p class="small fg-2">
      Per ogni socio nel gruppo: come va su BuonaStrada la privacy (gestione digitale, completata o
      no; gestione cartacea, con il modulo verificato nell'app e poi caricato su BuonaStrada), la
      quota di censimento e la scheda medica. I capi hanno solo la gestione digitale. Cambia gli
      interruttori e salva una volta sola.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <p v-if="esito" class="alert theme-success small" role="status">{{ esito }}</p>
    <template v-if="dati">
      <div class="d-flex flex-wrap align-items-end gap-5 mb-3">
        <div>
          <label class="form-label small" for="censimento-unita">Unità</label>
          <select id="censimento-unita" v-model="unitaScelta" class="form-control form-control-sm">
            <option value="">Tutte</option>
            <option v-for="u in unita" :key="u" :value="u">{{ u }}</option>
          </select>
        </div>
        <div class="form-field mb-0">
          <input
            id="censimento-da-completare"
            v-model="soloDaCompletare"
            type="checkbox"
            class="check"
          />
          <label for="censimento-da-completare">Solo chi è da completare</label>
        </div>
        <button
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="inCorso || !daSalvare.length"
          @click="salva"
        >
          Salva ({{ daSalvare.length }})
        </button>
      </div>
      <p v-if="!righe.length" class="fg-2">Nessun socio da mostrare.</p>
      <div v-else class="table-responsive">
        <table class="table table-sm align-middle" data-censimento>
          <thead>
            <tr>
              <th scope="col">Socio</th>
              <th scope="col">Privacy</th>
              <th scope="col">Quota</th>
              <th scope="col">Scheda medica</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in righe" :key="r.persona_id" :data-persona="r.persona_id">
              <td>
                <RouterLink :to="{ name: 'persona', params: { id: r.persona_id } }"
                  >{{ r.cognome }} {{ r.nome }}</RouterLink
                >
                <div class="small fg-2">
                  {{ r.unita }}<template v-if="r.codice_socio"> · {{ r.codice_socio }}</template>
                  <span v-if="r.provvisorio" class="badge theme-warning ms-1">provvisorio</span>
                </div>
              </td>
              <td>
                <select
                  :id="`modo-${r.persona_id}`"
                  class="form-control form-control-sm mb-1"
                  :aria-label="`Gestione della privacy di ${r.nome} ${r.cognome}`"
                  :value="valori(r).modo"
                  :disabled="r.capo || r.digitale_da_export"
                  @change="
                    cambia(r, {
                      modo: ($event.target as HTMLSelectElement)
                        .value as ModificaCensimento['modo'],
                    })
                  "
                >
                  <option value="">Da scegliere</option>
                  <option value="DIGITALE">Gestione digitale</option>
                  <option value="CARTACEA">Gestione cartacea</option>
                </select>
                <!-- The theme's switch is a wrapper of the input only; the label comes after. -->
                <div v-if="valori(r).modo === 'DIGITALE'" class="d-flex align-items-center gap-1">
                  <div class="switch">
                    <input
                      :id="`completata-${r.persona_id}`"
                      type="checkbox"
                      role="switch"
                      :checked="valori(r).digitale_completata"
                      :disabled="r.digitale_da_export"
                      @change="
                        cambia(r, {
                          digitale_completata: ($event.target as HTMLInputElement).checked,
                        })
                      "
                    />
                  </div>
                  <label :for="`completata-${r.persona_id}`" class="small">
                    Completata<template v-if="r.digitale_da_export"> (da BuonaStrada)</template>
                  </label>
                </div>
                <template v-else-if="valori(r).modo === 'CARTACEA'">
                  <span v-if="r.modulo" class="badge" :class="MODULO[r.modulo][1]">{{
                    MODULO[r.modulo][0]
                  }}</span>
                  <span v-else class="badge theme-secondary">modulo da caricare</span>
                  <div class="d-flex align-items-center gap-1 mt-1">
                    <div class="switch">
                      <input
                        :id="`caricato-${r.persona_id}`"
                        type="checkbox"
                        role="switch"
                        :checked="valori(r).caricato_su_buonastrada"
                        @change="
                          cambia(r, {
                            caricato_su_buonastrada: ($event.target as HTMLInputElement).checked,
                          })
                        "
                      />
                    </div>
                    <label :for="`caricato-${r.persona_id}`" class="small"
                      >Caricato su BuonaStrada</label
                    >
                  </div>
                </template>
                <div class="small" :class="r.privacy_a_posto ? 'fg-2' : 'fg-danger'">
                  {{ r.privacy_testo }}
                </div>
              </td>
              <td>
                <span class="badge" :class="QUOTA[r.quota][1]">{{ QUOTA[r.quota][0] }}</span>
              </td>
              <td>
                <span v-if="r.scheda.compilata" class="badge theme-success">compilata</span>
                <span v-else class="badge theme-secondary">da compilare</span>
                <div v-if="r.scheda.firmata_il" class="small fg-2">
                  firmata il {{ dataBreve(r.scheda.firmata_il) }}
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>
