<script setup lang="ts">
import { ref, watch } from 'vue'

import { api, type Impostazioni } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// The ages up to which one is in each branch, for the table of the ragazzi's ages in the next
// years on the Soci page (DEC-532): the capigruppo and the technical administrator.
const props = defineProps<{ impostazioni: Impostazioni }>()
const emit = defineEmits<{ aggiornate: [Impostazioni] }>()
const { errore, inCorso, esegui } = useErrore()

const lc = ref(11)
const eg = ref(15)
const rs = ref(21)
const salvato = ref(false)
watch(
  () => props.impostazioni,
  (imp) => {
    lc.value = imp.eta_massime?.LC ?? 11
    eg.value = imp.eta_massime?.EG ?? 15
    rs.value = imp.eta_massime?.RS ?? 21
  },
  { immediate: true },
)

async function salva() {
  salvato.value = false
  const nuove = await esegui(() =>
    api.salvaEtaBranche({ lc: lc.value, eg: eg.value, rs: rs.value }),
  )
  if (nuove) {
    salvato.value = true
    emit('aggiornate', nuove)
  }
}
</script>

<template>
  <section id="eta-branche" class="mb-7">
    <h2 class="h5">Età delle branche</h2>
    <p class="small fg-2">
      Fino a che età si sta in ogni branca, compresa: colorano la tabella «Età nei prossimi anni»
      della pagina Soci. L'età è l'anno meno l'anno di nascita. Le età delle unità per la lista
      d'attesa sono a parte.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="salvato" class="alert theme-success small" role="status">Età salvate.</div>
    <form class="card card-body" @submit.prevent="salva">
      <div class="row g-3 mb-3">
        <div class="col-12 md:col-4">
          <label class="form-label small mb-0" for="eta-lc">Lupetti e Coccinelle fino a</label>
          <input
            id="eta-lc"
            v-model.number="lc"
            type="number"
            min="5"
            max="30"
            class="form-control form-control-sm"
            required
          />
        </div>
        <div class="col-12 md:col-4">
          <label class="form-label small mb-0" for="eta-eg">Esploratori e Guide fino a</label>
          <input
            id="eta-eg"
            v-model.number="eg"
            type="number"
            min="5"
            max="30"
            class="form-control form-control-sm"
            required
          />
        </div>
        <div class="col-12 md:col-4">
          <label class="form-label small mb-0" for="eta-rs">Rover e Scolte fino a</label>
          <input
            id="eta-rs"
            v-model.number="rs"
            type="number"
            min="5"
            max="30"
            class="form-control form-control-sm"
            required
          />
        </div>
      </div>
      <div>
        <button class="btn btn-solid theme-primary" :disabled="inCorso">Salva</button>
      </div>
    </form>
  </section>
</template>
