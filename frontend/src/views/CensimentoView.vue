<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'

import {
  api,
  censimentoPdf,
  FILE_CENSIMENTO,
  FILE_PER_BUONASTRADA,
  type Censimento,
  type DocumentoDaVerificare,
  type ModificaCensimento,
  type RigaCensimento,
} from '@/api/qdc'
import Icona from '@/components/Icona.vue'
import { useErrore } from '@/composables/useErrore'

// The census of the year, member by member (DEC-458): how the privacy goes to BuonaStrada
// (digital, completed or not; paper, the form verified and then entered on BuonaStrada), the
// census fee and the medical form (filled in or not, never its data). The capigruppo and the
// census delegate; switches in the table and one save. A staff reads its units' rows only
// (DEC-516). On top, what this capo has to check, with the way into the documents checked one
// after the other. The Excel file of the whole group goes to the Comunità Capi (DEC-536).
// Who has completed it also goes in a file with their data, to enter on BuonaStrada (DEC-548).
// The summary in PDF, by unit or for the whole group, is also for the staffs (DEC-551).
// Online only.
const { errore, inCorso, esegui } = useErrore()
const dati = ref<Censimento | null>(null)
const modifiche = reactive<Record<number, ModificaCensimento>>({})
const unitaScelta = ref('')
const soloDaCompletare = ref(false)
const esito = ref('')
const riepilogo = ref(0)
const riepilogoScelto = computed(() => dati.value?.riepiloghi[riepilogo.value])

function mostra(nuovi: Censimento) {
  dati.value = nuovi
  for (const k of Object.keys(modifiche)) delete modifiche[Number(k)]
}
const documenti = ref<DocumentoDaVerificare[]>([])
onMounted(async () => {
  const [letti, daVerificare] = await Promise.all([
    esegui(() => api.censimento()),
    api.documentiDaVerificare().catch(() => null),
  ])
  if (letti) mostra(letti)
  documenti.value = daVerificare?.documenti ?? []
})
const privacyDaVerificare = computed(
  () => documenti.value.filter((d) => d.genere === 'PRIVACY').length,
)
const schedeDaVerificare = computed(
  () => documenti.value.filter((d) => d.genere === 'SANITARIO').length,
)
/** The member has a document this capo may check: the link goes there. */
const daVerificareDa = computed(() => new Set(documenti.value.map((d) => d.persona_id)))
const plurale = (n: number, uno: string, tanti: string) => `${n} ${n === 1 ? uno : tanti}`
const testoDaVerificare = computed(() =>
  [
    privacyDaVerificare.value &&
      plurale(privacyDaVerificare.value, 'modulo privacy', 'moduli privacy'),
    schedeDaVerificare.value &&
      plurale(
        schedeDaVerificare.value,
        'documento della scheda medica',
        'documenti della scheda medica',
      ),
  ]
    .filter(Boolean)
    .join(', '),
)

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
      inserito_su_buonastrada: r.inserito_su_buonastrada,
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
      Per ogni socio<template v-if="dati && !dati.puo_modificare"> delle tue unità</template>
      <template v-else> nel gruppo</template>: come va su BuonaStrada la privacy (gestione digitale,
      completata o no; gestione cartacea, con il modulo verificato nell'app e poi caricato su
      BuonaStrada), la quota di censimento e la scheda medica.
      <template v-if="dati && !dati.puo_modificare"
        >La tabella la cambiano i capigruppo e il delegato censimenti.</template
      >
      <template v-else
        >I capi hanno solo la gestione digitale. Cambia gli interruttori e salva una volta
        sola.</template
      >
    </p>
    <div
      v-if="documenti.length"
      class="alert theme-warning d-flex flex-wrap align-items-center justify-content-between gap-3"
      role="status"
      data-da-verificare
    >
      <div><strong>Da verificare da te:</strong> {{ testoDaVerificare }}.</div>
      <RouterLink
        :to="{ name: 'documenti-da-verificare' }"
        class="btn btn-sm btn-solid theme-primary"
        >Inizia a verificare</RouterLink
      >
    </div>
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
          v-if="dati.puo_modificare"
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="inCorso || !daSalvare.length"
          @click="salva"
        >
          Salva ({{ daSalvare.length }})
        </button>
        <template v-if="dati.puo_modificare">
          <!-- The file has what is saved: with changes still to save it would be old. -->
          <span v-if="daSalvare.length" class="small fg-2">Salva per scaricare l'Excel</span>
          <template v-else>
            <a :href="FILE_CENSIMENTO" class="btn btn-sm btn-outline theme-primary" download
              ><Icona nome="download" /> Scarica in Excel</a
            >
            <a :href="FILE_PER_BUONASTRADA" class="btn btn-sm btn-outline theme-primary" download
              ><Icona nome="download" /> Dati per BuonaStrada</a
            >
          </template>
        </template>
      </div>
      <div v-if="dati.puo_modificare" class="small fg-2">
        <p class="mb-1">
          <strong>Scarica in Excel</strong> ha tutti i soci del gruppo, qualunque filtro scegli qui,
          con cosa manca dalla famiglia e cosa dal gruppo: è da mandare alla Comunità Capi per
          sollecitare chi non ha finito.
        </p>
        <p>
          <strong>Dati per BuonaStrada</strong> ha i dati di chi ha completato il censimento e dei
          genitori, con in evidenza quelli cambiati dall'ultima importazione. Contiene dati
          personali: è solo per chi li inserisce su BuonaStrada.
        </p>
      </div>
      <div v-if="riepilogoScelto" class="mb-3" data-riepilogo>
        <div class="d-flex flex-wrap align-items-end gap-3">
          <div>
            <label class="form-label small" for="censimento-riepilogo">Riepilogo in PDF</label>
            <select
              id="censimento-riepilogo"
              v-model.number="riepilogo"
              class="form-control form-control-sm"
            >
              <option v-for="(r, n) in dati.riepiloghi" :key="n" :value="n">{{ r.nome }}</option>
            </select>
          </div>
          <span v-if="daSalvare.length" class="small fg-2">Salva per scaricare il PDF</span>
          <a
            v-else
            :href="censimentoPdf(riepilogoScelto)"
            class="btn btn-sm btn-outline theme-primary"
            download
            ><Icona nome="download" /> Scarica in PDF</a
          >
        </div>
        <p class="small fg-2 mt-1">
          Per ogni socio: quota di censimento e di gruppo, scheda privacy, scheda medica (mai i dati
          sanitari) e account.
          <template v-if="dati.puo_modificare"
            >I capi ci sono nel riepilogo di tutto il gruppo e in quello della Comunità
            Capi.</template
          >
        </p>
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
              <th scope="col">Su BuonaStrada</th>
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
                  :disabled="!dati.puo_modificare || r.capo || r.digitale_da_export"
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
                      :disabled="!dati.puo_modificare || r.digitale_da_export"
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
                  <RouterLink
                    v-if="r.modulo === 'DA_VERIFICARE' && daVerificareDa.has(r.persona_id)"
                    :to="{ name: 'documenti-da-verificare', query: { persona: r.persona_id } }"
                    class="badge theme-warning"
                    data-verifica-modulo
                    >modulo da verificare: verifica</RouterLink
                  >
                  <span v-else-if="r.modulo" class="badge" :class="MODULO[r.modulo][1]">{{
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
                        :disabled="!dati.puo_modificare"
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
                <div v-if="r.scheda.documenti_da_verificare" class="mt-1">
                  <RouterLink
                    v-if="daVerificareDa.has(r.persona_id)"
                    :to="{ name: 'documenti-da-verificare', query: { persona: r.persona_id } }"
                    class="badge theme-warning"
                    data-verifica-scheda
                    >{{ plurale(r.scheda.documenti_da_verificare, 'documento', 'documenti') }} da
                    verificare</RouterLink
                  >
                  <span v-else class="badge theme-warning"
                    >{{ plurale(r.scheda.documenti_da_verificare, 'documento', 'documenti') }} da
                    verificare</span
                  >
                </div>
              </td>
              <td>
                <div class="d-flex align-items-center gap-1">
                  <div class="switch">
                    <input
                      :id="`inserito-${r.persona_id}`"
                      type="checkbox"
                      role="switch"
                      :checked="valori(r).inserito_su_buonastrada"
                      :disabled="!dati.puo_modificare || r.inserito_da_export"
                      @change="
                        cambia(r, {
                          inserito_su_buonastrada: ($event.target as HTMLInputElement).checked,
                        })
                      "
                    />
                  </div>
                  <label :for="`inserito-${r.persona_id}`" class="small"
                    >Inserito<template v-if="r.inserito_da_export">
                      (da BuonaStrada)</template
                    ></label
                  >
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>
