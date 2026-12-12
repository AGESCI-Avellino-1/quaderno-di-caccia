<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api, type CandidatoImpersonazione, type Impersonazione, type Visione } from '@/api/qdc'
import AvviaImpersonazione from '@/components/AvviaImpersonazione.vue'
import { useErrore } from '@/composables/useErrore'
import { useRicercaMentreScrivi } from '@/composables/useRicercaMentreScrivi'

// Using the app as another user, to help them or check a problem: the capigruppo and
// the administrators who are capi with anyone, the unit staff with its ragazzi and their
// parents (the API decides). Also accounts without a record, e.g. a family still
// completing a registration. The Co.Ca. sees who did it, when and why.
const { errore, esegui } = useErrore()
const cerca = ref('')
const elenco = ref<Impersonazione[]>([])
// Who looked at the app as someone else, view only (DEC-528).
const visioni = ref<Visione[]>([])

onMounted(async () => {
  try {
    elenco.value = await api.impersonazioni()
  } catch {
    elenco.value = []
  }
  try {
    visioni.value = await api.visioni()
  } catch {
    visioni.value = []
  }
})

// Who can be impersonated appears while one writes (DEC-397).
const { trovati, subito } = useRicercaMentreScrivi<CandidatoImpersonazione[]>(cerca, (testo) =>
  esegui(() => api.candidatiImpersonazione(testo)),
)

const quando = (iso: string) =>
  new Date(iso).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' })
</script>

<template>
  <section>
    <h1 class="h4">Impersona</h1>
    <p class="small fg-2">
      Per aiutare qualcuno a compilare o per vedere un problema come lo vede lui. Puoi fare quello
      che fa lui, ma non cambiare il suo account (password, email, accessi, dispositivi) né le sue
      scelte personali (consensi, email da ricevere, cosa vedono i genitori). Dura al massimo 30
      minuti; la persona vede chi l'ha fatto e perché.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <form class="mb-3" role="search" @submit.prevent="subito">
      <label class="form-label small" for="cerca-imp">Nome, cognome o email</label>
      <input
        id="cerca-imp"
        v-model="cerca"
        type="search"
        class="form-control form-control-sm"
        autocomplete="off"
        placeholder="Scrivi almeno due lettere…"
      />
    </form>
    <div aria-live="polite">
      <p v-if="trovati && !trovati.length" class="small">Nessuno che tu possa impersonare.</p>
      <ul v-else-if="trovati" class="list-group mb-5">
        <li v-for="c in trovati" :key="c.utente_id" class="list-group-item">
          <div class="mb-1">
            <strong>{{ c.nome }}</strong> <span class="small fg-2">{{ c.email }}</span>
          </div>
          <AvviaImpersonazione :utente="c.utente_id" :nome="c.nome" />
        </li>
      </ul>
    </div>

    <section v-if="elenco.length" class="mt-5">
      <h2 class="h5">Chi l'ha fatto</h2>
      <ul class="list-group small">
        <li v-for="i in elenco" :key="i.id" class="list-group-item">
          <strong>{{ i.impersonatore }}</strong> al posto di <strong>{{ i.impersonato }}</strong>,
          {{ quando(i.iniziata_il) }} – {{ quando(i.finita_il ?? i.scade_il) }}: {{ i.motivo }}
        </li>
      </ul>
    </section>
    <section v-if="visioni.length" class="mt-5">
      <h2 class="h5">Chi ha guardato l'app come un altro</h2>
      <ul class="list-group small">
        <li v-for="v in visioni" :key="v.id" class="list-group-item">
          <strong>{{ v.capogruppo }}</strong> come <strong>{{ v.persona }}</strong><template
            v-if="v.ruolo"
          >
            ({{ v.ruolo.toLowerCase() }})</template
          >, {{ quando(v.iniziata_il) }} – {{ quando(v.finita_il ?? v.scade_il) }}
        </li>
      </ul>
    </section>
  </section>
</template>
