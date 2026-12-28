<script setup lang="ts">
import { computed, reactive, ref } from 'vue'

import {
  api,
  type CataloghiPP,
  type DataParziale,
  type SchedaProgressione,
  type TipoCompetenza,
} from '@/api/qdc'
import GrigliaDistintivi from '@/components/GrigliaDistintivi.vue'
import InputDataParziale from '@/components/InputDataParziale.vue'
import LoSaGia from '@/components/LoSaGia.vue'
import { useErrore } from '@/composables/useErrore'
import { leggiConCache } from '@/offline/cache'

// A badge added by hand to the lists (DEC-556): it becomes the entry of the Progressione it
// stands for. The CSQ reports specialità and brevetti only, for the staff to confirm.
const props = defineProps<{
  id: string
  branca: string
  ragazzi: { id: number; nome: string }[]
  segnala?: boolean
}>()
const emit = defineEmits<{ fatto: [string]; chiudi: [] }>()
const { errore, inCorso, esegui } = useErrore()

type Cosa = TipoCompetenza | 'TAPPA' | 'PROMESSA'
const cataloghi = ref<CataloghiPP | null>(null)
const scheda = ref<SchedaProgressione | null>(null)
const modulo = reactive({
  persona: null as number | null,
  cosa: '' as Cosa | '',
  codice: null as string | null,
  quando: { data: new Date().toLocaleDateString('sv'), precisione: 'GIORNO' } as DataParziale,
  saputo: false,
})
const COSE = computed<[Cosa, string][]>(() => {
  const competenze: [Cosa, string][] =
    props.branca === 'LC'
      ? [['SPECIALITA_LC', 'Specialità']]
      : props.branca === 'EG'
        ? [
            ['SPECIALITA', 'Specialità'],
            ['BREVETTO', 'Brevetto di competenza'],
          ]
        : []
  if (props.segnala) return competenze
  const tappa: [Cosa, string][] =
    props.branca === 'RS' ? [] : [['TAPPA', props.branca === 'LC' ? 'Momento' : 'Tappa']]
  return [...competenze, ...tappa, ['PROMESSA', 'Promessa']]
})

async function scegliPersona() {
  scheda.value = null
  if (modulo.persona === null) return
  scheda.value = (await esegui(() => api.progressione(modulo.persona!))) ?? null
}
async function scegliCosa() {
  modulo.codice = null
  // The Promessa is made by them: they know.
  modulo.saputo = modulo.cosa === 'PROMESSA'
  if (!cataloghi.value)
    cataloghi.value =
      (await esegui(async () => (await leggiConCache('cataloghi-pp', api.cataloghiPP)).dati)) ??
      null
}

const periodo = computed(() => scheda.value?.periodi.find((p) => p.attivo) ?? null)
const tappa = computed(() => periodo.value?.tappe.find((t) => t.in_corso) ?? null)
const voci = computed(() =>
  modulo.cosa === 'BREVETTO'
    ? (cataloghi.value?.brevetti ?? [])
    : modulo.cosa === 'SPECIALITA_LC'
      ? (cataloghi.value?.specialita_lc ?? [])
      : (cataloghi.value?.specialita ?? []),
)
const diCompetenza = computed(() => !!modulo.cosa && !['TAPPA', 'PROMESSA'].includes(modulo.cosa))
const stati = computed(() =>
  Object.fromEntries(
    (scheda.value?.competenze ?? [])
      .filter((c) => c.stato !== 'INTERROTTO')
      .map((c) => [c.codice, c.stato === 'RICONOSCIUTO' ? 'Conquistata' : 'In corso']),
  ),
)
// What will be recorded, or why it cannot be.
const impedimento = computed(() => {
  if (!scheda.value || !modulo.cosa) return ''
  if (!periodo.value)
    return props.segnala
      ? 'Il percorso non è ancora aperto: lo apre lo staff.'
      : 'Il percorso non è ancora aperto: aprilo dalla sua Progressione.'
  if (modulo.cosa === 'PROMESSA' && periodo.value.promessa) return 'La Promessa è già registrata.'
  if (modulo.cosa === 'TAPPA' && (!tappa.value || tappa.value.completata))
    return "L'ultima tappa è già riconosciuta."
  return ''
})
const nota = computed(() => {
  if (modulo.cosa !== 'TAPPA' || !tappa.value || impedimento.value) return ''
  return props.branca === 'LC'
    ? `Si riconosce il momento di ora, ${tappa.value.fase_nome}: ci vuole almeno una conquista.`
    : `Si riconosce la ${tappa.value.fase_nome}, la tappa di ora: inizia la successiva, con il suo distintivo.`
})
const pronto = computed(
  () =>
    !!scheda.value && !!modulo.cosa && !impedimento.value && (!diCompetenza.value || modulo.codice),
)

async function salva() {
  const { persona, cosa, codice, quando, saputo } = modulo
  const fatto = await esegui(() =>
    cosa === 'PROMESSA'
      ? api.promessa(periodo.value!.id, quando, saputo)
      : cosa === 'TAPPA'
        ? api.riconosciTappa(tappa.value!.id, quando, false, saputo)
        : api.nuovaCompetenza(persona!, {
            tipo: cosa as TipoCompetenza,
            codice: codice!,
            carta: '',
            maestro: '',
            conquistata: quando,
            comunicato: saputo,
          }),
  )
  if (fatto)
    emit(
      'fatto',
      props.segnala
        ? 'Segnalata: quando lo staff la conferma la vede anche chi l’ha conquistata.'
        : 'Aggiunta, anche nella sua Progressione.',
    )
}
</script>

<template>
  <form class="card card-body mb-3" @submit.prevent="salva">
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <p v-if="segnala" class="small fg-2">
      Una specialità o un brevetto che qualcuno della squadriglia ha conquistato e qui non c'è. Lo
      staff la conferma; fino ad allora la persona non la vede.
    </p>
    <div class="row g-3 mb-3">
      <div class="col-12 md:col-6">
        <label class="form-label small" :for="`${id}-chi`">Chi</label>
        <select
          :id="`${id}-chi`"
          v-model="modulo.persona"
          class="form-control form-control-sm"
          required
          @change="scegliPersona"
        >
          <option :value="null" disabled>—</option>
          <option v-for="r in ragazzi" :key="r.id" :value="r.id">{{ r.nome }}</option>
        </select>
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" :for="`${id}-cosa`">Cosa</label>
        <select
          :id="`${id}-cosa`"
          v-model="modulo.cosa"
          class="form-control form-control-sm"
          required
          @change="scegliCosa"
        >
          <option value="" disabled>—</option>
          <option v-for="[valore, nome] in COSE" :key="valore" :value="valore">{{ nome }}</option>
        </select>
      </div>
    </div>
    <p v-if="branca === 'EG' && !segnala" class="small fg-2">
      La barretta di capo e vice capo squadriglia non si aggiunge qui: compare da sola con la
      nomina.
    </p>
    <GrigliaDistintivi
      v-if="diCompetenza && scheda"
      :id="`${id}-voce`"
      v-model="modulo.codice"
      class="mb-3"
      etichetta="Quale"
      :voci="voci"
      :stati="stati"
    />
    <p v-if="impedimento" class="small fg-danger">{{ impedimento }}</p>
    <p v-else-if="nota" class="small fg-2">{{ nota }}</p>
    <InputDataParziale
      :id="`${id}-quando`"
      v-model="modulo.quando"
      :etichetta="modulo.cosa === 'PROMESSA' ? 'Data della Promessa' : 'Conquistata il'"
      class="mb-3"
    />
    <LoSaGia v-if="!segnala" :id="`${id}-saputo`" v-model="modulo.saputo" class="mb-3" />
    <div class="d-flex gap-3">
      <button
        type="submit"
        class="btn btn-sm btn-solid theme-primary"
        :disabled="inCorso || !pronto"
      >
        {{ segnala ? 'Segnala allo staff' : 'Aggiungi' }}
      </button>
      <button type="button" class="btn btn-sm btn-link" @click="emit('chiudi')">Annulla</button>
    </div>
  </form>
</template>
