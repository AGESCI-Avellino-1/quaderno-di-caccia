<script setup lang="ts">
import { reactive } from 'vue'

// The check of a signed privacy form (DEC-447): the consents of points b and c ticked, or a
// refusal with a reason emailed to who uploaded it. Used on the member's privacy page and in
// the documents checked one after the other (DEC-516).
export interface EsitoVerificaPrivacy {
  valida: boolean
  motivo?: string
  consenso_foto?: boolean | null
  consenso_commerciale?: boolean | null
}

defineProps<{ inCorso: boolean; annullabile?: boolean }>()
const emit = defineEmits<{ conferma: [EsitoVerificaPrivacy]; annulla: [] }>()

const scelta = reactive({
  foto: null as boolean | null,
  commerciale: null as boolean | null,
  motivo: '',
  rifiuta: false,
})

function conferma() {
  emit(
    'conferma',
    scelta.rifiuta
      ? { valida: false, motivo: scelta.motivo }
      : { valida: true, consenso_foto: scelta.foto, consenso_commerciale: scelta.commerciale },
  )
}
</script>

<template>
  <form class="border rounded p-5 mt-3" data-verifica @submit.prevent="conferma">
    <div class="form-field mb-3">
      <input id="privacy-rifiuta" v-model="scelta.rifiuta" type="checkbox" class="check" />
      <label for="privacy-rifiuta">Il modulo non va bene</label>
    </div>
    <template v-if="scelta.rifiuta">
      <label class="form-label small" for="privacy-motivo"
        >Perché (arriva a chi l'ha caricato)</label
      >
      <input
        id="privacy-motivo"
        v-model="scelta.motivo"
        class="form-control form-control-sm mb-3"
        maxlength="300"
        required
      />
    </template>
    <template v-else>
      <fieldset class="mb-3">
        <legend class="small">Consenso alle foto (punto b)</legend>
        <div class="d-flex gap-5">
          <div class="form-field mb-0">
            <input
              id="foto-si"
              v-model="scelta.foto"
              type="radio"
              class="radio"
              :value="true"
              required
            />
            <label for="foto-si">Sì</label>
          </div>
          <div class="form-field mb-0">
            <input id="foto-no" v-model="scelta.foto" type="radio" class="radio" :value="false" />
            <label for="foto-no">No</label>
          </div>
        </div>
      </fieldset>
      <fieldset class="mb-3">
        <legend class="small">Consenso agli usi commerciali (punto c)</legend>
        <div class="d-flex gap-5">
          <div class="form-field mb-0">
            <input
              id="comm-si"
              v-model="scelta.commerciale"
              type="radio"
              class="radio"
              :value="true"
              required
            />
            <label for="comm-si">Sì</label>
          </div>
          <div class="form-field mb-0">
            <input
              id="comm-no"
              v-model="scelta.commerciale"
              type="radio"
              class="radio"
              :value="false"
            />
            <label for="comm-no">No</label>
          </div>
        </div>
      </fieldset>
    </template>
    <div class="d-flex flex-wrap gap-3">
      <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
        {{ scelta.rifiuta ? 'Rifiuta' : 'Segna valido' }}
      </button>
      <button v-if="annullabile" type="button" class="btn btn-sm btn-link" @click="emit('annulla')">
        Annulla
      </button>
      <slot />
    </div>
  </form>
</template>
