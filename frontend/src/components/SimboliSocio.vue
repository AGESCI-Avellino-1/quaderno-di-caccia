<script setup lang="ts">
import { ref } from 'vue'

import Icona from '@/components/Icona.vue'
import type { NomeIcona } from '@/navigazione/icone'
import { useSessioneStore } from '@/stores/sessione'

// The symbols by a name on the reparto's pages (DEC-526): who carries the reparto's flame,
// the capo squadriglia and the vice, in the branch colour; screen readers hear their name.
// Where the barrette's images were loaded, they take the place of the stars (DEC-560).
const props = defineProps<{ simboli?: string[] }>()

const SIMBOLI: Record<string, { icona: NomeIcona; nome: string }> = {
  fiamma: { icona: 'fire', nome: 'fiamma del reparto' },
  csq: { icona: 'star-fill', nome: 'capo squadriglia' },
  vcsq: { icona: 'star-half', nome: 'vice capo squadriglia' },
}
const sessione = useSessioneStore()
// Not downloaded yet and no network: the star again.
const mancanti = ref<string[]>([])
function immagine(simbolo: string) {
  const percorso = sessione.profilo?.barrette?.[simbolo] ?? ''
  return mancanti.value.includes(percorso) ? '' : percorso
}
const elenco = () =>
  (props.simboli ?? [])
    .filter((s) => s in SIMBOLI)
    .map((s) => ({ ...SIMBOLI[s]!, immagine: immagine(s) }))
</script>

<template>
  <span v-for="s in elenco()" :key="s.nome" class="simbolo-socio ms-1" :title="s.nome">
    <img
      v-if="s.immagine"
      :src="s.immagine"
      alt=""
      class="barretta"
      @error="mancanti.push(s.immagine)"
    /><Icona v-else :nome="s.icona" /><span class="visually-hidden">({{ s.nome }})</span>
  </span>
</template>

<style scoped>
.simbolo-socio {
  color: var(--ag-primary);
}
.barretta {
  height: 1.25rem;
  max-width: 3.5rem;
  object-fit: contain;
  vertical-align: middle;
}
</style>
