<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api, type AnteprimaLista, type GruppiGoogle } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// Who enters and who leaves a Google group (DEC-558): nothing changes before the confirmation.
const props = defineProps<{ lista: number }>()
const emit = defineEmits<{ confermata: [GruppiGoogle]; chiudi: [] }>()
const { errore, inCorso, esegui } = useErrore()
const dati = ref<AnteprimaLista | null>(null)
const letto = ref(false)

async function carica() {
  letto.value = false
  dati.value = (await esegui(() => api.anteprimaListaGoogle(props.lista))) ?? dati.value
}
onMounted(carica)

async function conferma() {
  const escono = dati.value?.escono.map((e) => e.indirizzo) ?? []
  const gruppi = await esegui(() => api.confermaListaGoogle(props.lista, escono))
  if (gruppi) emit('confermata', gruppi)
}
const chi = (nomi: string[]) => nomi.join(' e ')
</script>

<template>
  <div class="card card-body mt-3" data-anteprima>
    <div v-if="errore" class="alert theme-danger small" role="alert">
      <div>
        {{ errore }}
        <button type="button" class="btn btn-link btn-sm p-0" @click="carica">Ricarica</button>
      </div>
    </div>
    <p v-if="!dati && !errore" class="small fg-2 mb-0">Leggo il gruppo su Google…</p>
    <template v-if="dati">
      <h4 class="h6 text-break">{{ dati.indirizzo }}</h4>
      <p class="small">
        {{
          dati.esiste
            ? "Il gruppo su Google c'è già: ecco cosa cambia."
            : 'Il gruppo su Google non c’è ancora: lo crea l’app.'
        }}
        Finché non confermi non cambia niente.
      </p>
      <h5 class="h6 fg-success">Entrano ({{ dati.entrano.length }})</h5>
      <ul v-if="dati.entrano.length" class="small">
        <li v-for="e in dati.entrano" :key="e.indirizzo">
          {{ chi(e.nomi) }} <span class="fg-2 text-break">{{ e.indirizzo }}</span><template
            v-if="e.gestore"
          >
            · può scrivere e gestire</template
          >
        </li>
      </ul>
      <h5 class="h6 fg-danger">Escono ({{ dati.escono.length }})</h5>
      <ul v-if="dati.escono.length" class="small">
        <li v-for="e in dati.escono" :key="e.indirizzo">
          <span class="text-break">{{ e.indirizzo }}</span>
          <template v-if="e.nomi.length"> ({{ chi(e.nomi) }})</template>
          <template v-if="e.gruppo"> · un altro gruppo, al suo posto le persone</template>
        </li>
      </ul>
      <details class="small mb-3">
        <summary>Restano ({{ dati.restano.length }})</summary>
        <ul>
          <li v-for="e in dati.restano" :key="e.indirizzo">
            {{ chi(e.nomi) }} <span class="fg-2 text-break">{{ e.indirizzo }}</span>
          </li>
        </ul>
      </details>
      <p v-if="dati.senza_indirizzo.length" class="small">
        Senza email, restano fuori: {{ dati.senza_indirizzo.join(', ') }}
      </p>
      <p v-if="dati.usciti.length" class="small">
        Fuori per loro scelta: {{ dati.usciti.join(', ') }}
      </p>
      <div v-if="dati.escono.length" class="form-field">
        <input id="anteprima-letto" v-model="letto" type="checkbox" class="check" />
        <label for="anteprima-letto" class="small">
          Ho controllato chi esce: perde anche le cartelle del Drive condivise con il gruppo.
        </label>
      </div>
    </template>
    <div class="d-flex flex-wrap gap-3 mt-3">
      <button
        v-if="dati"
        type="button"
        class="btn btn-sm btn-solid theme-primary"
        :disabled="inCorso || (dati.escono.length > 0 && !letto)"
        @click="conferma"
      >
        Conferma
      </button>
      <button type="button" class="btn btn-sm btn-link" @click="emit('chiudi')">Annulla</button>
    </div>
  </div>
</template>
