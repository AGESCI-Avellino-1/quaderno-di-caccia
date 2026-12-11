<script setup lang="ts">
import { ref, watch } from 'vue'

import { api } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// A ragazzo under 14 allowed in writing by the parents to create their own account from the
// personal link (DEC-519): only the mark, the signed authorisation stays with the group.
// Shown to the unit staff and the capigruppo while the feature is on. Online only.
const props = defineProps<{ persona: number; nome: string; segnato: boolean }>()
const emit = defineEmits<{ cambiato: [] }>()
const { errore, inCorso, esegui } = useErrore()
const acceso = ref(props.segnato)
watch(
  () => props.segnato,
  (v) => (acceso.value = v),
)

async function imposta(valore: boolean) {
  acceso.value = valore
  await esegui(() =>
    valore ? api.segnaAutoiscrizione(props.persona) : api.togliAutoiscrizione(props.persona),
  )
  if (errore.value) acceso.value = !valore
  else emit('cambiato')
}
</script>

<template>
  <section class="card card-body mb-5" data-autoiscrizione>
    <h2 class="h5">Account sotto i 14 anni</h2>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div class="form-field">
      <div class="switch">
        <input
          :id="`autoiscrizione-${persona}`"
          type="checkbox"
          role="switch"
          :checked="acceso"
          :disabled="inCorso"
          @change="imposta(($event.target as HTMLInputElement).checked)"
        />
      </div>
      <label :for="`autoiscrizione-${persona}`">
        Autoiscrizione
        <span class="d-block small fg-2">
          Accendila se i genitori hanno autorizzato per iscritto {{ nome }} a creare il suo account:
          il link personale si potrà generare anche dal capo squadriglia. Spegnendola, un link già
          mandato non vale più.
        </span>
      </label>
    </div>
  </section>
</template>
