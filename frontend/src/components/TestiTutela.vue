<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'

import { api, type DocumentoDownload, type Impostazioni } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// «A chi rivolgersi» (DEC-457): the group's text for the next steps (Zona, Regione) and the
// policy «Crescere protetti» chosen among the documents in Download. The capigruppo.
const props = defineProps<{ impostazioni: Impostazioni }>()
const emit = defineEmits<{ aggiornate: [Impostazioni] }>()
const { errore, inCorso, esegui } = useErrore()

const testo = ref('')
const documento = ref<number | null>(null)
const documenti = ref<DocumentoDownload[]>([])
const salvato = ref(false)
watch(
  () => props.impostazioni,
  (imp) => {
    testo.value = imp.testo_tutela ?? ''
    documento.value = imp.documento_tutela ?? null
  },
  { immediate: true },
)
onMounted(async () => {
  documenti.value = (await esegui(() => api.download()))?.documenti ?? []
})

async function salva() {
  salvato.value = false
  const nuove = await esegui(() => api.salvaTutela(testo.value, documento.value))
  if (nuove) {
    salvato.value = true
    emit('aggiornate', nuove)
  }
}
</script>

<template>
  <section id="tutela" class="mb-7">
    <h2 class="h5">A chi rivolgersi</h2>
    <p class="small fg-2">
      La pagina per la tutela di ragazzi e ragazze (policy AGESCI <em>Crescere protetti</em>), che
      vedono tutti: i capi unità, i capigruppo e l'assistente ecclesiastico vengono dagli incarichi;
      qui scrivi a chi rivolgersi dopo (Zona, Regione) e scegli il documento della policy, da
      caricare prima in Download per genitori e ragazzi/e.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="salvato" class="alert theme-success small" role="status">Salvato.</div>
    <form class="card card-body" @submit.prevent="salva">
      <label class="form-label small" for="tutela-testo">E se non basta</label>
      <textarea
        id="tutela-testo"
        v-model="testo"
        class="form-control mb-3"
        rows="5"
        maxlength="2000"
      />
      <label class="form-label small" for="tutela-documento">La policy, in Download</label>
      <select id="tutela-documento" v-model="documento" class="form-control mb-3">
        <option :value="null">Nessun documento</option>
        <option v-for="d in documenti" :key="d.id" :value="d.id">{{ d.titolo }}</option>
      </select>
      <div class="d-flex flex-wrap gap-3">
        <button class="btn btn-solid theme-primary" :disabled="inCorso">Salva</button>
        <button
          type="button"
          class="btn btn-link"
          @click="testo = impostazioni.testo_tutela_base ?? ''"
        >
          Torna al testo di base
        </button>
      </div>
    </form>
  </section>
</template>
