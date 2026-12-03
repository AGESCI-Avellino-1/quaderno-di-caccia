<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, ref, watch } from 'vue'

import { api, allegatoVerbale, verbalePdf, verbaleZip, type Verbale } from '@/api/qdc'
import { caricaAPezzi, misura } from '@/components/allegatiVerbale'
import VerbaleAssemblea from '@/components/VerbaleAssemblea.vue'
import SceltaDaElenco from '@/components/SceltaDaElenco.vue'
import { opzioniDa } from '@/components/sceltaDaElenco'
import { useErrore } from '@/composables/useErrore'

// The minutes of a meeting (DEC-322…DEC-331): online only, never kept on the device. What
// each user may do comes from the backend, which answers 404 to who may not read: then
// there is nothing here. The text is asked for only when opened, because a read of the
// Co.Ca.'s minutes goes to the access log (DEC-329).
const EditorTesto = defineAsyncComponent(() => import('@/components/EditorTesto.vue'))
const editor = ref<{ inserisci: (testo: string) => void } | null>(null)
const props = defineProps<{
  evento: number
  /** Changes when the page sends the attendance: who is present comes again (#135). */
  presenze?: number
}>()
// The assembly's data saved: the minutes written with them (the budget's) show them again.
const emit = defineEmits<{ datiSalvati: [] }>()
const { errore, inCorso, esegui } = useErrore()
const verbale = ref<Verbale | null>(null)
const aperto = ref(false)
const testo = ref('')
const salvato = ref(false)
const redattore = ref<number | null>(null)
const confermaDefinitivo = ref(false)
const riapertura = ref<string | null>(null)
const caricamento = ref<{ nome: string; percentuale: number } | null>(null)
const daTogliere = ref<number | null>(null)
const presidente = ref<number | null>(null)
const segretari = ref<number[]>([])
// The form of the template asks again when the offices change: they are in its text.
const giro = ref(0)
// The text on screen as it will be, nothing saved (DEC-373).
const finestraAnteprima = ref<HTMLDialogElement | null>(null)
const anteprima = ref<{ testo: string; mancanti: string[] } | null>(null)
const mancanti = ref<string[]>([])

const definitivo = computed(() => verbale.value?.stato === 'DEFINITIVO')
const dimensioneAllegati = computed(() =>
  (verbale.value?.allegati ?? []).reduce((somma, a) => somma + a.dimensione, 0),
)

function mostra(dati: Verbale) {
  verbale.value = dati
  redattore.value = dati.redattore?.id ?? null
  presidente.value = dati.presidente_id
  segretari.value = [...dati.segretari_ids]
}

async function salvaCariche() {
  const dati = await esegui(() =>
    api.caricheVerbale(props.evento, presidente.value, segretari.value),
  )
  if (dati) mostra({ ...dati, testo: testo.value })
  giro.value++
}

onMounted(async () => {
  try {
    mostra(await api.verbale(props.evento))
  } catch {
    verbale.value = null
  }
})

// Only the candidates: the text being written stays, and no read goes to the access log.
watch(
  () => props.presenze,
  async () => {
    if (!verbale.value) return
    const dati = await esegui(() => api.verbale(props.evento))
    if (dati && verbale.value) verbale.value.candidati_cariche = dati.candidati_cariche
  },
)

async function apri() {
  const dati = await esegui(() => api.verbale(props.evento, true))
  if (!dati) return
  mostra(dati)
  testo.value = dati.testo
  aperto.value = true
}

async function salva() {
  salvato.value = false
  const dati = await esegui(() => api.scriviVerbale(props.evento, testo.value))
  if (!dati) return
  mostra(dati)
  salvato.value = true
}

async function apriAnteprima() {
  const dati = await esegui(() => api.anteprimaVerbale(props.evento, testo.value))
  if (!dati) return
  anteprima.value = dati
  finestraAnteprima.value?.showModal()
}

// Before the definitive: a placeholder with no value disappears, who writes must know (DEC-372).
async function chiediConferma() {
  const dati = verbale.value?.da_modello
    ? null
    : await esegui(() => api.anteprimaVerbale(props.evento, testo.value))
  mancanti.value = dati?.mancanti ?? []
  confermaDefinitivo.value = true
}

async function indica() {
  const dati = await esegui(() => api.indicaRedattore(props.evento, redattore.value))
  if (dati) mostra(dati)
}

async function nonPrevisto(valore: boolean) {
  const dati = await esegui(() => api.verbaleNonPrevisto(props.evento, valore))
  if (dati) mostra(dati)
}

async function rendiDefinitivo() {
  const daModello = verbale.value?.da_modello ?? false
  if (!daModello) {
    // What is on screen is what becomes definitive.
    const scritto = await esegui(() => api.scriviVerbale(props.evento, testo.value))
    if (!scritto) return
  }
  const dati = await esegui(() => api.verbaleDefinitivo(props.evento))
  confermaDefinitivo.value = false
  if (!dati) return
  if (daModello) testo.value = dati.testo
  mostra({ ...dati, testo: testo.value })
}

async function riapri() {
  const dati = await esegui(() => api.riapriVerbale(props.evento, riapertura.value ?? ''))
  if (!dati) return
  mostra(dati)
  testo.value = dati.testo
  aperto.value = true
  riapertura.value = null
}

async function carica(evento: Event) {
  const campo = evento.target as HTMLInputElement
  const file = campo.files?.[0]
  campo.value = ''
  if (!file || !verbale.value) return
  const pezzo = verbale.value.pezzo
  caricamento.value = { nome: file.name, percentuale: 0 }
  await esegui(async () => {
    const allegato = await api.nuovoAllegatoVerbale(props.evento, file.name, file.size)
    await caricaAPezzi(allegato.id, file, pezzo, (percentuale) => {
      caricamento.value = { nome: file.name, percentuale }
    })
    mostra({ ...(await api.verbale(props.evento)), testo: testo.value })
  })
  caricamento.value = null
}

async function togli(id: number) {
  const fatto = await esegui(async () => {
    await api.togliAllegatoVerbale(id)
    mostra({ ...(await api.verbale(props.evento)), testo: testo.value })
    return true
  })
  if (fatto) daTogliere.value = null
}

const testoApri = computed(() => {
  if (!verbale.value?.puo_scrivere) return 'Leggi il verbale'
  return verbale.value.da_modello ? 'Compila il verbale' : 'Scrivi il verbale'
})
const quando = (iso: string) => new Date(iso).toLocaleString('it-IT')
</script>

<template>
  <section v-if="verbale" class="card card-body mb-5">
    <div class="d-flex flex-wrap align-items-center gap-3 mb-3">
      <h2 class="h5 mb-0">Verbale</h2>
      <span v-if="verbale.non_previsto" class="badge theme-secondary">Non previsto</span>
      <span v-else-if="definitivo" class="badge theme-success">Definitivo</span>
      <span v-else class="badge theme-warning">Bozza</span>
    </div>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <p v-if="verbale.redattore && !definitivo" class="small fg-2 mb-3">
      Lo scrive {{ verbale.redattore.nome }} {{ verbale.redattore.cognome }}.
    </p>
    <p v-else-if="verbale.autore_nome" class="small fg-2 mb-3">
      Scritto da {{ verbale.autore_nome }}.
    </p>

    <button
      v-if="!aperto"
      type="button"
      class="btn btn-sm btn-outline theme-primary align-self-start mb-3"
      :disabled="inCorso"
      @click="apri"
    >
      {{ testoApri }}
    </button>

    <template v-if="aperto">
      <VerbaleAssemblea
        v-if="verbale.puo_scrivere && verbale.da_modello"
        :key="giro"
        :evento="evento"
        :presenze="presenze"
        @salvato="emit('datiSalvati')"
      />
      <form v-if="verbale.puo_scrivere" class="mb-3" @submit.prevent="salva">
        <div v-if="verbale.segnaposto?.length" class="mb-3">
          <p class="form-text mt-0 mb-1">
            Tocca un dato per inserirlo dove sei: nel verbale definitivo trovi il valore.
          </p>
          <div class="d-flex flex-wrap gap-1">
            <button
              v-for="s in verbale.segnaposto"
              :key="s"
              type="button"
              class="btn btn-sm btn-outline"
              @click="editor?.inserisci(s)"
            >
              {{ s }}
            </button>
          </div>
        </div>
        <EditorTesto
          v-if="!verbale.da_modello"
          ref="editor"
          v-model="testo"
          etichetta="Testo del verbale"
        />
        <p v-if="verbale.con_ordine_del_giorno" class="form-text mt-1 mb-0">
          Dove c'è [Ordine del giorno], nel verbale definitivo trovi l'ordine del giorno della
          riunione. Puoi toglierlo o
          <button
            type="button"
            class="btn btn-link btn-sm p-0 align-baseline"
            @click="editor?.inserisci('[Ordine del giorno]')"
          >
            inserirlo dove sei
          </button>
        </p>
        <div class="d-flex flex-wrap align-items-center gap-3 mt-3">
          <button
            v-if="!verbale.da_modello"
            type="submit"
            class="btn btn-sm btn-solid theme-primary"
            :disabled="inCorso"
          >
            Salva la bozza
          </button>
          <button
            v-if="!verbale.da_modello"
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            :disabled="inCorso"
            @click="apriAnteprima"
          >
            Anteprima
          </button>
          <span v-if="salvato" class="small fg-2" role="status">Salvato.</span>
          <template v-if="verbale.puo_indicare">
            <button
              v-if="!confermaDefinitivo"
              type="button"
              class="btn btn-sm btn-outline theme-primary"
              :disabled="inCorso"
              @click="chiediConferma"
            >
              Rendi definitivo
            </button>
            <span v-else class="small">
              <template v-if="mancanti.length">
                Resteranno vuoti: {{ mancanti.join('; ') }}.
              </template>
              Da definitivo lo leggono tutti quelli che ne hanno diritto. Confermi?
              <button
                type="button"
                class="btn btn-sm btn-solid theme-primary py-0"
                :disabled="inCorso"
                @click="rendiDefinitivo"
              >
                Sì
              </button>
              <button
                type="button"
                class="btn btn-sm btn-link py-0"
                @click="confermaDefinitivo = false"
              >
                No
              </button>
            </span>
          </template>
        </div>
      </form>
      <!-- eslint-disable-next-line vue/no-v-html -- HTML cleaned by the server (DEC-322) -->
      <div v-else-if="verbale.testo" class="mb-3" v-html="verbale.testo"></div>
      <p v-else class="fg-2 small mb-3">Il verbale è ancora vuoto.</p>
      <dialog ref="finestraAnteprima" class="dialog" aria-labelledby="anteprima-verbale">
        <div class="dialog-body">
          <h2 id="anteprima-verbale" class="h5">Anteprima del verbale</h2>
          <div v-if="anteprima?.mancanti.length" class="alert theme-warning small" role="status">
            <div>Mancano: {{ anteprima.mancanti.join('; ') }}.</div>
          </div>
          <!-- eslint-disable-next-line vue/no-v-html -- HTML cleaned by the server (DEC-322) -->
          <div class="qdc-anteprima mb-3" v-html="anteprima?.testo"></div>
          <button
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            @click="finestraAnteprima?.close()"
          >
            Chiudi
          </button>
        </div>
      </dialog>
    </template>

    <template v-if="aperto && verbale.tipo === 'SOCI'">
      <p v-if="verbale.presidente && !verbale.puo_cariche" class="mb-1">
        <strong>Presidente</strong> {{ verbale.presidente }}
      </p>
      <p v-if="verbale.segretari.length && !verbale.puo_cariche" class="mb-3">
        <strong>Segretari</strong> {{ verbale.segretari.join(', ') }}
      </p>
      <!-- From the template they are in its form, with the rest of the data (#135). -->
      <form
        v-if="verbale.puo_cariche && !verbale.da_modello"
        class="mb-3"
        @submit.prevent="salvaCariche"
      >
        <p v-if="!verbale.candidati_cariche.length" class="small fg-2 mb-1">
          Presidente e segretari si scelgono tra i presenti: segna prima le presenze.
        </p>
        <template v-else>
          <div class="row g-3 mb-3">
            <div class="col-12 md:col-6">
              <label class="form-label small" :for="`presidente-${evento}`">Presidente</label>
              <SceltaDaElenco
                :id="`presidente-${evento}`"
                v-model="presidente"
                :opzioni="opzioniDa(verbale.candidati_cariche)"
                vuoto="Nessuno scelto"
              />
            </div>
            <div class="col-12 md:col-6">
              <label class="form-label small" :for="`segretari-${evento}`">Segretari</label>
              <SceltaDaElenco
                :id="`segretari-${evento}`"
                v-model="segretari"
                :opzioni="opzioniDa(verbale.candidati_cariche)"
                multipla
              />
            </div>
          </div>
          <button type="submit" class="btn btn-sm btn-outline theme-primary" :disabled="inCorso">
            Salva presidente e segretari
          </button>
        </template>
      </form>
    </template>

    <details v-if="aperto && verbale.presenti.length" class="mb-3">
      <summary>Presenti ({{ verbale.presenti.length }})</summary>
      <ul class="list-unstyled small mb-0 mt-1">
        <li v-for="(p, i) in verbale.presenti" :key="i">
          {{ p.nome }}
          <span v-if="verbale.tipo === 'SOCI'" class="fg-2">
            · {{ p.qualita }} · {{ p.voto ? 'con diritto di voto' : 'senza diritto di voto' }}
          </span>
        </li>
      </ul>
    </details>

    <form v-if="verbale.puo_indicare" class="row g-3 align-items-end mb-3" @submit.prevent="indica">
      <div class="col-12 sm:col-8">
        <label class="form-label small" :for="`redattore-${evento}`">Chi lo scrive</label>
        <SceltaDaElenco
          :id="`redattore-${evento}`"
          v-model="redattore"
          :opzioni="opzioniDa(verbale.candidati)"
          vuoto="Nessuno in particolare"
        />
      </div>
      <div class="col-12 sm:col-4">
        <button
          type="submit"
          class="btn btn-sm btn-outline theme-primary w-100"
          :disabled="inCorso"
        >
          Indica
        </button>
      </div>
    </form>

    <div v-if="verbale.puo_dire_non_previsto" class="form-field mb-3">
      <input
        :id="`non-previsto-${evento}`"
        type="checkbox"
        class="check"
        :checked="verbale.non_previsto"
        :disabled="inCorso"
        @change="nonPrevisto(($event.target as HTMLInputElement).checked)"
      />
      <label :for="`non-previsto-${evento}`">
        Per questa riunione il verbale non c'è (non arrivano più promemoria)
      </label>
    </div>

    <h3 class="h6">Allegati</h3>
    <ul class="list-unstyled mb-3">
      <li
        v-for="a in verbale.allegati"
        :key="a.id"
        class="d-flex flex-wrap align-items-center gap-3"
      >
        <a :href="allegatoVerbale(a.id)" :data-dimensione="a.dimensione">{{ a.nome_file }}</a>
        <span class="small fg-2">{{ misura(a.dimensione) }}</span>
        <template v-if="verbale.puo_scrivere && (!a.di_convocazione || verbale.puo_indicare)">
          <button
            v-if="daTogliere !== a.id"
            type="button"
            class="btn btn-link btn-sm p-0"
            @click="daTogliere = a.id"
          >
            togli
          </button>
          <span v-else class="small">
            Toglierlo?
            <button
              type="button"
              class="btn btn-sm btn-solid theme-danger py-0"
              :disabled="inCorso"
              @click="togli(a.id)"
            >
              Sì
            </button>
            <button type="button" class="btn btn-sm btn-link py-0" @click="daTogliere = null">
              No
            </button>
          </span>
        </template>
      </li>
      <li v-if="!verbale.allegati.length" class="fg-2 small">Nessun allegato.</li>
    </ul>
    <div v-if="verbale.puo_scrivere" class="mb-3">
      <label class="form-label small" :for="`allegato-${evento}`">
        Aggiungi un file (PDF, immagini, Word, Excel, PowerPoint, audio, video), al massimo
        {{ misura(verbale.massimo_allegato) }}
      </label>
      <input
        :id="`allegato-${evento}`"
        type="file"
        class="form-control form-control-sm"
        :disabled="!!caricamento"
        @change="carica"
      />
      <p v-if="caricamento" class="small fg-2 mb-0 mt-1" role="status">
        Carico {{ caricamento.nome }}: {{ caricamento.percentuale }}%. Non chiudere la pagina.
      </p>
    </div>

    <div v-if="verbale.puo_stampare" class="d-flex flex-wrap gap-3 mb-3">
      <a :href="verbalePdf(evento)" class="btn btn-sm btn-outline theme-primary">Scarica il PDF</a>
      <a
        v-if="verbale.zip_possibile && verbale.allegati.length"
        :href="verbaleZip(evento)"
        :data-dimensione="dimensioneAllegati"
        class="btn btn-sm btn-outline theme-primary"
      >
        Scarica lo ZIP con gli allegati
      </a>
      <span v-else-if="verbale.allegati.length && !verbale.zip_possibile" class="small fg-2">
        Gli allegati superano 2 GB: scaricali uno per uno.
      </span>
    </div>

    <form
      v-if="verbale.puo_riaprire && riapertura !== null"
      class="row g-3 align-items-end mb-3"
      @submit.prevent="riapri"
    >
      <div class="col-12 sm:col-8">
        <label class="form-label small" :for="`riapertura-${evento}`">Perché lo riapri</label>
        <input
          :id="`riapertura-${evento}`"
          v-model="riapertura"
          class="form-control form-control-sm"
          maxlength="300"
          required
        />
      </div>
      <div class="col-12 sm:col-4 d-flex gap-3">
        <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
          Riapri
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="riapertura = null">
          Annulla
        </button>
      </div>
    </form>
    <button
      v-else-if="verbale.puo_riaprire"
      type="button"
      class="btn btn-link btn-sm p-0 align-self-start"
      @click="riapertura = ''"
    >
      Riapri il verbale
    </button>

    <details v-if="verbale.accessi" class="mt-3 small">
      <summary>Chi l'ha letto</summary>
      <ul class="list-unstyled mb-0 mt-1">
        <li v-for="(a, i) in verbale.accessi" :key="i">
          {{ quando(a.quando) }} · {{ a.chi }} · {{ a.azione }}
        </li>
        <li v-if="!verbale.accessi.length" class="fg-2">Nessuna lettura.</li>
      </ul>
    </details>
  </section>
</template>
