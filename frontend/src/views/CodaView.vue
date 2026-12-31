<script setup lang="ts">
import { liveQuery } from 'dexie'
import { onScopeDispose, ref } from 'vue'

import { testoErrore } from '@/composables/useErrore'
import { useRete } from '@/composables/useRete'
import { db, type OperazioneInCoda } from '@/offline/db'
import { leggiErrore, riprova, scarta } from '@/offline/outbox'

// Changes made offline, waiting to be sent or needing a decision (DEC-96).
const { online, invia } = useRete()
const operazioni = ref<(OperazioneInCoda & { motivo: string })[]>([])
async function conMotivo(o: OperazioneInCoda) {
  const errore = await leggiErrore(o)
  return { ...o, motivo: errore ? testoErrore(errore) : '' }
}
let ultima = 0
const sottoscrizione = liveQuery(() => db.coda.orderBy('id').toArray()).subscribe(async (v) => {
  const questa = ++ultima
  const lette = await Promise.all(v.map(conMotivo))
  if (questa === ultima) operazioni.value = lette
})
onScopeDispose(() => sottoscrizione.unsubscribe())
</script>

<template>
  <section>
    <h1 class="h4 mb-5">Modifiche in sospeso</h1>
    <button class="btn btn-solid theme-primary mb-5" :disabled="!online" @click="invia()">
      Invia ora
    </button>
    <p v-if="!operazioni.length" class="fg-2">Tutto inviato.</p>
    <ul class="list-group">
      <li v-for="o in operazioni" :key="o.id" class="list-group-item">
        <div class="d-flex justify-content-between">
          <span>{{ o.descrizione }}</span>
          <small class="fg-2">{{ new Date(o.creata_il).toLocaleString('it-IT') }}</small>
        </div>
        <template v-if="o.stato === 'errore'">
          <p class="small fg-danger mb-1">{{ o.motivo }}</p>
          <button class="btn btn-sm btn-outline theme-primary me-3" @click="riprova(o.id!)">
            Riprova
          </button>
          <button class="btn btn-sm btn-outline theme-danger" @click="scarta(o.id!)">Scarta</button>
        </template>
      </li>
    </ul>
  </section>
</template>
