<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import {
  api,
  euro,
  percorsoPagamentiEvento,
  type Cassa,
  type MetodoPagamento,
  type RigaPagamentoEvento,
  type SituazioneQuoteEvento,
} from '@/api/qdc'
import CampoImporto from '@/components/CampoImporto.vue'
import { useErrore } from '@/composables/useErrore'
import { leggiConCache } from '@/offline/cache'
import { scrivi } from '@/offline/outbox'

// Several fees of an event marked paid together (DEC-442): each ticked fee has its own
// amount, day, way, cash box and payer; the server makes one receipt per family with the
// same data, all or none. Fees this user may not record have no tick (DEC-148).
const props = defineProps<{ evento: number; situazione: SituazioneQuoteEvento[] }>()
const emit = defineEmits<{ pagate: [] }>()
const { errore, inCorso, esegui } = useErrore()

const oggi = () => new Date().toLocaleDateString('sv')
const aperto = ref(false)
const esito = ref('')
const scelte = reactive<Record<number, RigaPagamentoEvento>>({})
// Cash boxes the user may record on; empty = the default box (unit cash or the bank).
const casse = ref<Cassa[]>([])

const aperte = computed(() =>
  props.situazione.flatMap((r) =>
    r.quote
      .filter((q) => !q.annullata && Number(q.residuo) > 0)
      .map((q) => ({ ...q, persona: r.persona, versato_da: r.versato_da, puo: r.puo_pagare })),
  ),
)
const pagabili = computed(() => aperte.value.filter((q) => q.puo))
const numeroScelte = computed(() => Object.keys(scelte).length)
const totale = computed(() =>
  Object.values(scelte).reduce((somma, r) => somma + (Number(r.importo) || 0), 0),
)

watch(aperto, async (si) => {
  if (!si || casse.value.length) return
  try {
    casse.value = (await leggiConCache('casse', () => api.casse())).dati.filter(
      (c) => c.puo_registrare && c.attiva,
    )
  } catch {
    casse.value = []
  }
})

/** A new tick starts from the data of the fee ticked last, or from today in cash. */
function proposta(): Pick<RigaPagamentoEvento, 'data' | 'metodo' | 'cassa_id'> {
  const ultima = Object.values(scelte).at(-1)
  return ultima
    ? { data: ultima.data, metodo: ultima.metodo, cassa_id: ultima.cassa_id }
    : { data: oggi(), metodo: 'CONTANTI' as MetodoPagamento, cassa_id: null }
}

function scegli(q: (typeof aperte.value)[number], si: boolean) {
  if (!si) {
    delete scelte[q.quota_id]
    return
  }
  scelte[q.quota_id] = {
    quota_id: q.quota_id,
    importo: q.residuo,
    versato_da: q.versato_da,
    ...proposta(),
  }
}

function tutte() {
  for (const q of pagabili.value) if (!(q.quota_id in scelte)) scegli(q, true)
}

function nessuna() {
  for (const id of Object.keys(scelte)) delete scelte[Number(id)]
}

function apri() {
  nessuna()
  esito.value = ''
  aperto.value = true
}

async function registra() {
  const righe = Object.values(scelte).map((r) => ({
    ...r,
    importo: Number(r.importo).toFixed(2),
  }))
  const risultato = await esegui(() =>
    scrivi({
      metodo: 'POST',
      percorso: percorsoPagamentiEvento(props.evento),
      corpo: { righe },
      // Stored in clear in the queue: no names.
      descrizione: `Pagamento di ${righe.length} quote, ${euro(totale.value)} (evento n. ${props.evento})`,
    }),
  )
  if (!risultato) return
  aperto.value = false
  nessuna()
  esito.value = risultato.inCoda
    ? 'Pagamenti salvati su questo dispositivo: saranno registrati, con le ricevute, appena torna la rete.'
    : 'Pagamenti registrati: le ricevute sono partite per email.'
  if (!risultato.inCoda) emit('pagate')
}
</script>

<template>
  <div class="mb-5" data-paga-quote>
    <p v-if="esito" class="alert theme-success small" role="status">{{ esito }}</p>
    <button
      v-if="!aperto"
      type="button"
      class="btn btn-sm btn-outline theme-primary"
      :disabled="!pagabili.length"
      @click="apri"
    >
      Segna pagate
    </button>
    <form v-else class="card card-body" @submit.prevent="registra">
      <h4 class="h6">Segna pagate</h4>
      <p class="small fg-2">
        Spunta le quote pagate e controlla i dati di ciascuna. Le quote della stessa famiglia con
        gli stessi dati fanno una sola ricevuta, che parte per email.
      </p>
      <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
      <div class="d-flex flex-wrap gap-3 mb-3">
        <button type="button" class="btn btn-sm btn-link" @click="tutte">
          Seleziona tutte da pagare
        </button>
        <button v-if="numeroScelte" type="button" class="btn btn-sm btn-link" @click="nessuna">
          Togli la selezione
        </button>
      </div>
      <ul class="list-group mb-3">
        <li v-for="q in aperte" :key="q.quota_id" class="list-group-item" data-riga-quota>
          <div v-if="q.puo" class="form-field mb-0">
            <input
              :id="`paga-evento-${q.quota_id}`"
              type="checkbox"
              class="check"
              :checked="q.quota_id in scelte"
              @change="scegli(q, ($event.target as HTMLInputElement).checked)"
            />
            <label :for="`paga-evento-${q.quota_id}`">
              {{ q.persona }} · {{ q.descrizione }}
              <span class="fg-2 small">(resta {{ euro(q.residuo) }})</span>
            </label>
          </div>
          <span v-else>
            {{ q.persona }} · {{ q.descrizione }}
            <span class="fg-2 small"
              >(resta {{ euro(q.residuo) }}; il pagamento lo segna lo staff della sua unità)</span
            >
          </span>
          <div v-if="scelte[q.quota_id]" class="row g-3 mt-1">
            <div class="col-6 md:col-2">
              <label class="form-label small" :for="`paga-importo-${q.quota_id}`">Importo</label>
              <CampoImporto
                :id="`paga-importo-${q.quota_id}`"
                v-model="scelte[q.quota_id]!.importo"
                min="0.01"
                :max="q.residuo"
                required
              />
            </div>
            <div class="col-6 md:col-3">
              <label class="form-label small" :for="`paga-data-${q.quota_id}`">Data</label>
              <input
                :id="`paga-data-${q.quota_id}`"
                v-model="scelte[q.quota_id]!.data"
                type="date"
                :max="oggi()"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div class="col-6 md:col-2">
              <label class="form-label small" :for="`paga-metodo-${q.quota_id}`">Come</label>
              <select
                :id="`paga-metodo-${q.quota_id}`"
                v-model="scelte[q.quota_id]!.metodo"
                class="form-control form-control-sm"
              >
                <option value="CONTANTI">Contanti</option>
                <option value="BONIFICO">Bonifico</option>
                <option value="CARTA">Carta o POS</option>
                <option value="PAYPAL">PayPal</option>
                <option value="ALTRO">Altro</option>
              </select>
            </div>
            <div v-if="casse.length" class="col-6 md:col-2">
              <label class="form-label small" :for="`paga-cassa-${q.quota_id}`">Cassa</label>
              <select
                :id="`paga-cassa-${q.quota_id}`"
                v-model="scelte[q.quota_id]!.cassa_id"
                class="form-control form-control-sm"
              >
                <option :value="null">Automatica</option>
                <option v-for="c in casse" :key="c.id" :value="c.id">{{ c.nome }}</option>
              </select>
            </div>
            <div class="col-12 md:col-3">
              <label class="form-label small" :for="`paga-chi-${q.quota_id}`">Versato da</label>
              <input
                :id="`paga-chi-${q.quota_id}`"
                v-model="scelte[q.quota_id]!.versato_da"
                class="form-control form-control-sm"
                required
              />
            </div>
          </div>
        </li>
      </ul>
      <div class="d-flex flex-wrap align-items-center gap-3">
        <button
          type="submit"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="inCorso || !numeroScelte"
        >
          Segna pagato
          <template v-if="numeroScelte">({{ numeroScelte }}, {{ euro(totale) }})</template>
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="aperto = false">Annulla</button>
      </div>
    </form>
  </div>
</template>
