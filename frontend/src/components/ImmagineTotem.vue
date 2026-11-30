<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'

import { scaricaImmagineTotem } from '@/pwa/totem'

// A totem's image, whole (DEC-453): downloaded and checked by pwa/totem.ts, kept on the
// device when approved. While it comes a blank square of the same size; if every try
// failed, «Riprova».
const props = defineProps<{ src: string; alt: string; width: number; height: number }>()
const indirizzo = ref<string | null>(null)
const stato = ref<'carica' | 'pronta' | 'errore'>('carica')

function libera() {
  if (indirizzo.value) URL.revokeObjectURL(indirizzo.value)
  indirizzo.value = null
}

async function carica() {
  stato.value = 'carica'
  const richiesto = props.src
  const dati = await scaricaImmagineTotem(richiesto)
  if (richiesto !== props.src) return // another image was asked meanwhile
  libera()
  if (!dati) {
    stato.value = 'errore'
    return
  }
  indirizzo.value = URL.createObjectURL(dati)
  stato.value = 'pronta'
}

watch(() => props.src, carica, { immediate: true })
onBeforeUnmount(libera)
</script>

<template>
  <img
    v-if="stato === 'pronta' && indirizzo"
    :src="indirizzo"
    :alt="alt"
    :width="width"
    :height="height"
  />
  <button
    v-else-if="stato === 'errore'"
    type="button"
    class="btn btn-sm btn-outline theme-secondary immagine-totem"
    :style="{ width: `${width}px`, height: `${height}px` }"
    :aria-label="`Riprova a scaricare: ${alt}`"
    @click="carica"
  >
    Riprova
  </button>
  <span
    v-else
    class="immagine-totem attesa"
    :style="{ width: `${width}px`, height: `${height}px` }"
    role="img"
    :aria-label="`${alt}: in arrivo`"
  />
</template>

<style scoped>
.immagine-totem {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.attesa {
  background: var(--ag-primary-subtle);
}
</style>
