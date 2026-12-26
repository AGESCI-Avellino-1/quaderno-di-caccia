<script setup lang="ts">
import { reactive } from 'vue'
import { RouterLink } from 'vue-router'

import { api, euro, type Cassa, type Credito } from '@/api/qdc'
import CampoImporto from '@/components/CampoImporto.vue'
import { useErrore } from '@/composables/useErrore'

// Open credits (DEC-553): the app uses them by itself on the next fees; the group treasurer and
// the capigruppo may hand back what is left. Online only: money goes out.
defineProps<{ crediti: Credito[]; casse: Cassa[] }>()
const emit = defineEmits<{ fatto: [messaggio: string] }>()
const { errore, inCorso, esegui } = useErrore()

const oggi = () => new Date().toLocaleDateString('sv')
const data = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
const modulo = reactive({
  credito: 0,
  importo: '',
  data: oggi(),
  motivo: '',
  cassa_id: null as number | null,
})

function apri(c: Credito) {
  Object.assign(modulo, {
    credito: c.id,
    importo: c.residuo,
    data: oggi(),
    motivo: c.da_rimborsare ? 'Ha lasciato il gruppo' : '',
    cassa_id: null,
  })
}

async function rimborsa() {
  const { credito, ...corpo } = modulo
  const fatto = await esegui(() =>
    api.rimborsaCredito(credito, { ...corpo, importo: Number(corpo.importo).toFixed(2) }),
  )
  if (!fatto) return
  modulo.credito = 0
  emit('fatto', "Credito rimborsato: la famiglia riceve un'email.")
}
</script>

<template>
  <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
  <ul class="list-group">
    <li v-for="c in crediti" :key="c.id" class="list-group-item">
      <div class="d-flex flex-wrap align-items-baseline gap-3">
        <strong>{{ euro(c.residuo) }}</strong>
        <RouterLink v-if="c.puo_rimborsare" :to="`/persone/${c.persona_id}`">{{
          c.persona
        }}</RouterLink>
        <span v-else>{{ c.persona }}</span>
        <span v-if="c.da_rimborsare" class="badge theme-warning">da rimborsare</span>
        <button
          v-if="c.puo_rimborsare"
          type="button"
          class="btn btn-sm btn-link py-0"
          @click="apri(c)"
        >
          Rimborsa
        </button>
      </div>
      <div class="small fg-2">
        Da «{{ c.quota }}», ricevuta {{ c.ricevuta }}, il {{ data(c.data) }}:
        {{ euro(c.importo) }} · {{ c.motivo }}<template v-if="c.cassa"> · {{ c.cassa }}</template>
      </div>
      <form
        v-if="modulo.credito === c.id"
        class="row g-3 align-items-end mt-1"
        @submit.prevent="rimborsa"
      >
        <div class="col-6 md:col-2">
          <label class="form-label small" :for="`cred-importo-${c.id}`">Importo</label>
          <CampoImporto
            :id="`cred-importo-${c.id}`"
            v-model="modulo.importo"
            min="0.01"
            :max="c.residuo"
            required
          />
        </div>
        <div class="col-6 md:col-3">
          <label class="form-label small" :for="`cred-data-${c.id}`">Rimborsato il</label>
          <input
            :id="`cred-data-${c.id}`"
            v-model="modulo.data"
            type="date"
            class="form-control form-control-sm"
            :max="oggi()"
            required
          />
        </div>
        <div class="col-12 md:col-4">
          <label class="form-label small" :for="`cred-motivo-${c.id}`">Motivo</label>
          <input
            :id="`cred-motivo-${c.id}`"
            v-model="modulo.motivo"
            class="form-control form-control-sm"
            maxlength="300"
            required
          />
        </div>
        <div v-if="casse.length" class="col-12 md:col-3">
          <label class="form-label small" :for="`cred-cassa-${c.id}`">Da quale cassa</label>
          <select
            :id="`cred-cassa-${c.id}`"
            v-model="modulo.cassa_id"
            class="form-control form-control-sm"
          >
            <option :value="null">Quella del credito{{ c.cassa ? ` (${c.cassa})` : '' }}</option>
            <option v-for="x in casse" :key="x.id" :value="x.id">{{ x.nome }}</option>
          </select>
        </div>
        <div class="col-12 d-flex gap-3">
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Rimborsa
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="modulo.credito = 0">
            Lascia stare
          </button>
        </div>
      </form>
    </li>
  </ul>
</template>
