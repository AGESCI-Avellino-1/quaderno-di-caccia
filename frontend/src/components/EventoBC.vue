<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import {
  api,
  euro,
  type DettaglioBC,
  type EventoBCIn,
  type IscrizioneBC,
  type IscrizioniBCIn,
  type SchedaBC,
} from '@/api/qdc'
import CampoImporto from '@/components/CampoImporto.vue'
import DaIscrivereBC from '@/components/DaIscrivereBC.vue'
import IscrizioneBCVue from '@/components/IscrizioneBC.vue'
import ModuloEventoBC from '@/components/ModuloEventoBC.vue'
import SceltaDaElenco from '@/components/SceltaDaElenco.vue'
import { opzioniDa, type Opzione } from '@/components/sceltaDaElenco'
import { useErrore } from '@/composables/useErrore'
import { useSessioneStore } from '@/stores/sessione'

// An event on BuonaCaccia (DEC-158…DEC-164): the registrations of minors, recorded by the
// staff of their unit, with what the family has to do; the adults who take part (for a
// capi training camp also the fee they paid). Online only.
const props = defineProps<{ evento: number }>()
const emit = defineEmits<{ cambiato: [] }>()
const sessione = useSessioneStore()
const { errore, inCorso, esegui } = useErrore()
const dettaglio = ref<DettaglioBC | null>(null)
const schede = ref<SchedaBC[]>([])
const oggi = () => new Date().toLocaleDateString('sv')

async function carica() {
  dettaglio.value = (await esegui(() => api.eventoBC(props.evento))) ?? null
}
watch(() => props.evento, carica, { immediate: true })

function cambiata(nuova: IscrizioneBC) {
  if (!dettaglio.value) return
  dettaglio.value.iscrizioni = dettaglio.value.iscrizioni.map((i) =>
    i.id === nuova.id ? nuova : i,
  )
  // Over: it may be the last one, and the event goes to the archive (DEC-567).
  if (!['AMMESSO', 'IN_ATTESA'].includes(nuova.stato)) void carica()
}

// --- Changing the event (DEC-391): the page around it shows the new dates ---------------

const inModifica = ref(false)
async function salvaEvento(dati: EventoBCIn) {
  if (!(await esegui(() => api.modificaEventoBC(props.evento, dati)))) return
  inModifica.value = false
  await carica()
  emit('cambiato')
}

// --- The event form -----------------------------------------------------------------

const sceltaScheda = ref<number | null>(null)
async function apriSchede() {
  schede.value = (await esegui(() => api.schedeBC())) ?? []
  sceltaScheda.value = dettaglio.value?.scheda?.id ?? null
}
async function salvaScheda() {
  const dati = await esegui(() => api.schedaEventoBC(props.evento, sceltaScheda.value))
  if (dati) {
    dettaglio.value = dati
    schede.value = []
  }
}

// --- New registration ---------------------------------------------------------------

// One or more at once, with the same data (DEC-396); the management link of each is added
// afterwards in their card, as it differs for each.
const iscrivibili = ref<Opzione[]>([])
const nuova = ref<IscrizioniBCIn | null>(null)

async function apriIscrizione() {
  nuova.value = {
    persone: [],
    iscritto_il: oggi(),
    stato: 'AMMESSO',
    modo_liberatoria: 'APP',
    scadenza_liberatoria: null,
    importo: null,
    scadenza_quota: null,
  }
  iscrivibili.value = opzioniDa((await esegui(() => api.iscrivibiliBC(props.evento))) ?? [])
}

async function iscrivi() {
  if (!nuova.value?.persone.length) {
    errore.value = 'Scegli almeno una persona.'
    return
  }
  const dati = { ...nuova.value, importo: nuova.value.importo || null }
  if (!dati.importo) dati.scadenza_quota = null
  if (await esegui(() => api.iscriviInsiemeBC(props.evento, dati))) {
    nuova.value = null
    await carica()
  }
}

// --- Adults (DEC-164) ----------------------------------------------------------------

const quote = reactive<Record<number, string>>({})
// The group pays the training fee: an outflow in the cash book (DEC-474).
const dalGruppo = reactive<Record<number, boolean>>({})
watch(dettaglio, (d) => {
  for (const a of d?.adulti ?? []) {
    quote[a.persona_id] = a.quota_versata ?? ''
    dalGruppo[a.persona_id] = !!a.pagata_dal_gruppo
  }
})

async function partecipo(persona: number, partecipa: boolean) {
  const adulto = dettaglio.value?.adulti.find((a) => a.persona_id === persona)
  const dati = await esegui(() =>
    api.partecipanteBC(props.evento, {
      persona_id: persona,
      partecipa,
      quota_versata: quote[persona] || null,
      ...(adulto?.puo_far_pagare_al_gruppo ? { pagata_dal_gruppo: !!dalGruppo[persona] } : {}),
    }),
  )
  if (dati) dettaglio.value = dati
}

const io = () => sessione.profilo?.persona?.id

// BuonaCaccia's window, always at 09:00 there (DEC-521): outside it only a warning.
const giornoIt = (iso: string) => new Date(`${iso}T12:00`).toLocaleDateString('it-IT')
const finestra = computed(() => {
  const d = dettaglio.value
  if (!d || (!d.apertura_iscrizioni && !d.chiusura_iscrizioni)) return ''
  const parti: string[] = []
  if (d.apertura_iscrizioni) parti.push(`si aprono il ${giornoIt(d.apertura_iscrizioni)}`)
  if (d.chiusura_iscrizioni) parti.push(`si chiudono il ${giornoIt(d.chiusura_iscrizioni)}`)
  return `Su BuonaCaccia le iscrizioni ${parti.join(' e ')}, alle 09:00.`
})
const fuoriDalleDate = computed(() => {
  const d = dettaglio.value
  const giorno = nuova.value?.iscritto_il
  if (!d || !giorno) return null
  if (d.apertura_iscrizioni && giorno < d.apertura_iscrizioni)
    return `Su BuonaCaccia le iscrizioni si aprono il ${giornoIt(d.apertura_iscrizioni)}: controlla la data.`
  if (d.chiusura_iscrizioni && giorno > d.chiusura_iscrizioni)
    return `Su BuonaCaccia le iscrizioni si sono chiuse il ${giornoIt(d.chiusura_iscrizioni)}: controlla la data.`
  return null
})

// The event's constraints in words (DEC-398); the maximums only warn.
const vincoliTesto = computed(() => {
  const d = dettaglio.value
  if (!d) return ''
  const parti: string[] = []
  if (d.branche_nomi.length) parti.push(d.branche_nomi.join(', '))
  // Only some members (DEC-520): their names only to the capi who may choose them.
  if (d.solo_soci_scelti)
    parti.push(
      d.soci.length
        ? `solo ${d.soci.map((s) => `${s.cognome} ${s.nome}`).join(', ')}`
        : 'solo alcuni soci scelti',
    )
  if (d.eta_minima != null && d.eta_massima != null)
    parti.push(`da ${d.eta_minima} a ${d.eta_massima} anni alla partenza`)
  else if (d.eta_minima != null) parti.push(`almeno ${d.eta_minima} anni alla partenza`)
  else if (d.eta_massima != null) parti.push(`al massimo ${d.eta_massima} anni alla partenza`)
  if (d.livello_minimo != null) parti.push(`livello Fo.Ca. almeno ${d.livello_minimo}`)
  if (d.massimo_per_unita != null) parti.push(`al massimo ${d.massimo_per_unita} per unità`)
  if (d.massimo_per_gruppo != null) parti.push(`al massimo ${d.massimo_per_gruppo} per il gruppo`)
  return parti.join('; ')
})
</script>

<template>
  <section v-if="dettaglio" class="mb-5">
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <p class="small mb-1">
      <strong>{{ dettaglio.tipologia }}</strong>
      <template v-if="dettaglio.formazione_capi">
        · formazione capi, per la Zona: {{ dettaglio.tipo_campo_nome }}</template
      >
    </p>
    <p v-if="vincoliTesto" class="small">Chi può iscriversi: {{ vincoliTesto }}.</p>
    <p v-if="finestra" class="small">{{ finestra }}</p>
    <div v-if="dettaglio.avvisi.length" class="alert theme-warning small" role="status">
      <ul class="mb-0">
        <li v-for="a in dettaglio.avvisi" :key="a">{{ a }}</li>
      </ul>
    </div>
    <p v-if="dettaglio.link" class="small">
      <a :href="dettaglio.link" target="_blank" rel="noopener noreferrer">
        Pagina dell'evento su BuonaCaccia
      </a>
    </p>
    <template v-if="dettaglio.puo_modificare && !dettaglio.annullato">
      <button
        v-if="!inModifica"
        type="button"
        class="btn btn-sm btn-outline theme-primary mb-5"
        @click="inModifica = true"
      >
        Modifica l'evento
      </button>
      <ModuloEventoBC
        v-else
        class="mb-5"
        :evento="dettaglio"
        :in-corso="inCorso"
        etichetta="Salva"
        @salva="salvaEvento"
        @annulla="inModifica = false"
      />
    </template>

    <!-- Event form -->
    <section v-if="dettaglio.iscrizioni.length || dettaglio.puo_gestire" class="mb-5">
      <h2 class="h5">Scheda dell'evento</h2>
      <p class="small mb-1">
        <template v-if="dettaglio.scheda">
          {{ dettaglio.scheda.nome }} (versione {{ dettaglio.scheda.numero }}):
          {{ dettaglio.scheda.domande.length }} domande{{
            dettaglio.scheda.chiede_foto ? ', con foto' : ''
          }}.
        </template>
        <template v-else>Nessuna scheda: le domande le prepara lo staff.</template>
      </p>
      <template v-if="dettaglio.puo_gestire">
        <button
          v-if="!schede.length"
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          @click="apriSchede"
        >
          {{ dettaglio.scheda ? 'Cambia la scheda' : 'Scegli la scheda' }}
        </button>
        <form v-else class="d-flex flex-wrap align-items-end gap-3" @submit.prevent="salvaScheda">
          <div>
            <label class="form-label small" for="scheda-evento">Scheda</label>
            <select id="scheda-evento" v-model="sceltaScheda" class="form-control form-control-sm">
              <option :value="null">Nessuna</option>
              <option v-for="s in schede" :key="s.id" :value="s.ultima.id">
                {{ s.nome }} (versione {{ s.ultima.numero }})
              </option>
              <option
                v-if="
                  dettaglio.scheda && !schede.some((s) => s.ultima.id === dettaglio!.scheda!.id)
                "
                :value="dettaglio.scheda.id"
              >
                {{ dettaglio.scheda.nome }} (versione {{ dettaglio.scheda.numero }})
              </option>
            </select>
          </div>
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Salva
          </button>
          <RouterLink to="/buonacaccia/schede" class="small">Prepara o cambia le schede</RouterLink>
        </form>
      </template>
    </section>

    <DaIscrivereBC
      v-if="dettaglio.puo_gestire_da_iscrivere"
      :dettaglio="dettaglio"
      @aggiornato="dettaglio = $event"
    />

    <!-- Registrations of minors -->
    <section class="mb-5">
      <div class="d-flex flex-wrap align-items-center gap-3 mb-3">
        <h2 class="h5 mb-0">Iscrizioni su BuonaCaccia</h2>
        <button
          v-if="dettaglio.puo_iscrivere && !nuova && !dettaglio.annullato"
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          @click="apriIscrizione"
        >
          Registra un'iscrizione
        </button>
      </div>
      <form v-if="nuova" class="card card-body mb-3" @submit.prevent="iscrivi">
        <p class="small fg-2">
          Registra qui uno o più soci minorenni che lo staff ha già iscritto su BuonaCaccia, con gli
          stessi dati: il link di gestione di ciascuno lo aggiungi poi nella sua scheda. I
          maggiorenni si iscrivono da soli: segna solo la loro partecipazione qui sotto.
        </p>
        <div v-if="fuoriDalleDate" class="alert theme-warning small" role="status">
          {{ fuoriDalleDate }}
        </div>
        <div class="row g-3">
          <div class="col-12">
            <label class="form-label small" for="bc-persone">
              Chi (uno o più, delle unità che gestisci)
            </label>
            <SceltaDaElenco
              id="bc-persone"
              v-model="nuova.persone"
              :opzioni="iscrivibili"
              multipla
            />
          </div>
          <div class="col-12 md:col-6">
            <label class="form-label small" for="bc-data">Iscritto su BuonaCaccia il</label>
            <input
              id="bc-data"
              v-model="nuova.iscritto_il"
              type="date"
              :max="oggi()"
              class="form-control form-control-sm"
              required
            />
          </div>
          <div class="col-12 md:col-6">
            <label class="form-label small" for="bc-stato">Stato</label>
            <select id="bc-stato" v-model="nuova.stato" class="form-control form-control-sm">
              <option value="AMMESSO">Ammesso</option>
              <option value="IN_ATTESA">In lista d'attesa</option>
            </select>
          </div>
          <div class="col-12 md:col-6">
            <label class="form-label small" for="bc-modo">La liberatoria</label>
            <select
              id="bc-modo"
              v-model="nuova.modo_liberatoria"
              class="form-control form-control-sm"
            >
              <option value="APP">passa dall'app</option>
              <option value="ALTRI_CANALI">arriva per altri canali</option>
            </select>
          </div>
          <div class="col-12 md:col-6">
            <label class="form-label small" for="bc-scad-lib">
              Scadenza della liberatoria (vuota: 2 giorni prima della scadenza dell'iscrizione)
            </label>
            <input
              id="bc-scad-lib"
              v-model="nuova.scadenza_liberatoria"
              type="date"
              class="form-control form-control-sm"
            />
          </div>
          <div class="col-12 md:col-6">
            <label class="form-label small" for="bc-importo">
              Quota per la famiglia (anche in lista d'attesa)
            </label>
            <CampoImporto id="bc-importo" v-model="nuova.importo" min="0" />
          </div>
          <div class="col-12 md:col-6">
            <label class="form-label small" for="bc-scad-q">Da pagare entro</label>
            <input
              id="bc-scad-q"
              v-model="nuova.scadenza_quota"
              type="date"
              class="form-control form-control-sm"
              :required="!!nuova.importo"
            />
          </div>
        </div>
        <div class="d-flex gap-3 mt-3">
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Registra
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="nuova = null">Annulla</button>
        </div>
      </form>
      <ul v-if="dettaglio.iscrizioni.length" class="list-group">
        <IscrizioneBCVue
          v-for="i in dettaglio.iscrizioni"
          :key="i.id"
          :iscrizione="i"
          :scheda="dettaglio.scheda"
          @cambiata="cambiata"
        />
      </ul>
      <p v-else class="small fg-2">Nessuna iscrizione di soci minorenni.</p>
    </section>

    <!-- Adults (DEC-164) -->
    <section v-if="dettaglio.adulti.length || dettaglio.puo_partecipare" class="mb-5">
      <h2 class="h5">Maggiorenni che partecipano</h2>
      <p class="small fg-2">
        R/S maggiorenni e capi si iscrivono da soli su BuonaCaccia: qui si segna solo che
        partecipano<template v-if="dettaglio.formazione_capi">
          e la quota versata, per l'elenco della Zona</template
        >.
      </p>
      <p v-if="dettaglio.non_puoi_partecipare" class="small fg-2">
        Non puoi segnarti: {{ dettaglio.non_puoi_partecipare }}
      </p>
      <p
        v-else-if="dettaglio.puo_partecipare && dettaglio.fuori_dalle_iscrizioni"
        class="small fg-2"
      >
        {{ dettaglio.fuori_dalle_iscrizioni }}
      </p>
      <ul v-if="dettaglio.adulti.length" class="list-group mb-3">
        <li v-for="a in dettaglio.adulti" :key="a.persona_id" class="list-group-item">
          <div class="d-flex flex-wrap align-items-end justify-content-between gap-3">
            <span>
              {{ a.persona }}
              <span v-if="!a.partecipa" class="badge theme-warning ms-1">Non partecipa</span>
              <span v-for="avviso in a.avvisi" :key="avviso" class="d-block small fg-2">
                {{ avviso }}
              </span>
              <span v-if="a.quota_versata && !a.puo_modificare" class="small">
                · quota {{ euro(a.quota_versata) }}
              </span>
              <span v-if="a.pagata_dal_gruppo" class="small"> · pagata dal gruppo</span>
            </span>
            <form
              v-if="a.puo_modificare"
              class="d-flex flex-wrap align-items-end gap-3"
              @submit.prevent="partecipo(a.persona_id, true)"
            >
              <div v-if="dettaglio.formazione_capi">
                <label class="form-label small" :for="`versata-${a.persona_id}`"
                  >Quota versata</label
                >
                <CampoImporto
                  :id="`versata-${a.persona_id}`"
                  v-model="quote[a.persona_id]"
                  min="0"
                />
              </div>
              <div
                v-if="dettaglio.formazione_capi && a.puo_far_pagare_al_gruppo"
                class="form-field"
              >
                <input
                  :id="`gruppo-${a.persona_id}`"
                  v-model="dalGruppo[a.persona_id]"
                  type="checkbox"
                  class="check"
                />
                <label class="small" :for="`gruppo-${a.persona_id}`">La paga il gruppo</label>
              </div>
              <button
                v-if="dettaglio.formazione_capi"
                type="submit"
                class="btn btn-sm btn-outline theme-primary"
                :disabled="inCorso"
              >
                Salva
              </button>
              <button
                type="button"
                class="btn btn-sm btn-link"
                :disabled="inCorso"
                @click="partecipo(a.persona_id, false)"
              >
                Togli
              </button>
            </form>
          </div>
        </li>
      </ul>
      <button
        v-if="
          dettaglio.puo_partecipare &&
          !dettaglio.non_puoi_partecipare &&
          io() &&
          !dettaglio.adulti.some((a) => a.persona_id === io())
        "
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        :disabled="inCorso || dettaglio.annullato"
        @click="partecipo(io()!, true)"
      >
        Partecipo anch'io
      </button>
    </section>
  </section>
</template>
