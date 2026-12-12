<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import { api, type PersonaVista, type RuoloVista } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { useRicercaMentreScrivi } from '@/composables/useRicercaMentreScrivi'
import { useSessioneStore } from '@/stores/sessione'

// Looking at the app as someone else sees it, view only (DEC-528): the capigruppo choose a
// role, with an example person they may change, or any person, with or without an account.
// The server refuses every write while it lasts; the Co.Ca. sees who looked, as whom, when.
const sessione = useSessioneStore()
const { errore, inCorso, esegui } = useErrore()
const ruoli = ref<RuoloVista[]>([])
const ruolo = ref('')
const esempio = ref<number | null>(null)
const cerca = ref('')

onMounted(async () => {
  ruoli.value = (await esegui(() => api.ruoliVisione())) ?? []
  ruolo.value = ruoli.value[0]?.chiave ?? ''
})

const scelto = computed(() => ruoli.value.find((r) => r.chiave === ruolo.value) ?? null)
watch(scelto, (r) => {
  esempio.value = r?.esempi[0]?.persona_id ?? null
})

const { trovati, subito } = useRicercaMentreScrivi<PersonaVista[]>(cerca, (testo) =>
  esegui(() => api.personeVisione(testo)),
)

async function guarda(persona_id: number, nomeRuolo = '') {
  await esegui(() => sessione.guardaCome({ persona_id, ruolo: nomeRuolo }))
}
</script>

<template>
  <section>
    <h1 class="h4">Guarda l'app come…</h1>
    <p class="small fg-2">
      Vedi l'app come la vede un altro ruolo o un'altra persona, per esempio per controllare cosa
      trova un genitore. Solo visione: non puoi salvare niente e niente parte a suo nome. Dura al
      massimo 30 minuti; la Comunità capi vede chi l'ha fatto e come chi.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>

    <h2 class="h5 mt-5">Un ruolo</h2>
    <form
      v-if="ruoli.length"
      class="d-flex flex-wrap align-items-end gap-3 mb-5"
      @submit.prevent="esempio && guarda(esempio, scelto?.nome)"
    >
      <div>
        <label class="form-label small" for="guarda-ruolo">Ruolo</label>
        <select id="guarda-ruolo" v-model="ruolo" class="form-control form-control-sm">
          <option v-for="r in ruoli" :key="r.chiave" :value="r.chiave">{{ r.nome }}</option>
        </select>
      </div>
      <div v-if="scelto?.esempi.length">
        <label class="form-label small" for="guarda-esempio">Per esempio</label>
        <select id="guarda-esempio" v-model="esempio" class="form-control form-control-sm">
          <option v-for="e in scelto.esempi" :key="e.persona_id" :value="e.persona_id">
            {{ e.nome }}<template v-if="!e.account"> (senza account)</template>
          </option>
        </select>
      </div>
      <p v-else class="small mb-0">Oggi nessuno ha questo ruolo.</p>
      <button
        type="submit"
        class="btn btn-sm btn-solid theme-primary"
        :disabled="inCorso || !esempio"
      >
        Guarda
      </button>
    </form>

    <h2 class="h5">Una persona</h2>
    <form class="mb-3" role="search" @submit.prevent="subito">
      <label class="form-label small" for="guarda-cerca">Nome o cognome</label>
      <input
        id="guarda-cerca"
        v-model="cerca"
        type="search"
        class="form-control form-control-sm"
        autocomplete="off"
        placeholder="Scrivi almeno due lettere…"
      />
    </form>
    <div aria-live="polite">
      <p v-if="trovati && !trovati.length" class="small">Nessuno con questo nome.</p>
      <ul v-else-if="trovati" class="list-group mb-5">
        <li
          v-for="p in trovati"
          :key="p.persona_id"
          class="list-group-item d-flex flex-wrap align-items-center justify-content-between gap-3"
        >
          <span>
            <strong>{{ p.nome }}</strong>
            <span v-if="!p.account" class="small fg-2"> · senza account</span>
          </span>
          <button
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            :disabled="inCorso"
            @click="guarda(p.persona_id)"
          >
            Guarda come {{ p.nome }}
          </button>
        </li>
      </ul>
    </div>
  </section>
</template>
