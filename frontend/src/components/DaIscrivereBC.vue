<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import {
  api,
  type CandidatoBC,
  type DettaglioBC,
  type EsclusoBC,
  type VoceDaIscrivere,
} from '@/api/qdc'
import EventoArchiviato from '@/components/EventoArchiviato.vue'
import EsitoBC from '@/components/EsitoBC.vue'
import SceltaDaElenco from '@/components/SceltaDaElenco.vue'
import { opzioniDa, type Opzione } from '@/components/sceltaDaElenco'
import { useErrore } from '@/composables/useErrore'

// Who is to be registered on BuonaCaccia for one event (DEC-565): any capo prepares the names,
// with the capo unità whose codice socio is needed, then records how it went. Online only.
const props = defineProps<{ dettaglio: DettaglioBC }>()
const emit = defineEmits<{ aggiornato: [dettaglio: DettaglioBC] }>()
const { errore, inCorso, esegui } = useErrore()
const giorno = (iso: string) => new Date(`${iso}T12:00`).toLocaleDateString('it-IT')
const attivo = computed(
  () => !props.dettaglio.annullato && new Date(props.dettaglio.fine) >= new Date(),
)

async function cambia(azione: () => Promise<DettaglioBC>): Promise<boolean> {
  const dettaglio = await esegui(azione)
  if (dettaglio) emit('aggiornato', dettaglio)
  return !!dettaglio
}

// --- Adding -------------------------------------------------------------------------------

const candidati = ref<CandidatoBC[] | null>(null)
const scelti = ref<number[]>([])
const capi = reactive<Record<number, number | null>>({})
/** Who cannot be added, found by name with the reason (DEC-566). */
const esclusi = ref<EsclusoBC[]>([])
const escluso = ref<EsclusoBC | null>(null)
const opzioni = computed<Opzione[]>(() => opzioniDa([...(candidati.value ?? []), ...esclusi.value]))
/** Who, among the chosen ones, needs a capo unità. */
const conCapoUnita = computed(() =>
  scelti.value
    .map((id) => candidati.value?.find((c) => c.id === id))
    .filter((c): c is CandidatoBC => !!c && !c.e_capo),
)
const senzaCapi = computed(() => conCapoUnita.value.some((c) => !c.capi_unita.length))
watch(scelti, () => (escluso.value = null))
watch(conCapoUnita, (persone) => {
  // Only one to choose from: already chosen.
  for (const p of persone) capi[p.id] ??= p.capi_unita.length === 1 ? p.capi_unita[0]!.id : null
})

async function apri() {
  scelti.value = []
  for (const id of Object.keys(capi)) delete capi[Number(id)]
  escluso.value = null
  // Without the reasons one can still add people.
  const [possibili, altri] = await Promise.all([
    esegui(() => api.candidatiBC(props.dettaglio.id)),
    api.esclusiBC(props.dettaglio.id).catch(() => []),
  ])
  esclusi.value = altri
  candidati.value = possibili ?? null
}

async function aggiungi() {
  if (!scelti.value.length) {
    errore.value = 'Scegli almeno una persona.'
    return
  }
  const persone = scelti.value.map((id) => ({ persona_id: id, capo_unita_id: capi[id] ?? null }))
  if (await cambia(() => api.aggiungiDaIscrivere(props.dettaglio.id, persone)))
    candidati.value = null
}

// --- One entry ----------------------------------------------------------------------------

const conEsito = ref<number | null>(null)

const cambiaCapo = (voce: VoceDaIscrivere, evento: Event) =>
  cambia(() => api.cambiaCapoUnitaBC(voce.id, Number((evento.target as HTMLSelectElement).value)))

const togli = (voce: VoceDaIscrivere) =>
  cambia(async () => {
    await api.togliDaIscrivere(voce.id)
    return api.eventoBC(props.dettaglio.id)
  })

function fatto(dettaglio: DettaglioBC) {
  conEsito.value = null
  emit('aggiornato', dettaglio)
}

const COLORI = {
  AMMESSO: 'success',
  IN_ATTESA: 'warning',
  NON_AMMESSO: 'danger',
  PROBLEMI: 'danger',
} as const
const aperta = (v: VoceDaIscrivere) => !v.esito || v.esito === 'PROBLEMI'

// --- Nobody goes: out of the calendar (DEC-567) --------------------------------------------

const archivia = (si: boolean) => cambia(() => api.archiviaEventoBC(props.dettaglio.id, si))

// --- Who gets the reminders ----------------------------------------------------------------

const capiGruppo = ref<Opzione[] | null>(null)
const destinatari = ref<number[]>([])

async function apriDestinatari() {
  destinatari.value = props.dettaglio.destinatari_promemoria.map((p) => p.id)
  const elenco = await esegui(() => api.capi())
  capiGruppo.value = elenco ? opzioniDa(elenco) : null
}

async function salvaDestinatari() {
  if (await cambia(() => api.destinatariPromemoriaBC(props.dettaglio.id, destinatari.value)))
    capiGruppo.value = null
}
</script>

<template>
  <section class="mb-5">
    <div class="d-flex flex-wrap align-items-center gap-3 mb-3">
      <h2 class="h5 mb-0">Da iscrivere</h2>
      <button
        v-if="attivo && !candidati"
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        :disabled="inCorso"
        @click="apri"
      >
        Aggiungi da iscrivere
      </button>
    </div>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <EventoArchiviato v-if="dettaglio.archiviato" :in-corso="inCorso" @rimetti="archivia(false)">
      L'evento è archiviato, perché non ci va nessuno: non è più nel calendario e non arrivano
      promemoria.
    </EventoArchiviato>
    <p class="small fg-2">
      Prepara qui chi va iscritto quando su BuonaCaccia si aprono le iscrizioni, poi segna com'è
      andata. Lo può fare ogni capo, per chiunque; ragazzi e famiglie non vedono questo elenco.
    </p>

    <form v-if="candidati" class="card card-body mb-3" @submit.prevent="aggiungi">
      <label class="form-label small" for="da-iscrivere-chi">Chi (uno o più)</label>
      <SceltaDaElenco
        id="da-iscrivere-chi"
        v-model="scelti"
        :opzioni="opzioni"
        multipla
        @escluso="(id) => (escluso = esclusi.find((e) => e.id === id) ?? null)"
      />
      <div v-if="escluso" class="alert theme-warning small mt-3 mb-0" role="status">
        <div>
          {{ escluso.cognome }} {{ escluso.nome }} non si può aggiungere: {{ escluso.motivo }}
          <RouterLink :to="{ name: 'persona', params: { id: escluso.id } }">
            Apri la sua scheda
          </RouterLink>
        </div>
      </div>
      <p v-if="!candidati.length" class="small fg-2 mb-0">
        Nessun altro può essere iscritto a questo evento.
      </p>
      <div v-for="p in conCapoUnita" :key="p.id" class="mt-3">
        <template v-if="p.capi_unita.length">
          <label class="form-label small" :for="`capo-di-${p.id}`">
            Capo unità per {{ p.cognome }} {{ p.nome }}
          </label>
          <select
            :id="`capo-di-${p.id}`"
            v-model="capi[p.id]"
            class="form-control form-control-sm"
            required
          >
            <option :value="null" disabled>Scegli…</option>
            <option v-for="c in p.capi_unita" :key="c.id" :value="c.id">{{ c.nome }}</option>
          </select>
        </template>
        <div v-else class="alert theme-warning small mb-0" role="status">
          {{ p.cognome }} {{ p.nome }}: la sua unità non ha capi unità in carica, e su BuonaCaccia
          serve il codice socio di uno di loro.
        </div>
      </div>
      <div class="d-flex gap-3 mt-3">
        <button
          type="submit"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="inCorso || senzaCapi"
        >
          Aggiungi
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="candidati = null">Annulla</button>
      </div>
    </form>

    <ul v-if="dettaglio.da_iscrivere.length" class="list-group mb-3">
      <li v-for="v in dettaglio.da_iscrivere" :key="v.id" class="list-group-item">
        <div class="d-flex flex-wrap justify-content-between align-items-start gap-3">
          <div>
            <strong>{{ v.persona }}</strong>
            <span class="small fg-2"> · {{ v.unita }}</span>
            <span v-if="v.esito" class="badge ms-1" :class="`theme-${COLORI[v.esito]}`">
              {{ v.esito_nome }}
            </span>
            <span v-if="v.esito_il" class="small fg-2"> il {{ giorno(v.esito_il) }}</span>
            <p v-if="v.nota" class="small mb-1 qdc-nota">{{ v.nota }}</p>
            <div v-if="aperta(v)" class="small">
              Codice socio: {{ v.codice_socio || 'manca' }}
              <template v-if="v.capo_unita">
                · capo unità {{ v.capo_unita }}, {{ v.capo_unita_codice || 'senza codice' }}
              </template>
            </div>
          </div>
          <div v-if="!dettaglio.annullato" class="d-flex flex-wrap gap-3">
            <button
              v-if="conEsito !== v.id"
              type="button"
              class="btn btn-sm btn-outline theme-primary"
              @click="conEsito = v.id"
            >
              {{ v.esito ? "Cambia l'esito" : "Inserisci l'esito" }}
            </button>
            <button
              v-if="aperta(v)"
              type="button"
              class="btn btn-sm btn-link"
              :disabled="inCorso"
              :aria-label="`Togli ${v.persona}`"
              @click="togli(v)"
            >
              Togli
            </button>
          </div>
        </div>
        <ul v-if="v.avvisi.length" class="small fg-danger mb-0 mt-1">
          <li v-for="a in v.avvisi" :key="a">{{ a }}</li>
        </ul>
        <!-- Another capo unità: when there is a choice, or the one written is no longer good. -->
        <div
          v-if="aperta(v) && v.capi_unita.some((c) => c.id !== v.capo_unita_id)"
          class="d-flex flex-wrap align-items-center gap-3 mt-1"
        >
          <label class="small" :for="`cambia-capo-${v.id}`">Capo unità</label>
          <select
            :id="`cambia-capo-${v.id}`"
            class="form-control form-control-sm w-auto"
            :value="v.capi_unita.some((c) => c.id === v.capo_unita_id) ? v.capo_unita_id : ''"
            :disabled="inCorso"
            @change="cambiaCapo(v, $event)"
          >
            <option value="" disabled>Scegli…</option>
            <option v-for="c in v.capi_unita" :key="c.id" :value="c.id">{{ c.nome }}</option>
          </select>
        </div>
        <EsitoBC v-if="conEsito === v.id" :voce="v" @fatto="fatto" @annulla="conEsito = null" />
      </li>
    </ul>
    <p v-else class="small fg-2">Nessuno da iscrivere.</p>
    <div v-if="dettaglio.puo_archiviare" class="mb-3">
      <button
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        :disabled="inCorso"
        @click="archivia(true)"
      >
        Archivia l'evento
      </button>
      <p class="form-text mb-0">
        Non ci va nessuno: togli l'evento dal calendario. Puoi rimetterlo quando vuoi.
      </p>
    </div>

    <!-- Reminders of BuonaCaccia's window -->
    <template v-if="attivo && !dettaglio.archiviato">
      <h3 class="h6">Promemoria delle iscrizioni</h3>
      <p class="small mb-1">
        Se c'è qualcuno da iscrivere, il promemoria di apertura e chiusura elenca solo loro. Lo
        ricevono sempre il capo unità indicato e il capo da iscrivere.
      </p>
      <p v-if="dettaglio.destinatari_promemoria.length" class="small mb-1">
        Lo ricevono anche:
        <strong>{{
          dettaglio.destinatari_promemoria.map((p) => `${p.cognome} ${p.nome}`).join(', ')
        }}</strong>
      </p>
      <button
        v-if="!capiGruppo"
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        :disabled="inCorso"
        @click="apriDestinatari"
      >
        Scegli a chi mandarlo
      </button>
      <form v-else class="card card-body" @submit.prevent="salvaDestinatari">
        <label class="form-label small" for="promemoria-capi">
          Altri capi che ricevono il promemoria
        </label>
        <SceltaDaElenco id="promemoria-capi" v-model="destinatari" :opzioni="capiGruppo" multipla />
        <div class="d-flex gap-3 mt-3">
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Salva
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="capiGruppo = null">
            Annulla
          </button>
        </div>
      </form>
    </template>
  </section>
</template>

<style scoped>
.qdc-nota {
  white-space: pre-line;
}
</style>
