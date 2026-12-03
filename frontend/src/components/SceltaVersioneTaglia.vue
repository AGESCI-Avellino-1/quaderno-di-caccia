<script setup lang="ts">
import { computed } from 'vue'

import { euro, type ArticoloShop } from '@/api/qdc'
import { ordinaTaglie } from '@/scoutshop/taglie'
import { ALTERNATIVA, daValore, valoreDi } from '@/scoutshop/versioni'

// Version and size of a generic item in one menu (DEC-505), grouped by version: «Camicia
// donna» then its sizes. One version only: just its sizes. The app proposes nothing.
// A version of text only (DEC-508) is one more choice, last: nothing goes in the cart.
const props = defineProps<{ id: string; versioni: ArticoloShop[]; alternativa?: string }>()
const valore = defineModel<string>({ required: true })
// With the menu closed only the size shows: the version chosen is said below.
const scelta = computed(() =>
  props.versioni.length > 1 || props.alternativa ? daValore(props.versioni, valore.value) : null,
)
</script>

<template>
  <select :id="id" v-model="valore" class="form-control form-control-sm" required>
    <option value="" disabled>
      {{ versioni.length > 1 || alternativa ? 'Versione e taglia…' : 'Taglia…' }}
    </option>
    <template v-if="versioni.length === 1 && !alternativa">
      <option
        v-for="t in ordinaTaglie(versioni[0]!.taglie)"
        :key="t.taglia"
        :value="valoreDi(versioni[0]!, t.taglia)"
      >
        {{ t.taglia }} · {{ euro(t.prezzo) }}{{ t.disponibile ? '' : ' · esaurita' }}
      </option>
    </template>
    <template v-else>
      <template v-for="a in versioni" :key="a.id">
        <optgroup v-if="a.taglie.length" :label="a.nome">
          <option
            v-for="t in ordinaTaglie(a.taglie)"
            :key="t.taglia"
            :value="valoreDi(a, t.taglia)"
          >
            {{ t.taglia }} · {{ euro(t.prezzo) }}{{ t.disponibile ? '' : ' · esaurita' }}
          </option>
        </optgroup>
        <option v-else :value="valoreDi(a)">
          {{ a.nome }} · {{ euro(a.prezzo ?? '0') }}{{ a.disponibile ? '' : ' · esaurito' }}
        </option>
      </template>
    </template>
    <option v-if="alternativa" :value="ALTERNATIVA">{{ alternativa }}</option>
  </select>
  <div v-if="valore === ALTERNATIVA" class="form-text mt-1">
    Si prende altrove: non va nel carrello.
  </div>
  <div v-else-if="scelta" class="form-text mt-1">
    {{ scelta.articolo.nome }}<template v-if="scelta.taglia">, taglia {{ scelta.taglia }}</template>
  </div>
</template>
