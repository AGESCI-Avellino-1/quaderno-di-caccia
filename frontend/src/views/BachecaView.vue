<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api, type Avviso, type Bacheca } from '@/api/qdc'
import ModuloAvviso from '@/components/ModuloAvviso.vue'
import SchedaAvviso from '@/components/SchedaAvviso.vue'
import { useErrore } from '@/composables/useErrore'

// The notice board (DEC-03, DEC-218…DEC-220, DEC-545): notices only, no replies, no read
// receipts. The unit staff publish for their unit, the capigruppo for the group; the capi
// also see the drafts, the scheduled ones and the expired ones. Online only.
const { errore, inCorso, esegui } = useErrore()
const dati = ref<Bacheca | null>(null)
const archivio = ref(false)
const esito = ref('')

async function carica() {
  dati.value = (await esegui(() => api.bacheca(archivio.value))) ?? dati.value
}
onMounted(carica)

// What is being written: null a new notice, undefined nothing.
const aperto = ref<Avviso | null | undefined>(undefined)

function apri(avviso: Avviso | null) {
  esito.value = ''
  aperto.value = avviso
  window.scrollTo?.({ top: 0 })
}

async function chiuso(testo: string) {
  aperto.value = undefined
  esito.value = testo
  // Attachments are saved at once, even when the rest is not.
  await carica()
}

// The notice whose removal waits for a confirmation.
const daTogliere = ref(0)
async function togli(id: number) {
  if ((await esegui(() => api.togliAvviso(id))) === undefined) return
  daTogliere.value = 0
  esito.value = 'Avviso tolto.'
  await carica()
}
</script>

<template>
  <section style="max-width: 50rem">
    <h1 class="h4 mb-1">Bacheca</h1>
    <p class="fg-2 small">Gli avvisi dei capi per la tua unità e per il gruppo.</p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <p v-if="inCorso && !dati" class="fg-2">Caricamento…</p>

    <template v-if="dati">
      <div class="d-flex flex-wrap align-items-center gap-3 mb-3">
        <button
          v-if="dati.pubblica_in.length && aperto === undefined"
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          @click="apri(null)"
        >
          Nuovo avviso
        </button>
        <div v-if="dati.vede_archivio" class="form-field mb-0">
          <div class="switch">
            <input
              id="bacheca-archivio"
              v-model="archivio"
              type="checkbox"
              role="switch"
              @change="carica"
            />
          </div>
          <label for="bacheca-archivio">Mostra anche gli avvisi scaduti</label>
        </div>
      </div>

      <ModuloAvviso
        v-if="aperto !== undefined"
        :avviso="aperto"
        :pubblica-in="dati.pubblica_in"
        :coppie="dati.coppie"
        @chiuso="chiuso"
      />

      <p v-if="!dati.avvisi.length" class="fg-2 small">Nessun avviso.</p>
      <SchedaAvviso v-for="a in dati.avvisi" :key="a.id" :avviso="a">
        <div v-if="a.puo_modificare && aperto === undefined" class="d-flex flex-wrap gap-3">
          <button type="button" class="btn btn-sm btn-link px-0" @click="apri(a)">
            {{ a.stato === 'PUBBLICATO' ? 'Modifica' : 'Modifica o pubblica' }}
          </button>
          <button
            v-if="daTogliere !== a.id"
            type="button"
            class="btn btn-sm btn-link px-0"
            @click="daTogliere = a.id"
          >
            Togli
          </button>
          <template v-else>
            <span class="small">Togliere l'avviso e i suoi allegati?</span>
            <button
              type="button"
              class="btn btn-sm btn-outline theme-danger"
              :disabled="inCorso"
              @click="togli(a.id)"
            >
              Sì, togli
            </button>
            <button type="button" class="btn btn-sm btn-link" @click="daTogliere = 0">No</button>
          </template>
        </div>
      </SchedaAvviso>
    </template>
  </section>
</template>
