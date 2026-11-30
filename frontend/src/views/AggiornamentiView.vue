<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

import { passkey } from '@/api/allauth'
import { ErroreApi } from '@/api/http'
import { api, type Aggiornamenti, type RiautenticazioneServer } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { appInstallata } from '@/pwa/installazione'

// Updating the server from the administration (DEC-446), as Plancia does: the technical
// administrator only, from a browser tab only (the installed app could be the one being
// replaced). The latest release is read only with «Controlla ora»; «Aggiorna» goes only to
// it, after confirming one's identity; the server runs the update and the page follows it,
// also while the app does not answer.
const { errore, inCorso, esegui } = useErrore()
const stato = ref<Aggiornamenti | null>(null)
const installata = appInstallata()
const conferma = ref(false)
// The ways allauth offers when the last login is not recent.
const riautentica = ref<RiautenticazioneServer['flussi'] | null>(null)
const password = ref('')
const codice = ref('')
// While the server restarts the page cannot read: it says so and keeps asking.
const nonRisponde = ref(false)
let timer: ReturnType<typeof setInterval> | null = null

const richiesta = computed(() => stato.value?.richiesta ?? null)
const aperta = computed(() => ['IN_ATTESA', 'IN_CORSO'].includes(richiesta.value?.stato ?? ''))
const conPassword = computed(() => !!riautentica.value?.some((f) => f.id === 'reauthenticate'))
const conPasskey = computed(
  () =>
    !!riautentica.value?.some(
      (f) => f.id === 'mfa_reauthenticate' && f.types?.includes('webauthn'),
    ),
)
const conCodice = computed(
  () =>
    !!riautentica.value?.some((f) => f.id === 'mfa_reauthenticate' && f.types?.includes('totp')),
)

const data = (iso: string | null) => (iso ? new Date(iso).toLocaleString('it-IT') : '')

async function carica() {
  try {
    const nuovo = await api.aggiornamenti()
    nonRisponde.value = false
    const eraAperta = aperta.value
    stato.value = nuovo
    // Done while the page was open: a successful update brings a new app too.
    if (eraAperta && !aperta.value && nuovo.richiesta?.stato === 'RIUSCITO') {
      setTimeout(() => window.location.reload(), 3000)
    }
  } catch {
    if (aperta.value) nonRisponde.value = true
  }
  segui()
}

function segui() {
  if (aperta.value && timer === null) timer = setInterval(carica, 3000)
  if (!aperta.value && timer !== null) {
    clearInterval(timer)
    timer = null
  }
}

onMounted(() => {
  if (!installata) void esegui(carica)
})
onBeforeUnmount(() => {
  if (timer !== null) clearInterval(timer)
})

async function controlla() {
  const nuovo = await esegui(() => api.controllaAggiornamenti())
  if (nuovo) stato.value = nuovo
}

async function aggiorna() {
  const versione = stato.value?.ultima?.versione
  if (!versione) return
  errore.value = null
  inCorso.value = true
  try {
    await api.richiediAggiornamento(versione)
    conferma.value = false
    riautentica.value = null
    await carica()
  } catch (e) {
    const dati = e instanceof ErroreApi ? (e.dati as RiautenticazioneServer | null) : null
    if (e instanceof ErroreApi && e.stato === 401 && dati?.riautenticazione_richiesta) {
      riautentica.value = dati.flussi
    } else {
      await esegui(() => Promise.reject(e))
    }
  } finally {
    inCorso.value = false
  }
}

async function confermaCon(modo: 'password' | 'passkey' | 'codice') {
  const fatto = await esegui(async () => {
    if (modo === 'password') await passkey.riautenticaConPassword(password.value)
    else if (modo === 'codice') await passkey.riautenticaConCodice(codice.value.trim())
    else await passkey.riautenticaConPasskey()
    return true
  })
  if (!fatto) return
  password.value = ''
  codice.value = ''
  await aggiorna()
}

async function annulla() {
  const nuovo = await esegui(() => api.annullaAggiornamento())
  if (nuovo) stato.value = nuovo
  segui()
}
</script>

<template>
  <section>
    <h1 class="h3 mb-3">Aggiornamenti</h1>
    <div v-if="installata" class="alert theme-warning" role="status" data-solo-browser>
      <div>
        L'aggiornamento del server si fa solo dal browser, non dall'app installata: apri questo sito
        in una scheda del browser del computer.
      </div>
    </div>
    <template v-else>
      <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>

      <section v-if="stato" class="card card-body mb-5" data-versioni>
        <h2 class="h5">Versione</h2>
        <p class="mb-1">
          Installata:
          <strong>{{ stato.installata ? `v${stato.installata}` : 'sconosciuta' }}</strong>
        </p>
        <template v-if="stato.ultima">
          <p class="mb-1">
            Ultima pubblicata: <strong>{{ stato.ultima.versione || 'nessuna' }}</strong>
            <template v-if="stato.ultima.pubblicata_il">
              del {{ data(stato.ultima.pubblicata_il) }}</template
            >
          </p>
          <p class="small fg-2 mb-1">Controllata il {{ data(stato.ultima.controllata_il) }}</p>
          <p v-if="stato.ultima.errore" class="small fg-danger mb-1">
            Controllo non riuscito: {{ stato.ultima.errore }}
          </p>
        </template>
        <p v-else class="small fg-2 mb-1">L'ultima versione non è ancora stata controllata.</p>
        <div class="d-flex flex-wrap align-items-center gap-3 mt-3">
          <button
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            :disabled="inCorso || aperta"
            @click="controlla"
          >
            Controlla ora
          </button>
          <button
            v-if="stato.disponibile && !aperta && !conferma"
            type="button"
            class="btn btn-sm btn-solid theme-primary"
            @click="conferma = true"
          >
            Aggiorna a {{ stato.ultima?.versione }}
          </button>
        </div>
        <p
          v-if="stato.ultima && !stato.disponibile && !stato.ultima.errore"
          class="small mt-3 mb-0"
        >
          Il server è già all'ultima versione.
        </p>

        <div v-if="conferma && !aperta" class="border rounded p-5 mt-3" data-conferma>
          <p class="small">
            L'app resterà in manutenzione per qualche minuto: prima si costruisce la versione nuova
            (l'app intanto funziona), poi backup, avvio e controllo. Se qualcosa va storto il server
            torna alla versione di prima. Alla fine gli amministratori tecnici ricevono un'email con
            l'esito.
          </p>
          <template v-if="riautentica">
            <p class="small"><strong>Conferma che sei tu</strong> per avviare l'aggiornamento.</p>
            <form
              v-if="conPassword"
              class="d-flex flex-wrap gap-3 align-items-end mb-3"
              @submit.prevent="confermaCon('password')"
            >
              <div>
                <label class="form-label small" for="agg-password">Password</label>
                <input
                  id="agg-password"
                  v-model="password"
                  type="password"
                  autocomplete="current-password"
                  class="form-control form-control-sm"
                  required
                />
              </div>
              <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
                Conferma
              </button>
            </form>
            <form
              v-if="conCodice"
              class="d-flex flex-wrap gap-3 align-items-end mb-3"
              @submit.prevent="confermaCon('codice')"
            >
              <div>
                <label class="form-label small" for="agg-codice"
                  >Codice dell'app di autenticazione</label
                >
                <input
                  id="agg-codice"
                  v-model="codice"
                  inputmode="numeric"
                  autocomplete="one-time-code"
                  class="form-control form-control-sm"
                  required
                />
              </div>
              <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
                Conferma
              </button>
            </form>
            <button
              v-if="conPasskey"
              type="button"
              class="btn btn-sm btn-outline theme-primary mb-3"
              :disabled="inCorso"
              @click="confermaCon('passkey')"
            >
              Conferma con la passkey
            </button>
            <p v-if="!conPassword && !conCodice && !conPasskey" class="small">
              Entri solo con il codice via email: esci, rientra e torna qui entro cinque minuti.
            </p>
          </template>
          <div class="d-flex flex-wrap gap-3">
            <button
              v-if="!riautentica"
              type="button"
              class="btn btn-sm btn-solid theme-primary"
              :disabled="inCorso"
              @click="aggiorna"
            >
              Sì, aggiorna a {{ stato.ultima?.versione }}
            </button>
            <button
              type="button"
              class="btn btn-sm btn-link"
              @click="((conferma = false), (riautentica = null))"
            >
              Annulla
            </button>
          </div>
        </div>
      </section>

      <section v-if="richiesta" class="card card-body mb-5" data-avanzamento>
        <h2 class="h5">Aggiornamento a {{ richiesta.versione }}: {{ richiesta.stato_nome }}</h2>
        <p v-if="nonRisponde" class="alert theme-info small">
          Il server si sta riavviando e per qualche istante non risponde: la pagina continua a
          seguirlo.
        </p>
        <p class="mb-1">{{ richiesta.messaggio }}</p>
        <div
          v-if="aperta && richiesta.percentuale !== null"
          class="progress my-3"
          role="progressbar"
          :aria-valuenow="richiesta.percentuale"
          aria-valuemin="0"
          aria-valuemax="100"
          :aria-label="`Avanzamento: ${richiesta.percentuale}%`"
        >
          <div class="progress-bar" :style="{ width: `${richiesta.percentuale}%` }"></div>
        </div>
        <p v-if="richiesta.stato === 'RIUSCITO' && richiesta.concluso_il" class="small mb-1">
          Concluso il {{ data(richiesta.concluso_il) }}: la pagina si ricarica con la versione
          nuova.
        </p>
        <button
          v-if="richiesta.annullabile"
          type="button"
          class="btn btn-sm btn-outline theme-danger mt-3 align-self-start"
          :disabled="inCorso"
          @click="annulla"
        >
          Annulla la richiesta
        </button>
        <details v-if="richiesta.log" class="mt-3">
          <summary class="small">Registro dell'aggiornamento</summary>
          <pre class="small font-monospace text-break mt-3 mb-0 qdc-registro">{{
            richiesta.log
          }}</pre>
        </details>
      </section>

      <section v-if="stato?.ultima?.note" class="card card-body mb-5">
        <h2 class="h5">Novità della {{ stato.ultima.versione }}</h2>
        <pre class="small text-break mb-0 qdc-registro">{{ stato.ultima.note }}</pre>
        <a
          v-if="stato.ultima.url"
          :href="stato.ultima.url"
          target="_blank"
          rel="noopener"
          class="small mt-3"
          >Le note su GitHub</a
        >
      </section>

      <section v-if="stato?.storico.length" class="card card-body mb-5">
        <h2 class="h5">Storico degli aggiornamenti</h2>
        <div class="table-responsive">
          <table class="table table-sm small mb-0">
            <thead>
              <tr>
                <th>Versione</th>
                <th>Richiesto</th>
                <th>Da</th>
                <th>Esito</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in stato.storico" :key="r.id">
                <td>
                  {{ r.versione_partenza ? `v${r.versione_partenza} → ` : '' }}{{ r.versione }}
                </td>
                <td>{{ data(r.richiesta_il) }}</td>
                <td>{{ r.richiesta_da ?? '' }}</td>
                <td>
                  {{ r.stato_nome
                  }}<template v-if="r.concluso_il && !['IN_ATTESA', 'IN_CORSO'].includes(r.stato)">
                    il {{ data(r.concluso_il) }}</template
                  >
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </section>
</template>
