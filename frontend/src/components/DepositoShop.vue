<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'

import {
  api,
  CATEGORIE_SHOP,
  fileDepositoShop,
  nomeCategoriaShop,
  type AnteprimaDepositoShop,
  type DepositoBreveShop,
  type DepositoShop,
  type MovimentoDepositoShop,
  type RigaDepositoShop,
} from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// The pieces already bought (DEC-543): a stock of the group and one per unit, two linked units
// sharing theirs. Every capo sees and does everything: counts by hand or with an Excel file,
// the threshold below which to buy again, the moves between stocks. The families are never
// told of it. Online only.
const MASSIMO_RIGHE = 100
const { errore, inCorso, esegui } = useErrore()
const depositi = ref<DepositoBreveShop[]>([])
const scelto = ref<number | null>(null) // null = the group's
const deposito = ref<DepositoShop | null>(null)
const esito = ref('')

const mostra = ref<'presenti' | 'ricomprare' | 'tutto'>('presenti')
const categoria = ref('')
const cerca = ref('')

async function carica() {
  const chiesto = scelto.value
  const letto = await esegui(() => api.depositoShop(chiesto))
  if (letto && chiesto === scelto.value) deposito.value = letto
}
onMounted(async () => {
  depositi.value = (await esegui(() => api.depositiShop())) ?? []
  const mio = depositi.value.find((d) => d.mio)
  if (mio)
    scelto.value = mio.unita_id // the watch loads it
  else await carica()
})
watch(scelto, async () => {
  deposito.value = null
  chiudi()
  anteprima.value = null
  esito.value = ''
  await carica()
})

const chiave = (r: { articolo_id: number; taglia: string }) => `${r.articolo_id}|${r.taglia}`
const liberi = (r: RigaDepositoShop) => r.pezzi - r.prenotati
const daRicomprare = (r: RigaDepositoShop) => r.soglia !== null && liberi(r) < r.soglia
const vuoto = computed(() => !!deposito.value && !deposito.value.righe.some((r) => r.pezzi))
const filtrate = computed(() => {
  const parole = cerca.value.trim().toLowerCase().split(/\s+/).filter(Boolean)
  return (deposito.value?.righe ?? []).filter(
    (r) =>
      (mostra.value === 'tutto' ||
        (mostra.value === 'ricomprare' ? daRicomprare(r) : r.pezzi !== 0 || r.prenotati > 0)) &&
      (!categoria.value || r.categoria === categoria.value) &&
      parole.every((p) => `${r.nome_articolo} ${r.taglia}`.toLowerCase().includes(p)),
  )
})
const visibili = computed(() => filtrate.value.slice(0, MASSIMO_RIGHE))

// --- One item -------------------------------------------------------------------------------
const aperta = reactive({
  chiave: '',
  azione: '' as '' | 'conta' | 'sposta' | 'movimenti',
  pezzi: 0,
  soglia: '' as number | string,
  motivo: '',
  a: '' as number | string, // 0 = the group's
  quantita: 1,
})
const movimenti = ref<MovimentoDepositoShop[]>([])
function chiudi() {
  aperta.chiave = ''
}
function apri(r: RigaDepositoShop, azione: 'conta' | 'sposta') {
  esito.value = ''
  Object.assign(aperta, {
    chiave: chiave(r),
    azione,
    pezzi: r.pezzi,
    soglia: r.soglia ?? '',
    motivo: '',
    a: '',
    quantita: 1,
  })
}
async function vediMovimenti(r: RigaDepositoShop) {
  const letti = await esegui(() => api.movimentiDepositoShop(r.articolo_id, r.taglia, scelto.value))
  if (!letti) return
  movimenti.value = letti
  Object.assign(aperta, { chiave: chiave(r), azione: 'movimenti' })
}
const altri = computed(() => depositi.value.filter((d) => d.unita_id !== scelto.value))
async function conta(r: RigaDepositoShop) {
  const fatto = await esegui(() =>
    api.contaDepositoShop({
      unita_id: scelto.value,
      motivo: aperta.motivo || 'Conteggio in sede',
      righe: [
        {
          articolo_id: r.articolo_id,
          taglia: r.taglia,
          prima: r.pezzi,
          pezzi: aperta.pezzi,
          soglia: Number(aperta.soglia) || 0,
        },
      ],
    }),
  )
  if (!fatto) return
  chiudi()
  esito.value = `${r.nome_articolo} ${r.taglia}`.trim() + ': salvato.'
  await carica()
}
async function sposta(r: RigaDepositoShop) {
  const fatto = await esegui(() =>
    api.spostaDepositoShop({
      articolo_id: r.articolo_id,
      taglia: r.taglia,
      da_unita_id: scelto.value,
      a_unita_id: Number(aperta.a) || null,
      quantita: aperta.quantita,
    }),
  )
  if (!fatto) return
  chiudi()
  deposito.value = fatto
  esito.value = 'Pezzi spostati.'
}

// --- With an Excel file: the differences first, then the confirmation -------------------------
const anteprima = ref<AnteprimaDepositoShop | null>(null)
const motivoFile = ref('')
async function leggiFile(evento: Event) {
  const campo = evento.target as HTMLInputElement
  const file = campo.files?.[0]
  campo.value = '' // the same file, corrected, can be chosen again
  if (!file) return
  esito.value = ''
  motivoFile.value = 'Conteggio con il file Excel'
  anteprima.value = (await esegui(() => api.anteprimaDepositoShop(scelto.value, file))) ?? null
}
async function confermaFile() {
  const fatto = await esegui(() =>
    api.contaDepositoShop({
      unita_id: scelto.value,
      motivo: motivoFile.value,
      righe: anteprima.value!.differenze.map((d) => ({
        articolo_id: d.articolo_id,
        taglia: d.taglia,
        prima: d.prima,
        pezzi: d.pezzi,
        soglia: d.soglia,
      })),
    }),
  )
  if (!fatto) return
  anteprima.value = null
  esito.value =
    fatto.cambiate === 1 ? 'Un articolo aggiornato.' : `${fatto.cambiate} articoli aggiornati.`
  await carica()
}
const quando = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
</script>

<template>
  <section>
    <p class="fg-2 small">
      I pezzi già comprati, del gruppo e delle unità: quando confermi una richiesta l'app propone di
      prenderli da qui invece di ordinarli. Ogni capo può contarli e spostarli da un deposito
      all'altro. Le famiglie non vedono il deposito.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>

    <div class="row g-3 align-items-end mb-3">
      <div class="col-12 md:col-6">
        <label class="form-label small" for="deposito-quale">Deposito</label>
        <select id="deposito-quale" v-model="scelto" class="form-control form-control-sm">
          <option v-for="d in depositi" :key="d.unita_id ?? 0" :value="d.unita_id">
            {{ d.nome }}
          </option>
        </select>
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" for="deposito-mostra">Mostra</label>
        <select id="deposito-mostra" v-model="mostra" class="form-control form-control-sm">
          <option value="presenti">Quello che c'è in deposito</option>
          <option value="ricomprare">Quello da ricomprare</option>
          <option value="tutto">Tutto il catalogo</option>
        </select>
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" for="deposito-categoria">Categoria</label>
        <select id="deposito-categoria" v-model="categoria" class="form-control form-control-sm">
          <option value="">Tutte</option>
          <option v-for="[c, n] in CATEGORIE_SHOP" :key="c" :value="c">{{ n }}</option>
        </select>
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" for="deposito-cerca">Cerca</label>
        <input
          id="deposito-cerca"
          v-model="cerca"
          type="search"
          class="form-control form-control-sm"
          placeholder="Promessa, camicia, specialità…"
        />
      </div>
    </div>

    <details class="card card-body mb-5">
      <summary class="small">Contare con un file Excel</summary>
      <p class="form-text mt-3">
        Scarica il file di questo deposito: ha un foglio per categoria. Scrivi i pezzi nella colonna
        gialla e ricaricalo qui: prima di salvare vedi cosa cambia. Una casella vuota non cambia
        niente, 0 vuol dire finiti.
      </p>
      <div class="d-flex flex-wrap align-items-end gap-3">
        <a :href="fileDepositoShop(scelto)" download class="btn btn-sm btn-outline theme-primary">
          Scarica il file
        </a>
        <div>
          <label class="form-label small" for="deposito-file">Ricarica il file compilato</label>
          <input
            id="deposito-file"
            type="file"
            accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            class="form-control form-control-sm"
            :disabled="inCorso"
            @change="leggiFile"
          />
        </div>
      </div>
      <form v-if="anteprima" class="mt-3" @submit.prevent="confermaFile">
        <p v-if="anteprima.non_riconosciute" class="small fg-danger">
          Righe non riconosciute, lasciate fuori: {{ anteprima.non_riconosciute }}.
        </p>
        <p v-if="!anteprima.differenze.length" class="small">Il file non cambia niente.</p>
        <template v-else>
          <h2 class="h6">Cosa cambia ({{ anteprima.differenze.length }})</h2>
          <ul class="list-group mb-3">
            <li
              v-for="d in anteprima.differenze"
              :key="chiave(d)"
              class="list-group-item small d-flex flex-wrap align-items-baseline gap-3"
            >
              <span class="me-auto">
                <strong>{{ d.nome_articolo }}</strong> {{ d.taglia }}
              </span>
              <span v-if="d.pezzi !== null">pezzi {{ d.prima }} → {{ d.pezzi }}</span>
              <span v-if="d.soglia !== null"
                >da ricomprare sotto {{ d.soglia_prima ?? '—' }} → {{ d.soglia || '—' }}</span
              >
              <span v-if="d.cambiato" class="fg-danger w-100">
                Dopo che hai scaricato il file il deposito è cambiato (erano {{ d.al_file }}):
                controlla il conto.
              </span>
            </li>
          </ul>
          <label class="form-label small" for="deposito-motivo-file">Motivo</label>
          <input
            id="deposito-motivo-file"
            v-model="motivoFile"
            maxlength="300"
            class="form-control form-control-sm mb-3"
            required
          />
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Salva le modifiche
          </button>
        </template>
        <button type="button" class="btn btn-sm btn-link" @click="anteprima = null">
          Lascia stare
        </button>
      </form>
    </details>

    <template v-if="deposito">
      <p v-if="vuoto && mostra === 'presenti'" class="small fg-2">
        Il deposito è vuoto. Per il primo conto scegli «Tutto il catalogo», oppure usa il file
        Excel.
      </p>
      <p v-else-if="!filtrate.length" class="small fg-2">Nessun articolo.</p>
      <ul class="list-group">
        <li v-for="r in visibili" :key="chiave(r)" class="list-group-item">
          <div class="d-flex flex-wrap align-items-baseline gap-3">
            <span class="me-auto">
              <strong>{{ r.nome_articolo }}</strong> {{ r.taglia }}
              <span class="small fg-2"> · {{ nomeCategoriaShop(r.categoria) }}</span>
            </span>
            <span v-if="!r.attivo" class="badge theme-secondary">fuori catalogo</span>
            <span v-if="daRicomprare(r)" class="badge theme-warning">da ricomprare</span>
            <strong>{{ r.pezzi }} {{ r.pezzi === 1 ? 'pezzo' : 'pezzi' }}</strong>
          </div>
          <div v-if="r.prenotati || r.soglia !== null" class="small fg-2">
            <template v-if="r.prenotati"
              >prenotati per richieste confermate: {{ r.prenotati }}</template
            >
            <template v-if="r.prenotati && r.soglia !== null"> · </template>
            <template v-if="r.soglia !== null">si ricompra sotto {{ r.soglia }}</template>
          </div>
          <div v-if="r.prenotati > r.pezzi" class="small fg-danger">
            Ne mancano {{ r.prenotati - r.pezzi }} per le richieste già confermate.
          </div>

          <div v-if="aperta.chiave !== chiave(r)" class="d-flex flex-wrap gap-1 mt-1">
            <button
              type="button"
              class="btn btn-sm btn-outline theme-primary"
              @click="apri(r, 'conta')"
            >
              Correggi…
            </button>
            <button
              v-if="liberi(r) > 0 && altri.length"
              type="button"
              class="btn btn-sm btn-outline theme-primary"
              @click="apri(r, 'sposta')"
            >
              Sposta…
            </button>
            <button type="button" class="btn btn-sm btn-link" @click="vediMovimenti(r)">
              Movimenti
            </button>
          </div>

          <form
            v-else-if="aperta.azione === 'conta'"
            class="row g-3 align-items-end mt-1"
            @submit.prevent="conta(r)"
          >
            <div class="col-6 md:col-3">
              <label class="form-label small" for="deposito-pezzi">Quanti ce ne sono</label>
              <input
                id="deposito-pezzi"
                v-model.number="aperta.pezzi"
                type="number"
                min="0"
                max="9999"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div class="col-6 md:col-3">
              <label class="form-label small" for="deposito-soglia">Da ricomprare sotto</label>
              <input
                id="deposito-soglia"
                v-model="aperta.soglia"
                type="number"
                min="0"
                max="9999"
                class="form-control form-control-sm"
                placeholder="facoltativo"
              />
            </div>
            <div class="col-12 md:col-6">
              <label class="form-label small" for="deposito-motivo">Motivo</label>
              <input
                id="deposito-motivo"
                v-model="aperta.motivo"
                maxlength="300"
                class="form-control form-control-sm"
                placeholder="Conteggio in sede"
              />
            </div>
            <div class="col-12 d-flex gap-3">
              <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
                Salva
              </button>
              <button type="button" class="btn btn-sm btn-link" @click="chiudi">
                Lascia stare
              </button>
            </div>
          </form>

          <form
            v-else-if="aperta.azione === 'sposta'"
            class="row g-3 align-items-end mt-1"
            @submit.prevent="sposta(r)"
          >
            <div class="col-6 md:col-3">
              <label class="form-label small" for="deposito-quanti">Quanti pezzi</label>
              <input
                id="deposito-quanti"
                v-model.number="aperta.quantita"
                type="number"
                min="1"
                :max="liberi(r)"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div class="col-12 md:col-6">
              <label class="form-label small" for="deposito-a">Nel deposito</label>
              <select
                id="deposito-a"
                v-model="aperta.a"
                class="form-control form-control-sm"
                required
              >
                <option v-for="d in altri" :key="d.unita_id ?? 0" :value="d.unita_id ?? 0">
                  {{ d.nome }}
                </option>
              </select>
            </div>
            <div class="col-12 d-flex gap-3">
              <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
                Sposta
              </button>
              <button type="button" class="btn btn-sm btn-link" @click="chiudi">
                Lascia stare
              </button>
            </div>
          </form>

          <div v-else class="small mt-1">
            <p v-if="!movimenti.length" class="fg-2 mb-1">Nessun movimento.</p>
            <ul class="mb-1">
              <li v-for="(m, n) in movimenti" :key="n">
                {{ quando(m.quando) }}: {{ m.quantita > 0 ? '+' : '−' }}{{ Math.abs(m.quantita) }} ·
                {{ m.motivo }}<template v-if="m.da"> · {{ m.da }}</template>
              </li>
            </ul>
            <button type="button" class="btn btn-sm btn-link px-0" @click="chiudi">Chiudi</button>
          </div>
        </li>
      </ul>
      <p v-if="filtrate.length > visibili.length" class="small fg-2 mt-3">
        Ne vedi {{ visibili.length }} su {{ filtrate.length }}: cerca un articolo o scegli una
        categoria.
      </p>
    </template>
  </section>
</template>
