<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import { api, euro, ricevutaPdf, type MetodoPagamento, type Pagamento } from '@/api/qdc'
import CampoImporto from '@/components/CampoImporto.vue'
import { useErrore } from '@/composables/useErrore'

// Fees of people not in the registry, already received, added after the event (DEC-461):
// a receipt in their name to download and forward, an income for the event in the cash book.
// Only the capigruppo and the group treasurer see them; online only.
const props = defineProps<{ evento: number }>()
const emit = defineEmits<{ cambiate: [] }>()
const { errore, inCorso, esegui } = useErrore()
const quote = ref<Pagamento[]>([])
const oggi = () => new Date().toLocaleDateString('sv')
const nuova = reactive({
  aperto: false,
  nome: '',
  importo: '' as string | number,
  data: oggi(),
  metodo: 'CONTANTI' as MetodoPagamento,
})
const daAnnullare = ref<number | null>(null)
const motivo = ref('')

async function carica() {
  const dati = await esegui(() => api.quoteEsterne(props.evento))
  if (dati) quote.value = dati.quote
}
onMounted(carica)

async function aggiungi() {
  const fatta = await esegui(() =>
    api.aggiungiQuotaEsterna(props.evento, {
      nome: nuova.nome,
      importo: Number(nuova.importo || 0).toFixed(2),
      data: nuova.data,
      metodo: nuova.metodo,
    }),
  )
  if (!fatta) return
  Object.assign(nuova, { aperto: false, nome: '', importo: '', data: oggi() })
  await carica()
  emit('cambiate')
}

async function annulla(id: number) {
  const fatto = await esegui(() => api.annullaPagamento(id, motivo.value))
  if (!fatto) return
  daAnnullare.value = null
  motivo.value = ''
  await carica()
  emit('cambiate')
}

const giorno = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
</script>

<template>
  <section class="mt-5">
    <h3 class="h6">Quote di chi non è in anagrafica</h3>
    <p class="form-text mt-0">
      Già incassate, dopo l'evento: contano tra le quote e i partecipanti dell'evento ed entrano in
      prima nota. La ricevuta la scarichi e la inoltri tu.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <ul v-if="quote.length" class="list-group mb-3">
      <li v-for="q in quote" :key="q.id" class="list-group-item small">
        <div class="d-flex flex-wrap align-items-center gap-3">
          <span class="flex-grow-1" :class="{ 'text-decoration-line-through fg-2': q.annullato }">
            {{ q.versato_da }} · {{ euro(q.importo) }} · {{ q.metodo_nome }} del
            {{ giorno(q.data) }}
            <span class="fg-2">· ricevuta n. {{ q.numero }}</span>
          </span>
          <span v-if="q.annullato" class="badge theme-secondary">Annullata</span>
          <a :href="ricevutaPdf(q.id)" class="btn btn-sm btn-outline theme-primary">Ricevuta</a>
          <button
            v-if="q.puo_annullare && daAnnullare !== q.id"
            type="button"
            class="btn btn-sm btn-link"
            @click="daAnnullare = q.id"
          >
            Annulla
          </button>
        </div>
        <p v-if="q.annullato && q.motivo_annullamento" class="fg-2 mb-0 mt-1">
          {{ q.motivo_annullamento }}
        </p>
        <form
          v-if="daAnnullare === q.id"
          class="d-flex flex-wrap align-items-end gap-3 mt-3"
          @submit.prevent="annulla(q.id)"
        >
          <div class="flex-grow-1">
            <label class="form-label small" :for="`motivo-esterna-${q.id}`">Motivo</label>
            <input
              :id="`motivo-esterna-${q.id}`"
              v-model="motivo"
              class="form-control form-control-sm"
              required
            />
          </div>
          <button type="submit" class="btn btn-sm btn-solid theme-danger" :disabled="inCorso">
            Annulla la quota
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="daAnnullare = null">
            Lascia
          </button>
        </form>
      </li>
    </ul>
    <button
      v-if="!nuova.aperto"
      type="button"
      class="btn btn-sm btn-outline theme-primary"
      @click="nuova.aperto = true"
    >
      Aggiungi una quota
    </button>
    <form v-else class="row g-3" @submit.prevent="aggiungi">
      <div class="col-12 md:col-6">
        <label class="form-label small" for="esterna-nome">Nome e cognome</label>
        <input
          id="esterna-nome"
          v-model="nuova.nome"
          class="form-control form-control-sm"
          autocomplete="off"
          required
        />
      </div>
      <div class="col-6 md:col-3">
        <label class="form-label small" for="esterna-importo">Importo</label>
        <CampoImporto id="esterna-importo" v-model="nuova.importo" min="0.01" required />
      </div>
      <div class="col-6 md:col-3">
        <label class="form-label small" for="esterna-data">Pagata il</label>
        <input
          id="esterna-data"
          v-model="nuova.data"
          type="date"
          :max="oggi()"
          class="form-control form-control-sm"
          required
        />
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" for="esterna-metodo">Come</label>
        <select id="esterna-metodo" v-model="nuova.metodo" class="form-control form-control-sm">
          <option value="CONTANTI">Contanti</option>
          <option value="BONIFICO">Bonifico</option>
          <option value="CARTA">Carta o POS</option>
          <option value="PAYPAL">PayPal</option>
          <option value="ALTRO">Altro</option>
        </select>
      </div>
      <div class="col-12 d-flex gap-3">
        <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
          Registra e fai la ricevuta
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="nuova.aperto = false">
          Annulla
        </button>
      </div>
    </form>
  </section>
</template>
