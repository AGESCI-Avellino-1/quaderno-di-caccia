<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api, type VersioniDispositivi } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { versioneInferiore } from '@/pwa/aggiornamento'

// Which versions of the app are still around (DEC-611), for the technical administrator.
const { errore, esegui } = useErrore()
const versioni = ref<VersioniDispositivi | null>(null)

onMounted(async () => {
  versioni.value = (await esegui(() => api.versioniDispositivi())) ?? null
})

// "" did not say its version: older than any that does.
const indietro = (versione: string) =>
  !versione || versioneInferiore(versione, versioni.value?.versione_server ?? '')
</script>

<template>
  <section class="card card-body mb-5" data-versioni-dispositivi>
    <h2 class="h5">Versioni dell'app sui dispositivi</h2>
    <div v-if="errore" class="alert theme-danger small mb-0" role="alert">{{ errore }}</div>
    <template v-else-if="versioni">
      <p v-if="!versioni.voci.length" class="small mb-1">Nessun dispositivo.</p>
      <div v-else class="table-responsive">
        <table class="table table-sm small mb-3">
          <thead>
            <tr>
              <th>Versione</th>
              <th>Dispositivi</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="v in versioni.voci" :key="v.versione">
              <td>
                {{ v.versione || 'prima della 2.39' }}
                <span v-if="indietro(v.versione)" class="badge theme-warning ms-1" data-indietro>
                  da aggiornare
                </span>
              </td>
              <td>{{ v.dispositivi }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="small fg-2 mb-0">
        Sono contati i dispositivi visti negli ultimi {{ versioni.giorni }} giorni.
      </p>
    </template>
  </section>
</template>
