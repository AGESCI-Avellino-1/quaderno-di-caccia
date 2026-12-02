<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api, euro, type ArticoloShop, type MieRichiesteShop } from '@/api/qdc'
import CatalogoShop from '@/components/CatalogoShop.vue'
import GestioneShop from '@/components/GestioneShop.vue'
import NuovaRichiestaShop from '@/components/NuovaRichiestaShop.vue'
import { useErrore } from '@/composables/useErrore'

// Uniforms and lost badges from the ScoutShop Campania (DEC-483…DEC-489): the family asks
// and follows its requests; the staff and the capigruppo handle them and keep the catalog.
// The first badges are the group's, outside the app. Online only.
const { errore, inCorso, esegui } = useErrore()
const mie = ref<MieRichiesteShop | null>(null)
const catalogo = ref<ArticoloShop[]>([])
const vista = ref<'mie' | 'gestione' | 'catalogo'>('mie')
const esito = ref('')

async function carica() {
  mie.value = (await esegui(() => api.mieRichiesteShop())) ?? null
  catalogo.value = (await esegui(() => api.catalogoShop())) ?? []
  if (mie.value?.gestisce && !mie.value.richieste.length && !mie.value.per_chi.length)
    vista.value = 'gestione'
}
onMounted(carica)

async function annulla(id: number) {
  esito.value = ''
  if (!(await esegui(() => api.annullaMiaShop(id)))) return
  esito.value = 'Richiesta annullata.'
  await carica()
}

const data = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
</script>

<template>
  <section style="max-width: 60rem">
    <h1 class="h4 mb-1">Uniformi e distintivi</h1>
    <p class="fg-2 small">
      Un capo dell'uniforme o un distintivo perso da ricomprare, dal catalogo dello ScoutShop
      Campania: lo staff raccoglie le richieste, le ordina e te le consegna; tu rimborsi il costo
      con una quota. I distintivi della prima consegna li dà il gruppo.
    </p>
    <nav v-if="mie?.gestisce" class="d-flex flex-wrap gap-3 mb-5" aria-label="Sezioni">
      <button
        v-for="[chiave, titolo] in [
          ['mie', 'Le mie richieste'],
          ['gestione', 'Richieste da gestire'],
          ['catalogo', 'Catalogo'],
        ]"
        :key="chiave"
        type="button"
        class="btn btn-sm"
        :class="vista === chiave ? 'btn-solid theme-primary' : 'btn-outline theme-primary'"
        @click="vista = chiave as typeof vista"
      >
        {{ titolo }}
      </button>
    </nav>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>

    <template v-if="vista === 'mie' && mie">
      <NuovaRichiestaShop
        v-if="mie.per_chi.length && catalogo.length"
        :key="mie.richieste.length"
        :per-chi="mie.per_chi"
        :catalogo="catalogo"
        @inviata="carica"
      />
      <p v-else-if="mie.per_chi.length && !inCorso" class="small fg-2">
        Il catalogo non è ancora pronto: lo prepara lo staff.
      </p>
      <h2 class="h6">Le richieste</h2>
      <p v-if="!mie.richieste.length" class="small fg-2">Nessuna richiesta.</p>
      <ul class="list-group">
        <li v-for="r in mie.richieste" :key="r.id" class="list-group-item">
          <div class="d-flex flex-wrap align-items-baseline gap-3">
            <strong>{{ r.nome_articolo }} {{ r.taglia }}</strong>
            <span v-if="r.quantita > 1">×{{ r.quantita }}</span>
            <span class="small">per {{ r.persona }}</span>
            <span
              class="badge"
              :class="r.stato === 'ANNULLATA' ? 'theme-secondary' : 'theme-info'"
              >{{ r.stato_nome }}</span
            >
            <span class="ms-auto">{{ euro(r.totale) }}</span>
          </div>
          <div class="small fg-2">
            Chiesta il {{ data(r.creata_il) }}
            <template v-if="r.da_pagare !== null">
              ·
              <RouterLink v-if="!r.pagata" to="/mie-quote"
                >da pagare {{ euro(r.da_pagare)
                }}<template v-if="r.scadenza_quota">
                  entro il {{ data(r.scadenza_quota) }}</template
                ></RouterLink
              >
              <template v-else>pagata</template>
            </template>
            <template v-else-if="r.quando_pagare === 'CONSEGNA'"> · si paga alla consegna</template>
            <template v-if="r.motivo_annullamento"> · {{ r.motivo_annullamento }}</template>
          </div>
          <button
            v-if="r.puo_annullare"
            type="button"
            class="btn btn-sm btn-link px-0"
            :disabled="inCorso"
            @click="annulla(r.id)"
          >
            Annulla la richiesta
          </button>
        </li>
      </ul>
    </template>

    <GestioneShop v-if="vista === 'gestione'" :catalogo="catalogo" />
    <CatalogoShop v-if="vista === 'catalogo'" @cambiato="carica" />
  </section>
</template>
