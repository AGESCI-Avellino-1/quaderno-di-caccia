<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import { api, euro, type CollegamentoPaypal, type PaypalDaControllare } from '@/api/qdc'
import Icona from '@/components/Icona.vue'
import { useErrore } from '@/composables/useErrore'
import { inImpersonazione } from '@/sicurezza/impersonazione'

// The group's PayPal account (DEC-533). The credentials are written once: the server never
// gives them back. Below, for who manages the fees, the payments to look into.
const props = defineProps<{ gestisceQuote: boolean }>()
const emit = defineEmits<{ cambiato: [] }>()
const { errore, inCorso, esegui } = useErrore()
const stato = ref<CollegamentoPaypal | null>(null)
const daControllare = ref<PaypalDaControllare[]>([])
const aperto = ref(false)
const scollego = ref(false)
const sistemo = ref<{ riferimento: string; rimborsa: boolean } | null>(null)
const esito = ref('')
const campi = reactive({ ambiente: 'REALE' as 'REALE' | 'PROVA', client_id: '', segreto: '' })
const comeUnAltro = inImpersonazione()

async function caricaElenco() {
  if (!props.gestisceQuote) return
  daControllare.value = (await esegui(() => api.paypalDaControllare())) ?? []
}

onMounted(async () => {
  stato.value = (await esegui(() => api.collegamentoPaypal())) ?? null
  await caricaElenco()
})

function apri() {
  Object.assign(campi, {
    ambiente: stato.value?.ambiente || 'REALE',
    client_id: stato.value?.client_id ?? '',
    segreto: '',
  })
  esito.value = ''
  aperto.value = true
}

async function collega() {
  const nuovo = await esegui(() => api.collegaPaypal({ ...campi }))
  if (!nuovo) return
  campi.segreto = ''
  aperto.value = false
  stato.value = nuovo
  esito.value = nuovo.conto_paypal_creato
    ? 'PayPal collegato. Ho creato in prima nota il conto PayPal, con saldo zero da oggi: se il ' +
      'conto ha già dei soldi, correggi il saldo iniziale nella Prima nota.'
    : "PayPal collegato: da ora le famiglie pagano dall'app."
  emit('cambiato')
}

async function scollega() {
  const nuovo = await esegui(() => api.scollegaPaypal())
  scollego.value = false
  if (!nuovo) return
  stato.value = nuovo
  esito.value = "PayPal scollegato: le famiglie non pagano più dall'app."
  emit('cambiato')
  await caricaElenco()
}

async function sistema() {
  const s = sistemo.value
  if (!s) return
  const fatto = await esegui(() => api.sistemaPaypal(s.riferimento, s.rimborsa))
  if (!fatto) return
  sistemo.value = null
  esito.value = !s.rimborsa
    ? 'Pagamento segnato come sistemato.'
    : fatto.stato === 'SISTEMATO'
      ? 'Soldi restituiti su PayPal.'
      : "Restituzione chiesta a PayPal: l'app controlla da sola quando si conclude."
  await caricaElenco()
}

const data = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
</script>

<template>
  <section class="mb-7">
    <h2 class="h5 d-flex align-items-center gap-3"><Icona nome="paypal" /> PayPal nell'app</h2>
    <p class="small fg-2">
      Con un conto PayPal Business collegato, le famiglie pagano le quote dall'app: pagamento,
      ricevuta e prima nota si registrano da soli.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <div v-if="stato" class="card card-body">
      <div class="d-flex flex-wrap align-items-center gap-3">
        <span class="badge" :class="stato.collegato ? 'theme-success' : 'theme-secondary'">
          {{ stato.collegato ? 'Collegato' : 'Non collegato' }}
        </span>
        <span v-if="stato.collegato && stato.ambiente === 'PROVA'" class="badge theme-warning"
          >Ambiente di prova</span
        >
        <span v-if="stato.collegato_il" class="small fg-2">dal {{ data(stato.collegato_il) }}</span>
      </div>
      <p v-if="stato.collegato && !stato.avvisi_attivi" class="small mb-0 mt-3">
        PayPal non può avvisare l'app da solo, perché questo indirizzo non è raggiungibile da
        internet: l'app controlla i pagamenti ogni quarto d'ora.
      </p>
      <form v-if="aperto" class="row g-3 mt-1" autocomplete="off" @submit.prevent="collega">
        <div v-if="stato.prova_consentita" class="col-12 md:col-6">
          <label class="form-label small mb-0" for="paypal-ambiente">Ambiente</label>
          <select
            id="paypal-ambiente"
            v-model="campi.ambiente"
            class="form-control form-control-sm"
          >
            <option value="REALE">Reale</option>
            <option value="PROVA">Di prova, con soldi finti</option>
          </select>
        </div>
        <div class="col-12">
          <label class="form-label small mb-0" for="paypal-client">Client ID</label>
          <input
            id="paypal-client"
            v-model="campi.client_id"
            class="form-control form-control-sm"
            autocomplete="off"
            required
          />
        </div>
        <div class="col-12">
          <label class="form-label small mb-0" for="paypal-segreto">Secret</label>
          <input
            id="paypal-segreto"
            v-model="campi.segreto"
            type="password"
            class="form-control form-control-sm"
            autocomplete="new-password"
            required
          />
          <div class="form-text">
            Client ID e secret si trovano su developer.paypal.com, nell'app creata per il gruppo. Il
            secret si salva cifrato e nessuno può più rileggerlo da qui.
          </div>
        </div>
        <div class="col-12 d-flex flex-wrap gap-3">
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Prova e collega
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="aperto = false">Annulla</button>
        </div>
      </form>
      <div v-else-if="scollego" class="mt-3">
        <p class="small">
          Le famiglie non potranno più pagare dall'app, e i pagamenti già fatti non si potranno più
          restituire su PayPal da qui. Quelli in corso andranno controllati a mano.
        </p>
        <button
          type="button"
          class="btn btn-sm btn-solid theme-danger"
          :disabled="inCorso"
          @click="scollega"
        >
          Sì, scollega PayPal
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="scollego = false">
          Lascia collegato
        </button>
      </div>
      <div v-else-if="!comeUnAltro" class="d-flex flex-wrap gap-3 mt-3">
        <button type="button" class="btn btn-sm btn-outline theme-primary" @click="apri">
          {{ stato.collegato ? 'Cambia le credenziali' : 'Collega PayPal' }}
        </button>
        <button
          v-if="stato.collegato"
          type="button"
          class="btn btn-sm btn-link"
          @click="scollego = true"
        >
          Scollega
        </button>
      </div>
    </div>

    <template v-if="daControllare.length">
      <h3 class="h6 mt-5">Pagamenti da controllare</h3>
      <ul class="list-group">
        <li v-for="p in daControllare" :key="p.riferimento" class="list-group-item">
          <div class="d-flex flex-wrap align-items-center gap-3">
            <strong>{{ euro(p.totale) }}</strong>
            <span>{{ p.persone.join(', ') }}, {{ data(p.del_giorno) }}</span>
            <span
              class="badge"
              :class="p.stato === 'DA_SISTEMARE' ? 'theme-danger' : 'theme-warning'"
              >{{ p.stato_nome }}</span
            >
          </div>
          <div v-if="p.problema" class="small">{{ p.problema }}</div>
          <div class="small fg-2">Codice PayPal {{ p.codice }}</div>
          <template v-if="p.stato === 'DA_SISTEMARE' && !comeUnAltro">
            <div v-if="sistemo?.riferimento === p.riferimento" class="mt-1">
              <p class="small mb-1">
                {{
                  sistemo.rimborsa
                    ? `Tornano a chi ha pagato ${euro(p.totale)}, compresa la quota per i costi di PayPal.`
                    : "Conferma se l'hai registrato a mano o restituito dal sito di PayPal."
                }}
              </p>
              <button
                type="button"
                class="btn btn-sm btn-solid theme-primary"
                :disabled="inCorso"
                @click="sistema"
              >
                {{ sistemo.rimborsa ? 'Sì, restituisci tutto' : 'Sì, è sistemato' }}
              </button>
              <button type="button" class="btn btn-sm btn-link" @click="sistemo = null">
                Annulla
              </button>
            </div>
            <div v-else class="d-flex flex-wrap gap-3 mt-1">
              <button
                v-if="p.si_rimborsa"
                type="button"
                class="btn btn-sm btn-outline theme-primary"
                @click="sistemo = { riferimento: p.riferimento, rimborsa: true }"
              >
                Restituisci su PayPal
              </button>
              <button
                type="button"
                class="btn btn-sm btn-link"
                @click="sistemo = { riferimento: p.riferimento, rimborsa: false }"
              >
                L'ho sistemato a mano
              </button>
            </div>
          </template>
        </li>
      </ul>
    </template>
  </section>
</template>
