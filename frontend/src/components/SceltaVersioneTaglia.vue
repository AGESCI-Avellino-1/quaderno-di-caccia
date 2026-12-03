<script setup lang="ts">
import { computed } from 'vue'

import { euro, type ArticoloShop } from '@/api/qdc'
import { ordinaTaglie } from '@/scoutshop/taglie'
import { daValore, valoreDi } from '@/scoutshop/versioni'

// Version and size of a generic item in one menu (DEC-505), grouped by version: «Camicia
// donna» then its sizes. One version only: just its sizes. The app proposes nothing.
const props = defineProps<{ id: string; versioni: ArticoloShop[] }>()
const valore = defineModel<string>({ required: true })
// With the menu closed only the size shows: the version chosen is said below.
const scelta = computed(() =>
  props.versioni.length > 1 ? daValore(props.versioni, valore.value) : null,
)
</script>

<template>
  <select :id="id" v-model="valore" class="form-control form-control-sm" required>
    <option value="" disabled>{{ versioni.length > 1 ? 'Versione e taglia…' : 'Taglia…' }}</option>
    <template v-if="versioni.length === 1">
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
  </select>
  <div v-if="scelta" class="form-text mt-1">
    {{ scelta.articolo.nome }}<template v-if="scelta.taglia">, taglia {{ scelta.taglia }}</template>
  </div>
</template>
