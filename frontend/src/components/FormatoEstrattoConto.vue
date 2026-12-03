<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'

import {
  api,
  euro,
  type AnteprimaFormato,
  type FormatoConto,
  type FormatoEstratto,
} from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// The format of another bank's file for this account (DEC-503): from a sample file, the
// header's line and which column is what, with the preview of the lines it reads. The
// optional AI may propose it; the treasurer checks it before saving. Nothing of the file is
// kept on the device nor on the server.
const props = defineProps<{ cassa: number }>()
const emit = defineEmits<{ cambiato: [] }>()
const { errore, inCorso, esegui } = useErrore()
const conto = ref<FormatoConto | null>(null)
const file = ref<File | null>(null)
const anteprima = ref<AnteprimaFormato | null>(null)
const esito = ref('')

const VUOTO: FormatoEstratto = {
  riga_intestazione: 1,
  colonna_data: '',
  colonna_descrizione: '',
  colonna_dettaglio: '',
  colonna_importo: '',
  colonna_accrediti: '',
  colonna_addebiti: '',
  colonna_data_valuta: '',
  colonna_saldo: '',
  formato_data: '%d/%m/%Y',
  separatore_decimali: ',',
}
const formato = reactive<FormatoEstratto>({ ...VUOTO })
const importoUnico = ref(true)

async function carica() {
  conto.value = (await esegui(() => api.formatoConto(props.cassa))) ?? null
  Object.assign(formato, conto.value?.formato ?? VUOTO)
  importoUnico.value = !formato.colonna_accrediti
}
onMounted(carica)
watch(() => props.cassa, carica)

// The headers of the chosen line of the sample file.
const intestazioni = computed(() =>
  (anteprima.value?.inizio[formato.riga_intestazione - 1] ?? []).filter((h) => h),
)
const RUOLI: [keyof FormatoEstratto, string, boolean][] = [
  ['colonna_data', 'Data', true],
  ['colonna_descrizione', 'Descrizione', true],
  ['colonna_dettaglio', 'Dettaglio (facoltativo)', false],
  ['colonna_data_valuta', 'Data valuta (facoltativa)', false],
  ['colonna_saldo', 'Saldo dopo ogni riga (facoltativo)', false],
]

async function scegliFile(evento: Event) {
  file.value = (evento.target as HTMLInputElement).files?.[0] ?? null
  esito.value = ''
  if (file.value) await prova(false)
}
async function prova(conFormato = true) {
  if (!file.value) return
  const f = file.value
  if (importoUnico.value) formato.colonna_accrediti = formato.colonna_addebiti = ''
  else formato.colonna_importo = ''
  anteprima.value =
    (await esegui(() =>
      api.anteprimaFormato(props.cassa, f, conFormato && formato.colonna_data ? formato : null),
    )) ?? null
}
async function proponi() {
  if (!file.value) return
  const f = file.value
  esito.value = ''
  const risposta = await esegui(() => api.proponiFormato(props.cassa, f))
  if (!risposta?.proposta) return
  Object.assign(formato, risposta.proposta)
  importoUnico.value = !formato.colonna_accrediti
  anteprima.value = risposta
  esito.value = "Proposta dell'IA: controllala con l'anteprima qui sotto prima di salvarla."
}
async function salva() {
  if (importoUnico.value) formato.colonna_accrediti = formato.colonna_addebiti = ''
  else formato.colonna_importo = ''
  const fatto = await esegui(() => api.salvaFormatoConto(props.cassa, { ...formato }))
  if (!fatto) return
  conto.value = fatto
  esito.value = 'Formato salvato: ora puoi caricare i file di questa banca.'
  emit('cambiato')
}
async function togli() {
  const fatto = await esegui(() => api.togliFormatoConto(props.cassa))
  if (!fatto) return
  conto.value = fatto
  Object.assign(formato, VUOTO)
  esito.value = 'Formato tolto.'
  emit('cambiato')
}
const data = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
</script>

<template>
  <section v-if="conto" class="card card-body mb-5">
    <h2 class="h6">Formato di un'altra banca</h2>
    <p class="form-text">
      Se la banca di questo conto non è Intesa Sanpaolo, indica una volta come è fatto il suo file
      (Excel o CSV): poi lo carichi come gli altri. Scegli un file di esempio, la riga delle
      intestazioni e quale colonna è cosa; l'anteprima mostra le righe lette.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <p v-if="conto.formato" class="small">
      Questo conto ha già un formato: data in «{{ conto.formato.colonna_data }}», importi in «{{
        conto.formato.colonna_importo ||
        `${conto.formato.colonna_accrediti}» e «${conto.formato.colonna_addebiti}`
      }}».
      <button type="button" class="btn btn-sm btn-link px-0" :disabled="inCorso" @click="togli">
        Togli il formato
      </button>
    </p>

    <div class="row g-3 align-items-end mb-3">
      <div class="col-12 md:col-8">
        <label class="form-label small" for="formato-file">File di esempio della banca</label>
        <input
          id="formato-file"
          type="file"
          accept=".xlsx,.csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv"
          class="form-control form-control-sm"
          @change="scegliFile"
        />
      </div>
      <div v-if="conto.ia && file" class="col-12 md:col-4">
        <button
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          :disabled="inCorso"
          @click="proponi"
        >
          Proponi con l'IA
        </button>
      </div>
    </div>
    <p v-if="conto.ia && file" class="form-text mt-0">
      All'IA vanno solo le intestazioni e due righe in cui ogni testo è sostituito: restano solo
      date e importi.
    </p>

    <template v-if="anteprima">
      <details class="mb-3">
        <summary class="small">Le prime righe del file</summary>
        <div class="table-responsive">
          <table class="table table-sm small mb-0">
            <tbody>
              <tr v-for="(riga, n) in anteprima.inizio" :key="n">
                <th scope="row" class="fg-2">{{ n + 1 }}</th>
                <td v-for="(c, k) in riga" :key="k">{{ c }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </details>

      <form class="row g-3 align-items-end" @submit.prevent="salva">
        <div class="col-6 md:col-3">
          <label class="form-label small" for="formato-riga">Riga delle intestazioni</label>
          <input
            id="formato-riga"
            v-model.number="formato.riga_intestazione"
            type="number"
            min="1"
            :max="anteprima.inizio.length"
            class="form-control form-control-sm"
            required
          />
        </div>
        <div class="col-6 md:col-4">
          <label class="form-label small" for="formato-date">Formato delle date</label>
          <select
            id="formato-date"
            v-model="formato.formato_data"
            class="form-control form-control-sm"
          >
            <option v-for="f in conto.formati_data" :key="f.valore" :value="f.valore">
              {{ f.nome }}
            </option>
          </select>
        </div>
        <div class="col-6 md:col-3">
          <label class="form-label small" for="formato-decimali">Decimali con</label>
          <select
            id="formato-decimali"
            v-model="formato.separatore_decimali"
            class="form-control form-control-sm"
          >
            <option value=",">la virgola (12,50)</option>
            <option value=".">il punto (12.50)</option>
          </select>
        </div>

        <div v-for="[campo, nome, obbligatoria] in RUOLI" :key="campo" class="col-12 md:col-6">
          <label class="form-label small" :for="`formato-${campo}`">{{ nome }}</label>
          <select
            :id="`formato-${campo}`"
            v-model="formato[campo]"
            class="form-control form-control-sm"
            :required="obbligatoria"
          >
            <option value="">{{ obbligatoria ? 'Scegli…' : 'Nessuna' }}</option>
            <option v-for="h in intestazioni" :key="h" :value="h">{{ h }}</option>
          </select>
        </div>

        <div class="col-12">
          <div class="form-field mb-1">
            <input
              id="formato-unico"
              v-model="importoUnico"
              type="radio"
              class="radio"
              :value="true"
            />
            <label for="formato-unico">Una colonna con l'importo (negativo per le uscite)</label>
          </div>
          <div class="form-field">
            <input
              id="formato-due"
              v-model="importoUnico"
              type="radio"
              class="radio"
              :value="false"
            />
            <label for="formato-due">Due colonne: accrediti e addebiti</label>
          </div>
        </div>
        <div v-if="importoUnico" class="col-12 md:col-6">
          <label class="form-label small" for="formato-importo">Importo</label>
          <select
            id="formato-importo"
            v-model="formato.colonna_importo"
            class="form-control form-control-sm"
            required
          >
            <option value="">Scegli…</option>
            <option v-for="h in intestazioni" :key="h" :value="h">{{ h }}</option>
          </select>
        </div>
        <template v-else>
          <div class="col-12 md:col-6">
            <label class="form-label small" for="formato-accrediti">Accrediti (entrate)</label>
            <select
              id="formato-accrediti"
              v-model="formato.colonna_accrediti"
              class="form-control form-control-sm"
              required
            >
              <option value="">Scegli…</option>
              <option v-for="h in intestazioni" :key="h" :value="h">{{ h }}</option>
            </select>
          </div>
          <div class="col-12 md:col-6">
            <label class="form-label small" for="formato-addebiti">Addebiti (uscite)</label>
            <select
              id="formato-addebiti"
              v-model="formato.colonna_addebiti"
              class="form-control form-control-sm"
              required
            >
              <option value="">Scegli…</option>
              <option v-for="h in intestazioni" :key="h" :value="h">{{ h }}</option>
            </select>
          </div>
        </template>

        <div class="col-12 d-flex flex-wrap gap-3">
          <button
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            :disabled="inCorso || !formato.colonna_data"
            @click="prova()"
          >
            Anteprima
          </button>
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Salva il formato
          </button>
        </div>
      </form>

      <div v-if="anteprima.errore" class="alert theme-warning small mt-3 mb-0" role="status">
        <div>{{ anteprima.errore }}</div>
      </div>
      <div v-if="anteprima.movimenti.length" class="mt-3">
        <p class="small mb-1">Righe lette: {{ anteprima.letti }}. Le prime, dalla più vecchia:</p>
        <div class="table-responsive">
          <table class="table table-sm small mb-0">
            <thead>
              <tr>
                <th scope="col">Data</th>
                <th scope="col">Descrizione</th>
                <th scope="col" class="text-end">Importo</th>
                <th scope="col" class="text-end">Saldo</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(m, n) in anteprima.movimenti" :key="n">
                <td>{{ data(m.data) }}</td>
                <td>
                  {{ m.descrizione }}
                  <span v-if="m.dettaglio" class="fg-2"> · {{ m.dettaglio }}</span>
                </td>
                <td class="text-end">{{ euro(m.importo) }}</td>
                <td class="text-end">{{ m.saldo === null ? '—' : euro(m.saldo) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
  </section>
</template>
