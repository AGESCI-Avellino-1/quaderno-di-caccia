<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import { api, type TabellaPartecipanti } from '@/api/qdc'

// Soci and capi of the staff with their fees, for who manages the event and the
// capigruppo (DEC-452). A table on the page, nothing to download. Online only: the fees
// change with every payment. Offline, or for anyone else, the section stays hidden;
// `versione` reads it again after the attendance is saved.
const props = defineProps<{ evento: number; versione?: number }>()
const tabella = ref<TabellaPartecipanti | null>(null)

watch(
  () => [props.evento, props.versione] as const,
  async ([id]) => {
    try {
      tabella.value = await api.tabellaPartecipanti(id)
    } catch {
      tabella.value = null
    }
  },
  { immediate: true },
)

const riassunto = computed(() => {
  const t = tabella.value
  if (!t) return ''
  const parti = [
    `${t.soci} ${t.soci === 1 ? 'socio' : 'soci'}`,
    `${t.capi} ${t.capi === 1 ? 'capo' : 'capi'}`,
  ]
  if (t.con_quota) parti.push(`pagano ${t.pagano}, non pagano ${t.non_pagano}`)
  return parti.join(' · ')
})

const QUOTA = {
  PAGATA: ['pagata', 'theme-success'],
  DA_PAGARE: ['da pagare', 'theme-warning'],
  NON_PAGA: ['non paga', 'theme-secondary'],
} as const
</script>

<template>
  <section v-if="tabella" class="mb-5">
    <h2 class="h5">Tabella dei partecipanti</h2>
    <template v-if="tabella">
      <p class="small fg-2">
        <template v-if="tabella.previsione">
          Previsione: le presenze non sono ancora segnate, qui ci sono gli invitati che non hanno
          detto di no e lo staff delle unità coinvolte.
        </template>
        <template v-else>Chi è segnato presente, ragazzi/e e capi dello staff.</template>
      </p>
      <p>{{ riassunto }}</p>
      <p v-if="!tabella.righe.length" class="small fg-2">Nessun partecipante.</p>
      <div v-else class="table-responsive">
        <table class="table table-sm">
          <thead>
            <tr>
              <th scope="col">Nome</th>
              <th scope="col">Unità</th>
              <th scope="col">Socio o capo</th>
              <th v-if="tabella.con_quota" scope="col">Quota</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in tabella.righe" :key="r.persona_id">
              <td>{{ r.cognome }} {{ r.nome }}</td>
              <td>{{ r.unita ?? '—' }}</td>
              <td>{{ r.capo ? 'Capo' : 'Socio' }}</td>
              <td v-if="tabella.con_quota">
                <span v-if="r.quota" class="badge" :class="QUOTA[r.quota][1]">
                  {{ QUOTA[r.quota][0] }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>
