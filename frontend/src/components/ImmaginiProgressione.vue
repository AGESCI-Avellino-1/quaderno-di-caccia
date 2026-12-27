<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'

import {
  api,
  type DistintivoSito,
  type ImmaginiPP,
  type SceltaImmagine,
  type VoceImmagine,
} from '@/api/qdc'
import SezioneApribile from '@/components/SezioneApribile.vue'
import { useErrore } from '@/composables/useErrore'

// The images of the badges (DEC-557): read from the ScoutShop's site by hand, previewed,
// completed where the names do not match, applied. Capigruppo and technical administrator.
const { errore, inCorso, esegui } = useErrore()
const dati = ref<ImmaginiPP | null>(null)
const tutte = ref(false)
// What was chosen now, by key; a null code goes back to the badge found by its name.
const scelte = reactive(new Map<string, SceltaImmagine>())
const aperta = ref('')
const cerca = ref('')
let attesa: ReturnType<typeof setTimeout> | null = null

const lettura = computed(() => dati.value?.lettura ?? null)
const inLettura = computed(() => !!lettura.value && !lettura.value.finita)
const daVedere = computed(() => !!lettura.value?.voci.length)
const lavora = computed(
  () => !lettura.value?.errore && (inLettura.value || !!lettura.value?.in_applicazione),
)

function mostra(nuovi: ImmaginiPP | null | undefined) {
  if (attesa) clearTimeout(attesa)
  if (nuovi) dati.value = nuovi
  if (lavora.value) attesa = setTimeout(carica, 3000)
}
async function carica() {
  mostra(await esegui(() => api.immaginiPP()))
}
onMounted(carica)
onBeforeUnmount(() => attesa && clearTimeout(attesa))

async function leggi() {
  scelte.clear()
  aperta.value = ''
  mostra(await esegui(() => api.leggiImmaginiPP()))
}
async function applica() {
  const nuovi = await esegui(() =>
    api.applicaImmaginiPP(lettura.value!.id, [...scelte.values()], tutte.value),
  )
  if (!nuovi) return
  scelte.clear()
  tutte.value = false
  mostra(nuovi)
}

// --- The preview ----------------------------------------------------------------------------
type Riga = VoceImmagine & { scelta: boolean; piccola: string }
const perCodice = computed(
  () => new Map((lettura.value?.distintivi ?? []).map((d) => [d.codice_sito, d])),
)
const piccola = (codice: number | null, origine: string) =>
  perCodice.value.get(codice ?? 0)?.immagini.find((i) => i.origine === origine)?.piccola ?? ''
const righe = computed<Riga[]>(() =>
  (lettura.value?.voci ?? []).map((v) => {
    const s = scelte.get(v.chiave)
    if (!s) return { ...v, scelta: false, piccola: piccola(v.codice_sito, v.origine) }
    if (s.codice_sito === null) return { ...v, scelta: true, piccola: '', nome_sito: '' }
    return {
      ...v,
      scelta: true,
      codice_sito: s.codice_sito,
      origine: s.origine,
      nome_sito: perCodice.value.get(s.codice_sito)?.nome ?? '',
      piccola: piccola(s.codice_sito, s.origine),
    }
  }),
)
const GRUPPI: { stato: string; titolo: string; aperto: boolean }[] = [
  { stato: 'scelta', titolo: 'Scelte da te adesso', aperto: true },
  { stato: 'manca', titolo: 'Senza immagine, da completare', aperto: true },
  { stato: 'cambiata', titolo: 'Immagini cambiate sul sito', aperto: true },
  { stato: 'nuova', titolo: 'Immagini nuove', aperto: false },
  { stato: 'resta', titolo: 'Non più sul sito: resta l’immagine di ora', aperto: false },
  { stato: 'uguale', titolo: 'Già aggiornate', aperto: false },
]
const gruppi = computed(() =>
  GRUPPI.map((g) => ({
    ...g,
    righe: righe.value.filter((r) => (r.scelta ? 'scelta' : r.stato) === g.stato),
  })).filter((g) => g.righe.length),
)
const daScaricare = computed(
  () => righe.value.filter((r) => r.scelta || ['nuova', 'cambiata'].includes(r.stato)).length,
)

// --- Choosing a badge by hand -----------------------------------------------------------------
function apri(chiave: string) {
  aperta.value = aperta.value === chiave ? '' : chiave
  cerca.value = ''
}
const trovati = computed(() => {
  const parola = cerca.value.trim().toLowerCase()
  return (lettura.value?.distintivi ?? []).filter(
    (d) => d.immagini.length && (!parola || d.nome.toLowerCase().includes(parola)),
  )
})
function scegli(chiave: string, d: DistintivoSito, origine: string) {
  scelte.set(chiave, { chiave, codice_sito: d.codice_sito, origine })
  aperta.value = ''
}
function perNome(chiave: string) {
  scelte.set(chiave, { chiave, codice_sito: null, origine: '' })
  aperta.value = ''
}
</script>

<template>
  <section id="immagini-progressione" class="mb-7">
    <h2 class="h5">Immagini della Progressione</h2>
    <p class="small fg-2">
      Le immagini di specialità, brevetti, tappe, momenti e Promessa, che si vedono nella
      Progressione Personale. Vengono dal sito dello ScoutShop Campania, sono dell'AGESCI e restano
      solo su questo server: usale con il permesso di chi le pubblica. Si aggiornano solo quando lo
      chiedi tu, e prima di cambiarle vedi l'anteprima.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="lettura?.errore" class="alert theme-warning small" role="alert">
      {{ lettura.errore }}
    </div>
    <div v-if="dati" class="card card-body">
      <p class="small mb-3">
        Hanno un'immagine <strong>{{ dati.con_immagine }}</strong> voci su {{ dati.totale }}.
      </p>
      <p v-if="lavora && inLettura" class="small mb-3" role="status">
        Leggo il sito dello ScoutShop: ci vuole qualche secondo…
      </p>
      <p v-else-if="lavora" class="small mb-3" role="status">
        Scarico le immagini: {{ lettura!.scaricate + lettura!.non_scaricate.length }} di
        {{ lettura!.da_scaricare }}. Puoi anche lasciare questa pagina.
      </p>
      <div v-else-if="lettura?.applicata" class="alert theme-success small" role="status">
        <div>
          Immagini aggiornate: {{ lettura.scaricate }} scaricate.
          <template v-if="lettura.non_scaricate.length">
            Non scaricate: {{ lettura.non_scaricate.join(', ') }}. Ripeti l'aggiornamento per
            riprovare.
          </template>
        </div>
      </div>

      <template v-if="daVedere">
        <div v-for="g in gruppi" :key="g.stato" class="mb-3">
          <SezioneApribile :titolo="`${g.titolo} (${g.righe.length})`" :aperta="g.aperto">
            <ul class="list-group">
              <li v-for="r in g.righe" :key="r.chiave" class="list-group-item">
                <div class="d-flex align-items-center gap-3">
                  <img
                    v-if="r.piccola || r.attuale"
                    class="anteprima"
                    :src="r.piccola || r.attuale"
                    alt=""
                    loading="lazy"
                    referrerpolicy="no-referrer"
                  />
                  <div class="flex-grow-1 small">
                    <strong>{{ r.nome }}</strong> <span class="fg-2">· {{ r.gruppo }}</span>
                    <div class="fg-2">
                      <template v-if="r.nome_sito">Sul sito: {{ r.nome_sito }}</template>
                      <template v-else-if="r.scelta">Torna a quello trovato per nome</template>
                      <template v-else>Sul sito non c'è un distintivo con questo nome</template>
                      <template v-if="r.a_mano && !r.scelta"> (scelto a mano)</template>
                    </div>
                  </div>
                  <button
                    type="button"
                    class="btn btn-sm btn-link"
                    :aria-expanded="aperta === r.chiave"
                    @click="apri(r.chiave)"
                  >
                    {{ r.nome_sito ? 'Cambia' : 'Scegli' }}
                  </button>
                </div>
                <div v-if="aperta === r.chiave" class="mt-3">
                  <label class="form-label small" :for="`cerca-${r.chiave}`"
                    >Quale distintivo del sito è «{{ r.nome }}»</label
                  >
                  <input
                    :id="`cerca-${r.chiave}`"
                    v-model="cerca"
                    type="search"
                    class="form-control form-control-sm mb-3"
                    placeholder="Cerca per nome…"
                    autocomplete="off"
                  />
                  <ul class="griglia list-unstyled">
                    <template v-for="d in trovati" :key="d.codice_sito">
                      <li v-for="(i, n) in d.immagini" :key="i.origine">
                        <button type="button" class="voce" @click="scegli(r.chiave, d, i.origine)">
                          <img
                            class="anteprima"
                            :src="i.piccola"
                            alt=""
                            loading="lazy"
                            referrerpolicy="no-referrer"
                          />
                          <span class="small"
                            >{{ d.nome
                            }}<template v-if="d.immagini.length > 1">
                              (immagine {{ n + 1 }})</template
                            ></span
                          >
                        </button>
                      </li>
                    </template>
                  </ul>
                  <p v-if="!trovati.length" class="small fg-2">
                    Nessun distintivo con questo nome.
                  </p>
                  <button
                    v-if="r.a_mano || r.scelta"
                    type="button"
                    class="btn btn-sm btn-link"
                    @click="perNome(r.chiave)"
                  >
                    Torna a quello trovato per nome
                  </button>
                </div>
              </li>
            </ul>
          </SezioneApribile>
        </div>
        <div class="form-field mb-3">
          <input id="immagini-tutte" v-model="tutte" type="checkbox" class="check" />
          <label class="small" for="immagini-tutte"
            >Scarica di nuovo tutte le immagini, anche quelle già aggiornate</label
          >
        </div>
      </template>
      <div class="d-flex flex-wrap gap-3">
        <button
          v-if="daVedere"
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="inCorso || (!daScaricare && !tutte)"
          @click="applica"
        >
          {{ tutte ? 'Applica e scarica tutte' : `Applica (${daScaricare})` }}
        </button>
        <button
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          :disabled="inCorso || lavora"
          @click="leggi"
        >
          {{ daVedere ? 'Leggi di nuovo il sito' : 'Aggiorna dallo ScoutShop' }}
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.anteprima {
  flex: none;
  width: 3.5rem;
  height: 3.5rem;
  object-fit: contain;
}
.griglia {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(7rem, 1fr));
  gap: 0.5rem;
  max-height: 22rem;
  overflow-y: auto;
}
.voce {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.25rem;
  width: 100%;
  height: 100%;
  padding: 0.5rem 0.25rem;
  border: 1px solid var(--bs-border-color);
  border-radius: var(--bs-border-radius);
  background: none;
  color: inherit;
  overflow-wrap: anywhere;
}
.voce:hover {
  background: var(--ag-primary-subtle);
}
</style>
