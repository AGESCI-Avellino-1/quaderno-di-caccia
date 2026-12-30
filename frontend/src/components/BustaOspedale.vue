<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import type { DettaglioEvento } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { useRete } from '@/composables/useRete'
import {
  busteSulDispositivo,
  eliminaBusta,
  scaricaBusta,
  type BustaSulDispositivo,
} from '@/offline/buste'
import { protetta } from '@/sicurezza/cassaforte'
import { inImpersonazione } from '@/sicurezza/impersonazione'

// The envelope for the hospital (DEC-595): who manages a camp or an outing takes the complete
// forms and the scans on their protected device, for the days of the event only.
const props = defineProps<{ evento: number; busta: NonNullable<DettaglioEvento['busta']> }>()
const { errore, inCorso, esegui } = useErrore()
const { online } = useRete()
const salvata = ref<BustaSulDispositivo | null>(null)
const avanzamento = ref('')
const mancanti = ref<number | null>(null)
const puoSalvare = protetta()
const giorno = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
const finita = computed(() => new Date().toLocaleDateString('sv-SE') > props.busta.al)

async function cerca() {
  const tutte = await busteSulDispositivo().catch(() => [])
  salvata.value = tutte.find((b) => b.evento === props.evento) ?? null
}
watch(() => props.evento, cerca, { immediate: true })

async function scarica() {
  mancanti.value = null
  avanzamento.value = 'Scarico le schede…'
  const fatta = await esegui(() =>
    scaricaBusta(props.evento, (fatte, tutte) => {
      avanzamento.value = tutte ? `Documenti: ${fatte} di ${tutte}` : ''
    }),
  )
  avanzamento.value = ''
  if (fatta) mancanti.value = fatta.scansioni.filter((s) => s.motivo).length
  await cerca()
}

async function elimina() {
  if (!window.confirm("Elimini la busta per l'ospedale da questo dispositivo?")) return
  await esegui(() => eliminaBusta(props.evento))
  mancanti.value = null
  await cerca()
}
</script>

<template>
  <section v-if="!inImpersonazione()" class="card card-body mb-5">
    <h3 class="h6">Busta per l'ospedale</h3>
    <p class="small mb-3">
      Le schede sanitarie complete dei partecipanti e le scansioni di tessera sanitaria e documento
      dei ragazzi, da leggere anche senza rete. Restano cifrate su questo dispositivo e si
      cancellano da sole il giorno dopo la fine.
    </p>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <p v-if="salvata" class="small mb-3">
      Scaricata il {{ new Date(salvata.scaricata_il).toLocaleString('it-IT') }}.
      <RouterLink :to="{ name: 'busta-ospedale', params: { id: evento } }"
        >Apri la busta</RouterLink
      >
    </p>
    <div v-if="mancanti" class="alert theme-warning small">
      <div>
        {{ mancanti === 1 ? 'Manca un documento' : `Mancano ${mancanti} documenti` }}: apri la busta
        per vedere quali, così puoi chiederli alla famiglia.
      </div>
    </div>
    <p v-if="!puoSalvare" class="small mb-0">
      Per scaricarla serve la protezione del dispositivo:
      <RouterLink :to="{ name: 'protezione', query: { prossima: `/eventi/${evento}` } }"
        >attivala con un PIN</RouterLink
      >.
    </p>
    <p v-else-if="finita" class="small fg-2 mb-0">L'evento è finito: non si scarica più.</p>
    <p v-else-if="!busta.aperta" class="small fg-2 mb-0">
      Si scarica dal {{ giorno(busta.dal) }} al {{ giorno(busta.al) }}.
    </p>
    <div v-else class="d-flex flex-wrap align-items-center gap-3">
      <button
        type="button"
        class="btn btn-sm btn-solid theme-primary"
        :disabled="inCorso || !online"
        @click="scarica"
      >
        {{ salvata ? 'Aggiorna la busta' : 'Scarica la busta' }}
      </button>
      <span v-if="avanzamento" class="small fg-2" role="status">{{ avanzamento }}</span>
      <span v-else-if="!online" class="small fg-2">Per scaricarla serve la rete.</span>
    </div>
    <button
      v-if="salvata"
      type="button"
      class="btn btn-sm btn-link fg-danger px-0 align-self-start"
      :disabled="inCorso"
      @click="elimina"
    >
      Elimina da questo dispositivo
    </button>
  </section>
</template>
