<script setup lang="ts">
import { reactive, ref } from 'vue'

import { allegatoAvviso, api, type Avviso } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// The attachments of a notice, inside its form: no form of its own, HTML does not nest them.
// They are saved at once; a notice still without an id becomes a draft first (`assicura`).
const allegati = defineModel<Avviso['allegati']>({ required: true })
const props = defineProps<{ assicura: () => Promise<number> }>()
const { errore, inCorso, esegui } = useErrore()

const aperto = ref(false)
const nuovo = reactive({ titolo: '', file: null as File | null })

function scegliFile(evento: Event) {
  nuovo.file = (evento.target as HTMLInputElement).files?.[0] ?? null
}

async function carica() {
  const { file, titolo } = nuovo
  if (!file || !titolo.trim()) {
    errore.value = "Scrivi cos'è l'allegato e scegli il file."
    return
  }
  const avviso = await esegui(async () =>
    api.caricaAllegatoAvviso(await props.assicura(), titolo, file),
  )
  if (!avviso) return
  allegati.value = avviso.allegati
  Object.assign(nuovo, { titolo: '', file: null })
  aperto.value = false
}

async function togli(id: number) {
  const avviso = await esegui(() => api.togliAllegatoAvviso(id))
  if (avviso) allegati.value = avviso.allegati
}
</script>

<template>
  <div data-allegati>
    <span class="form-label small d-block">Allegati</span>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <ul v-if="allegati.length" class="list-unstyled small mb-1">
      <li v-for="a in allegati" :key="a.id">
        <a :href="allegatoAvviso(a.id)" target="_blank" rel="noopener">{{ a.titolo }}</a>
        <button
          type="button"
          class="btn btn-sm btn-link py-0"
          :aria-label="`Togli l'allegato ${a.titolo}`"
          :disabled="inCorso"
          @click="togli(a.id)"
        >
          Togli
        </button>
      </li>
    </ul>
    <button
      v-if="!aperto"
      type="button"
      class="btn btn-sm btn-outline theme-primary"
      @click="aperto = true"
    >
      Aggiungi un allegato
    </button>
    <div v-else class="d-flex flex-wrap align-items-end gap-3">
      <div>
        <label class="form-label small mb-0" for="avv-allegato-titolo">Che cos'è</label>
        <input
          id="avv-allegato-titolo"
          v-model="nuovo.titolo"
          class="form-control form-control-sm"
          maxlength="120"
          placeholder="Es. Programma del campo"
          @keydown.enter.prevent="carica"
        />
      </div>
      <div>
        <label class="form-label small mb-0" for="avv-allegato-file">
          PDF o immagine, fino a 10 MB
        </label>
        <input
          id="avv-allegato-file"
          type="file"
          accept="application/pdf,image/jpeg,image/png"
          class="form-control form-control-sm"
          @change="scegliFile"
        />
      </div>
      <button
        type="button"
        class="btn btn-sm btn-solid theme-primary"
        :disabled="inCorso"
        @click="carica"
      >
        Carica
      </button>
      <button type="button" class="btn btn-sm btn-link" @click="aperto = false">Annulla</button>
    </div>
  </div>
</template>
