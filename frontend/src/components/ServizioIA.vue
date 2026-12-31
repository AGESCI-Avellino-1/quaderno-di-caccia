<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { api, type ServizioIA } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// The service of the optional AI (DEC-503): Claude, or one with OpenAI's interface (also a
// local one, as Ollama). The key is saved encrypted and never comes back to the page.
const { errore, inCorso, esegui } = useErrore()
const servizio = ref<ServizioIA | null>(null)
const modulo = reactive({ servizio: '', indirizzo: '', modello: '', chiave: '' })
const esito = ref('')

function riempi(s: ServizioIA) {
  servizio.value = s
  Object.assign(modulo, {
    servizio: s.servizio,
    indirizzo: s.indirizzo,
    modello: s.modello,
    chiave: '',
  })
}
onMounted(async () => {
  const s = await esegui(() => api.servizioIA())
  if (s) riempi(s)
})
// Another address: the server drops the saved key, it is never sent elsewhere.
const stessoServizio = computed(
  () =>
    modulo.servizio === servizio.value?.servizio &&
    (modulo.servizio !== 'openai' || modulo.indirizzo.trim() === servizio.value.indirizzo),
)
async function salva() {
  esito.value = ''
  const s = await esegui(() => api.salvaServizioIA({ ...modulo }))
  if (!s) return
  riempi(s)
  esito.value = 'Servizio di IA salvato.'
}
</script>

<template>
  <section v-if="servizio" class="mb-7">
    <h2 class="h5">Servizio di intelligenza artificiale</h2>
    <p class="small fg-2">
      Lo usa la funzione «IA per l'estratto conto» qui sopra, se accesa: per il file di una banca
      che l'app non conosce, propone quali colonne sono data, descrizione e importi (riceve solo le
      intestazioni e due righe senza testi); per le righe che l'app non sa dove mettere, propone la
      voce del Modello D (riceve il testo della banca senza i nomi delle persone del gruppo, IBAN,
      codici fiscali, email e numeri lunghi). Il nome di chi non è in anagrafica (un nonno che paga,
      un fornitore) l'app non lo riconosce e può arrivare al servizio. Il servizio lo paga il
      gruppo, con la sua chiave.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <div v-if="!servizio.segreti_disponibili" class="alert theme-warning small" role="status">
      <div>
        Per conservare la chiave serve QDC_CHIAVE_SEGRETI nella configurazione del server: la
        imposta chi ha installato l'app.
      </div>
    </div>
    <form class="row g-3 align-items-end" @submit.prevent="salva">
      <div class="col-12 md:col-6">
        <label class="form-label small" for="ia-servizio">Servizio</label>
        <select id="ia-servizio" v-model="modulo.servizio" class="form-control form-control-sm">
          <option value="">Nessuno</option>
          <option value="anthropic">Claude (Anthropic)</option>
          <option value="openai">Compatibile con OpenAI (anche locale)</option>
        </select>
      </div>
      <template v-if="modulo.servizio">
        <div v-if="modulo.servizio === 'openai'" class="col-12 md:col-6">
          <label class="form-label small" for="ia-indirizzo">Indirizzo del servizio</label>
          <input
            id="ia-indirizzo"
            v-model="modulo.indirizzo"
            type="url"
            class="form-control form-control-sm"
            placeholder="https://api.openai.com/v1"
          />
        </div>
        <div class="col-12 md:col-6">
          <label class="form-label small" for="ia-modello">Modello</label>
          <input
            id="ia-modello"
            v-model="modulo.modello"
            class="form-control form-control-sm"
            :placeholder="modulo.servizio === 'anthropic' ? servizio.modello_predefinito : ''"
            :required="modulo.servizio === 'openai'"
          />
        </div>
        <div class="col-12 md:col-6">
          <label class="form-label small" for="ia-chiave">Chiave</label>
          <input
            id="ia-chiave"
            v-model="modulo.chiave"
            type="password"
            autocomplete="off"
            class="form-control form-control-sm"
            :placeholder="
              servizio.chiave_salvata && stessoServizio ? 'Salvata: lascia vuoto per tenerla' : ''
            "
          />
          <p v-if="servizio.chiave_salvata && !stessoServizio" class="form-text mb-0">
            Hai cambiato servizio: la chiave salvata si cancella, scrivi quella nuova.
          </p>
        </div>
      </template>
      <div class="col-12">
        <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
          Salva il servizio
        </button>
      </div>
    </form>
  </section>
</template>
