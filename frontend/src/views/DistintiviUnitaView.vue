<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { api, type DistintiviUnita } from '@/api/qdc'
import AggiungiConquista from '@/components/AggiungiConquista.vue'
import CopiaLocale from '@/components/CopiaLocale.vue'
import SezioneApribile from '@/components/SezioneApribile.vue'
import VoceDistintivo from '@/components/VoceDistintivo.vue'
import { useErrore } from '@/composables/useErrore'
import { leggiConCache } from '@/offline/cache'

// The badges to hand over in a unit (DEC-556), from the Progressione of its ragazzi: the ones
// they do not know of yet, and the ones they know and have not received. Every capo reads, the
// unit's staff hands them over; online only, the lists also without the network.
const props = defineProps<{ id: number }>()
const { errore, esegui } = useErrore()
const dati = ref<DistintiviUnita | null>(null)
const copiaDel = ref<string | null>(null)
const aggiungi = ref(false)
const esito = ref('')
const soloDisponibili = ref(false)

async function carica() {
  const letto = await esegui(() =>
    leggiConCache(`distintivi-unita:${props.id}`, () => api.distintiviUnita(props.id)),
  )
  dati.value = letto?.dati ?? null
  copiaDel.value = letto?.copiaDel ?? null
}
watch(() => props.id, carica, { immediate: true })

async function fatto(messaggio: string) {
  aggiungi.value = false
  esito.value = messaggio
  await carica()
}

const ELENCHI = [
  {
    chiave: 'da_comunicare',
    titolo: 'Non ancora comunicati',
    spiega:
      'Decisi dallo staff: li vedono solo i capi, non i ragazzi, i genitori e i capi squadriglia.',
    vuoto: 'Nessun distintivo da comunicare.',
  },
  {
    chiave: 'comunicati',
    titolo: 'Comunicati, da ricevere',
    spiega: 'I ragazzi e le ragazze sanno di averli conquistati, ma non li hanno ancora.',
    vuoto: 'Nessuno aspetta un distintivo.',
  },
] as const
const elenchi = computed(() =>
  ELENCHI.map((e) => ({
    ...e,
    voci: (dati.value?.[e.chiave] ?? []).filter(
      (v) =>
        !soloDisponibili.value || (v.disponibili && v.disponibili.unita + v.disponibili.gruppo),
    ),
  })),
)
</script>

<template>
  <section>
    <div class="d-flex flex-wrap align-items-baseline gap-3">
      <h1 class="h4 mb-1">Distintivi da consegnare</h1>
      <CopiaLocale :del="copiaDel" />
    </div>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">{{ esito }}</div>
    <template v-if="dati">
      <p class="small fg-2">
        {{ dati.unita }}.
        <RouterLink :to="`/unita/${props.id}/sentiero`">Progressione dell'unità</RouterLink>
      </p>
      <p v-if="!dati.puo_gestire" class="small fg-2">
        Li consegna lo staff dell'unità: tu puoi solo guardarli.
      </p>
      <div class="d-flex flex-wrap align-items-center gap-3 mb-5">
        <button
          v-if="dati.puo_gestire && !aggiungi"
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          @click="((aggiungi = true), (esito = ''))"
        >
          Aggiungi un distintivo
        </button>
        <div v-if="dati.con_deposito" class="form-field">
          <input id="solo-disponibili" v-model="soloDisponibili" type="checkbox" class="check" />
          <label class="small" for="solo-disponibili">Solo quelli disponibili in deposito</label>
        </div>
      </div>
      <AggiungiConquista
        v-if="aggiungi"
        id="aggiungi-distintivo"
        :branca="dati.branca"
        :ragazzi="dati.ragazzi"
        @fatto="fatto"
        @chiudi="aggiungi = false"
      />
      <section v-for="e in elenchi" :key="e.chiave" class="mb-5">
        <h2 class="h5">{{ e.titolo }} ({{ e.voci.length }})</h2>
        <p class="small fg-2">{{ e.spiega }}</p>
        <p v-if="!e.voci.length" class="small">{{ e.vuoto }}</p>
        <ul v-else class="list-group">
          <VoceDistintivo
            v-for="v in e.voci"
            :key="`${v.tipo}-${v.id}`"
            :voce="v"
            :gestisce="dati.puo_gestire"
            con-persona
            @cambiata="(_, messaggio) => fatto(messaggio)"
          />
        </ul>
      </section>
      <SezioneApribile
        v-if="dati.consegnati.length"
        :titolo="`Consegnati negli ultimi 30 giorni (${dati.consegnati.length})`"
      >
        <ul class="list-group">
          <VoceDistintivo
            v-for="v in dati.consegnati"
            :key="`${v.tipo}-${v.id}`"
            :voce="v"
            :gestisce="dati.puo_gestire"
            con-persona
            @cambiata="(_, messaggio) => fatto(messaggio)"
          />
        </ul>
      </SezioneApribile>
    </template>
  </section>
</template>
