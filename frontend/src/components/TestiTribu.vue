<script setup lang="ts">
import { ref, watch } from 'vue'

import { api, type Impostazioni, type NomeInTribu } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// «La mia tribù» (DEC-416): the description at the top of the page, with the base text
// one click away. The capigruppo. The totem ceremony is an entry of the book of ceremonies
// (DEC-437). With it, what the ragazzi read next to a totem whose holder they may know
// (DEC-454); the capi always read name and surname.
const props = defineProps<{ impostazioni: Impostazioni }>()
const emit = defineEmits<{ aggiornate: [Impostazioni] }>()
const { errore, inCorso, esegui } = useErrore()

const descrizione = ref('')
const nomeInTribu = ref<NomeInTribu>('NIENTE')
const salvato = ref(false)
watch(
  () => props.impostazioni,
  (imp) => {
    descrizione.value = imp.descrizione_tribu ?? ''
    nomeInTribu.value = imp.nome_in_tribu ?? 'NIENTE'
  },
  { immediate: true },
)

function testoDiBase() {
  descrizione.value = props.impostazioni.descrizione_tribu_base ?? ''
}

const SCELTE: [NomeInTribu, string][] = [
  ['NIENTE', 'Niente: solo il nome di totem'],
  ['NOME', 'Solo il nome'],
  ['NOME_COGNOME', 'Nome e cognome'],
]

async function salva() {
  salvato.value = false
  const nuove = await esegui(() => api.salvaTribu(descrizione.value, nomeInTribu.value))
  if (nuove) {
    salvato.value = true
    emit('aggiornate', nuove)
  }
}
</script>

<template>
  <section id="tribu" class="mb-7" data-totem>
    <h2 class="h5">La mia tribù</h2>
    <p class="small fg-2">
      La descrizione in cima alla pagina dei nomi di totem, che leggono i capi e chi ha un nome di
      totem; una riga vuota separa i paragrafi. La cerimonia del totem è nel libro delle cerimonie e
      tradizioni.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="salvato" class="alert theme-success small" role="status">Salvato.</div>
    <form class="card card-body" @submit.prevent="salva">
      <label class="form-label small" for="tribu-descrizione">Descrizione della tribù</label>
      <textarea
        id="tribu-descrizione"
        v-model="descrizione"
        class="form-control mb-3"
        rows="6"
        maxlength="2000"
      />
      <fieldset class="mb-3">
        <legend class="form-label small">
          Cosa leggono i ragazzi/e accanto ai totem di cui sanno di chi sono (i capi leggono sempre
          nome e cognome)
        </legend>
        <div v-for="[valore, etichetta] in SCELTE" :key="valore" class="form-field">
          <input
            :id="`tribu-nome-${valore}`"
            v-model="nomeInTribu"
            type="radio"
            class="radio"
            name="tribu-nome"
            :value="valore"
          />
          <label :for="`tribu-nome-${valore}`">{{ etichetta }}</label>
        </div>
      </fieldset>
      <div class="d-flex flex-wrap gap-3">
        <button class="btn btn-solid theme-primary" :disabled="inCorso">Salva</button>
        <button type="button" class="btn btn-link" @click="testoDiBase">
          Torna alla descrizione di base
        </button>
      </div>
    </form>
  </section>
</template>
