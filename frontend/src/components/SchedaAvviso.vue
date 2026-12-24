<script setup lang="ts">
import { allegatoAvviso, type Avviso } from '@/api/qdc'
import VideoDrive from '@/components/VideoDrive.vue'

// A notice as its readers see it: on the board and in the preview (DEC-545).
defineProps<{ avviso: Avviso }>()

const data = (d: string) => new Date(d).toLocaleDateString('it-IT')
const ora = (d: string) =>
  new Date(d).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' })
</script>

<template>
  <article class="card card-body mb-3">
    <div class="d-flex flex-wrap align-items-center gap-1 mb-1">
      <h2 class="h5 mb-0 me-1">{{ avviso.titolo || 'Senza titolo' }}</h2>
      <span v-if="avviso.stato === 'BOZZA'" class="badge theme-warning">bozza</span>
      <span v-else-if="avviso.stato === 'PIANIFICATO'" class="badge theme-info">pianificato</span>
      <span v-if="avviso.scaduto" class="badge theme-secondary">scaduto</span>
    </div>
    <p class="small fg-2 mb-3">
      {{ avviso.dove }} · {{ avviso.destinatari_nome }}
      <template v-if="avviso.pubblicato_il">
        · pubblicato il {{ data(avviso.pubblicato_il) }}
      </template>
      <template v-else-if="avviso.pubblica_il"> · esce il {{ ora(avviso.pubblica_il) }}</template>
      <template v-if="avviso.autore"> · di {{ avviso.autore }}</template>
      · fino al {{ data(avviso.scade_il) }}
      <template v-if="avviso.email_inviata"> · mandato anche per email</template>
    </p>
    <!-- eslint-disable-next-line vue/no-v-html -- HTML cleaned by the server (DEC-545) -->
    <div class="qdc-testo-avviso mb-3" v-html="avviso.testo"></div>
    <VideoDrive v-if="avviso.video" :link="avviso.video" :riquadro="avviso.video_riquadro" />
    <ul v-if="avviso.allegati.length" class="list-unstyled small mb-3">
      <li v-for="f in avviso.allegati" :key="f.id">
        <a :href="allegatoAvviso(f.id)" target="_blank" rel="noopener">{{ f.titolo }}</a>
      </li>
    </ul>
    <slot />
  </article>
</template>
