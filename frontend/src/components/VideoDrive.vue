<script setup lang="ts">
import { ref, watch } from 'vue'

import Icona from '@/components/Icona.vue'

// The video of a notice, on Google Drive (DEC-545). Google's player is loaded only when
// tapped: until then the reader's device sends nothing to Google.
const props = defineProps<{ link: string; riquadro: string }>()
const aperto = ref(false)
watch(
  () => props.riquadro,
  () => (aperto.value = false),
)
</script>

<template>
  <div class="mb-3" data-video>
    <iframe
      v-if="aperto"
      class="qdc-video rounded"
      :src="riquadro"
      title="Video dell'avviso"
      allow="autoplay; fullscreen"
      allowfullscreen
      referrerpolicy="no-referrer"
    ></iframe>
    <button v-else type="button" class="btn btn-outline theme-primary" @click="aperto = true">
      <Icona nome="play-circle" /> Guarda il video
    </button>
    <p class="small fg-2 mt-1 mb-0">
      Il video è su Google Drive.
      <a :href="link" target="_blank" rel="noopener noreferrer">Aprilo su Drive</a>
    </p>
  </div>
</template>
