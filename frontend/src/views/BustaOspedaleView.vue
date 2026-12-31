<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import type { BustaOspedale, ScansioneBusta } from '@/api/qdc'
import LettorePdf from '@/components/LettorePdf.vue'
import SchedaSanitaria from '@/components/SchedaSanitaria.vue'
import Telefono from '@/components/Telefono.vue'
import { leggiBusta, leggiScansione } from '@/offline/buste'

// The envelope for the hospital (DEC-595), only from the copy on this device: in an emergency
// one looks for a name, and the page must open with no network.
const props = defineProps<{ id: number }>()
const busta = ref<BustaOspedale | null>(null)
const pronta = ref(false)
const errore = ref('')
const filtro = ref('')
// The scans opened, as data URLs: decrypted one at a time, only when asked.
const aperte = reactive<Record<number, string>>({})

watch(
  () => props.id,
  async (id) => {
    pronta.value = false
    errore.value = ''
    try {
      busta.value = await leggiBusta(id)
    } catch {
      busta.value = null
      errore.value = 'La busta su questo dispositivo non si legge: scaricala di nuovo.'
    }
    pronta.value = true
  },
  { immediate: true },
)

const persone = computed(() => {
  const testo = filtro.value.trim().toLowerCase()
  return (busta.value?.persone ?? []).filter(
    (p) => !testo || `${p.cognome} ${p.nome} ${p.cognome}`.toLowerCase().includes(testo),
  )
})
const scansioni = (persona: number) =>
  (busta.value?.scansioni ?? []).filter((s) => s.persona_id === persona)
const mancanti = computed(() =>
  (busta.value?.persone ?? [])
    .map((p) => ({ persona: p, documenti: scansioni(p.id).filter((s) => s.motivo) }))
    .filter((v) => v.documenti.length),
)
const giorno = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
// The last day it stays here: it goes at midnight.
const ultimoGiorno = computed(() =>
  busta.value ? giorno(new Date(+new Date(busta.value.scade_il) - 1000).toISOString()) : '',
)

async function apri(s: ScansioneBusta) {
  const id = s.id!
  if (aperte[id]) {
    delete aperte[id]
    return
  }
  errore.value = ''
  const contenuto = await leggiScansione(props.id, id).catch(() => null)
  if (contenuto) aperte[id] = contenuto
  else errore.value = 'Il documento non si legge: aggiorna la busta con la rete.'
}
</script>

<template>
  <section>
    <h1 class="h4 mb-1">Busta per l'ospedale</h1>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <template v-if="busta">
      <p class="fg-2">
        {{ busta.titolo }} · scaricata il
        {{ new Date(busta.scaricata_il).toLocaleString('it-IT') }} · resta su questo dispositivo
        fino al {{ ultimoGiorno }}
      </p>
      <div v-if="mancanti.length" class="alert theme-warning mb-3">
        <div>
          <strong>Documenti che mancano.</strong> Chiedi alla famiglia di caricarli di nuovo nella
          scheda sanitaria, poi aggiorna la busta.
          <ul class="mb-0">
            <li v-for="v in mancanti" :key="v.persona.id">
              {{ v.persona.cognome }} {{ v.persona.nome }}:
              <template v-for="(d, i) in v.documenti" :key="d.tipo"
                >{{ i ? '; ' : '' }}{{ d.tipo_nome }} ({{ d.motivo }})</template
              >
            </li>
          </ul>
        </div>
      </div>
      <div v-if="busta.capi_senza_scheda?.length" class="alert theme-warning mb-3">
        <div>
          <strong>Capi senza scheda.</strong> Quando hanno confermato, dalla pagina dell'evento,
          aggiorna la busta.
          <ul class="mb-0">
            <li v-for="(c, i) in busta.capi_senza_scheda" :key="i">
              {{ c.cognome }} {{ c.nome }}: {{ c.motivo }}
            </li>
          </ul>
        </div>
      </div>
      <input
        v-model="filtro"
        class="form-control mb-5"
        style="max-width: 20rem"
        type="search"
        placeholder="Cerca per nome"
        aria-label="Cerca per nome"
      />
      <details v-for="p in persone" :key="p.id" class="card card-body mb-3">
        <summary class="fw-bold">
          {{ p.cognome }} {{ p.nome }}
          <span v-if="p.capo" class="badge badge-outline theme-secondary">capo</span>
        </summary>
        <ul class="list-unstyled small mt-3 mb-1">
          <li v-if="p.data_nascita">
            Nato/a il {{ giorno(p.data_nascita) }}
            <template v-if="p.luogo_nascita"> a {{ p.luogo_nascita }}</template>
          </li>
          <li v-if="p.codice_fiscale">Codice fiscale: {{ p.codice_fiscale }}</li>
          <li v-if="p.cellulare">
            Cellulare: <Telefono :numero="p.cellulare" :di="`${p.nome} ${p.cognome}`" />
          </li>
          <li v-if="p.reperibilita_evento">
            Contatto per questo evento: <strong>{{ p.reperibilita_evento.nome }}</strong>
            <Telefono :numero="p.reperibilita_evento.telefono" :di="p.reperibilita_evento.nome" />
          </li>
        </ul>
        <SchedaSanitaria :dati="p.sanitarie" />
        <!-- With the form not filled in, the parents' phones would not show. -->
        <ul v-if="!p.sanitarie.compilate" class="list-unstyled small mb-0">
          <li v-for="g in p.sanitarie.genitori ?? []" :key="g.id">
            {{ g.nome }}:
            <Telefono
              v-if="g.cellulare || g.telefono_fisso"
              :numero="g.cellulare || g.telefono_fisso"
              :di="g.nome"
            />
            <template v-else>—</template>
          </li>
        </ul>
        <template v-if="scansioni(p.id).length">
          <h3 class="h6 mt-3">Documenti</h3>
          <div v-for="s in scansioni(p.id)" :key="s.tipo" class="mb-3">
            <p v-if="s.motivo" class="small fg-2 mb-0">{{ s.tipo_nome }}: {{ s.motivo }}</p>
            <template v-else-if="s.id !== null">
              <button type="button" class="btn btn-sm btn-outline theme-primary" @click="apri(s)">
                {{ aperte[s.id] ? 'Chiudi' : 'Mostra' }}: {{ s.tipo_nome }}
              </button>
              <template v-if="aperte[s.id]">
                <LettorePdf
                  v-if="s.tipo_contenuto === 'application/pdf'"
                  :url="aperte[s.id]!"
                  class="mt-3"
                />
                <img v-else :src="aperte[s.id]" :alt="s.tipo_nome" class="img-fluid mt-3" />
              </template>
            </template>
          </div>
        </template>
      </details>
      <p v-if="!persone.length" class="fg-2">Nessuno con questo nome.</p>
    </template>
    <p v-else-if="pronta && !errore" class="fg-2">
      Su questo dispositivo non c'è la busta di questo evento: scaricala dalla pagina dell'evento,
      finché c'è rete. Il giorno dopo la fine si cancella da sola.
    </p>
  </section>
</template>
