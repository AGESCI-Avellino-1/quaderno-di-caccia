<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api, moduloPrivacyVuoto, type ModuloPrivacy } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// AGESCI's two privacy forms (DEC-447): they come with the app, which fills them in with
// what it knows; a capogruppo may upload a newer revision before the release, given blank,
// and go back to the app's.
const props = defineProps<{ capogruppo: boolean }>()
const { errore, inCorso, esegui } = useErrore()
const moduli = ref<ModuloPrivacy[]>([])

async function carica() {
  moduli.value = (await esegui(() => api.moduliPrivacy())) ?? moduli.value
}
onMounted(carica)

async function sostituisci(m: ModuloPrivacy, evento: Event) {
  const input = evento.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || !props.capogruppo) return
  const nuovo = await esegui(() => api.caricaModuloPrivacy(m.tipo, file))
  if (nuovo) await carica()
}

async function dellApp(m: ModuloPrivacy) {
  if (await esegui(() => api.moduloPrivacyDellApp(m.tipo))) await carica()
}

const data = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString('it-IT') : '')
</script>

<template>
  <section class="card card-body mb-5" data-moduli-privacy>
    <h2 class="h5">Moduli privacy</h2>
    <p class="small fg-2">
      I moduli AGESCI per i soci maggiorenni e per i minorenni (li compilano i genitori). L'app li
      dà già compilati con i dati che conosce. Se esce una revisione nuova prima che l'app si
      aggiorni, puoi caricarla: si darà vuota, da compilare a mano.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <ul class="list-group">
      <li v-for="m in moduli" :key="m.tipo" class="list-group-item">
        <div class="d-flex flex-wrap align-items-center gap-3">
          <strong>{{ m.nome }}</strong>
          <span class="small fg-2">{{
            m.del_gruppo
              ? `caricato dal gruppo il ${data(m.caricato_il)}, dato vuoto`
              : "dell'app (AGESCI, revisione del 10/11/2023), dato già compilato"
          }}</span>
          <a :href="moduloPrivacyVuoto(m.tipo)" class="small">Scarica vuoto</a>
          <template v-if="capogruppo">
            <label class="btn btn-sm btn-outline theme-primary mb-0" :class="{ disabled: inCorso }">
              Carica una revisione nuova
              <input
                type="file"
                accept="application/pdf"
                class="d-none"
                @change="sostituisci(m, $event)"
              />
            </label>
            <button
              v-if="m.del_gruppo"
              type="button"
              class="btn btn-sm btn-link"
              :disabled="inCorso"
              @click="dellApp(m)"
            >
              Torna a quello dell'app
            </button>
          </template>
        </div>
      </li>
    </ul>
  </section>
</template>
