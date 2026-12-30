<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import {
  api,
  euro,
  totaleRicevuta,
  PERCORSO_PAGAMENTI,
  ricevutaPdf,
  type Cassa,
  type MetodoPagamento,
  type StimaPaypal,
  type Pagamento,
  type Quota,
  type QuotePersona,
} from '@/api/qdc'
import CampoImporto from '@/components/CampoImporto.vue'
import CopiaLocale from '@/components/CopiaLocale.vue'
import ElencoCrediti from '@/components/ElencoCrediti.vue'
import RinunciaEvento from '@/components/RinunciaEvento.vue'
import { useErrore } from '@/composables/useErrore'
import { leggiConCache } from '@/offline/cache'
import { scrivi } from '@/offline/outbox'

// Fees of one member for the current associative year (DEC-80…DEC-84, DEC-92). The
// backend answers 404 to whoever may not see them, and leaves the agevolazione out for
// an R/S treasurer. Fees are cached for offline use; a payment recorded offline waits in
// the queue and gets its receipt number when it reaches the server (DEC-96).
const props = defineProps<{ id: number }>()
const { errore, inCorso, esegui } = useErrore()
const dati = ref<QuotePersona | null>(null)
const copiaDel = ref<string | null>(null)
const pagamenti = ref<Pagamento[]>([])
// Cash boxes the user may record on; empty = the default box (unit cash or the bank).
const casse = ref<Cassa[]>([])
const esito = ref('')

const oggi = () => new Date().toLocaleDateString('sv')
const modulo = reactive({
  aperto: false,
  data: oggi(),
  metodo: 'CONTANTI' as MetodoPagamento,
  versato_da: '',
  note: '',
  cassa_id: null as number | null,
  importi: {} as Record<number, string>,
  // PayPal (DEC-459): the extra the family paid, what PayPal credited, the estimate used.
  quota_paypal: '',
  accreditato: '',
  usa_stima: false,
})
const agevolazione = reactive({ quota: 0, importo: '', decisa_il: oggi(), nota: '' })
const annullamento = reactive({ tipo: '' as '' | 'quota' | 'pagamento', id: 0, motivo: '' })

async function carica(id: number) {
  try {
    const letto = await leggiConCache(`quote:${id}`, () => api.quotePersona(id))
    dati.value = letto.dati
    copiaDel.value = letto.copiaDel
  } catch {
    dati.value = null
    return
  }
  try {
    pagamenti.value = await api.pagamentiPersona(id)
  } catch {
    pagamenti.value = [] // offline: the payments list needs the network
  }
  if (dati.value?.puo_registrare) {
    try {
      casse.value = (await leggiConCache('casse', () => api.casse())).dati.filter(
        (c) => c.puo_registrare && c.attiva,
      )
    } catch {
      casse.value = []
    }
  }
}
watch(() => props.id, carica, { immediate: true })

const aperte = computed(() =>
  [...(dati.value?.quote ?? []), ...(dati.value?.famiglia ?? [])].filter(
    (q) => !q.annullata && Number(q.residuo) > 0,
  ),
)
const totale = computed(() =>
  Object.values(modulo.importi).reduce((somma, v) => somma + (Number(v) || 0), 0),
)
// A fee the family reported paid, waiting for the check (DEC-464): registering it here
// is allowed, the report is then closed with «Collega».
const sceltaInVerifica = computed(() =>
  aperte.value.some((q) => q.in_verifica && q.id in modulo.importi),
)
// An R/S treasurer sees what is paid and what is left, never the amounts (DEC-586).
const conImporti = computed(() => dati.value?.quote.every((q) => q.dovuto !== null) ?? true)
const scaduta = (q: Quota) => Number(q.residuo) > 0 && q.scadenza < oggi()
const data = (iso: string) => new Date(iso).toLocaleDateString('it-IT')

// PayPal's estimate for the fees chosen (DEC-459), online only: offline the capo writes them.
const stima = ref<StimaPaypal | null>(null)
watch(
  () => [modulo.metodo, totale.value] as const,
  async ([metodo, importo]) => {
    stima.value = null
    modulo.usa_stima = false
    if (metodo !== 'PAYPAL' || importo <= 0) return
    try {
      stima.value = await api.stimaPaypal(importo)
      modulo.quota_paypal = stima.value.quota_paypal
    } catch {
      stima.value = null
    }
  },
)
watch(
  () => modulo.usa_stima,
  (usa) => {
    if (usa && stima.value) {
      modulo.quota_paypal = stima.value.quota_paypal
      modulo.accreditato = stima.value.accreditato
    }
  },
)

function apriPagamento() {
  modulo.aperto = true
  modulo.data = oggi()
  modulo.note = ''
  modulo.cassa_id = null
  modulo.importi = {}
  modulo.quota_paypal = ''
  modulo.accreditato = ''
  modulo.usa_stima = false
  esito.value = ''
}

function scegli(q: Quota, scelta: boolean) {
  if (scelta) modulo.importi[q.id] = q.residuo
  else delete modulo.importi[q.id]
}

async function registra() {
  const righe = Object.entries(modulo.importi)
    .filter(([, importo]) => Number(importo) > 0)
    .map(([quota, importo]) => ({ quota_id: Number(quota), importo: Number(importo).toFixed(2) }))
  const risultato = await esegui(() =>
    scrivi({
      metodo: 'POST',
      percorso: PERCORSO_PAGAMENTI,
      corpo: {
        data: modulo.data,
        metodo: modulo.metodo,
        versato_da: modulo.versato_da,
        note: modulo.note,
        righe,
        cassa_id: modulo.cassa_id,
        ...(modulo.metodo === 'PAYPAL'
          ? {
              quota_paypal: modulo.quota_paypal ? Number(modulo.quota_paypal).toFixed(2) : null,
              accreditato: modulo.accreditato ? Number(modulo.accreditato).toFixed(2) : null,
            }
          : {}),
      },
      // Stored in clear in the queue: no names.
      descrizione: `Pagamento di ${euro(totale.value)} (scheda n. ${props.id})`,
    }),
  )
  if (!risultato) return
  modulo.aperto = false
  esito.value = risultato.inCoda
    ? 'Pagamento salvato su questo dispositivo: sarà registrato, con la sua ricevuta, appena torna la rete.'
    : 'Pagamento registrato: la ricevuta è partita per email.'
  if (!risultato.inCoda) await carica(props.id)
}

function apriAgevolazione(q: Quota) {
  Object.assign(agevolazione, {
    quota: q.id,
    importo: q.agevolazione?.importo ?? '',
    decisa_il: q.agevolazione?.decisa_il ?? oggi(),
    nota: q.agevolazione?.nota ?? '',
  })
}

async function salvaAgevolazione() {
  const fatto = await esegui(() =>
    api.agevola(agevolazione.quota, {
      importo: Number(agevolazione.importo).toFixed(2),
      decisa_il: agevolazione.decisa_il,
      nota: agevolazione.nota,
    }),
  )
  if (!fatto) return
  agevolazione.quota = 0
  await carica(props.id)
}

async function togliAgevolazione() {
  if (!(await esegui(() => api.togliAgevolazione(agevolazione.quota)))) return
  agevolazione.quota = 0
  await carica(props.id)
}

async function annulla() {
  const { tipo, id, motivo } = annullamento
  const fatto = await esegui<unknown>(() =>
    tipo === 'quota' ? api.annullaQuota(id, motivo) : api.annullaPagamento(id, motivo),
  )
  if (!fatto) return
  annullamento.tipo = ''
  await carica(props.id)
}

// Money of a paid fee given back to the family (DEC-472): online only, the money leaves.
const restituzione = reactive({
  pagamento: 0,
  quota_id: 0,
  importo: '',
  data: oggi(),
  motivo: '',
  cassa_id: null as number | null,
  su_paypal: false,
})
// For a payment made in the app: asked of PayPal, already given back on PayPal's site (out of
// the PayPal account, PayPal not asked again, DEC-538) or from another cash.
const comeRestituire = ref<'paypal' | 'sito' | 'cassa'>('cassa')
watch(comeRestituire, (come) => {
  restituzione.su_paypal = come === 'paypal'
  restituzione.cassa_id = null
})
// What can still be given back: not what is already on its way on PayPal (DEC-533).
const restituibile = (r: Pagamento['righe'][number]) =>
  Number(r.importo) - Number(r.restituito ?? 0) - Number(r.in_restituzione ?? 0)
function apriRestituzione(p: Pagamento, r: Pagamento['righe'][number]) {
  Object.assign(restituzione, {
    pagamento: p.id,
    quota_id: r.quota_id,
    importo: String(restituibile(r)),
    data: oggi(),
    motivo: '',
    cassa_id: null,
    su_paypal: !!p.dall_app,
  })
  comeRestituire.value = p.dall_app ? 'paypal' : 'cassa'
}
async function restituisci() {
  const { pagamento, ...corpo } = restituzione
  const fatto = await esegui(() => api.restituisciQuota(pagamento, corpo))
  if (!fatto) return
  restituzione.pagamento = 0
  const inAttesa = fatto.righe?.some(
    (r) => r.quota_id === corpo.quota_id && Number(r.in_restituzione),
  )
  esito.value = inAttesa
    ? "Restituzione chiesta a PayPal: quando la conferma, l'app la registra e avvisa la famiglia."
    : "Quota restituita: la famiglia riceve un'email."
  await carica(props.id)
}

// A credit born, used or given back (DEC-553): fees and payments change with it.
async function fattoSuiCrediti(messaggio: string) {
  esito.value = messaggio
  await carica(props.id)
}

async function reinvia(id: number) {
  if (await esegui(() => api.reinviaRicevuta(id))) esito.value = 'Ricevuta inviata di nuovo.'
}
</script>

<template>
  <section v-if="dati" class="card card-body mb-5">
    <div class="d-flex flex-wrap align-items-baseline gap-3 mb-3">
      <h2 class="h5 mb-0">Quote</h2>
      <CopiaLocale :del="copiaDel" />
    </div>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <p v-if="!dati.quote.length" class="fg-2 mb-0">Nessuna quota per quest'anno.</p>

    <div v-else class="table-responsive">
      <table class="table table-sm align-middle">
        <thead>
          <tr>
            <th>Quota</th>
            <!-- On a phone the due date goes under the fee and the amount before
                 discounts is left out: the table fits the screen. -->
            <th class="d-none md:d-table-cell">Scadenza</th>
            <template v-if="conImporti">
              <th class="d-none md:d-table-cell text-end">Importo</th>
              <th class="text-end">Da pagare</th>
            </template>
            <th v-else class="text-end">Pagato</th>
            <th class="text-end">Resta</th>
            <th v-if="dati.puo_gestire || dati.puo_agevolare"></th>
          </tr>
        </thead>
        <tbody>
          <template v-for="q in dati.quote" :key="q.id">
            <tr :class="{ 'fg-2': q.annullata }">
              <td>
                <span :class="{ 'text-decoration-line-through': q.annullata }">{{
                  q.descrizione
                }}</span>
                <span v-if="q.arretrata" class="badge theme-warning ms-1">anno precedente</span>
                <span v-if="q.in_verifica" class="badge theme-warning ms-1">in verifica</span>
                <div class="small md:d-none" :class="{ 'fg-danger': scaduta(q) }">
                  Entro il {{ data(q.scadenza) }}
                </div>
                <div v-if="Number(q.sconto)" class="small fg-2">
                  Sconto famiglia {{ euro(q.sconto!) }}
                </div>
                <div v-if="q.agevolazione" class="small fg-2">
                  Agevolazione {{ euro(q.agevolazione.importo) }}
                  <template v-if="q.agevolazione.nota"> · {{ q.agevolazione.nota }}</template>
                </div>
                <div v-if="q.annullata" class="small">
                  Annullata<template v-if="q.motivo_annullamento"
                    >: {{ q.motivo_annullamento }}</template
                  >
                </div>
              </td>
              <td class="d-none md:d-table-cell" :class="{ 'fg-danger': scaduta(q) }">
                {{ data(q.scadenza) }}
              </td>
              <template v-if="conImporti">
                <td class="d-none md:d-table-cell text-end">{{ euro(q.importo!) }}</td>
                <td class="text-end">{{ euro(q.dovuto!) }}</td>
              </template>
              <td v-else class="text-end">{{ euro(q.pagato) }}</td>
              <td class="text-end">
                <strong v-if="Number(q.residuo) > 0">{{ euro(q.residuo) }}</strong>
                <span v-else-if="!q.annullata" class="badge theme-success">Pagata</span>
              </td>
              <td v-if="dati.puo_gestire || dati.puo_agevolare" class="text-end text-nowrap">
                <button
                  v-if="dati.puo_agevolare && !q.annullata"
                  type="button"
                  class="btn btn-sm btn-link"
                  @click="apriAgevolazione(q)"
                >
                  Agevolazione
                </button>
                <button
                  v-if="dati.puo_gestire && !q.annullata && Number(q.pagato) === 0"
                  type="button"
                  class="btn btn-sm btn-link"
                  @click="Object.assign(annullamento, { tipo: 'quota', id: q.id, motivo: '' })"
                >
                  Annulla
                </button>
              </td>
            </tr>
            <tr v-if="agevolazione.quota === q.id">
              <td colspan="6">
                <form
                  class="d-flex flex-wrap align-items-end gap-3"
                  @submit.prevent="salvaAgevolazione"
                >
                  <div>
                    <label class="form-label small" for="agev-importo">Importo coperto</label>
                    <CampoImporto
                      id="agev-importo"
                      v-model="agevolazione.importo"
                      min="0.01"
                      required
                    />
                  </div>
                  <div>
                    <label class="form-label small" for="agev-data">Decisa dalla Co.Ca. il</label>
                    <input
                      id="agev-data"
                      v-model="agevolazione.decisa_il"
                      type="date"
                      class="form-control form-control-sm"
                      required
                    />
                  </div>
                  <div class="flex-grow-1">
                    <label class="form-label small" for="agev-nota">
                      Nota (la vedono solo i capi)
                    </label>
                    <input
                      id="agev-nota"
                      v-model="agevolazione.nota"
                      class="form-control form-control-sm"
                    />
                  </div>
                  <button
                    type="submit"
                    class="btn btn-sm btn-solid theme-primary"
                    :disabled="inCorso"
                  >
                    Salva
                  </button>
                  <button
                    v-if="q.agevolazione"
                    type="button"
                    class="btn btn-sm btn-outline theme-danger"
                    @click="togliAgevolazione"
                  >
                    Togli
                  </button>
                  <button type="button" class="btn btn-sm btn-link" @click="agevolazione.quota = 0">
                    Chiudi
                  </button>
                </form>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <form
      v-if="annullamento.tipo"
      class="d-flex flex-wrap align-items-end gap-3 mb-3"
      @submit.prevent="annulla"
    >
      <div class="flex-grow-1">
        <label class="form-label small" for="motivo-annullamento">
          Perché annulli {{ annullamento.tipo === 'quota' ? 'la quota' : 'il pagamento' }}?
        </label>
        <input
          id="motivo-annullamento"
          v-model="annullamento.motivo"
          class="form-control form-control-sm"
          required
        />
      </div>
      <button type="submit" class="btn btn-sm btn-solid theme-danger" :disabled="inCorso">
        Annulla {{ annullamento.tipo === 'quota' ? 'la quota' : 'il pagamento' }}
      </button>
      <button type="button" class="btn btn-sm btn-link" @click="annullamento.tipo = ''">
        Lascia stare
      </button>
    </form>

    <template v-if="dati.puo_registrare && aperte.length">
      <button
        v-if="!modulo.aperto"
        type="button"
        class="btn btn-sm btn-solid theme-primary align-self-start"
        @click="apriPagamento"
      >
        Registra un pagamento
      </button>
      <form v-else class="border rounded p-5" @submit.prevent="registra">
        <h3 class="h6">Pagamento ricevuto</h3>
        <p class="form-text">
          Scegli le quote che paga e quanto per ciascuna: si può pagare anche solo una parte.
          Compaiono anche le quote aperte di fratelli e genitori.
        </p>
        <div v-for="q in aperte" :key="q.id" class="d-flex flex-wrap align-items-center gap-3 mb-3">
          <div class="form-field mb-0 flex-grow-1">
            <input
              :id="`paga-${q.id}`"
              type="checkbox"
              class="check"
              :checked="q.id in modulo.importi"
              @change="scegli(q, ($event.target as HTMLInputElement).checked)"
            />
            <label :for="`paga-${q.id}`">
              {{ q.persona }} · {{ q.descrizione }}
              <span class="fg-2 small">(resta {{ euro(q.residuo) }})</span>
              <span v-if="q.in_verifica" class="badge theme-warning ms-1">in verifica</span>
            </label>
          </div>
          <CampoImporto
            v-if="q.id in modulo.importi"
            v-model="modulo.importi[q.id]"
            min="0.01"
            :max="q.residuo"
            class="w-auto"
            :aria-label="`Importo per ${q.descrizione}`"
            required
          />
        </div>
        <div v-if="sceltaInVerifica" class="alert theme-warning small" role="status">
          <div>
            La famiglia ha già segnalato il pagamento di una quota scelta: confermalo da
            <RouterLink to="/pagamenti-da-verificare">Pagamenti da verificare</RouterLink>. Se lo
            registri qui, lì la segnalazione si chiude con «Collega».
          </div>
        </div>
        <div class="row g-3">
          <div class="md:col-4">
            <label class="form-label small" for="paga-data">Data</label>
            <input
              id="paga-data"
              v-model="modulo.data"
              type="date"
              :max="oggi()"
              class="form-control form-control-sm"
              required
            />
          </div>
          <div class="md:col-4">
            <label class="form-label small" for="paga-metodo">Come</label>
            <select id="paga-metodo" v-model="modulo.metodo" class="form-control form-control-sm">
              <option value="CONTANTI">Contanti</option>
              <option value="BONIFICO">Bonifico</option>
              <option value="CARTA">Carta o POS</option>
              <option value="PAYPAL">PayPal</option>
              <option value="ALTRO">Altro</option>
            </select>
          </div>
          <div class="md:col-4">
            <label class="form-label small" for="paga-chi">Chi ha pagato</label>
            <!-- The parents and guardians proposed, any other name may be written (DEC-459). -->
            <input
              id="paga-chi"
              v-model="modulo.versato_da"
              class="form-control form-control-sm"
              placeholder="Nome e cognome, per la ricevuta"
              list="paga-chi-proposte"
              autocomplete="off"
              required
            />
            <datalist id="paga-chi-proposte">
              <option v-for="nome in dati?.pagatori ?? []" :key="nome" :value="nome" />
            </datalist>
          </div>
          <div v-if="casse.length" class="col-12">
            <label class="form-label small" for="paga-cassa">In quale cassa entrano</label>
            <select id="paga-cassa" v-model="modulo.cassa_id" class="form-control form-control-sm">
              <option :value="null">
                Automatica: contanti nella cassa dell'unità, il resto nel conto
              </option>
              <option v-for="c in casse" :key="c.id" :value="c.id">{{ c.nome }}</option>
            </select>
          </div>
          <!-- PayPal (DEC-459): the extra and PayPal's fee go to the PayPal account, never on
               the receipt nor to the family, whose fees stay paid in full. -->
          <template v-if="modulo.metodo === 'PAYPAL'">
            <div class="md:col-6">
              <label class="form-label small" for="paga-quota-paypal">
                Quota PayPal pagata in più dalla famiglia
              </label>
              <input
                id="paga-quota-paypal"
                v-model="modulo.quota_paypal"
                type="number"
                min="0"
                step="0.01"
                class="form-control form-control-sm"
                :disabled="modulo.usa_stima"
              />
            </div>
            <div class="md:col-6">
              <label class="form-label small" for="paga-accreditato">
                Accreditato da PayPal (dalla mail, facoltativo)
              </label>
              <input
                id="paga-accreditato"
                v-model="modulo.accreditato"
                type="number"
                min="0"
                step="0.01"
                class="form-control form-control-sm"
                :disabled="modulo.usa_stima"
              />
            </div>
            <div v-if="stima" class="col-12" data-stima-paypal>
              <p class="small fg-2 mb-1">
                Stima: la famiglia paga {{ euro(stima.totale) }}, PayPal trattiene
                {{ euro(stima.commissione) }} e accredita {{ euro(stima.accreditato) }}.
              </p>
              <div class="form-field mb-0">
                <input
                  id="paga-usa-stima"
                  v-model="modulo.usa_stima"
                  type="checkbox"
                  class="check"
                />
                <label for="paga-usa-stima">Usa questi valori</label>
              </div>
            </div>
          </template>
          <div class="col-12">
            <label class="form-label small" for="paga-note">Note (vanno sulla ricevuta)</label>
            <input id="paga-note" v-model="modulo.note" class="form-control form-control-sm" />
          </div>
        </div>
        <div class="d-flex flex-wrap align-items-center gap-3 mt-3">
          <button
            type="submit"
            class="btn btn-sm btn-solid theme-primary"
            :disabled="inCorso || totale <= 0"
          >
            Registra {{ euro(totale) }}
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="modulo.aperto = false">
            Annulla
          </button>
        </div>
      </form>
    </template>

    <RinunciaEvento
      v-if="dati.rinunce?.length"
      :persona="id"
      :rinunce="dati.rinunce"
      :casse="casse"
      @fatto="fattoSuiCrediti"
    />
    <template v-if="dati.crediti?.length">
      <h3 class="h6 mt-5">Crediti della famiglia</h3>
      <ElencoCrediti :crediti="dati.crediti" :casse="casse" @fatto="fattoSuiCrediti" />
    </template>

    <template v-if="pagamenti.length">
      <h3 class="h6 mt-5">Pagamenti</h3>
      <ul class="list-group">
        <li v-for="p in pagamenti" :key="p.id" class="list-group-item">
          <div class="d-flex flex-wrap align-items-baseline gap-3">
            <strong :class="{ 'text-decoration-line-through': p.annullato }"
              >Ricevuta {{ p.numero }}</strong
            >
            <span>{{ data(p.data) }} · {{ euro(totaleRicevuta(p)) }} · {{ p.metodo_nome }}</span>
            <a v-if="!p.altre_quote" :href="ricevutaPdf(p.id)" class="small">Scarica</a>
            <button
              v-if="dati.puo_registrare && !p.annullato && !p.altre_quote"
              type="button"
              class="btn btn-sm btn-link"
              @click="reinvia(p.id)"
            >
              Invia di nuovo
            </button>
            <button
              v-if="p.puo_annullare"
              type="button"
              class="btn btn-sm btn-link"
              @click="Object.assign(annullamento, { tipo: 'pagamento', id: p.id, motivo: '' })"
            >
              Annulla
            </button>
          </div>
          <div class="small fg-2">
            Versato da {{ p.versato_da }}
            <template v-if="p.registrato_da"> · registrato da {{ p.registrato_da }}</template>
          </div>
          <div v-for="r in p.righe" :key="r.quota_id" class="small">
            {{ r.persona }} · {{ r.descrizione }}: {{ euro(r.importo)
            }}<template v-if="Number(r.restituito)">, restituiti {{ euro(r.restituito!) }}</template
            ><template v-if="Number(r.in_restituzione)"
              >, {{ euro(r.in_restituzione!) }} in restituzione su PayPal</template
            >
            <button
              v-if="p.puo_restituire && restituibile(r) > 0"
              type="button"
              class="btn btn-sm btn-link py-0"
              @click="apriRestituzione(p, r)"
            >
              Restituisci
            </button>
            <form
              v-if="restituzione.pagamento === p.id && restituzione.quota_id === r.quota_id"
              class="row g-3 align-items-end mt-1 mb-3"
              @submit.prevent="restituisci"
            >
              <div class="col-6 md:col-2">
                <label class="form-label small" :for="`rest-importo-${p.id}`">Importo</label>
                <CampoImporto
                  :id="`rest-importo-${p.id}`"
                  v-model="restituzione.importo"
                  min="0.01"
                  :max="String(restituibile(r))"
                />
              </div>
              <div v-if="p.dall_app" class="col-12 md:col-4">
                <label class="form-label small" :for="`rest-come-${p.id}`">Come</label>
                <select
                  :id="`rest-come-${p.id}`"
                  v-model="comeRestituire"
                  class="form-control form-control-sm"
                >
                  <option value="paypal">Su PayPal, a chi ha pagato</option>
                  <option value="sito">Già restituita dal sito di PayPal</option>
                  <option value="cassa">Da un'altra cassa</option>
                </select>
              </div>
              <div v-if="!restituzione.su_paypal" class="col-6 md:col-3">
                <label class="form-label small" :for="`rest-data-${p.id}`">Restituita il</label>
                <input
                  :id="`rest-data-${p.id}`"
                  v-model="restituzione.data"
                  type="date"
                  class="form-control form-control-sm"
                  :max="oggi()"
                  required
                />
              </div>
              <div class="col-12 md:col-4">
                <label class="form-label small" :for="`rest-motivo-${p.id}`">Motivo</label>
                <input
                  :id="`rest-motivo-${p.id}`"
                  v-model="restituzione.motivo"
                  class="form-control form-control-sm"
                  maxlength="300"
                  required
                />
              </div>
              <div
                v-if="casse.length && !restituzione.su_paypal && comeRestituire !== 'sito'"
                class="col-12 md:col-3"
              >
                <label class="form-label small" :for="`rest-cassa-${p.id}`">Da quale cassa</label>
                <select
                  :id="`rest-cassa-${p.id}`"
                  v-model="restituzione.cassa_id"
                  class="form-control form-control-sm"
                >
                  <option :value="null">Quella dell'incasso</option>
                  <option v-for="c in casse" :key="c.id" :value="c.id">{{ c.nome }}</option>
                </select>
              </div>
              <div class="col-12 d-flex gap-3">
                <button
                  type="submit"
                  class="btn btn-sm btn-solid theme-primary"
                  :disabled="inCorso"
                >
                  Restituisci
                </button>
                <button
                  type="button"
                  class="btn btn-sm btn-link"
                  @click="restituzione.pagamento = 0"
                >
                  Lascia stare
                </button>
              </div>
              <div class="col-12 form-text">
                I soldi tornano davvero alla famiglia: la quota torna da pagare per questa parte, in
                prima nota l'incasso si riduce dal giorno della restituzione. Per un errore di
                registrazione, annulla invece il pagamento.
                <template v-if="restituzione.su_paypal">
                  Torna solo la quota, non quanto la famiglia ha aggiunto per i costi di PayPal.
                </template>
              </div>
            </form>
          </div>
          <div v-if="Number(p.costi_paypal)" class="small">
            Costi di PayPal: {{ euro(p.costi_paypal!) }}
          </div>
          <div v-if="p.altre_quote" class="small fg-2">
            La ricevuta paga anche quote di altre persone, che non puoi vedere.
          </div>
          <div v-if="p.annullato" class="small">
            Annullato<template v-if="p.motivo_annullamento">: {{ p.motivo_annullamento }}</template>
          </div>
        </li>
      </ul>
    </template>
  </section>
</template>
