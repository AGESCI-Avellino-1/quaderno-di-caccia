<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api, type SezioneChiVede } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// Who reads and who changes each kind of data (DEC-596): read only, no personal data. The
// answers come from the server's rules, nothing is written here.
const { errore, esegui } = useErrore()
const sezioni = ref<SezioneChiVede[]>([])

onMounted(async () => {
  sezioni.value = (await esegui(() => api.chiVedeCosa())) ?? []
})
</script>

<template>
  <section>
    <h1 class="h4">Chi vede cosa</h1>
    <p class="small fg-2">
      Chi può leggere e chi può cambiare i dati nell'app. Le risposte vengono dalle regole che l'app
      applica davvero. Chi è insieme capo e genitore vede come capo.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <section v-for="(s, i) in sezioni" :key="s.titolo" class="mb-7">
      <h2 :id="`chi-vede-${i}`" class="h5">{{ s.titolo }}</h2>
      <p v-if="s.nota" class="small fg-2 mb-1">{{ s.nota }}</p>
      <table class="table table-sm small tabella-chi-vede" :aria-labelledby="`chi-vede-${i}`">
        <thead>
          <tr>
            <th scope="col">Chi legge</th>
            <th scope="col">Chi cambia</th>
          </tr>
        </thead>
        <tbody v-for="v in s.voci" :key="v.nome">
          <tr>
            <th colspan="2" scope="rowgroup">
              {{ v.nome }}
              <div v-if="v.nota" class="fg-2 fw-normal">{{ v.nota }}</div>
            </th>
          </tr>
          <tr>
            <td v-for="(chi, c) in [v.legge, v.cambia]" :key="c">
              <ul v-if="chi.length" class="mb-0 ps-5">
                <li v-for="nome in chi" :key="nome">{{ nome }}</li>
              </ul>
              <template v-else>nessuno</template>
            </td>
          </tr>
        </tbody>
      </table>
    </section>
  </section>
</template>

<style scoped>
.tabella-chi-vede {
  table-layout: fixed;
}
</style>
