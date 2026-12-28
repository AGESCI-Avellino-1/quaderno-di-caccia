<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { api, distintiviDaConsegnarePdf, type DistintiviUnita } from '@/api/qdc'
import AggiungiConquista from '@/components/AggiungiConquista.vue'
import CopiaLocale from '@/components/CopiaLocale.vue'
import SezioneApribile from '@/components/SezioneApribile.vue'
import VoceDistintivo from '@/components/VoceDistintivo.vue'
import { useErrore } from '@/composables/useErrore'
import { useSessioneStore } from '@/stores/sessione'
import { leggiConCache } from '@/offline/cache'

// The badges to hand over in a unit (DEC-556), from the Progressione of its ragazzi: the ones
// they do not know of yet, and the ones they know and have not received. Every capo reads, the
// unit's staff hands them over; online only, the lists also without the network.
// Without `id`, the units the capo serves together, to choose from (DEC-559).
const props = defineProps<{ id?: number }>()
const sessione = useSessioneStore()
const { errore, esegui } = useErrore()
const unita = ref<DistintiviUnita[] | null>(null)
// The unit chosen, null for all.
const scelta = ref<number | null>(null)
const copiaDel = ref<string | null>(null)
const aggiungi = ref(false)
const esito = ref('')
const soloDisponibili = ref(false)

async function carica() {
  const id = props.id
  const letto = await esegui(async () => {
    if (!id) return leggiConCache('distintivi-da-consegnare', () => api.distintiviDaConsegnare())
    const una = await leggiConCache(`distintivi-unita:${id}`, () => api.distintiviUnita(id))
    return { ...una, dati: [una.dati] }
  })
  unita.value = letto?.dati ?? null
  copiaDel.value = letto?.copiaDel ?? null
}
watch(() => props.id, carica, { immediate: true })

const viste = computed(() =>
  (unita.value ?? []).filter((u) => scelta.value === null || u.unita_id === scelta.value),
)
/** The units shown as one. */
const dati = computed(() => {
  const prima = viste.value[0]
  if (!prima) return null
  return {
    puo_gestire: viste.value.every((u) => u.puo_gestire),
    con_deposito: viste.value.some((u) => u.con_deposito),
    // A badge is added in one branch at a time.
    branca: viste.value.every((u) => u.branca === prima.branca) ? prima.branca : null,
    ragazzi: viste.value.flatMap((u) => u.ragazzi).sort((a, b) => a.nome.localeCompare(b.nome)),
    comunicati: insieme('comunicati'),
    da_comunicare: insieme('da_comunicare'),
    consegnati: insieme('consegnati'),
  }
})
function insieme(elenco: 'comunicati' | 'da_comunicare' | 'consegnati') {
  return viste.value
    .flatMap((u) => u[elenco].map((v) => ({ ...v, unita: u.unita })))
    .sort((a, b) => a.persona.localeCompare(b.persona))
}
const piu = computed(() => viste.value.length > 1)
// The pictures in the sheet are a choice, for a light file (DEC-563).
const conImmagini = ref(false)
const haImmagini = computed(() =>
  [...(dati.value?.comunicati ?? []), ...(dati.value?.da_comunicare ?? [])].some((v) => v.immagine),
)
const pdf = computed(() =>
  distintiviDaConsegnarePdf(props.id ?? scelta.value, conImmagini.value && haImmagini.value),
)

async function fatto(messaggio: string) {
  aggiungi.value = false
  esito.value = messaggio
  const prima = daConsegnare()
  await carica()
  // The number in the menu, without asking the whole profile again.
  const p = sessione.profilo
  if (p && typeof p.distintivi_da_consegnare === 'number' && dati.value?.puo_gestire)
    p.distintivi_da_consegnare += daConsegnare() - prima
}

const daConsegnare = () =>
  (unita.value ?? []).reduce((n, u) => n + u.comunicati.length + u.da_comunicare.length, 0)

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
        {{ viste.map((u) => u.unita).join(', ') }}.
        <RouterLink v-if="viste.length === 1" :to="`/unita/${viste[0]!.unita_id}/sentiero`"
          >Progressione dell'unità</RouterLink
        >
      </p>
      <div v-if="unita && unita.length > 1" class="d-flex flex-wrap gap-3 mb-5" role="group">
        <button
          v-for="u in [{ unita_id: null, unita: 'Tutte' }, ...unita]"
          :key="u.unita_id ?? 0"
          type="button"
          class="btn btn-sm theme-primary"
          :class="scelta === u.unita_id ? 'btn-solid' : 'btn-outline'"
          :aria-pressed="scelta === u.unita_id"
          @click="((scelta = u.unita_id), (aggiungi = false))"
        >
          {{ u.unita }}
        </button>
      </div>
      <p v-if="!dati.puo_gestire" class="small fg-2">
        Li consegna lo staff dell'unità: tu puoi solo guardarli.
      </p>
      <div class="d-flex flex-wrap align-items-center gap-3 mb-5">
        <a v-if="dati.puo_gestire" :href="pdf" class="btn btn-sm btn-solid theme-primary" download
          >Scarica PDF</a
        >
        <div v-if="dati.puo_gestire && haImmagini" class="form-field">
          <input id="pdf-immagini" v-model="conImmagini" type="checkbox" class="check" />
          <label class="small" for="pdf-immagini">Immagini dei distintivi nel PDF</label>
        </div>
        <button
          v-if="dati.puo_gestire && dati.branca && !aggiungi"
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
        v-if="aggiungi && dati.branca"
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
            :unita="piu ? v.unita : ''"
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
            :unita="piu ? v.unita : ''"
            @cambiata="(_, messaggio) => fatto(messaggio)"
          />
        </ul>
      </SezioneApribile>
    </template>
    <p v-else-if="unita" class="small">Non sei nello staff di un'unità.</p>
  </section>
</template>
