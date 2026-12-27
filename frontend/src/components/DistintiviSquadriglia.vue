<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api, type DistintiviSquadriglia } from '@/api/qdc'
import AggiungiConquista from '@/components/AggiungiConquista.vue'
import VoceDistintivo from '@/components/VoceDistintivo.vue'
import { useErrore } from '@/composables/useErrore'
import { leggiConCache } from '@/offline/cache'

// For the CSQ (DEC-556): the badges the members conquered and have not received, and the ones
// to report to the staff.
const props = defineProps<{ squadriglia: number }>()
const { errore, esegui } = useErrore()
const dati = ref<DistintiviSquadriglia | null>(null)
const segnala = ref(false)
const esito = ref('')

async function carica() {
  const letto = await esegui(() =>
    leggiConCache('distintivi-squadriglia', () => api.distintiviSquadriglia()),
  )
  dati.value = letto?.dati.find((d) => d.squadriglia_id === props.squadriglia) ?? null
}
onMounted(carica)

async function fatto(messaggio: string) {
  segnala.value = false
  esito.value = messaggio
  await carica()
}
</script>

<template>
  <section v-if="dati || errore">
    <h3 class="h6">Distintivi da ricevere</h3>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">{{ esito }}</div>
    <template v-if="dati">
      <p v-if="!dati.distintivi.length" class="small fg-2">
        Nessuno aspetta un distintivo già conquistato.
      </p>
      <ul v-else class="list-group mb-3">
        <VoceDistintivo
          v-for="d in dati.distintivi"
          :key="`${d.tipo}-${d.id}`"
          :voce="d"
          con-persona
        />
      </ul>
      <button
        v-if="!segnala && dati.ragazzi.length"
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        @click="((segnala = true), (esito = ''))"
      >
        Segnala una conquista
      </button>
      <AggiungiConquista
        v-if="segnala"
        :id="`segnala-${squadriglia}`"
        branca="EG"
        segnala
        :ragazzi="dati.ragazzi"
        @fatto="fatto"
        @chiudi="segnala = false"
      />
    </template>
  </section>
</template>
