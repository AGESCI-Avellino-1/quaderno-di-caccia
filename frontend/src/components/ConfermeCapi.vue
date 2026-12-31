<script setup lang="ts">
import { computed } from 'vue'

import { api, type DettaglioEvento } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { useRete } from '@/composables/useRete'

// The capi who go to a camp or an outing (DEC-593): each says it themself, or a capogruppo for
// them; until then who manages it does not have their medical form, and sees whose is missing.
const props = defineProps<{ evento: DettaglioEvento }>()
const emit = defineEmits<{ aggiornato: [dati: DettaglioEvento] }>()
const { errore, inCorso, esegui } = useErrore()
const { online } = useRete()
const capi = computed(() => props.evento.capi ?? [])
const finito = () => new Date(props.evento.fine) < new Date()
const mancanti = computed(() => capi.value.filter((c) => !c.confermato).length)

async function conferma(persona: number, si: boolean) {
  const dati = await esegui(() => api.confermaCapo(props.evento.id, persona, si))
  if (dati) emit('aggiornato', dati)
}
</script>

<template>
  <section v-if="capi.length && !finito()" class="card card-body mb-5">
    <h3 class="h6">Capi che partecipano</h3>
    <p class="small mb-3">
      La scheda sanitaria di un capo la hai, anche nella busta per l'ospedale, solo se quel capo ha
      confermato che partecipa: lo fa lui dalla pagina di questo evento, o un capogruppo per lui.
    </p>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <div v-if="mancanti" class="alert theme-warning small">
      <div>
        {{
          mancanti === 1 ? 'Manca la conferma di un capo' : `Manca la conferma di ${mancanti} capi`
        }}: le loro schede non ci sono. L'app non manda un promemoria: avvisali tu.
      </div>
    </div>
    <ul class="list-group">
      <li
        v-for="c in capi"
        :key="c.persona_id"
        class="list-group-item d-flex flex-wrap align-items-center justify-content-between gap-3"
      >
        <span>{{ c.cognome }} {{ c.nome }}</span>
        <span class="d-flex flex-wrap align-items-center gap-3">
          <span class="badge" :class="c.confermato ? 'theme-success' : 'theme-warning'">
            {{ c.confermato ? 'Ha confermato' : 'Non ha ancora confermato' }}
          </span>
          <button
            v-if="c.puo_confermare"
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            :disabled="inCorso || !online"
            @click="conferma(c.persona_id, !c.confermato)"
          >
            {{ c.confermato ? 'Togli la conferma' : 'Conferma' }}
          </button>
        </span>
      </li>
    </ul>
  </section>
</template>
