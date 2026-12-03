<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { api, CATEGORIE_SHOP, type CategoriaShop, type CategoriaSitoShop } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// Which categories of the shop's site the app reads, and in which tab of the Negozio their
// items go (DEC-509). Uniforme and Distintivi are always read.
const { errore, inCorso, esegui } = useErrore()
const categorie = ref<CategoriaSitoShop[]>([])
const accese = computed(() => categorie.value.filter((c) => c.attiva))
// Only the three of the start: the site's list has never been read.
const maiLette = computed(() => categorie.value.length <= 3)

onMounted(async () => {
  categorie.value = (await esegui(() => api.categorieSitoShop())) ?? []
})
async function leggi() {
  const elenco = await esegui(() => api.leggiCategorieSitoShop())
  if (elenco) categorie.value = elenco
}
async function salva(c: CategoriaSitoShop, attiva: boolean, categoria: CategoriaShop) {
  const elenco = await esegui(() => api.salvaCategoriaSitoShop(c.codice_sito, attiva, categoria))
  if (elenco) categorie.value = elenco
}
</script>

<template>
  <div>
    <p class="small fg-2">
      L'app legge solo le categorie accese. Uniforme e distintivi si leggono sempre. Una categoria
      accesa comprende le sue sottocategorie. Per ognuna scegli la scheda del Negozio in cui
      finiscono i suoi articoli. Quello che cambi vale dalla prossima lettura, stanotte o con
      «Aggiorna dal sito»: gli articoli di una categoria spenta escono allora dal catalogo, le
      richieste già fatte restano.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <p class="small">Accese: {{ accese.map((c) => c.nome).join(', ') || 'nessuna' }}.</p>
    <button
      type="button"
      class="btn btn-sm btn-outline theme-primary mb-3"
      :disabled="inCorso"
      @click="leggi"
    >
      {{ maiLette ? 'Leggi le categorie dal sito' : 'Aggiorna le categorie dal sito' }}
    </button>
    <ul v-if="!maiLette" class="list-unstyled small">
      <li
        v-for="c in categorie"
        :key="c.codice_sito"
        class="d-flex flex-wrap align-items-center gap-3 py-1"
        :style="{ paddingInlineStart: `${c.livello * 1.25}rem` }"
      >
        <div class="switch">
          <input
            :id="`categoria-sito-${c.codice_sito}`"
            type="checkbox"
            role="switch"
            :checked="c.attiva"
            :disabled="c.fissa || inCorso"
            @change="salva(c, ($event.target as HTMLInputElement).checked, c.categoria)"
          />
        </div>
        <label :for="`categoria-sito-${c.codice_sito}`" class="flex-grow-1">
          {{ c.nome }}
          <span v-if="c.fissa" class="fg-2">· sempre letta</span>
          <span v-else-if="!c.sul_sito" class="badge theme-warning ms-1">non più sul sito</span>
          <span v-else-if="c.compresa_in && !c.attiva" class="fg-2">
            · già letta con «{{ c.compresa_in }}»</span
          >
        </label>
        <select
          v-if="c.attiva && !c.fissa"
          :aria-label="`Scheda del Negozio per ${c.nome}`"
          class="form-control form-control-sm w-auto"
          :value="c.categoria"
          :disabled="inCorso"
          @change="salva(c, true, ($event.target as HTMLSelectElement).value as CategoriaShop)"
        >
          <option v-for="[k, n] in CATEGORIE_SHOP" :key="k" :value="k">{{ n }}</option>
        </select>
      </li>
    </ul>
  </div>
</template>
