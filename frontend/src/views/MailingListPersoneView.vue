<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { api, type PersonaListe } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { STATI_LISTA } from '@/navigazione/mailingList'

// The address everyone uses in the mailing lists (DEC-558), and writing another one in their
// place: nobody is told, the register keeps it. Online only.
const { errore, inCorso, esegui } = useErrore()
const persone = ref<PersonaListe[] | null>(null)
const cerca = ref('')
const chi = ref('')
const solo = ref('')
const aperta = ref<number | null>(null)
const indirizzo = ref('')
const rimetti = ref('')

onMounted(async () => {
  persone.value = (await esegui(() => api.personeGruppiGoogle())) ?? null
})

const FILTRI: Record<string, (p: PersonaListe) => boolean> = {
  senza: (p) => !p.indirizzo,
  diversa: (p) => p.origine === 'PERSONA' || p.origine === 'ASSISTENZA',
  fuori: (p) => p.liste.some((l) => l.stato === 'USCITO'),
  rifiutata: (p) => p.liste.some((l) => l.stato === 'RIFIUTATO'),
}
const visibili = computed(() => {
  const parole = cerca.value.toLowerCase().split(/\s+/).filter(Boolean)
  return (persone.value ?? []).filter(
    (p) =>
      (!chi.value || p.chi.includes(chi.value)) &&
      (!solo.value || FILTRI[solo.value]!(p)) &&
      parole.every((x) => `${p.nome} ${p.indirizzo}`.toLowerCase().includes(x)),
  )
})

function origine(p: PersonaListe): string {
  if (p.origine === 'PERSONA') return "scelta dalla persona, diversa da quella dell'app"
  if (p.origine === 'ASSISTENZA') {
    const quando = p.modificata_il ? new Date(p.modificata_il).toLocaleDateString('it-IT') : ''
    return `scritta per assistenza${p.modificata_da ? ` da ${p.modificata_da}` : ''}${quando ? ` il ${quando}` : ''}`
  }
  return p.origine === 'APP' ? "quella dell'app" : ''
}
function apri(p: PersonaListe) {
  aperta.value = aperta.value === p.persona_id ? null : p.persona_id
  rimetti.value = ''
  indirizzo.value = p.origine === 'APP' ? '' : p.indirizzo
}
async function fai(azione: () => Promise<PersonaListe>) {
  const nuova = await esegui(azione)
  if (!nuova) return
  persone.value = persone.value?.map((p) => (p.persona_id === nuova.persona_id ? nuova : p)) ?? null
  rimetti.value = ''
  aperta.value = null
}
</script>

<template>
  <section>
    <h1 class="h4">Indirizzi delle persone</h1>
    <p class="small fg-2">
      Quale email usa ognuno nelle mailing list. Quella che scrivi qui vale solo per le mailing
      list: non cambia la scheda e non va a BuonaStrada. Un indirizzo nuovo vale quando la persona
      apre il link che riceve lì; fino ad allora resta quello di prima. Resta nel registro delle
      modifiche.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div class="row g-3 mb-5">
      <div class="col-12 md:col-4">
        <label for="mlp-cerca" class="visually-hidden">Cerca per nome o email</label>
        <input
          id="mlp-cerca"
          v-model="cerca"
          type="search"
          class="form-control"
          placeholder="Cerca per nome o email"
          autocomplete="off"
        />
      </div>
      <div class="col-6 md:col-4">
        <label for="mlp-chi" class="visually-hidden">Chi</label>
        <select id="mlp-chi" v-model="chi" class="form-control">
          <option value="">Tutti</option>
          <option value="capo">Capi</option>
          <option value="genitore">Genitori</option>
          <option value="socio">R/S</option>
        </select>
      </div>
      <div class="col-6 md:col-4">
        <label for="mlp-solo" class="visually-hidden">Quali indirizzi</label>
        <select id="mlp-solo" v-model="solo" class="form-control">
          <option value="">Ogni indirizzo</option>
          <option value="senza">Senza email</option>
          <option value="diversa">Email diversa da quella dell'app</option>
          <option value="rifiutata">Non accettata da Google</option>
          <option value="fuori">Uscito da una mailing list</option>
        </select>
      </div>
    </div>
    <p v-if="persone && !visibili.length" class="fg-2">Nessuna persona.</p>
    <ul v-else-if="persone" class="list-group">
      <li v-for="p in visibili" :key="p.persona_id" class="list-group-item">
        <div class="d-flex flex-wrap align-items-center gap-3">
          <strong>{{ p.nome }}</strong>
          <span class="small fg-2">{{ p.chi.join(', ') }}</span>
          <button
            type="button"
            class="btn btn-link btn-sm p-0 ms-auto"
            :aria-expanded="aperta === p.persona_id"
            @click="apri(p)"
          >
            {{ aperta === p.persona_id ? 'Chiudi' : 'Modifica' }}
          </button>
        </div>
        <div class="small">
          <span v-if="p.indirizzo" class="text-break">{{ p.indirizzo }}</span>
          <span v-else class="fg-danger">Senza email</span>
          <span v-if="origine(p)" class="fg-2"> · {{ origine(p) }}</span>
          <span v-if="!p.riceve" class="fg-2"> · non riceve le email, solo foto e video</span>
        </div>
        <div v-if="p.in_attesa" class="small" data-in-attesa>
          Da confermare dal link ricevuto: <span class="text-break">{{ p.in_attesa }}</span>
          <button
            type="button"
            class="btn btn-link btn-sm p-0 ms-3"
            :disabled="inCorso"
            @click="fai(() => api.annullaIndirizzoGoogle(p.persona_id))"
          >
            Annulla
          </button>
        </div>
        <ul v-if="p.liste.length" class="small list-unstyled mb-0">
          <li v-for="l in p.liste" :key="l.id">
            <span class="text-break">{{ l.indirizzo }}</span>: {{ STATI_LISTA[l.stato]
            }}<template v-if="l.da_google"> (da Google)</template>
            <template v-if="l.stato === 'USCITO'">
              <button
                v-if="rimetti !== `${p.persona_id}-${l.id}`"
                type="button"
                class="btn btn-link btn-sm p-0"
                @click="rimetti = `${p.persona_id}-${l.id}`"
              >
                Rimetti nel gruppo
              </button>
              <span v-else>
                <br />Solo se te lo ha chiesto, anche a voce.
                <button
                  type="button"
                  class="btn btn-sm btn-solid theme-primary"
                  :disabled="inCorso"
                  @click="fai(() => api.rimettiInLista(p.persona_id, l.id))"
                >
                  Sì, me lo ha chiesto
                </button>
                <button type="button" class="btn btn-sm btn-link" @click="rimetti = ''">
                  Annulla
                </button>
              </span>
            </template>
          </li>
        </ul>
        <form
          v-if="aperta === p.persona_id"
          class="mt-3"
          @submit.prevent="fai(() => api.scriviIndirizzoGoogle(p.persona_id, indirizzo))"
        >
          <label :for="`mlp-${p.persona_id}`" class="form-label small">
            Email per le mailing list
          </label>
          <input
            :id="`mlp-${p.persona_id}`"
            v-model="indirizzo"
            type="email"
            class="form-control form-control-sm"
            autocomplete="off"
            :placeholder="p.indirizzo_app"
          />
          <div class="form-text">Vuota: torna quella dell'app.</div>
          <button type="submit" class="btn btn-sm btn-solid theme-primary mt-3" :disabled="inCorso">
            Salva
          </button>
        </form>
      </li>
    </ul>
  </section>
</template>
