<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api, fileDocumento, type ARivolgersi } from '@/api/qdc'
import Telefono from '@/components/Telefono.vue'
import { useErrore } from '@/composables/useErrore'

// Whom to turn to about the protection of minors (DEC-457, AGESCI policy «Crescere protetti»
// 2026, chapters 3 and 6): the capi unità of one's units, the capigruppo and the group's AE,
// with email and mobile; the group's text for the next steps; the national address. Online
// only: the people change with the roles.
const { errore, esegui } = useErrore()
const dati = ref<ARivolgersi | null>(null)
onMounted(async () => {
  dati.value = (await esegui(() => api.aChiRivolgersi())) ?? null
})
const paragrafi = (testo: string) => testo.split(/\n\s*\n/).filter((p) => p.trim())
</script>

<template>
  <section>
    <h1 class="h4">A chi rivolgersi</h1>
    <p>
      L'AGESCI si impegna perché bambini, bambine, ragazzi e ragazze crescano in un ambiente sicuro
      e rispettoso: la policy <em>Crescere protetti</em> dice come i capi custodiscono la relazione
      educativa e cosa fare se qualcosa non va.
      <template v-if="dati?.documento">
        Puoi leggerla qui:
        <a :href="fileDocumento(dati.documento.id)" target="_blank" rel="noopener">{{
          dati.documento.titolo
        }}</a>.
      </template>
    </p>
    <p>
      Se un ragazzo o una ragazza, un genitore o un capo vive una difficoltà, o vuole parlare di
      qualcosa che lo preoccupa, può rivolgersi a queste persone: ascoltano con riservatezza.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <template v-if="dati">
      <ul v-if="dati.riferimenti.length" class="list-group mb-5" data-riferimenti>
        <li
          v-for="r in dati.riferimenti"
          :key="`${r.persona_id}-${r.ruolo}`"
          class="list-group-item"
        >
          <strong>{{ r.nome }} {{ r.cognome }}</strong>
          <span class="small fg-2">
            · {{ r.ruolo }}<template v-if="r.unita">, {{ r.unita }}</template></span
          >
          <div class="d-flex flex-wrap align-items-center gap-3 mt-1 small">
            <a v-if="r.email" :href="`mailto:${r.email}`">{{ r.email }}</a>
            <Telefono v-if="r.cellulare" :numero="r.cellulare" :di="`${r.nome} ${r.cognome}`" />
          </div>
        </li>
      </ul>
      <p v-else class="fg-2">Nessun capo unità, capogruppo o assistente ecclesiastico in carica.</p>
      <h2 class="h5">E se non basta</h2>
      <p v-for="(p, i) in paragrafi(dati.testo)" :key="i">{{ p }}</p>
      <p>
        Indirizzo nazionale:
        <a :href="`mailto:${dati.indirizzo_nazionale}`">{{ dati.indirizzo_nazionale }}</a>
      </p>
      <p class="small fg-2">
        I capi trovano la policy anche in
        <RouterLink :to="{ name: 'download' }">Download</RouterLink>, se il gruppo l'ha caricata.
      </p>
    </template>
  </section>
</template>
