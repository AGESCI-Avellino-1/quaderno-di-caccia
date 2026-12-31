<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { api, type FlussoConferma } from '@/api/qdc'
import ConfermaIdentita from '@/components/ConfermaIdentita.vue'
import { useErrore } from '@/composables/useErrore'
import { appInstallata } from '@/pwa/installazione'

// The way into the Django admin, which has no login page: logged in here, then a confirmation
// of who you are unless it was just given. The server decides whether it opens.
const route = useRoute()
const { errore, esegui } = useErrore()
const flussi = ref<FlussoConferma[] | null>(null)
const installata = appInstallata()

// Only an address of the panel, whatever the link says.
function prossima(): string {
  const chiesta = route.query.prossima
  return typeof chiesta === 'string' && chiesta.startsWith('/admin/') ? chiesta : '/admin/'
}

async function apri() {
  const stato = await esegui(() => api.confermaPannello())
  if (!stato) return
  if (stato.confermata) window.location.assign(prossima())
  else flussi.value = stato.flussi
}

onMounted(() => {
  if (!installata) void apri()
})
</script>

<template>
  <section>
    <h1 class="h3 mb-3">Pannello di amministrazione</h1>
    <div v-if="installata" class="alert theme-warning" role="status">
      <div>
        Il pannello si apre solo dal browser, non dall'app installata: apri questo sito in una
        scheda del browser.
      </div>
    </div>
    <div v-else-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <div v-else-if="flussi" class="card card-body">
      <h2 class="h5">Conferma che sei tu</h2>
      <p class="small">
        Dal pannello si cambiano dati di tutto il gruppo. Resta aperto finché lo usi; dopo un'ora
        senza toccarlo, o al massimo dopo otto ore, chiede di nuovo la conferma.
      </p>
      <ConfermaIdentita id="pannello" :flussi="flussi" @confermata="apri" />
    </div>
    <p v-else class="fg-2">Un momento…</p>
  </section>
</template>
