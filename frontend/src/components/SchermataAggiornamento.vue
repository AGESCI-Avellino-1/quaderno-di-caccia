<script setup lang="ts">
// Over everything while the app updates itself (DEC-609); mounted on its own, also before the app
// (pwa/aggiornamentoAutomatico.ts).
import type { StatoAggiornamento } from '@/pwa/aggiornamentoAutomatico'

defineProps<{ stato: StatoAggiornamento }>()
defineEmits<{ continua: [] }>()
</script>

<template>
  <section class="qdc-aggiornamento" aria-labelledby="aggiornamento-titolo">
    <div class="qdc-aggiornamento-riquadro">
      <img src="/icons/icon-192.png" alt="" width="96" height="96" class="mb-5" />
      <h1 id="aggiornamento-titolo" class="h5" role="status">
        Sto aggiornando il Quaderno di Caccia…
      </h1>
      <p class="small fg-2">
        Ci vuole poco. Le modifiche non ancora inviate restano su questo dispositivo.
      </p>
      <div
        class="progress"
        role="progressbar"
        aria-label="Aggiornamento"
        aria-valuemin="0"
        aria-valuemax="100"
        :aria-valuenow="stato.percento ?? undefined"
      >
        <div
          class="progress-bar"
          :class="{ 'progress-bar-striped progress-bar-animated': stato.percento === null }"
          :style="{ width: `${stato.percento ?? 100}%` }"
        ></div>
      </div>
      <p class="small mt-1 mb-0" aria-hidden="true">
        {{ stato.percento === null ? '&nbsp;' : `${stato.percento}%` }}
      </p>
      <button
        v-if="stato.puoContinuare"
        type="button"
        class="btn btn-outline theme-primary mt-5"
        @click="$emit('continua')"
      >
        Continua senza aggiornare
      </button>
    </div>
  </section>
</template>

<style scoped>
/* Above the start screen (index.html), which has 9999. */
.qdc-aggiornamento {
  position: fixed;
  inset: 0;
  z-index: 10000;
  display: grid;
  place-items: center;
  padding: 1.5rem;
  background: var(--bs-body-bg, #fff);
  text-align: center;
}
.qdc-aggiornamento-riquadro {
  width: 100%;
  max-width: 22rem;
}
</style>
