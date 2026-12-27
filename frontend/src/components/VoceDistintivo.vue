<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'

import {
  api,
  quandoParziale,
  type DataParziale,
  type DistintivoPP,
  type ModoConsegna,
  type SchedaProgressione,
} from '@/api/qdc'
import ImmagineDistintivo from '@/components/ImmagineDistintivo.vue'
import InputDataParziale from '@/components/InputDataParziale.vue'
import { useErrore } from '@/composables/useErrore'

// One badge of the Progressione, to tell, to receive or received (DEC-556). The staff hands it
// over: from the stock, without touching it, or only as a sign when there is none; and undoes
// a delivery recorded by mistake.
const props = defineProps<{
  voce: DistintivoPP
  gestisce?: boolean
  /** On the pages of a unit or a patrol: whose it is, with the link to the Progressione. */
  conPersona?: boolean
  /** Whose unit it is, when several are listed together. */
  unita?: string
}>()
const emit = defineEmits<{ cambiata: [SchedaProgressione, string] }>()
const { errore, inCorso, esegui } = useErrore()

const aperta = ref<'' | 'consegna' | 'annulla'>('')
const modo = ref<ModoConsegna>('A_MANO')
const quando = ref<DataParziale>({ data: null, precisione: 'GIORNO' })

const liberi = computed(() => {
  const d = props.voce.disponibili
  return d ? d.unita + d.gruppo : 0
})
const disponibilita = computed(() => {
  const d = props.voce.disponibili
  if (!d) return ''
  if (!liberi.value) return 'Non è in deposito'
  const parti = []
  if (d.unita) parti.push(`${d.unita} nel deposito dell'unità`)
  if (d.gruppo) parti.push(`${d.gruppo} in quello del gruppo`)
  return `Disponibile: ${parti.join(', ')}`
})
const primaTappa = computed(() => props.voce.gruppo === 'Tappa' && props.voce.nome === 'Scoperta')

// The barretta of a patrol role: handed over after the appointment, on another day (DEC-560).
const barretta = computed(() => ['CSQ', 'VCSQ'].includes(props.voce.tipo))

const inizio = computed(() => {
  if (barretta.value) return 'Incarico iniziato'
  if (props.voce.tipo === 'PROMESSA') return 'Fatta'
  if (props.voce.gruppo === 'Tappa') return 'Iniziata'
  return props.voce.gruppo.startsWith('Specialità') ? 'Conquistata' : 'Conquistato'
})

function apri() {
  aperta.value = aperta.value === 'consegna' ? '' : 'consegna'
  modo.value = liberi.value ? 'DEPOSITO' : 'A_MANO'
  // The day of the conquest; today for a barretta, or for what arrives after a symbolic delivery.
  quando.value =
    props.voce.conquistato?.data && !props.voce.simbolica && !barretta.value
      ? { ...props.voce.conquistato }
      : { data: new Date().toLocaleDateString('sv'), precisione: 'GIORNO' }
}

async function invia(azione: () => Promise<SchedaProgressione>, esito: string) {
  const scheda = await esegui(azione)
  if (!scheda) return
  aperta.value = ''
  emit('cambiata', scheda, esito)
}
const consegna = () =>
  invia(
    () => api.consegnaDistintivo(props.voce, modo.value, quando.value),
    modo.value === 'SIMBOLICA'
      ? 'Consegna simbolica registrata: il distintivo resta da consegnare.'
      : 'Consegna del distintivo registrata.',
  )
const annulla = () =>
  invia(
    () => api.annullaConsegna(props.voce),
    props.voce.dal_deposito
      ? 'Consegna annullata: il distintivo è tornato in deposito.'
      : 'Consegna annullata.',
  )
const comunica = (comunicato: boolean) =>
  invia(
    () => api.comunicaDistintivo(props.voce, comunicato),
    comunicato
      ? 'Ora la vedono anche il ragazzo o la ragazza e i genitori.'
      : 'Ora la vedono solo i capi.',
  )
</script>

<template>
  <li class="list-group-item">
    <div class="d-flex align-items-start gap-3">
      <ImmagineDistintivo :immagine="voce.immagine" :attenuata="!voce.consegnato" />
      <div class="flex-grow-1 testo">
        <RouterLink v-if="conPersona" :to="`/persone/${voce.persona_id}/sentiero`" class="d-block"
          >{{ voce.persona }}<span v-if="unita" class="small fg-2"> · {{ unita }}</span></RouterLink
        >
        <strong>{{ voce.nome }}</strong>
        <span v-if="voce.gruppo !== voce.nome" class="small fg-2"> · {{ voce.gruppo }}</span>
        <div class="small fg-2">
          <template v-if="voce.consegnato">
            Consegnato {{ quandoParziale(voce.consegnato)
            }}<template v-if="voce.dal_deposito">, dal deposito: {{ voce.dal_deposito }}</template
            >.
          </template>
          <template v-if="voce.simbolica">
            Consegna simbolica {{ quandoParziale(voce.simbolica)
            }}<template v-if="!voce.consegnato">: il distintivo è ancora da ricevere</template>.
          </template>
          <template v-if="!voce.consegnato && !voce.simbolica && voce.conquistato">
            {{ inizio }}
            {{ quandoParziale(voce.conquistato) }}, distintivo da ricevere.
          </template>
        </div>
        <div v-if="disponibilita" class="small" :class="liberi ? 'fg-success' : 'fg-2'">
          {{ disponibilita }}
        </div>
      </div>
      <span v-if="voce.da_comunicare" class="badge theme-warning">Non comunicato</span>
    </div>
    <div v-if="errore" class="alert theme-danger small mt-1" role="alert">{{ errore }}</div>
    <div v-if="gestisce" class="d-flex flex-wrap gap-1 mt-1">
      <button
        v-if="!voce.consegnato"
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        :aria-expanded="aperta === 'consegna'"
        @click="apri"
      >
        Consegna…
      </button>
      <button
        v-if="voce.da_comunicare"
        type="button"
        class="btn btn-sm btn-link"
        :disabled="inCorso"
        @click="comunica(true)"
      >
        Lo sa già
      </button>
      <button
        v-else-if="!voce.consegnato && !voce.simbolica && !primaTappa && !barretta"
        type="button"
        class="btn btn-sm btn-link"
        :disabled="inCorso"
        @click="comunica(false)"
      >
        Non lo sa ancora
      </button>
      <button
        v-if="voce.consegnato || voce.simbolica"
        type="button"
        class="btn btn-sm btn-link"
        :aria-expanded="aperta === 'annulla'"
        @click="aperta = aperta === 'annulla' ? '' : 'annulla'"
      >
        {{ voce.consegnato ? 'Annulla la consegna' : 'Annulla la consegna simbolica' }}
      </button>
    </div>
    <div v-if="aperta === 'annulla'" class="alert theme-warning small mt-1" role="alert">
      <div>
        <p class="mb-1">
          Solo se è stata segnata per errore.
          <template v-if="voce.dal_deposito"
            >Il distintivo torna nel deposito: {{ voce.dal_deposito }}.</template
          >
        </p>
        <button
          type="button"
          class="btn btn-sm btn-solid theme-danger"
          :disabled="inCorso"
          @click="annulla"
        >
          Sì, annulla
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="aperta = ''">Lascia stare</button>
      </div>
    </div>
    <form v-if="aperta === 'consegna'" class="mt-3" @submit.prevent="consegna">
      <fieldset class="mb-3">
        <legend class="form-label small">Come lo consegni</legend>
        <div v-if="liberi" class="form-field">
          <input
            :id="`modo-d-${voce.tipo}-${voce.id}`"
            v-model="modo"
            type="radio"
            class="radio"
            value="DEPOSITO"
          />
          <label class="small" :for="`modo-d-${voce.tipo}-${voce.id}`"
            >Dal deposito {{ voce.disponibili?.unita ? "dell'unità" : 'del gruppo' }}: si scala un
            pezzo</label
          >
        </div>
        <div class="form-field">
          <input
            :id="`modo-m-${voce.tipo}-${voce.id}`"
            v-model="modo"
            type="radio"
            class="radio"
            value="A_MANO"
          />
          <label class="small" :for="`modo-m-${voce.tipo}-${voce.id}`"
            >L'abbiamo noi, o è stato consegnato in passato<template v-if="voce.disponibili"
              >: il deposito non cambia</template
            ></label
          >
        </div>
        <div v-if="!liberi && !voce.simbolica" class="form-field">
          <input
            :id="`modo-s-${voce.tipo}-${voce.id}`"
            v-model="modo"
            type="radio"
            class="radio"
            value="SIMBOLICA"
          />
          <label class="small" :for="`modo-s-${voce.tipo}-${voce.id}`"
            >Consegna simbolica: il distintivo non c'è e resta da consegnare</label
          >
        </div>
      </fieldset>
      <div class="d-flex flex-wrap align-items-end gap-3">
        <InputDataParziale
          :id="`consegna-${voce.tipo}-${voce.id}`"
          v-model="quando"
          etichetta="Quando"
        />
        <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
          Registra
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="aperta = ''">Annulla</button>
      </div>
      <p v-if="voce.da_comunicare" class="small fg-2 mb-0 mt-1">
        Dopo la consegna la vedono anche il ragazzo o la ragazza e i genitori.
      </p>
    </form>
  </li>
</template>

<style scoped>
.testo {
  min-width: 0;
  overflow-wrap: anywhere;
}
</style>
