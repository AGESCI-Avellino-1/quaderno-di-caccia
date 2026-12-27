<script setup lang="ts">
import { computed, ref } from 'vue'

import type { VoceCatalogo } from '@/api/qdc'
import ImmagineDistintivo from '@/components/ImmagineDistintivo.vue'

// The specialità or the brevetti as a grid of images with a search, to choose the next one or
// just to look at them (DEC-557). What one has already, or is walking towards, says so.
const props = defineProps<{
  id: string
  etichetta: string
  voci: VoceCatalogo[]
  /** Written under the name, by code: «Conquistata», «In corso»… */
  stati?: Record<string, string>
  /** Not to be chosen now: a path is already open. */
  bloccate?: string[]
  /** Only to look at. */
  solaLettura?: boolean
}>()
const scelta = defineModel<string | null>({ default: null })

const cerca = ref('')
const piatto = (testo: string) =>
  testo
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
const trovate = computed(() => {
  const parola = piatto(cerca.value.trim())
  return parola ? props.voci.filter((v) => piatto(v.nome).includes(parola)) : props.voci
})
const nomeScelta = computed(() => props.voci.find((v) => v.codice === scelta.value)?.nome ?? '')
const conquistata = (codice: string) => (props.stati?.[codice] ?? '').startsWith('Conquistat')
</script>

<template>
  <div>
    <label class="form-label small" :for="id">{{ etichetta }}</label>
    <input
      :id="id"
      v-model="cerca"
      type="search"
      class="form-control form-control-sm mb-3"
      placeholder="Cerca per nome…"
      autocomplete="off"
      @keydown.enter.prevent
    />
    <p v-if="!solaLettura" class="small mb-3" role="status">
      <template v-if="nomeScelta"
        >Hai scelto: <strong>{{ nomeScelta }}</strong></template
      >
      <template v-else>Tocca quella che vuoi scegliere.</template>
    </p>
    <p v-if="!trovate.length" class="small fg-2">Nessuna voce con questo nome.</p>
    <ul class="griglia list-unstyled mb-0">
      <li v-for="v in trovate" :key="v.codice">
        <component
          :is="solaLettura ? 'div' : 'button'"
          :type="solaLettura ? undefined : 'button'"
          class="voce"
          :class="{ scelta: !solaLettura && scelta === v.codice }"
          :aria-pressed="solaLettura ? undefined : scelta === v.codice"
          :disabled="solaLettura ? undefined : bloccate?.includes(v.codice)"
          @click="!solaLettura && (scelta = v.codice)"
        >
          <ImmagineDistintivo
            :immagine="v.immagine"
            :attenuata="!!stati?.[v.codice] && !conquistata(v.codice)"
          />
          <span class="small">{{ v.nome }}</span>
          <span v-if="stati?.[v.codice]" class="small fg-2">{{ stati[v.codice] }}</span>
        </component>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.griglia {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(6.5rem, 1fr));
  gap: 0.5rem;
  max-height: 26rem;
  overflow-y: auto;
}
.voce {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.25rem;
  width: 100%;
  height: 100%;
  padding: 0.5rem 0.25rem;
  border: 2px solid transparent;
  border-radius: var(--bs-border-radius);
  background: none;
  color: inherit;
  text-align: center;
  overflow-wrap: anywhere;
}
button.voce:hover:not(:disabled) {
  background: var(--ag-primary-subtle);
}
.voce.scelta {
  border-color: var(--ag-primary);
  background: var(--ag-primary-subtle);
}
button.voce:disabled {
  cursor: not-allowed;
}
</style>
