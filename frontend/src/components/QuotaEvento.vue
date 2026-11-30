<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { api, euro, type QuotaEvento, type RataEvento, type SituazioneQuoteEvento } from '@/api/qdc'
import CampoImporto from '@/components/CampoImporto.vue'
import PagaQuoteEvento from '@/components/PagaQuoteEvento.vue'
import { useErrore } from '@/composables/useErrore'

// The event's fee (DEC-77): everyone sees the instalments; the event's capi set them
// and may change one person's amount, down to zero. Online only for the changes.
const props = defineProps<{
  evento: number
  quota: QuotaEvento | null
  puoGestire: boolean
  inFamiglia: boolean
}>()
const emit = defineEmits<{ cambiata: [] }>()
const { errore, inCorso, esegui } = useErrore()
const situazione = ref<SituazioneQuoteEvento[]>([])
const modulo = reactive({
  aperto: false,
  nome: '',
  sconto_famiglia: '0',
  // What the capi pay (DEC-428): empty = nothing, the usual case.
  importo_capi: '',
  // Not defined yet (DEC-444): shown on the event, never issued.
  provvisoria: false,
  rate: [] as RataEvento[],
})
const modifica = reactive({ quota: 0, importo: '' })

async function caricaSituazione() {
  if (!props.puoGestire || !props.quota) {
    situazione.value = []
    return
  }
  situazione.value = (await esegui(() => api.quoteEvento(props.evento))) ?? []
}
watch(() => [props.evento, props.quota], caricaSituazione, { immediate: true })

function apri() {
  Object.assign(modulo, {
    aperto: true,
    nome: props.quota?.nome ?? '',
    sconto_famiglia: props.quota?.sconto_famiglia ?? '0',
    importo_capi: props.quota?.importo_capi ?? '',
    provvisoria: props.quota?.provvisoria ?? false,
    rate: props.quota
      ? props.quota.rate.map((r) => ({ ...r }))
      : [{ descrizione: '', importo: '', scadenza: '' }],
  })
}

const totale = computed(() => modulo.rate.reduce((s, r) => s + (Number(r.importo) || 0), 0))

async function salva() {
  const dati = {
    nome: modulo.nome,
    sconto_famiglia: Number(modulo.sconto_famiglia || 0).toFixed(2),
    importo_capi: Number(modulo.importo_capi) > 0 ? Number(modulo.importo_capi).toFixed(2) : null,
    rate: modulo.rate.map((r) => ({ ...r, importo: Number(r.importo).toFixed(2) })),
    provvisoria: modulo.provvisoria,
  }
  if (!(await esegui(() => api.fissaQuotaEvento(props.evento, dati)))) return
  modulo.aperto = false
  emit('cambiata')
}

// Taken away when nobody paid anything (DEC-444): the event is left without a fee.
const togliere = ref(false)

async function togli() {
  if (!(await esegui(() => api.togliQuotaEvento(props.evento)))) return
  togliere.value = false
  emit('cambiata')
}

async function salvaImporto() {
  const fatto = await esegui(() =>
    api.importoPartecipante(props.evento, modifica.quota, Number(modifica.importo).toFixed(2)),
  )
  if (!fatto) return
  modifica.quota = 0
  await caricaSituazione()
}

const data = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
const pagate = (r: SituazioneQuoteEvento) =>
  r.quote.filter((q) => !q.annullata).every((q) => Number(q.residuo) <= 0)
</script>

<template>
  <section v-if="quota || puoGestire" class="card card-body mb-5">
    <h2 class="h5">Quota</h2>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <template v-if="quota">
      <p v-if="quota.provvisoria" class="alert theme-warning small mb-3" data-provvisoria>
        Quota provvisoria, da confermare: non si paga ancora.
      </p>
      <p class="mb-1">
        <strong>{{ quota.nome }}</strong>: {{ euro(quota.totale) }}
        <template v-if="Number(quota.sconto_famiglia)">
          (sconto famiglia {{ euro(quota.sconto_famiglia) }} sul saldo)</template
        >
      </p>
      <p class="small mb-1" data-quota-capi>
        <template v-if="quota.importo_capi"
          >I capi pagano {{ euro(quota.importo_capi) }}, con il saldo.</template
        >
        <template v-else>I capi non pagano.</template>
      </p>
      <ul v-if="quota.rate.length > 1" class="list-unstyled small mb-1">
        <li v-for="r in quota.rate" :key="r.scadenza">
          {{ r.descrizione || 'Rata' }}: {{ euro(r.importo) }} entro il {{ data(r.scadenza) }}
        </li>
      </ul>
      <p v-else class="small mb-1">Entro il {{ data(quota.rate[0]!.scadenza) }}</p>
      <p v-if="inFamiglia && !quota.provvisoria" class="small mb-0">
        Le trovi, con quello che resta da pagare, in
        <RouterLink :to="{ name: 'mie-quote' }">Le mie quote</RouterLink>.
      </p>
    </template>
    <p v-else class="fg-2 small">Nessuna quota per questo evento.</p>

    <template v-if="puoGestire">
      <div v-if="!modulo.aperto" class="d-flex flex-wrap align-items-center gap-3 mt-3">
        <button type="button" class="btn btn-sm btn-outline theme-primary" @click="apri">
          {{ quota ? 'Cambia la quota' : 'Fissa una quota' }}
        </button>
        <template v-if="quota">
          <button
            v-if="!togliere"
            type="button"
            class="btn btn-sm btn-outline theme-danger"
            @click="togliere = true"
          >
            Togli la quota…
          </button>
          <template v-else>
            <span class="small">Togliere la quota? Si può solo se nessuno ha ancora pagato.</span>
            <button
              type="button"
              class="btn btn-sm btn-solid theme-danger"
              :disabled="inCorso"
              @click="togli"
            >
              Togli la quota
            </button>
            <button type="button" class="btn btn-sm btn-link" @click="togliere = false">No</button>
          </template>
        </template>
      </div>
      <form v-else class="border rounded p-5 mt-3" @submit.prevent="salva">
        <p class="form-text">
          Arriva a tutti i partecipanti, rata per rata; chi non partecipa non la paga. Le quote già
          emesse non cambiano importo: si correggono persona per persona. I capi pagano solo la
          quota per i capi, in una volta con il saldo; se la lasci vuota non pagano, e le loro quote
          non ancora pagate si annullano.
        </p>
        <div class="row g-3 mb-3">
          <div class="md:col-8">
            <label class="form-label small" for="quota-nome">Nome</label>
            <input
              id="quota-nome"
              v-model="modulo.nome"
              class="form-control form-control-sm"
              placeholder="Es. Campo estivo"
            />
          </div>
          <div class="md:col-4">
            <label class="form-label small" for="quota-sconto">Sconto famiglia sul saldo</label>
            <CampoImporto id="quota-sconto" v-model="modulo.sconto_famiglia" min="0" />
          </div>
          <div class="md:col-4">
            <label class="form-label small" for="quota-capi">Quota per i capi</label>
            <CampoImporto
              id="quota-capi"
              v-model="modulo.importo_capi"
              min="0"
              placeholder="Nessuna"
            />
          </div>
        </div>
        <div class="form-field mb-3">
          <input
            id="quota-provvisoria"
            v-model="modulo.provvisoria"
            type="checkbox"
            class="check"
          />
          <label for="quota-provvisoria">
            Provvisoria: non ancora da pagare
            <span class="fg-2 small d-block"
              >Si vede nell'evento come «da confermare», ma non arriva ai partecipanti. Una quota
              già arrivata torna provvisoria solo se nessuno ha ancora pagato.</span
            >
          </label>
        </div>
        <div v-for="(r, i) in modulo.rate" :key="i" class="row g-3 mb-3 align-items-end">
          <div class="md:col-5">
            <label class="form-label small" :for="`rata-descrizione-${i}`">Rata</label>
            <input
              :id="`rata-descrizione-${i}`"
              v-model="r.descrizione"
              class="form-control form-control-sm"
              :placeholder="i === modulo.rate.length - 1 ? 'Saldo' : 'Acconto'"
            />
          </div>
          <div class="md:col-3">
            <label class="form-label small" :for="`rata-importo-${i}`">Importo</label>
            <CampoImporto :id="`rata-importo-${i}`" v-model="r.importo" min="0.01" required />
          </div>
          <div class="md:col-3">
            <label class="form-label small" :for="`rata-scadenza-${i}`">Entro il</label>
            <input
              :id="`rata-scadenza-${i}`"
              v-model="r.scadenza"
              type="date"
              class="form-control form-control-sm"
              required
            />
          </div>
          <div class="md:col-1">
            <button
              v-if="modulo.rate.length > 1"
              type="button"
              class="btn btn-sm btn-link"
              :aria-label="`Togli la rata ${i + 1}`"
              @click="modulo.rate.splice(i, 1)"
            >
              Togli
            </button>
          </div>
        </div>
        <div class="d-flex flex-wrap align-items-center gap-3">
          <button
            type="button"
            class="btn btn-sm btn-link"
            @click="modulo.rate.push({ descrizione: '', importo: '', scadenza: '' })"
          >
            Aggiungi una rata
          </button>
          <span class="small">Totale {{ euro(totale) }}</span>
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Salva la quota
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="modulo.aperto = false">
            Annulla
          </button>
        </div>
      </form>

      <template v-if="situazione.length">
        <h3 class="h6 mt-5">Chi ha pagato</h3>
        <PagaQuoteEvento
          v-if="situazione.some((r) => r.puo_pagare)"
          :evento="evento"
          :situazione="situazione"
          @pagate="caricaSituazione"
        />
        <ul class="list-group">
          <li v-for="r in situazione" :key="r.persona_id" class="list-group-item">
            <div class="d-flex flex-wrap align-items-baseline gap-3">
              <RouterLink :to="{ name: 'persona', params: { id: r.persona_id } }">{{
                r.persona
              }}</RouterLink>
              <span v-if="pagate(r)" class="badge theme-success">In regola</span>
            </div>
            <div
              v-for="q in r.quote"
              :key="q.quota_id"
              class="d-flex flex-wrap align-items-center gap-3 small"
              :class="{ 'fg-2 text-decoration-line-through': q.annullata }"
            >
              <span>{{ q.descrizione }} · {{ euro(q.importo) }}</span>
              <span v-if="!q.annullata"
                >pagato {{ euro(q.pagato) }}, resta {{ euro(q.residuo) }}</span
              >
              <button
                v-if="!q.annullata && modifica.quota !== q.quota_id"
                type="button"
                class="btn btn-sm btn-link"
                @click="Object.assign(modifica, { quota: q.quota_id, importo: q.importo })"
              >
                Cambia importo
              </button>
              <form
                v-else-if="modifica.quota === q.quota_id"
                class="d-flex align-items-center gap-1"
                @submit.prevent="salvaImporto"
              >
                <CampoImporto
                  v-model="modifica.importo"
                  min="0"
                  class="w-auto"
                  :aria-label="`Importo di ${q.descrizione} per ${r.persona}`"
                  required
                />
                <button
                  type="submit"
                  class="btn btn-sm btn-solid theme-primary"
                  :disabled="inCorso"
                >
                  Salva
                </button>
                <button type="button" class="btn btn-sm btn-link" @click="modifica.quota = 0">
                  Annulla
                </button>
              </form>
            </div>
          </li>
        </ul>
      </template>
    </template>
  </section>
</template>
