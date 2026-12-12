<script setup lang="ts">
import Icona from '@/components/Icona.vue'
import type { NomeIcona } from '@/navigazione/icone'

// The symbols by a name on the reparto's pages (DEC-526): who carries the reparto's flame,
// the capo squadriglia and the vice, in the branch colour; screen readers hear their name.
const props = defineProps<{ simboli?: string[] }>()

const SIMBOLI: Record<string, { icona: NomeIcona; nome: string }> = {
  fiamma: { icona: 'fire', nome: 'fiamma del reparto' },
  csq: { icona: 'star-fill', nome: 'capo squadriglia' },
  vcsq: { icona: 'star-half', nome: 'vice capo squadriglia' },
}
const elenco = () => (props.simboli ?? []).filter((s) => s in SIMBOLI).map((s) => SIMBOLI[s]!)
</script>

<template>
  <span v-for="s in elenco()" :key="s.nome" class="simbolo-socio ms-1" :title="s.nome">
    <Icona :nome="s.icona" /><span class="visually-hidden">({{ s.nome }})</span>
  </span>
</template>

<style scoped>
.simbolo-socio {
  color: var(--ag-primary);
}
</style>
