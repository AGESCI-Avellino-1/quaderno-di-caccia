<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import {
  api,
  fileAllegatoSanitario,
  filePrivacyFirmata,
  type DocumentoDaVerificare,
} from '@/api/qdc'
import LettorePdf from '@/components/LettorePdf.vue'
import VerificaPrivacy, { type EsitoVerificaPrivacy } from '@/components/VerificaPrivacy.vue'
import { useErrore } from '@/composables/useErrore'
import { useSessioneStore } from '@/stores/sessione'

// The documents waiting for a check, one after the other (DEC-516): the signed privacy forms
// (DEC-447) and the scans of the medical form (DEC-290) this capo may check, the oldest first.
// Each is shown in the page with the same actions as on the member's page; after the check the
// next one comes by itself, «Salta» puts it at the end. Online only: every opening of a file
// goes to the access log on the server.
const route = useRoute()
const sessione = useSessioneStore()
const { errore, inCorso, esegui } = useErrore()
const tutti = ref<DocumentoDaVerificare[]>([])
const drive = ref(false)
const caricato = ref(false)
const unitaScelta = ref('')
const fatti = ref(0)
const esito = ref('')
// The order of the queue, as keys: «Salta» moves the current one to the end.
const ordine = ref<string[]>([])

const chiave = (d: DocumentoDaVerificare) => `${d.genere}:${d.id}`

onMounted(async () => {
  const letti = await esegui(() => api.documentiDaVerificare())
  if (!letti) return
  drive.value = letti.drive
  // From the census table: that member's documents first.
  const primo = Number(route.query.persona) || 0
  tutti.value = [
    ...letti.documenti.filter((d) => d.persona_id === primo),
    ...letti.documenti.filter((d) => d.persona_id !== primo),
  ]
  ordine.value = tutti.value.map(chiave)
  caricato.value = true
})

const unita = computed(() => [...new Set(tutti.value.map((d) => d.unita).filter(Boolean))].sort())
const coda = computed(() => {
  const perChiave = new Map(tutti.value.map((d) => [chiave(d), d]))
  return ordine.value
    .map((k) => perChiave.get(k))
    .filter((d): d is DocumentoDaVerificare => !!d)
    .filter((d) => !unitaScelta.value || d.unita === unitaScelta.value)
})
const corrente = computed(() => coda.value[0] ?? null)

function salta() {
  const d = corrente.value
  if (!d) return
  esito.value = ''
  ordine.value = [...ordine.value.filter((k) => k !== chiave(d)), chiave(d)]
}

async function fatto(d: DocumentoDaVerificare, testo: string) {
  tutti.value = tutti.value.filter((x) => chiave(x) !== chiave(d))
  ordine.value = ordine.value.filter((k) => k !== chiave(d))
  fatti.value++
  esito.value = `${testo}: ${d.documento.toLowerCase()} di ${d.nome} ${d.cognome}.`
  await sessione.carica() // the menu counter
}

async function verificaPrivacy(dati: EsitoVerificaPrivacy) {
  const d = corrente.value
  if (!d) return
  if (await esegui(() => api.verificaPrivacy(d.id, dati))) {
    await fatto(d, dati.valida ? 'Segnato valido' : 'Rifiutato')
  }
}

// The signed medical form asks the day of the signature.
const firmataIl = ref('')
watch(corrente, () => (firmataIl.value = ''))

async function salvaAllegato(dove: 'drive' | 'computer') {
  const d = corrente.value
  if (!d) return
  const data = firmataIl.value || null
  const salvato = await esegui(() =>
    dove === 'drive' ? api.allegatoSulDrive(d.id, data) : api.allegatoScaricato(d.id, data),
  )
  if (salvato) await fatto(d, dove === 'drive' ? 'Salvato sul Drive' : 'Verificato')
}

// Not good: removed, and who uploaded it gets the reason by email.
const rifiuto = ref({ aperto: false, motivo: '' })
watch(corrente, () => (rifiuto.value = { aperto: false, motivo: '' }))

async function rifiutaAllegato() {
  const d = corrente.value
  if (!d) return
  const motivo = rifiuto.value.motivo
  if (await esegui(() => api.rifiutaAllegatoSanitario(d.id, motivo))) await fatto(d, 'Rifiutato')
}

const indirizzo = (d: DocumentoDaVerificare) =>
  d.genere === 'PRIVACY' ? filePrivacyFirmata(d.id) : fileAllegatoSanitario(d.id)
const pdf = (d: DocumentoDaVerificare) => d.tipo_contenuto === 'application/pdf'

// A photo is read once with the session and shown from memory; the PDF has its own reader.
const immagine = ref('')
watch(
  corrente,
  async (d) => {
    if (immagine.value) URL.revokeObjectURL(immagine.value)
    immagine.value = ''
    if (!d || pdf(d)) return
    const risposta = await fetch(indirizzo(d), { credentials: 'same-origin' })
    if (risposta.ok && corrente.value === d) {
      immagine.value = URL.createObjectURL(await risposta.blob())
    }
  },
  { immediate: true },
)
onBeforeUnmount(() => {
  if (immagine.value) URL.revokeObjectURL(immagine.value)
})

// The signed form is confirmed on the medical form in the app: when the family filled in only
// the paper, the capo transcribes it first, then comes back here (DEC-517).
const senzaScheda = (d: DocumentoDaVerificare) =>
  d.genere === 'SANITARIO' && d.tipo === 'SCHEDA' && d.scheda_compilata === false

const dataBreve = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
</script>

<template>
  <section>
    <h1 class="h4 mb-1">Documenti da verificare</h1>
    <p class="small fg-2">
      I moduli privacy firmati e i documenti della scheda medica caricati dalle famiglie che puoi
      verificare tu, dal più vecchio. Guarda il documento, conferma o rifiuta: poi arriva il
      successivo.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <p v-if="esito" class="alert theme-success small" role="status">{{ esito }}</p>
    <template v-if="caricato">
      <div class="d-flex flex-wrap align-items-end gap-5 mb-3">
        <div v-if="unita.length > 1">
          <label class="form-label small" for="documenti-unita">Unità</label>
          <select id="documenti-unita" v-model="unitaScelta" class="form-control form-control-sm">
            <option value="">Tutte</option>
            <option v-for="u in unita" :key="u" :value="u">{{ u }}</option>
          </select>
        </div>
        <p class="small mb-0" data-conteggio>
          Ancora da verificare: <strong>{{ coda.length }}</strong><template v-if="fatti">
            · fatti ora: {{ fatti }}</template
          >
        </p>
      </div>
      <p v-if="!corrente" class="fg-2" data-niente>
        Nessun documento da verificare<template v-if="unitaScelta"> in questa unità</template>.
      </p>
      <article
        v-else
        :key="chiave(corrente)"
        class="card card-body"
        :data-documento="chiave(corrente)"
      >
        <div class="d-flex flex-wrap justify-content-between gap-3 mb-3">
          <div>
            <h2 class="h5 mb-0">
              <RouterLink :to="{ name: 'persona', params: { id: corrente.persona_id } }"
                >{{ corrente.cognome }} {{ corrente.nome }}</RouterLink
              >
            </h2>
            <div class="small fg-2">
              <template v-if="corrente.unita">{{ corrente.unita }} · </template
              >{{ corrente.documento }}, caricato il {{ dataBreve(corrente.caricato_il) }}
            </div>
          </div>
          <div class="d-flex flex-wrap align-items-center gap-3 small">
            <a :href="indirizzo(corrente)" :download="corrente.nome_file">Scarica</a>
            <button
              type="button"
              class="btn btn-sm btn-outline theme-secondary"
              :disabled="inCorso || coda.length < 2"
              data-salta
              @click="salta"
            >
              Salta
            </button>
          </div>
        </div>

        <LettorePdf v-if="pdf(corrente)" :url="indirizzo(corrente)" class="anteprima mb-3" />
        <img
          v-else-if="immagine"
          :src="immagine"
          :alt="`${corrente.documento} di ${corrente.nome} ${corrente.cognome}`"
          class="anteprima img-fluid border mb-3"
        />

        <VerificaPrivacy
          v-if="corrente.genere === 'PRIVACY'"
          :in-corso="inCorso"
          @conferma="verificaPrivacy"
        />
        <div v-else class="border rounded p-5" data-allegato>
          <div class="form-field mb-3">
            <input id="documento-rifiuta" v-model="rifiuto.aperto" type="checkbox" class="check" />
            <label for="documento-rifiuta">Il documento non va bene</label>
          </div>
          <form v-if="rifiuto.aperto" data-rifiuto @submit.prevent="rifiutaAllegato">
            <label class="form-label small" for="documento-motivo"
              >Perché (arriva a chi l'ha caricato, che ne caricherà un altro)</label
            >
            <input
              id="documento-motivo"
              v-model="rifiuto.motivo"
              class="form-control form-control-sm mb-3"
              maxlength="300"
              required
            />
            <button type="submit" class="btn btn-sm btn-solid theme-danger" :disabled="inCorso">
              Rifiuta
            </button>
          </form>
          <div
            v-else-if="senzaScheda(corrente)"
            class="alert theme-warning small"
            data-senza-scheda
          >
            <div>
              La scheda sanitaria di {{ corrente.nome }} non è ancora nell'app: la famiglia ha
              compilato solo il modulo di carta.
              <template v-if="corrente.puo_trascrivere">
                Trascrivi nell'app i dati scritti sul modulo firmato, poi torni qui per confermare
                la firma.
                <div class="mt-3">
                  <RouterLink
                    :to="{
                      name: 'sanitarie',
                      params: { id: corrente.persona_id },
                      query: { da: 'documenti' },
                    }"
                    class="btn btn-sm btn-solid theme-primary"
                    data-trascrivi
                    >Trascrivi la scheda</RouterLink
                  >
                </div>
              </template>
              <template v-else>
                Prima va trascritta nell'app dai dati scritti sul modulo firmato.
              </template>
            </div>
          </div>
          <template v-else>
            <p class="small mb-3">
              Se il documento va bene, salvalo: dopo il salvataggio viene cancellato dal server.
              <template v-if="!drive"> Prima scaricalo sul tuo computer.</template>
            </p>
            <div class="d-flex flex-wrap align-items-end gap-3">
              <div v-if="corrente.tipo === 'SCHEDA'">
                <label class="form-label small mb-0" for="documento-firmata-il">Firmata il</label>
                <input
                  id="documento-firmata-il"
                  v-model="firmataIl"
                  type="date"
                  class="form-control form-control-sm w-auto"
                  required
                />
              </div>
              <button
                v-if="drive"
                type="button"
                class="btn btn-sm btn-solid theme-primary"
                :disabled="inCorso || (corrente.tipo === 'SCHEDA' && !firmataIl)"
                data-drive
                @click="salvaAllegato('drive')"
              >
                Salva sul Drive del gruppo
              </button>
              <button
                type="button"
                class="btn btn-sm btn-outline theme-primary"
                :disabled="inCorso || (corrente.tipo === 'SCHEDA' && !firmataIl)"
                data-computer
                @click="salvaAllegato('computer')"
              >
                L'ho salvato sul mio computer
              </button>
            </div>
          </template>
        </div>
      </article>
    </template>
  </section>
</template>

<style scoped>
.anteprima {
  max-height: min(70vh, 32rem);
  overflow: auto;
}
</style>
