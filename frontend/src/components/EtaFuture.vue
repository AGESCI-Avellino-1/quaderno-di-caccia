<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import { api, type EtaFuture } from '@/api/qdc'
import CopiaLocale from '@/components/CopiaLocale.vue'
import { useErrore } from '@/composables/useErrore'
import { leggiConCache } from '@/offline/cache'

// The ragazzi's ages in the next five associative years (DEC-532): each cell has the colour of
// the branch for that age, past the R/S the capi's. The page's unit filter applies here too.
const props = defineProps<{ unita?: number }>()
const { errore, inCorso, esegui } = useErrore()
const dati = ref<EtaFuture | null>(null)
const copiaDel = ref<string | null>(null)

async function carica() {
  const letto = await esegui(() =>
    leggiConCache(`eta-future:${props.unita ?? 'tutte'}`, () => api.etaFuture(props.unita)),
  )
  if (letto) {
    dati.value = letto.dati
    copiaDel.value = letto.copiaDel
  }
}
watch(() => props.unita, carica, { immediate: true })

const TEMI: Record<string, string> = { LC: 'lc', EG: 'eg', RS: 'rs', CAPI: 'capi' }
const legenda = computed(() => {
  const m = dati.value?.eta_massime
  if (!m) return []
  return [
    { tema: 'lc', testo: `L/C fino a ${m.LC} anni` },
    { tema: 'eg', testo: `E/G fino a ${m.EG}` },
    { tema: 'rs', testo: `R/S fino a ${m.RS}` },
    { tema: 'capi', testo: 'oltre, capi' },
  ]
})
</script>

<template>
  <section data-eta-future>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <CopiaLocale :del="copiaDel" />
    <p v-if="inCorso && !dati" class="fg-2">Caricamento…</p>
    <template v-else-if="dati">
      <p class="small fg-2 mb-3">
        L'età è l'anno meno l'anno di nascita: nel 2026/27 chi è nato nel 2015 ha 11 anni.
      </p>
      <div class="d-flex flex-wrap gap-3 mb-3 small">
        <span v-for="l in legenda" :key="l.tema" class="cella-legenda" :data-branca="l.tema">{{
          l.testo
        }}</span>
      </div>
      <div class="table-responsive">
        <table class="table table-sm small mb-0">
          <thead>
            <tr>
              <th scope="col">Nome</th>
              <th scope="col" class="text-center">Nato/a</th>
              <th v-for="anno in dati.anni" :key="anno" scope="col" class="text-center">
                {{ anno }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in dati.righe" :key="r.id">
              <td class="nome">
                {{ r.nome }} {{ r.cognome }}
                <div v-if="r.unita" class="fg-2 unita">{{ r.unita }}</div>
              </td>
              <td class="text-center">{{ r.anno_nascita }}</td>
              <td
                v-for="(c, i) in r.eta"
                :key="i"
                class="text-center cella-eta"
                :data-branca="TEMI[c.branca]"
              >
                {{ c.eta }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="!dati.righe.length" class="fg-2 mt-3">Nessun ragazzo/a.</p>
    </template>
  </section>
</template>

<style scoped>
/* The branch's colour from the theme (data-branca sets --ag-primary on the element). */
.table > tbody > tr > td.cella-eta,
.cella-legenda {
  background: var(--ag-primary);
  color: var(--ag-on-primary);
}
/* White on the L/C yellow is hard to read. */
.table > tbody > tr > td.cella-eta[data-branca='lc'],
.cella-legenda[data-branca='lc'] {
  color: var(--bs-black);
}
.table td.nome {
  white-space: nowrap;
}
.unita {
  font-size: 0.75rem;
}
.cella-eta {
  vertical-align: middle;
}
.cella-legenda {
  padding: 0.125rem 0.5rem;
  border-radius: 0.25rem;
}
</style>
