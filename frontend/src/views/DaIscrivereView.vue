<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api, daIscriverePdf, type DettaglioBC, type EventoDaIscrivere } from '@/api/qdc'
import EventoArchiviato from '@/components/EventoArchiviato.vue'
import EsitoBC from '@/components/EsitoBC.vue'
import { useErrore } from '@/composables/useErrore'

// Who is to be registered on BuonaCaccia, for every event (DEC-565): the page to keep open at
// 09:00, with the link and the codes to type; then how it went. Online only.
const { errore, inCorso, esegui } = useErrore()
const eventi = ref<EventoDaIscrivere[] | null>(null)
const conEsito = ref<number | null>(null)
const giorno = (iso: string) =>
  new Date(iso.length === 10 ? `${iso}T12:00` : iso).toLocaleDateString('it-IT')

async function carica() {
  eventi.value = (await esegui(() => api.daIscrivereBC())) ?? eventi.value
}
onMounted(carica)

// The event just archived by the last outcome: it is no longer in the list (DEC-567).
const archiviato = ref<DettaglioBC | null>(null)

async function fatto(dettaglio: DettaglioBC) {
  conEsito.value = null
  archiviato.value = dettaglio.archiviato ? dettaglio : null
  await carica()
}

async function rimetti(evento: number) {
  if (await esegui(() => api.archiviaEventoBC(evento, false))) archiviato.value = null
}

function quando(e: EventoDaIscrivere): string {
  const dal = giorno(e.inizio)
  const al = giorno(e.fine)
  return dal === al ? dal : `dal ${dal} al ${al}`
}
</script>

<template>
  <section>
    <h1 class="h4">Da iscrivere su BuonaCaccia</h1>
    <p class="small fg-2">
      Chi va iscritto, evento per evento. L'iscrizione si fa su BuonaCaccia; qui poi segni com'è
      andata. Le persone si aggiungono dalla pagina dell'evento.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <EventoArchiviato v-if="archiviato" :in-corso="inCorso" @rimetti="rimetti(archiviato.id)">
      Nessuno è stato ammesso a
      <RouterLink :to="`/eventi/${archiviato.id}`">{{ archiviato.titolo }}</RouterLink>: l'evento è
      archiviato e non è più nel calendario.
    </EventoArchiviato>
    <p v-if="eventi?.length">
      <a :href="daIscriverePdf()" class="btn btn-sm btn-solid theme-primary" download>
        Scarica PDF
      </a>
    </p>
    <p v-if="eventi && !eventi.length" class="small">
      Nessuno da iscrivere. <RouterLink to="/buonacaccia">Eventi su BuonaCaccia</RouterLink>
    </p>

    <section v-for="e in eventi ?? []" :key="e.id" class="mb-5">
      <h2 class="h5 mb-1">
        <RouterLink :to="`/eventi/${e.id}`">{{ e.titolo }}</RouterLink>
      </h2>
      <p class="small mb-1">
        {{ [quando(e), e.luogo, e.tipologia].filter(Boolean).join(' · ') }}
      </p>
      <p v-if="e.apertura_iscrizioni" class="small mb-1">
        Apertura delle iscrizioni: <strong>{{ giorno(e.apertura_iscrizioni) }}, ore 9:00</strong>
      </p>
      <p v-else class="small mb-1">Il giorno di apertura delle iscrizioni non è indicato.</p>
      <p v-if="e.chiusura_iscrizioni" class="small mb-1">
        Chiusura delle iscrizioni: {{ giorno(e.chiusura_iscrizioni) }}, ore 9:00
      </p>
      <div v-if="e.avvisi.length" class="alert theme-warning small" role="status">
        <ul class="mb-0">
          <li v-for="a in e.avvisi" :key="a">{{ a }}</li>
        </ul>
      </div>
      <div class="d-flex flex-wrap gap-3 my-3">
        <a
          v-if="e.link"
          :href="e.link"
          target="_blank"
          rel="noopener noreferrer"
          class="btn btn-sm btn-outline theme-primary"
        >
          Apri su BuonaCaccia
        </a>
        <a
          :href="daIscriverePdf(e.id)"
          class="btn btn-sm btn-outline theme-primary"
          download
          :aria-label="`Scarica PDF di ${e.titolo}`"
        >
          Scarica PDF
        </a>
      </div>
      <ul class="list-group">
        <li v-for="v in e.persone" :key="v.id" class="list-group-item">
          <div class="d-flex flex-wrap justify-content-between align-items-start gap-3">
            <div>
              <strong>{{ v.persona }}</strong>
              <span class="small fg-2"> · {{ v.unita }}</span>
              <span v-if="v.esito" class="badge theme-danger ms-1">{{ v.esito_nome }}</span>
              <p v-if="v.nota" class="small mb-1 qdc-nota">{{ v.nota }}</p>
              <div class="small">
                Codice socio: <strong>{{ v.codice_socio || 'manca' }}</strong>
              </div>
              <div v-if="v.capo_unita" class="small">
                Capo unità: {{ v.capo_unita }},
                <strong>{{ v.capo_unita_codice || 'senza codice' }}</strong>
              </div>
            </div>
            <button
              v-if="conEsito !== v.id"
              type="button"
              class="btn btn-sm btn-outline theme-primary"
              :aria-label="`${v.esito ? 'Cambia' : 'Inserisci'} l'esito di ${v.persona}`"
              @click="conEsito = v.id"
            >
              {{ v.esito ? "Cambia l'esito" : "Inserisci l'esito" }}
            </button>
          </div>
          <ul v-if="v.avvisi.length" class="small fg-danger mb-0 mt-1">
            <li v-for="a in v.avvisi" :key="a">{{ a }}</li>
          </ul>
          <EsitoBC v-if="conEsito === v.id" :voce="v" @fatto="fatto" @annulla="conEsito = null" />
        </li>
      </ul>
    </section>
  </section>
</template>

<style scoped>
.qdc-nota {
  white-space: pre-line;
}
</style>
