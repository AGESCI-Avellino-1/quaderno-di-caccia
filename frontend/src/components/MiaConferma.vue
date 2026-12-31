<script setup lang="ts">
import { api, type DettaglioEvento } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { useRete } from '@/composables/useRete'
import { useSessioneStore } from '@/stores/sessione'

// A capo expected at a camp or an outing says whether they go (DEC-593).
const props = defineProps<{ evento: DettaglioEvento }>()
const emit = defineEmits<{ aggiornato: [dati: DettaglioEvento] }>()
const { errore, inCorso, esegui } = useErrore()
const { online } = useRete()
const finito = () => new Date(props.evento.fine) < new Date()

async function conferma(si: boolean) {
  const persona = useSessioneStore().profilo?.persona?.id
  if (!persona) return
  const dati = await esegui(() => api.confermaCapo(props.evento.id, persona, si))
  if (dati) emit('aggiornato', dati)
}
</script>

<template>
  <section
    v-if="typeof evento.mia_conferma === 'boolean' && !finito()"
    class="alert mb-5"
    :class="evento.mia_conferma ? 'theme-success' : 'theme-warning'"
  >
    <div>
      <p class="fw-semibold mb-1">
        {{ evento.mia_conferma ? 'Hai confermato che partecipi' : 'Vieni anche tu?' }}
      </p>
      <p class="small mb-3">
        Se confermi, chi gestisce l'evento può leggere la tua scheda sanitaria da tre giorni prima
        della partenza al giorno dopo la fine, e portarla con sé per un'emergenza.
      </p>
      <div v-if="errore" class="small fg-danger mb-3" role="alert">{{ errore }}</div>
      <button
        type="button"
        class="btn btn-sm theme-primary"
        :class="evento.mia_conferma ? 'btn-outline' : 'btn-solid'"
        :disabled="inCorso || !online"
        @click="conferma(!evento.mia_conferma)"
      >
        {{ evento.mia_conferma ? 'Togli la conferma' : 'Confermo che partecipo' }}
      </button>
      <span v-if="!online" class="small ms-3">Serve la rete.</span>
    </div>
  </section>
</template>
