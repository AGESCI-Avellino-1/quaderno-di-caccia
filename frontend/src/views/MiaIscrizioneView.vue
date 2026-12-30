<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api, type RichiestaIscrizione, type StatoIscrizione } from '@/api/qdc'
import CompletaIscrizione from '@/components/CompletaIscrizione.vue'
import ModuliIscrizione from '@/components/ModuliIscrizione.vue'
import Passi from '@/components/Passi.vue'
import { useErrore } from '@/composables/useErrore'
import { useSessioneStore } from '@/stores/sessione'

// The family follows its requests here and completes them after the approval. An account
// waiting for approval, or suspended because the deadline passed, sees only this page
// (the server gives it nothing else). Online only.
const { errore, inCorso, esegui } = useErrore()
const sessione = useSessioneStore()
const richieste = ref<RichiestaIscrizione[]>([])

async function ricarica() {
  richieste.value = (await esegui(() => api.mieIscrizioni())) ?? []
}
onMounted(ricarica)

async function aggiornata(nuova: RichiestaIscrizione) {
  const prima = richieste.value.find((r) => r.id === nuova.id)?.stato
  richieste.value = richieste.value.map((r) => (r.id === nuova.id ? nuova : r))
  if (prima === 'SOSPESA' && nuova.stato !== 'SOSPESA') await sessione.carica() // active again
}

const data = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
const tema = {
  IN_ATTESA: 'theme-warning',
  APPROVATA: 'theme-info',
  SOSPESA: 'theme-danger',
  COMPLETATA: 'theme-success',
  INSERITA: 'theme-success',
  RECEPITA: 'theme-success',
  RIFIUTATA: 'theme-secondary',
}
// Where the registration is, as steps (DEC-298): how many are done in each state.
const FATTI: Record<StatoIscrizione, number> = {
  IN_ATTESA: 1,
  APPROVATA: 2,
  SOSPESA: 2,
  COMPLETATA: 3,
  INSERITA: 3,
  RECEPITA: 4,
  RIFIUTATA: 0,
}
const PASSI = ['Richiesta inviata', 'Accolta dai capi', 'Completata', 'In BuonaStrada']
const passi = (r: RichiestaIscrizione) =>
  PASSI.map((etichetta, i) => ({
    etichetta,
    fatto: i < FATTI[r.stato],
    corrente: i === FATTI[r.stato],
  }))

const daCompletare = (r: RichiestaIscrizione) => r.stato === 'APPROVATA' || r.stato === 'SOSPESA'
</script>

<template>
  <section>
    <h1 class="h4 mb-3">La mia iscrizione</h1>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <p v-if="!inCorso && !richieste.length" class="fg-2">Nessuna richiesta di iscrizione.</p>
    <article v-for="r in richieste" :key="r.id" class="card card-body mb-5">
      <div class="d-flex flex-wrap align-items-baseline gap-3">
        <h2 class="h5 mb-0">{{ r.nome }} {{ r.cognome }}</h2>
        <span class="badge" :class="tema[r.stato]">{{ r.stato_nome }}</span>
      </div>
      <p class="fg-2 small mb-3">{{ r.unita }} · richiesta del {{ data(r.creata_il) }}</p>
      <Passi v-if="r.stato !== 'RIFIUTATA'" orizzontale class="small mb-3" :passi="passi(r)" />
      <p v-if="r.stato === 'IN_ATTESA'" class="mb-0">
        I capi dell'unità esamineranno la richiesta: riceverai un'email con la risposta.
      </p>
      <template v-else-if="daCompletare(r)">
        <p class="mb-1">
          <template v-if="r.stato === 'SOSPESA'">
            È scaduto il termine: finché non completi, nell'app vedi solo questa iscrizione e non la
            scheda di {{ r.nome }}.
          </template>
          <template v-else-if="r.scadenza_completamento">
            Iscrizione accolta. Completa entro il
            <strong>{{ data(r.scadenza_completamento) }}</strong>.
          </template>
        </p>
        <p v-if="r.mancanti.length" class="small mb-0">Mancano: {{ r.mancanti.join(', ') }}.</p>
        <p v-if="r.dati_dai_capi" class="small mt-3 mb-0">
          I dati di questa iscrizione li completano i capi dell'unità: tu carica i moduli firmati.
        </p>
        <CompletaIscrizione v-else :id="r.id" @cambiata="aggiornata" />
        <ModuliIscrizione :id="r.id" @cambiata="aggiornata" @aggiorna="ricarica" />
        <p v-if="r.persona_id" class="small mt-3 mb-0">
          La privacy è il modulo di AGESCI, già compilato con i vostri dati:
          <RouterLink :to="{ name: 'privacy-socio', params: { id: r.persona_id } }"
            >scaricalo, firmalo e ricaricalo</RouterLink
          >.
        </p>
      </template>
      <p v-else-if="r.stato === 'RECEPITA'" class="mb-0">
        Iscrizione conclusa: il socio è in BuonaStrada, con il codice socio definitivo.
      </p>
      <p v-else-if="r.stato === 'COMPLETATA' || r.stato === 'INSERITA'" class="mb-0">
        Iscrizione completa: il gruppo la inserirà in BuonaStrada, che darà il codice socio
        definitivo.
      </p>
      <p v-else class="mb-0">Non accolta: {{ r.motivo_rifiuto }}</p>
    </article>
  </section>
</template>
