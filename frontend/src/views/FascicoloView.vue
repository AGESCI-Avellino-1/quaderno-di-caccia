<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api, type AnteprimaCancellazione, type Fascicolo, type VoceRiservata } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { useNomePersona } from '@/composables/useNomePagina'
import { salvaFile } from '@/pwa/file'

// Full personal file for a data subject's request (DEC-102), capigruppo only: JSON for
// portability, this page to print or save as PDF, and erasure. Online only: never
// cached on the device; every export is in the access log.
const props = defineProps<{ id: number }>()
const { errore, inCorso, esegui } = useErrore()
const fascicolo = ref<Fascicolo | null>(null)
useNomePersona(
  () => props.id,
  () => fascicolo.value && `${fascicolo.value.persona.nome} ${fascicolo.value.persona.cognome}`,
)
const anteprima = ref<AnteprimaCancellazione | null>(null)
// What the file holds that who receives it may not read in the app: seen and confirmed before
// the file is taken out.
const riservate = ref<VoceRiservata[]>([])
const lette = ref(false)
const cognome = ref('')
const cancellata = ref<AnteprimaCancellazione | null>(null)

const TITOLI: Record<string, string> = {
  anagrafica: 'Dati anagrafici',
  account: 'Account',
  genitori_e_tutori: 'Genitori e tutori',
  figli_o_tutelati: 'Figli o tutelati',
  unita: 'Unità',
  squadriglie: 'Squadriglie',
  incarichi: 'Incarichi',
  telefono_in_squadriglia: 'Telefono in squadriglia',
  informazioni_sanitarie: 'Scheda sanitaria',
  reperibilita_per_evento: 'Reperibilità per un singolo evento',
  eccezioni_squadriglia: 'Eccezioni sulla squadriglia',
  visibilita_ai_genitori: 'Cosa vedono i genitori',
  quote: 'Quote e pagamenti',
  email_scelte: 'Email scelte',
  correzioni_ai_dati: 'Correzioni ai dati',
  eccezioni_unita: "Censito in un'altra unità",
  inviti: 'Inviti',
  accessi_ai_dati_delicati: 'Chi ha visto i dati delicati',
  iscrizioni_dall_app: "Iscrizioni dall'app",
  eventi_buonacaccia: 'Eventi su BuonaCaccia',
  progressione_personale: 'Progressione personale',
  mete_e_impegni: 'Mete, obiettivi e impegni',
  punti_della_strada: 'Punti della Strada',
  specialita_e_brevetti: 'Specialità e brevetti',
  posti_d_azione: "Posti d'azione nelle imprese",
  passaggi_di_branca: 'Passaggi di branca',
  campi_di_formazione: 'Campi di formazione capi',
  richieste_dei_diritti: 'Richieste fatte',
  account_dal_link_personale: 'Account creato dal link personale',
  agevolazioni: 'Agevolazioni sulle quote',
  alta_squadriglia: 'Alta Squadriglia',
  babbo_natale_segreto: 'Babbo Natale segreto',
  barrette_di_squadriglia: 'Barrette di squadriglia',
  capo_unita_indicato_su_buonacaccia: 'Capo unità indicato su BuonaCaccia',
  censimenti: 'Censimenti',
  conferme_agli_eventi: 'Campi e uscite confermati come capo',
  cerimonie_e_tradizioni: 'Cerimonie e tradizioni',
  cerimonie_vissute: 'Cerimonie vissute',
  coniuge_per_lo_sconto: 'Coniuge per lo sconto famiglia',
  crediti: 'Crediti',
  da_iscrivere_su_buonacaccia: 'Da iscrivere su BuonaCaccia',
  deleghe_per_le_presenze: 'Deleghe per le presenze',
  documenti_della_scheda_sanitaria: 'Documenti della scheda sanitaria',
  formazione_capi: 'Formazione capi',
  foto_profilo: 'Foto del profilo',
  inviti_agli_eventi: 'Inviti agli eventi e risposte',
  link_personali: "Link personali per creare l'account",
  mailing_list: 'Mailing list',
  nome_di_totem: 'Nome di totem',
  note: 'Note',
  notifiche_scelte: 'Notifiche scelte',
  ordini_scoutshop: 'Ordini ScoutShop',
  pagamenti_con_paypal: 'Pagamenti con PayPal',
  passaggio_in_comunita_capi: 'Passaggio in Comunità capi',
  percorso_scout: 'Percorso scout',
  presenze: 'Presenze',
  presenze_degli_anni_passati: 'Presenze degli anni passati',
  privacy: 'Moduli privacy',
  progetto_del_capo: 'Progetto del capo',
  promemoria_buonacaccia: 'Promemoria di BuonaCaccia',
  regole_sul_rapporto_con_il_minore: 'Regole sul rapporto con il minore',
  servizio_ricostruito: 'Servizio ricostruito a mano',
  sestiglie: 'Sestiglie',
  spese_anticipate: 'Spese anticipate',
  uscite_dal_gruppo: 'Uscite dal gruppo',
  usi_dell_app_al_suo_posto: "Usi dell'app al suo posto",
  verbali_scritti: 'Verbali scritti',
}
// A section added on the server is shown even before it has a title here: the page says
// it lists everything.
const titolo = (chiave: string) =>
  TITOLI[chiave] ?? chiave.charAt(0).toUpperCase() + chiave.slice(1).replaceAll('_', ' ')

onMounted(async () => {
  // The list first: without it the file is not offered.
  const voci = await esegui(() => api.vociRiservate(props.id))
  if (!voci) return
  riservate.value = voci
  fascicolo.value = (await esegui(() => api.fascicolo(props.id))) ?? null
})

const pronto = computed(() => !riservate.value.length || lette.value)
const giorno = (il: string) => il.split('-').reverse().join('/')

const sezioni = () =>
  Object.entries(fascicolo.value ?? {}).filter(
    ([chiave]) => !['generato_il', 'persona'].includes(chiave),
  )

const testo = (v: unknown): string => {
  if (v === true) return 'Sì'
  if (v === false) return 'No'
  if (v === null || v === '') return '—'
  if (Array.isArray(v)) return v.length ? v.map(testo).join(' · ') : '—'
  if (typeof v === 'object')
    return Object.entries(v as object)
      .map(([k, x]) => `${k}: ${testo(x)}`)
      .join(', ')
  const s = String(v)
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s.split('-').reverse().join('/')
  if (/^\d{4}-\d{2}-\d{2}T/.test(s)) return new Date(s).toLocaleString('it-IT')
  return s
}
const elenco = (v: unknown): v is Record<string, unknown>[] => Array.isArray(v)
const oggetto = (v: unknown): v is Record<string, unknown> =>
  !!v && typeof v === 'object' && !Array.isArray(v)

function scarica() {
  if (!fascicolo.value) return
  const file = new Blob([JSON.stringify(fascicolo.value, null, 2)], { type: 'application/json' })
  salvaFile(file, `fascicolo-${props.id}.json`)
}

const stampa = () => window.print()

async function preparaCancellazione() {
  cognome.value = ''
  anteprima.value = (await esegui(() => api.anteprimaCancellazione(props.id))) ?? null
}

async function cancella() {
  const esito = await esegui(() => api.cancella(props.id, cognome.value))
  if (!esito) return
  cancellata.value = esito
  anteprima.value = null
  fascicolo.value = null
}
</script>

<template>
  <section>
    <p class="qdc-non-stampare small">
      <RouterLink :to="{ name: 'persona', params: { id } }">← Torna alla scheda</RouterLink> ·
      <RouterLink to="/diritti">Richieste privacy</RouterLink>
    </p>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <div v-if="cancellata" class="alert theme-success" role="status">
      <div>
        Dati cancellati.
        <template v-if="cancellata.anonimizza">La persona è stata resa anonima.</template>
        <template v-else>{{ cancellata.motivo_anagrafica }}</template>
        Ricordati di segnare la richiesta come chiusa.
        <template v-if="cancellata.file_sul_drive.length">
          Togli a mano dal Drive del gruppo: {{ cancellata.file_sul_drive.join(', ') }}.
        </template>
      </div>
    </div>

    <template v-if="fascicolo">
      <h1 class="h4 mb-1">
        Fascicolo di {{ fascicolo.persona.nome }} {{ fascicolo.persona.cognome }}
      </h1>
      <p class="fg-2 small">
        Tutti i dati che il Quaderno di Caccia conserva su questa persona, al
        {{ new Date(fascicolo.generato_il).toLocaleString('it-IT') }}. Questa consultazione è
        registrata.
      </p>
      <div v-if="riservate.length" class="qdc-non-stampare alert theme-warning small" role="note">
        <div>
          <p class="fw-semibold mb-1">Prima di consegnare il file, leggi che cosa contiene.</p>
          <p class="mb-3">
            Il file è completo: ci sono anche queste voci, che nell'app il ragazzo/a o i genitori
            non leggono. Possono parlare proprio di chi ha chiesto la copia: se hai un dubbio, senti
            l'Ufficio Privacy nazionale prima di consegnarlo.
          </p>
          <ul class="mb-3">
            <li v-for="(voce, i) in riservate" :key="i">
              {{ voce.cosa }} del {{ giorno(voce.il)
              }}<template v-if="voce.di">, di {{ voce.di }}</template
              >. La leggono: {{ voce.chi_legge }}.
            </li>
          </ul>
          <div class="form-field">
            <input id="riservate-lette" v-model="lette" class="check" type="checkbox" />
            <label for="riservate-lette">Ho letto l'elenco e voglio consegnare il file.</label>
          </div>
        </div>
      </div>
      <div class="qdc-non-stampare d-flex flex-wrap gap-3 mb-5">
        <button
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="!pronto"
          @click="scarica"
        >
          Scarica il file (JSON)
        </button>
        <button
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          :disabled="!pronto"
          @click="stampa"
        >
          Stampa o salva in PDF
        </button>
      </div>

      <section v-for="[chiave, valore] in sezioni()" :key="chiave" class="mb-5">
        <h2 class="h6">{{ titolo(chiave) }}</h2>
        <p v-if="valore === null || (elenco(valore) && !valore.length)" class="small fg-2">
          Nessun dato.
        </p>
        <table v-else-if="elenco(valore)" class="table table-sm small">
          <thead>
            <tr>
              <th v-for="k in Object.keys(valore[0] ?? {})" :key="k" scope="col">{{ k }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(riga, i) in valore" :key="i">
              <td v-for="(v, k) in riga" :key="k">{{ testo(v) }}</td>
            </tr>
          </tbody>
        </table>
        <dl v-else-if="oggetto(valore)" class="row small mb-0">
          <template v-for="(v, k) in valore" :key="k">
            <dt class="col-5 md:col-4 fw-normal fg-2">{{ k }}</dt>
            <dd v-if="elenco(v)" class="col-7 md:col-8">
              <div v-for="(riga, i) in v" :key="i">
                {{ Object.values(riga).map(testo).join(' · ') }}
              </div>
              <span v-if="!v.length">—</span>
            </dd>
            <dd v-else class="col-7 md:col-8">{{ testo(v) }}</dd>
          </template>
        </dl>
      </section>

      <section class="qdc-non-stampare card card-body mb-5">
        <h2 class="h5 mb-1">Cancellazione</h2>
        <p class="form-text mb-3">
          Solo su richiesta dell'interessato o di chi esercita la responsabilità genitoriale. Non si
          può annullare.
        </p>
        <button
          v-if="!anteprima"
          type="button"
          class="btn btn-sm btn-outline theme-danger align-self-start"
          @click="preparaCancellazione"
        >
          Vedi cosa verrebbe cancellato
        </button>
        <form v-else class="vstack gap-3" @submit.prevent="cancella">
          <ul class="small mb-0">
            <li v-for="v in anteprima.voci" :key="v">{{ v }}</li>
          </ul>
          <div v-if="anteprima.verbali_col_nome.length" class="alert theme-warning small">
            <div>
              Il nome compare nel testo dei verbali di queste riunioni. Il testo non cambia da solo:
              controllali e correggili se serve (riaprendoli).
              <ul class="mb-0">
                <li v-for="r in anteprima.verbali_col_nome" :key="r">{{ r }}</li>
              </ul>
            </div>
          </div>
          <div v-if="anteprima.file_sul_drive.length" class="alert theme-warning small">
            <div>
              Questi documenti sanitari sono sul Drive del gruppo e l'app non li cancella da lì:
              segnati i nomi e toglili a mano, anche dal cestino del Drive.
              <ul class="mb-0">
                <li v-for="f in anteprima.file_sul_drive" :key="f">{{ f }}</li>
              </ul>
            </div>
          </div>
          <p v-if="anteprima.motivo_anagrafica" class="small mb-0">
            I dati anagrafici restano: {{ anteprima.motivo_anagrafica }}
          </p>
          <div>
            <label class="form-label small" for="conferma-cognome">
              Per confermare scrivi il cognome: {{ fascicolo.persona.cognome }}
            </label>
            <input
              id="conferma-cognome"
              v-model="cognome"
              class="form-control form-control-sm"
              autocomplete="off"
              required
            />
          </div>
          <div class="d-flex gap-3">
            <button type="submit" class="btn btn-sm btn-solid theme-danger" :disabled="inCorso">
              Cancella definitivamente
            </button>
            <button type="button" class="btn btn-sm btn-link" @click="anteprima = null">
              Annulla
            </button>
          </div>
        </form>
      </section>
    </template>
  </section>
</template>
