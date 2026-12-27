<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'

import { api, type GruppiGoogle, type ListaGoogle, type PrefissoGoogle } from '@/api/qdc'
import AnteprimaMailingList from '@/components/AnteprimaMailingList.vue'
import { useErrore } from '@/composables/useErrore'

// The mailing lists as Google Groups (DEC-558): the domain and the owner, a prefix for each unit
// and which lists to make, the confirmation of who enters and leaves. Online only.
const { errore, inCorso, esegui } = useErrore()
const dati = ref<GruppiGoogle | null>(null)
const esito = ref('')
const conf = reactive({ dominio: '', proprietario: '' })
const controllo = ref<{ ok: boolean; messaggio: string } | null>(null)
const aperto = ref('')
const modulo = reactive<{ prefisso: string; liste: string[] }>({ prefisso: '', liste: [] })
const anteprima = ref<number | null>(null)
let timer: ReturnType<typeof setTimeout> | undefined

const pronto = computed(() => !!dati.value?.dominio && !!dati.value.proprietario)
const chiave = (p: PrefissoGoogle) => `${p.ambito}-${p.unita_id ?? ''}-${p.id ?? ''}`
const SUFFISSI: Partial<Record<ListaGoogle['tipo'], string>> = {
  GENITORI: '-genitori',
  SOCI: '-soci',
}
const SPIEGA: Record<ListaGoogle['tipo'], string> = {
  STAFF: 'i capi dello staff',
  GENITORI: 'i genitori dei ragazzi, ci scrivono staff e capigruppo',
  SOCI: 'i rover e le scolte, ci scrivono staff e capigruppo',
  COCA: 'tutti i capi',
  TUTTI_GENITORI: 'i genitori di tutte le unità, ci scrivono solo i capigruppo',
}

function mostra(nuovi: GruppiGoogle) {
  dati.value = nuovi
  Object.assign(conf, { dominio: nuovi.dominio, proprietario: nuovi.proprietario })
  clearTimeout(timer)
  // An update takes a minute or two: the page follows it.
  if (nuovi.in_corso) timer = setTimeout(aggiorna, 5000)
}
async function aggiorna() {
  const nuovi = await esegui(() => api.gruppiGoogle())
  if (nuovi) mostra(nuovi)
}
onMounted(aggiorna)
onUnmounted(() => clearTimeout(timer))

async function fai(azione: () => Promise<GruppiGoogle>, detto: string) {
  esito.value = ''
  const nuovi = await esegui(azione)
  if (!nuovi) return false
  mostra(nuovi)
  aperto.value = ''
  esito.value = detto
  return true
}
async function controlla() {
  controllo.value = (await esegui(() => api.controllaGruppiGoogle())) ?? null
}
function apri(p: PrefissoGoogle) {
  aperto.value = chiave(p)
  modulo.prefisso = p.prefisso
  modulo.liste = p.liste.filter((l) => l.scelta).map((l) => l.tipo)
}
const salva = (p: PrefissoGoogle) =>
  fai(
    () =>
      api.salvaPrefissoGoogle({
        ambito: p.ambito,
        unita_id: p.unita_id,
        prefisso: modulo.prefisso,
        liste: [...modulo.liste],
      }),
    'Salvato. Per ogni mailing list nuova guarda chi entra e chi esce, poi conferma.',
  )
function confermata(nuovi: GruppiGoogle) {
  anteprima.value = null
  mostra(nuovi)
  esito.value = "Confermata: l'app aggiorna il gruppo adesso, può servire qualche minuto."
  clearTimeout(timer)
  timer = setTimeout(aggiorna, 5000)
}
const quando = (d: string) =>
  new Date(d).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' })
</script>

<template>
  <section>
    <h1 class="h4">Mailing list</h1>
    <p class="small fg-2">
      Sono gruppi Google del dominio del gruppo. Chi c'è lo decide l'app, dalle unità e dagli
      incarichi: chi è aggiunto a mano su Google viene tolto. Togliere una mailing list da qui non
      cancella il gruppo su Google: l'app smette solo di aggiornarlo.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <template v-if="dati">
      <div v-if="!dati.configurato" class="alert theme-warning small" role="status">
        <div>L'app non è ancora collegata a Google: lo fa chi ha installato l'app.</div>
      </div>
      <p>
        <RouterLink :to="{ name: 'mailing-list-persone' }">Gli indirizzi delle persone</RouterLink>
        <span class="small fg-2">: quale email usa ognuno, e scriverne un'altra al suo posto</span>
      </p>

      <form
        class="card card-body mb-5"
        @submit.prevent="
          fai(() => api.configuraGruppiGoogle(conf.dominio, conf.proprietario), 'Salvato.')
        "
      >
        <h2 class="h5">Dominio e proprietario</h2>
        <div class="row g-3">
          <div class="col-12 md:col-6">
            <label for="ml-dominio" class="form-label small">Dominio</label>
            <input
              id="ml-dominio"
              v-model="conf.dominio"
              class="form-control form-control-sm"
              placeholder="esempio.it"
              autocapitalize="none"
              autocomplete="off"
            />
          </div>
          <div class="col-12 md:col-6">
            <label for="ml-proprietario" class="form-label small">Proprietario dei gruppi</label>
            <input
              id="ml-proprietario"
              v-model="conf.proprietario"
              type="email"
              class="form-control form-control-sm"
              placeholder="direzione@esempio.it"
              autocomplete="off"
            />
            <div class="form-text">Un account del dominio, che resta in ogni gruppo.</div>
          </div>
        </div>
        <div class="d-flex flex-wrap gap-3 mt-3">
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Salva
          </button>
          <button
            v-if="pronto && dati.configurato"
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            :disabled="inCorso"
            @click="controlla"
          >
            Controlla il collegamento
          </button>
        </div>
        <p
          v-if="controllo"
          class="small mt-3 mb-0"
          :class="controllo.ok ? 'fg-success' : 'fg-danger'"
          role="status"
        >
          {{ controllo.messaggio }}
        </p>
      </form>

      <p v-if="dati.in_corso" class="small" role="status">Aggiornamento dei gruppi in corso…</p>
      <section
        v-for="p in pronto ? dati.prefissi : []"
        :key="chiave(p)"
        class="card card-body mb-5"
        :data-prefisso="p.ambito"
      >
        <div class="d-flex flex-wrap align-items-center gap-3">
          <h2 class="h5 mb-0">{{ p.nome }}</h2>
          <button
            v-if="!p.superato && aperto !== chiave(p)"
            type="button"
            class="btn btn-link btn-sm p-0 ms-auto"
            @click="apri(p)"
          >
            {{ p.prefisso ? 'Cambia' : 'Imposta' }}
          </button>
        </div>
        <div v-if="p.superato" class="small mt-1">
          <p class="mb-3">
            {{
              p.ambito === 'COPPIA'
                ? 'Le due unità non sono più collegate'
                : "L'unità non è più attiva"
            }}: l'app non aggiorna più queste mailing list.
          </p>
          <button
            type="button"
            class="btn btn-sm btn-outline theme-danger"
            :disabled="inCorso"
            @click="fai(() => api.togliPrefissoGoogle(p.id!), 'Tolta. I gruppi restano su Google.')"
          >
            Togli dall'elenco
          </button>
        </div>
        <form v-if="aperto === chiave(p)" class="mt-3" @submit.prevent="salva(p)">
          <label :for="`prefisso-${chiave(p)}`" class="form-label small">Prefisso</label>
          <input
            :id="`prefisso-${chiave(p)}`"
            v-model="modulo.prefisso"
            class="form-control form-control-sm mb-3"
            maxlength="40"
            autocapitalize="none"
            autocomplete="off"
            required
          />
          <p class="small mb-1">Quali mailing list</p>
          <div v-for="l in p.liste" :key="l.tipo" class="form-field">
            <input
              :id="`lista-${chiave(p)}-${l.tipo}`"
              v-model="modulo.liste"
              type="checkbox"
              class="check"
              :value="l.tipo"
            />
            <label :for="`lista-${chiave(p)}-${l.tipo}`" class="small">
              <strong class="text-break"
                >{{ modulo.prefisso.trim().toLowerCase() || '…' }}{{ SUFFISSI[l.tipo] ?? '' }}@{{
                  dati.dominio
                }}</strong
              ><br />{{ SPIEGA[l.tipo] }}
            </label>
          </div>
          <p v-if="p.liste.some((l) => l.collegata)" class="small fg-2">
            Se cambi il prefisso, i gruppi di prima restano su Google ma l'app non li aggiorna più:
            quelli nuovi vanno confermati di nuovo.
          </p>
          <div class="d-flex gap-3">
            <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
              Salva
            </button>
            <button type="button" class="btn btn-sm btn-link" @click="aperto = ''">Annulla</button>
          </div>
        </form>
        <ul v-else-if="p.liste.some((l) => l.scelta)" class="list-unstyled mt-3 mb-0">
          <li v-for="l in p.liste.filter((x) => x.scelta)" :key="l.tipo" class="mb-3">
            <strong class="text-break">{{ l.indirizzo }}</strong>
            <span class="small fg-2"> · {{ SPIEGA[l.tipo] }}</span>
            <div v-if="l.problema" class="small fg-danger">{{ l.problema }}</div>
            <div class="small fg-2">
              <template v-if="l.collegata">
                {{ l.membri === 1 ? '1 indirizzo' : `${l.membri} indirizzi` }}
                <template v-if="l.aggiornata_il">
                  · aggiornata il {{ quando(l.aggiornata_il) }}</template
                >
              </template>
              <template v-else>Da confermare: su Google non è cambiato niente.</template>
              <template v-if="l.senza_indirizzo"> · senza email: {{ l.senza_indirizzo }}</template>
              <template v-if="l.rifiutati"> · non accettati da Google: {{ l.rifiutati }}</template>
            </div>
            <template v-if="!p.superato && dati.configurato && (!l.collegata || l.da_riconfermare)">
              <button
                v-if="anteprima !== l.id"
                type="button"
                class="btn btn-sm btn-outline theme-primary mt-1"
                @click="anteprima = l.id"
              >
                Guarda chi entra e chi esce
              </button>
              <AnteprimaMailingList
                v-else
                :lista="l.id!"
                @confermata="confermata"
                @chiudi="anteprima = null"
              />
            </template>
          </li>
        </ul>
        <p v-else-if="!p.superato" class="small fg-2 mt-1 mb-0">Nessuna mailing list.</p>
      </section>
    </template>
  </section>
</template>
