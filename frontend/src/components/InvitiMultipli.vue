<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import { api, type CandidatoInvito, type EsclusoInvito, type EsitoInviti } from '@/api/qdc'
import Icona from '@/components/Icona.vue'
import { conFigli } from '@/components/sceltaDaElenco'
import { useErrore } from '@/composables/useErrore'

// Several invitations at once (DEC-308): who of the list may get one now (parents and
// adults with an email of their own, no account, no invitation still valid; the server
// decides), ticked and sent together. The emails go out a few at a time (DEC-311).
// Who cannot be invited is listed below with the reason, so the capo knows what to correct
// (DEC-451). Online only: nothing is kept on the device.
const props = defineProps<{ unita?: number; tipo: 'soci' | 'genitori' }>()
const attivo = defineModel<boolean>('attivo', { default: false })
const { errore, inCorso, esegui } = useErrore()

const candidati = ref<CandidatoInvito[] | null>(null)
const esclusi = ref<EsclusoInvito[]>([])
const scelti = ref(new Set<number>())
const esito = ref<EsitoInviti | null>(null)
// Parents: only those with a child in a unit today, unless unticked (DEC-448).
const soloAttivi = ref(true)
async function leggi() {
  const filtri = [props.unita, props.tipo, props.tipo === 'genitori' && soloAttivi.value] as const
  const letti = await esegui(() =>
    Promise.all([api.candidatiInvito(...filtri), api.esclusiInvito(...filtri)]),
  )
  candidati.value = letti?.[0] ?? []
  esclusi.value = letti?.[1] ?? []
}

async function apri() {
  attivo.value = true
  esito.value = null
  await leggi()
  scelti.value = new Set()
}
watch(
  () => [props.unita, props.tipo, soloAttivi.value],
  () => attivo.value && apri(),
)

const tutti = computed(() => candidati.value?.length ?? 0)
function alterna(id: number) {
  const nuovi = new Set(scelti.value)
  if (nuovi.has(id)) nuovi.delete(id)
  else nuovi.add(id)
  scelti.value = nuovi
}
function tuttiONessuno() {
  scelti.value =
    scelti.value.size === tutti.value ? new Set() : new Set(candidati.value!.map((c) => c.id))
}

async function invia() {
  const risposta = await esegui(() => api.invitaMolti([...scelti.value]))
  if (!risposta) return
  esito.value = risposta
  await leggi()
  scelti.value = new Set()
}
</script>

<template>
  <div class="mb-3">
    <button v-if="!attivo" type="button" class="btn btn-sm btn-outline theme-primary" @click="apri">
      <Icona nome="envelope-paper" /> Invita chi non ha un account
    </button>
    <div v-else class="card card-body">
      <p class="small mb-3">
        Qui ci sono i genitori e i maggiorenni con un'email che non hanno ancora un account né un
        invito valido. Spunta chi invitare e tocca <strong>Manda gli inviti</strong>: le email
        partono un po' alla volta. I soci minorenni si invitano con il link personale, dalla loro
        scheda.
      </p>
      <div v-if="tipo === 'genitori'" class="form-field mb-3">
        <input id="inviti-solo-attivi" v-model="soloAttivi" type="checkbox" class="check" />
        <label for="inviti-solo-attivi">Solo genitori di ragazzi/e attivi (oggi in un'unità)</label>
      </div>
      <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
      <div v-if="esito" class="alert theme-success small" role="status">
        <div>
          Inviti mandati: {{ esito.invitati }}.
          <ul v-if="esito.saltati.length" class="mb-0">
            <li v-for="s in esito.saltati" :key="s.id">
              {{ s.nome }} {{ s.cognome }}: {{ s.motivo }}
            </li>
          </ul>
        </div>
      </div>
      <p v-if="candidati && !candidati.length" class="small fg-2">Nessuno da invitare qui.</p>
      <div v-else-if="candidati" class="list-group mb-3">
        <label
          v-for="c in candidati"
          :key="c.id"
          class="list-group-item list-group-item-action d-flex flex-wrap align-items-center gap-3"
        >
          <input
            type="checkbox"
            class="check"
            :checked="scelti.has(c.id)"
            @change="alterna(c.id)"
          />
          <span class="me-auto">{{ conFigli(`${c.cognome} ${c.nome}`, c.figli) }}</span>
          <span class="small fg-2 text-break">{{ c.email }}</span>
        </label>
      </div>
      <details v-if="esclusi.length" class="mb-3">
        <summary class="small">Non si possono invitare ora: {{ esclusi.length }}</summary>
        <ul class="small mt-3 mb-0">
          <li v-for="e in esclusi" :key="e.id">
            {{ conFigli(`${e.cognome} ${e.nome}`, e.figli) }}: {{ e.motivo }}
          </li>
        </ul>
      </details>
      <div class="d-flex flex-wrap align-items-center gap-3">
        <button
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="!scelti.size || inCorso"
          @click="invia"
        >
          Manda gli inviti ({{ scelti.size }})
        </button>
        <button v-if="tutti" type="button" class="btn btn-sm btn-link" @click="tuttiONessuno">
          {{ scelti.size === tutti ? 'Nessuno' : 'Tutti' }}
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="attivo = false">Chiudi</button>
      </div>
    </div>
  </div>
</template>
