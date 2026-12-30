<script setup lang="ts">
import { api, type PersonaTrovata, type RichiestaIscrizione } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// Who decides a registration sees the people named in it that the app already has (DEC-573):
// the request alone never links an account or a parent to them.
const props = defineProps<{ richiesta: RichiestaIscrizione }>()
const emit = defineEmits<{ cambiata: [richiesta: RichiestaIscrizione] }>()
const { errore, inCorso, esegui } = useErrore()

const RUOLI = { SOCIO: 'Chi si iscrive', GENITORE: 'Il genitore', ALTRO: "L'altro genitore" }
const chi = (t: PersonaTrovata) =>
  [
    t.data_nascita && `nato/a il ${new Date(t.data_nascita).toLocaleDateString('it-IT')}`,
    t.capo && 'capo del gruppo',
    ...t.unita,
    t.genitori.length && `genitori: ${t.genitori.join(', ')}`,
  ]
    .filter(Boolean)
    .join(' · ')

async function collega(t: PersonaTrovata) {
  const nuova = await esegui(() => api.collegaGenitoreIscrizione(props.richiesta.id, t.ruolo))
  if (nuova) emit('cambiata', nuova)
}
</script>

<template>
  <div v-if="richiesta.trovate?.length" class="alert theme-warning small py-3 mt-3 mb-0">
    <div class="w-100">
      <strong>Codici fiscali già nell'app</strong>
      <ul class="list-unstyled mb-3 mt-1">
        <li v-for="t in richiesta.trovate" :key="t.ruolo" class="mb-1">
          {{ RUOLI[t.ruolo] }} è già nell'app:
          <RouterLink :to="{ name: 'persona', params: { id: t.persona_id } }"
            >{{ t.nome }} {{ t.cognome }}</RouterLink
          ><template v-if="chi(t)"> ({{ chi(t) }})</template>.
          <strong v-if="t.dati_diversi">I dati scritti nella richiesta sono diversi.</strong>
          <span v-if="t.collegata" class="d-block">Collegato come genitore.</span>
          <button
            v-else-if="t.collegabile"
            type="button"
            class="btn btn-sm btn-outline theme-primary d-block mt-1"
            :disabled="inCorso"
            @click="collega(t)"
          >
            Collega {{ t.nome }} {{ t.cognome }} come genitore
          </button>
        </li>
      </ul>
      <p class="mb-0">
        Chiunque può scrivere un codice fiscale: controlla con la famiglia che sia davvero questa
        persona. Accogliendo la richiesta la sua scheda non cambia e chi ha scritto non riceve il
        suo accesso: per l'account mandale l'invito dalla sua scheda.
        <template v-if="richiesta.stato === 'IN_ATTESA'">
          I genitori si collegano qui dopo averla accolta.
        </template>
      </p>
      <div v-if="errore" class="fg-danger mt-1" role="alert">{{ errore }}</div>
    </div>
  </div>
</template>
