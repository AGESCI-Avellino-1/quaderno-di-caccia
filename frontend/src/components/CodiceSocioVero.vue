<script setup lang="ts">
import { ref } from 'vue'

import { api } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// BuonaStrada's real code, written by a capogruppo before an export brings it (DEC-443):
// from then on it counts as the real one everywhere, and a capo is no longer waiting.
// Until the import confirms it, it may be corrected, never taken away.
const props = defineProps<{ persona: number; nome: string; aMano: boolean; codice: string }>()
const emit = defineEmits<{ cambiato: [] }>()
const { errore, inCorso, esegui } = useErrore()
const aperto = ref(false)
const nuovo = ref('')

function apri() {
  nuovo.value = props.aMano ? props.codice : ''
  aperto.value = true
}

async function salva() {
  await esegui(() => api.scriviCodiceSocio(props.persona, nuovo.value.trim()))
  if (errore.value) return
  aperto.value = false
  emit('cambiato')
}
</script>

<template>
  <section class="card card-body mb-5" data-codice-vero>
    <h2 class="h5">Codice socio di BuonaStrada</h2>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <p v-if="aMano" class="small fg-2">
      Il codice socio di {{ nome }} è stato scritto a mano. Puoi correggerlo finché un'importazione
      da BuonaStrada non lo conferma; se BuonaStrada ne porta uno diverso, vale quello.
    </p>
    <p v-else class="small fg-2">
      Se BuonaStrada ha già dato il codice socio a {{ nome }} ma non compare ancora nell'export,
      scrivilo qui: da subito vale come quello vero in tutta l'app e, per un capo, toglie l'attesa.
    </p>
    <button v-if="!aperto" type="button" class="btn btn-sm btn-outline theme-primary" @click="apri">
      {{ aMano ? 'Correggi il codice socio' : 'Scrivi il codice socio' }}
    </button>
    <form v-else class="d-flex flex-wrap gap-3 align-items-end" @submit.prevent="salva">
      <div>
        <label class="form-label small" for="codice-socio-vero">Codice socio</label>
        <input
          id="codice-socio-vero"
          v-model="nuovo"
          class="form-control form-control-sm"
          inputmode="numeric"
          pattern="[0-9 ]*"
          maxlength="12"
          autocomplete="off"
          required
        />
      </div>
      <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
        Salva
      </button>
      <button type="button" class="btn btn-sm btn-link" @click="aperto = false">Annulla</button>
    </form>
  </section>
</template>
