<script setup lang="ts">
import { ref, watch } from 'vue'

import { ErroreApi } from '@/api/http'
import { api, trasferimentoJson, type PersonaDettaglio, type Sanitarie } from '@/api/qdc'
import AccountPersona from '@/components/AccountPersona.vue'
import AutoiscrizionePersona from '@/components/AutoiscrizionePersona.vue'
import GruppoPagina from '@/components/GruppoPagina.vue'
import LinkPersonale from '@/components/LinkPersonale.vue'
import AvviaImpersonazione from '@/components/AvviaImpersonazione.vue'
import CopiaLocale from '@/components/CopiaLocale.vue'
import CorrezioniPersona from '@/components/CorrezioniPersona.vue'
import DerogheSquadriglia from '@/components/DerogheSquadriglia.vue'
import QuotePersona from '@/components/QuotePersona.vue'
import AllegatiSanitari from '@/components/AllegatiSanitari.vue'
import CartaSanitaria from '@/components/CartaSanitaria.vue'
import FotoProfilo from '@/components/FotoProfilo.vue'
import IncarichiSquadriglia from '@/components/IncarichiSquadriglia.vue'
import AbilitaCensito from '@/components/AbilitaCensito.vue'
import EccezioneUnita from '@/components/EccezioneUnita.vue'
import CodiceSocioVero from '@/components/CodiceSocioVero.vue'
import PassaggioInCoca from '@/components/PassaggioInCoca.vue'
import NotePersona from '@/components/NotePersona.vue'
import PercorsoScout from '@/components/PercorsoScout.vue'
import RegistroAccessi from '@/components/RegistroAccessi.vue'
import RegoleRapporto from '@/components/RegoleRapporto.vue'
import SchedaSanitaria from '@/components/SchedaSanitaria.vue'
import { useRete } from '@/composables/useRete'
import { useGruppiPagina } from '@/composables/useGruppiPagina'
import Telefono from '@/components/Telefono.vue'
import TelefonoSquadriglia from '@/components/TelefonoSquadriglia.vue'
import TotemPersona from '@/components/TotemPersona.vue'
import UscitaGruppo from '@/components/UscitaGruppo.vue'
import { conFigli } from '@/components/sceltaDaElenco'
import { useErrore } from '@/composables/useErrore'
import { useNomePagina } from '@/composables/useNomePagina'
import { leggiConCache, SERVER_IRRAGGIUNGIBILE } from '@/offline/cache'
import { nomeCammino } from '@/navigazione/menu'
import { useSessioneStore } from '@/stores/sessione'

// BuonaStrada writes it in capitals: «INSEGNANTE» → «Insegnante».
const professione = (testo: string) => testo.charAt(0) + testo.slice(1).toLowerCase()
const props = defineProps<{ id: number }>()
const sessione = useSessioneStore()
const { errore, inCorso, esegui } = useErrore()
const persona = ref<PersonaDettaglio | null>(null)
useNomePagina(() => persona.value && `${persona.value.nome} ${persona.value.cognome}`)
const copiaDel = ref<string | null>(null)
// Printing and paper dates need the network.
const { online } = useRete()
const sanitarie = ref<Sanitarie | null>(null)
// Whether the user may act as this person (online only; the API decides).
const impersonabile = ref(false)

watch(
  () => props.id,
  async (id) => {
    impersonabile.value = false
    if (!sessione.profilo?.puo_impersonare || sessione.profilo.impersonazione) return
    try {
      impersonabile.value = (await api.impersonabile(id)).puo
    } catch {
      impersonabile.value = false
    }
  },
  { immediate: true },
)

// The medical form: shown only if the backend lets this user see it (404 otherwise). From the
// server only: the whole form is never kept on the device (DEC-594).
const sanitarieSenzaRete = ref(false)
async function caricaSanitarie(id: number) {
  sanitarie.value = null
  sanitarieSenzaRete.value = false
  try {
    sanitarie.value = await api.sanitarie(id)
  } catch (e) {
    sanitarieSenzaRete.value = !(e instanceof ErroreApi) || SERVER_IRRAGGIUNGIBILE.has(e.stato)
  }
}

// A signed form confirmed by a capo sets the date of the signature (DEC-290).
async function ricaricaSanitarie() {
  if (persona.value) await caricaSanitarie(persona.value.id)
}

// What is shown depends on the access level computed by the backend (policy.py):
// fields the user may not see arrive as null and are simply not rendered.
// The email changed in the app (DEC-31, DEC-490): it counts at once, it waits to be
// forwarded to BuonaStrada, and the import shows the difference until BuonaStrada has it.
const nuovaEmail = ref<string | null>(null)
async function cambiaEmail() {
  if (!persona.value || nuovaEmail.value === null) return
  const id = persona.value.id
  const fatto = await esegui(() =>
    api.correggi(id, { campo: 'email', valore: nuovaEmail.value!.trim() }),
  )
  if (!fatto) return
  nuovaEmail.value = null
  await carica(id)
}

async function carica(id: number) {
  const letto = await esegui(() => leggiConCache(`persona:${id}`, () => api.persona(id)))
  persona.value = letto?.dati ?? null
  copiaDel.value = letto?.copiaDel ?? null
  if (letto) await caricaSanitarie(id)
}
watch(() => props.id, carica, { immediate: true })

const formattaData = (iso: string) => new Date(iso).toLocaleDateString('it-IT')

// «Privacy compilata su BuonaStrada», when the export does not say (DEC-447).
async function cambiaPrivacy(segna: boolean) {
  const id = persona.value?.id
  if (!id) return
  const fatto = await esegui(async () => {
    await (segna ? api.segnaPrivacyBuonaStrada(id) : api.togliPrivacyBuonaStrada(id))
    return true
  })
  if (fatto) await carica(id)
}

// The page in groups (DEC-426): the person's data first. Each group shows only what this user
// may see: a group whose parts all hide themselves does not show.
useGruppiPagina('persona', () => ['dati', 'sanitaria', 'note', 'squadriglia', 'quote', 'gestione'])
</script>

<template>
  <section>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <p v-if="inCorso" class="fg-2">Caricamento…</p>
    <template v-if="persona">
      <h1 class="h4 mb-1">
        {{ conFigli(`${persona.nome} ${persona.cognome}`, persona.figli) }}
      </h1>
      <p v-if="persona.genitore_inattivo" class="mb-1" data-genitore-inattivo>
        <span class="badge theme-secondary">inattivo: nessun figlio in un'unità</span>
      </p>
      <p class="fg-2 small">{{ persona.unita.join(' · ') }}</p>
      <p class="small">
        <RouterLink :to="{ name: 'sentiero', params: { id: persona.id } }">
          {{ nomeCammino(sessione.profilo) ?? 'Sentiero (Progressione Personale)' }}
        </RouterLink>
        <template v-if="persona.livello_accesso !== 'squadriglia'">
          ·
          <RouterLink :to="{ name: 'fascicolo-anno', params: { id: persona.id } }">
            Fascicolo dell'anno
          </RouterLink>
        </template>
        <template v-if="sessione.profilo?.capogruppo && persona.livello_accesso === 'completo'">
          ·
          <a
            :href="trasferimentoJson(persona.id)"
            title="Per un altro gruppo che usa il Quaderno di Caccia"
          >
            Esporta per un altro gruppo
          </a>
        </template>
        <template v-if="persona.fascicolo_capo">
          ·
          <RouterLink :to="{ name: 'fascicolo-capo', params: { id: persona.id } }">
            Servizio e formazione
          </RouterLink>
        </template>
      </p>
      <CopiaLocale :del="copiaDel" />
      <div class="accordion" data-gruppi>
        <GruppoPagina chiave="dati" titolo="Dati">
          <FotoProfilo v-if="online" :persona="persona" @cambiata="(nuova) => (persona = nuova)" />
          <dl class="row">
            <template v-if="persona.codice_socio">
              <dt class="col-5 md:col-3">Codice socio</dt>
              <dd class="col-7 md:col-9">
                {{ persona.codice_socio }}
                <span v-if="persona.codice_provvisorio" class="badge theme-warning ms-1">
                  provvisorio, in attesa di BuonaStrada
                </span>
                <span v-if="persona.codice_socio_a_mano_il" class="badge theme-info ms-1">
                  scritto a mano il {{ formattaData(persona.codice_socio_a_mano_il)
                  }}<template v-if="persona.codice_socio_a_mano_da">
                    da {{ persona.codice_socio_a_mano_da }}</template
                  >, in attesa della conferma di BuonaStrada
                </span>
                <span v-if="persona.abilitato_come_censito_il" class="badge theme-success ms-1">
                  abilitato come censito dal {{ formattaData(persona.abilitato_come_censito_il)
                  }}<template v-if="persona.abilitato_come_censito_da">
                    da {{ persona.abilitato_come_censito_da }}</template
                  >
                </span>
                <span v-if="persona.iscrizione_sospesa" class="badge theme-danger ms-1">
                  iscrizione sospesa: scaduto il termine per completarla
                </span>
              </dd>
            </template>
            <template v-if="persona.eccezione_unita">
              <dt class="col-5 md:col-3">Su BuonaStrada</dt>
              <dd class="col-7 md:col-9" data-eccezione-unita>
                {{ persona.eccezione_unita.unita }}
                <div class="small fg-2">{{ persona.eccezione_unita.motivo }}</div>
              </dd>
            </template>
            <template v-if="persona.privacy">
              <dt class="col-5 md:col-3">Privacy</dt>
              <dd class="col-7 md:col-9" data-privacy>
                <span
                  class="badge"
                  :class="persona.privacy.a_posto ? 'theme-success' : 'theme-warning'"
                  >{{ persona.privacy.testo }}</span
                >
                <template v-if="persona.privacy.segnata_il">
                  <span class="small fg-2 ms-1"
                    >(segnata il {{ formattaData(persona.privacy.segnata_il)
                    }}<template v-if="persona.privacy.segnata_da">
                      da {{ persona.privacy.segnata_da }}</template
                    >)</span
                  >
                </template>
                <RouterLink
                  v-if="online && !persona.privacy.a_posto"
                  :to="{ name: 'privacy-socio', params: { id: persona.id } }"
                  class="small ms-1"
                  >Modulo privacy</RouterLink
                >
                <template v-if="online && persona.puo_gestire_privacy">
                  <button
                    v-if="persona.privacy.stato === 'SEGNATA'"
                    type="button"
                    class="btn btn-sm btn-link"
                    @click="cambiaPrivacy(false)"
                  >
                    Togli il segno
                  </button>
                  <button
                    v-else-if="
                      !persona.privacy.a_posto && persona.privacy.gestione_digitale === null
                    "
                    type="button"
                    class="btn btn-sm btn-link"
                    @click="cambiaPrivacy(true)"
                  >
                    Compilata su BuonaStrada
                  </button>
                </template>
              </dd>
            </template>
            <template v-if="persona.data_nascita">
              <dt class="col-5 md:col-3">Data di nascita</dt>
              <dd class="col-7 md:col-9">{{ formattaData(persona.data_nascita) }}</dd>
            </template>
            <template v-if="persona.email || persona.puo_cambiare_email">
              <dt class="col-5 md:col-3">Email</dt>
              <dd class="col-7 md:col-9">
                <template v-if="nuovaEmail === null">
                  <a v-if="persona.email" :href="`mailto:${persona.email}`">{{ persona.email }}</a>
                  <span v-else class="fg-2">nessuna</span>
                  <button
                    v-if="persona.puo_cambiare_email && online"
                    type="button"
                    class="btn btn-sm btn-link py-0"
                    @click="nuovaEmail = persona.email ?? ''"
                  >
                    Cambia
                  </button>
                  <span v-if="persona.email_da_inoltrare" class="badge theme-warning ms-1"
                    >da correggere su BuonaStrada</span
                  >
                </template>
                <form v-else class="d-flex flex-wrap gap-1" @submit.prevent="cambiaEmail">
                  <input
                    v-model="nuovaEmail"
                    type="email"
                    class="form-control form-control-sm w-auto"
                    aria-label="Nuova email"
                    required
                  />
                  <button
                    type="submit"
                    class="btn btn-sm btn-solid theme-primary"
                    :disabled="inCorso"
                  >
                    Salva
                  </button>
                  <button type="button" class="btn btn-sm btn-link" @click="nuovaEmail = null">
                    Lascia stare
                  </button>
                  <div class="form-text w-100">
                    Vale subito nell'app; resta tra le correzioni da fare su BuonaStrada, e
                    all'importazione, se BuonaStrada ha un'altra email, scegli tu quale tenere.
                  </div>
                </form>
              </dd>
            </template>
            <template v-if="persona.cellulare">
              <dt class="col-5 md:col-3">Cellulare</dt>
              <dd class="col-7 md:col-9">
                <Telefono :numero="persona.cellulare" :di="`${persona.nome} ${persona.cognome}`" />
              </dd>
            </template>
            <template v-if="persona.professione">
              <dt class="col-5 md:col-3">Professione</dt>
              <dd class="col-7 md:col-9">{{ professione(persona.professione) }}</dd>
            </template>
            <template v-if="persona.indirizzo">
              <dt class="col-5 md:col-3">Indirizzo</dt>
              <dd class="col-7 md:col-9">{{ persona.indirizzo }} {{ persona.comune }}</dd>
            </template>
            <template v-if="persona.consenso_foto !== null">
              <dt class="col-5 md:col-3">Consenso foto</dt>
              <dd class="col-7 md:col-9">{{ persona.consenso_foto ? 'Sì' : 'No' }}</dd>
            </template>
          </dl>
          <CorrezioniPersona :id="persona.id" @cambiato="carica(persona.id)" />
          <PercorsoScout v-if="online" :persona="persona.id" />
          <TotemPersona v-if="online" :persona="persona.id" :nome="persona.nome" />
        </GruppoPagina>
        <GruppoPagina chiave="sanitaria" titolo="Scheda sanitaria">
          <section v-if="sanitarie" class="card card-body mb-5">
            <div class="d-flex align-items-center">
              <h2 class="h5 mb-0">Scheda sanitaria</h2>
              <RouterLink
                v-if="sanitarie.puo_modificare"
                :to="{ name: 'sanitarie', params: { id: persona.id } }"
                class="btn btn-sm btn-outline theme-primary ms-auto"
                >{{ sanitarie.compilate ? 'Modifica' : 'Compila' }}</RouterLink
              >
            </div>
            <SchedaSanitaria :dati="sanitarie" />
            <CartaSanitaria
              v-if="online"
              :persona="persona.id"
              :dati="sanitarie"
              @cambiata="(nuovi) => (sanitarie = nuovi)"
            />
            <AllegatiSanitari v-if="online" :persona="persona.id" @cambiati="ricaricaSanitarie" />
          </section>
          <p v-else-if="sanitarieSenzaRete" class="fg-2">
            La scheda sanitaria si apre solo con la rete: su questo dispositivo non ne resta una
            copia.
            <template v-if="sessione.capo">
              Farmaci e allergie dei ragazzi li hai anche senza rete in
              <RouterLink :to="{ name: 'campo' }">Al campo</RouterLink>, se li hai scaricati.
            </template>
          </p>
        </GruppoPagina>
        <GruppoPagina chiave="note" titolo="Note">
          <NotePersona :persona="persona.id" />
          <RegoleRapporto :persona="persona.id" />
        </GruppoPagina>
        <GruppoPagina chiave="squadriglia" titolo="Squadriglia">
          <TelefonoSquadriglia :id="persona.id" />
          <IncarichiSquadriglia :persona="persona.id" />
          <DerogheSquadriglia :id="persona.id" />
        </GruppoPagina>
        <GruppoPagina chiave="quote" titolo="Quote">
          <QuotePersona :id="persona.id" />
        </GruppoPagina>
        <GruppoPagina chiave="gestione" titolo="Account e gestione">
          <AccountPersona :id="persona.id" />
          <UscitaGruppo
            v-if="online"
            :persona="persona.id"
            :nome="persona.nome"
            @cambiato="carica(persona.id)"
          />
          <AutoiscrizionePersona
            v-if="online && persona.puo_segnare_autoiscrizione"
            :persona="persona.id"
            :nome="persona.nome"
            :segnato="!!persona.autoiscrizione"
            @cambiato="carica(persona.id)"
          />
          <LinkPersonale
            v-if="online && persona.puo_link_attivazione"
            :persona="persona.id"
            :nome="persona.nome"
          />
          <PassaggioInCoca
            v-if="online && (persona.puo_portare_in_coca || persona.puo_annullare_coca)"
            :persona="persona.id"
            :nome="persona.nome"
            :annullabile="!!persona.puo_annullare_coca"
            @cambiato="carica(persona.id)"
          />
          <CodiceSocioVero
            v-if="online && persona.puo_scrivere_codice_socio"
            :persona="persona.id"
            :nome="persona.nome"
            :a-mano="!!persona.codice_socio_a_mano_il"
            :codice="persona.codice_socio ?? ''"
            @cambiato="carica(persona.id)"
          />
          <EccezioneUnita
            v-if="online && persona.puo_gestire_eccezione_unita"
            :persona="persona.id"
            :nome="persona.nome"
            :unita-attuali="persona.unita"
            :eccezione="persona.eccezione_unita ?? null"
            @cambiato="carica(persona.id)"
          />
          <AbilitaCensito
            v-if="online && persona.puo_abilitare_come_censito"
            :persona="persona.id"
            :nome="persona.nome"
            :abilitato="!!persona.abilitato_come_censito_il"
            @cambiato="carica(persona.id)"
          />
          <RegistroAccessi v-if="online && persona.vede_registro_accessi" :id="persona.id" />
          <AvviaImpersonazione
            v-if="impersonabile"
            class="mb-5"
            :persona="persona.id"
            :nome="`${persona.nome} ${persona.cognome}`"
          />
          <!-- DEC-528: view only, for the capigruppo -->
          <p
            v-if="
              online &&
              sessione.profilo?.puo_vedere_come &&
              persona.id !== sessione.profilo?.persona?.id
            "
            class="mb-5"
          >
            <button
              type="button"
              class="btn btn-sm btn-outline theme-primary"
              @click="sessione.guardaCome({ persona_id: persona.id, ruolo: '' })"
            >
              Guarda l'app come {{ persona.nome }} {{ persona.cognome }}
            </button>
          </p>
          <p v-if="sessione.capogruppo" class="small">
            <RouterLink :to="{ name: 'fascicolo', params: { id: persona.id } }">
              Fascicolo completo e cancellazione (richieste dell'interessato)
            </RouterLink>
          </p>
        </GruppoPagina>
      </div>
    </template>
  </section>
</template>
