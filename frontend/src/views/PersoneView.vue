<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { api, nomeUnita, type PersonaElenco, type Unita } from '@/api/qdc'
import Avatar from '@/components/Avatar.vue'
import BarraRubrica from '@/components/BarraRubrica.vue'
import CopiaLocale from '@/components/CopiaLocale.vue'
import EtaFuture from '@/components/EtaFuture.vue'
import InvitiMultipli from '@/components/InvitiMultipli.vue'
import { conFigli } from '@/components/sceltaDaElenco'
import SceltaChip from '@/components/SceltaChip.vue'
import { useErrore } from '@/composables/useErrore'
import { useRubrica } from '@/composables/useRubrica'
import { leggiConCache } from '@/offline/cache'
import { useNavigazioneStore } from '@/stores/navigazione'
import { useSessioneStore } from '@/stores/sessione'

// Members (capi and ragazzi) or parents, each with its own search.
const props = defineProps<{ tipo: 'soci' | 'genitori' }>()
const sessione = useSessioneStore()
const navigazione = useNavigazioneStore()
const route = useRoute()
const router = useRouter()
const { errore, inCorso, esegui } = useErrore()

const persone = ref<PersonaElenco[]>([])
const unita = ref<Unita[]>([])
const unitaScelta = ref<number | undefined>(
  route.query.unita ? Number(route.query.unita) : undefined,
)
const filtro = ref(typeof route.query.cerca === 'string' ? route.query.cerca : '')
// The order (DEC-427): surname (default), name, or codice socio (members only).
type Ordine = 'cognome' | 'nome' | 'codice'
const ORDINI: Ordine[] = ['cognome', 'nome', 'codice']
const ordine = ref<Ordine>(
  ORDINI.includes(route.query.ordine as Ordine) ? (route.query.ordine as Ordine) : 'cognome',
)
const confronta = new Intl.Collator('it', { sensitivity: 'base', numeric: true }).compare
// From the unit page, «Aggiungi alla rubrica» opens this list ready to choose (DEC-302).
const rubrica = useRubrica()
rubrica.attiva.value = route.query.rubrica === '1'
const copiaDel = ref<string | null>(null)
// Several invitations at once (DEC-308): the list gives way to the candidates.
const invitando = ref(false)
// The ragazzi's ages in the next years (DEC-532): for the capi, not one «in attesa».
const vedeEta = computed(
  () => props.tipo === 'soci' && sessione.capo && !sessione.profilo?.capo_in_attesa,
)
const etaFuture = ref(route.query.eta === '1')
watch(etaFuture, (si) => {
  if (si !== (route.query.eta === '1'))
    router.replace({ query: { ...route.query, eta: si ? '1' : undefined } })
})

// The parents' way into the app (DEC-450): shown to the capi, and a filter.
type Accesso = 'tutti' | 'account' | 'invitati' | 'senza'
const accesso = ref<Accesso>('tutti')
const conAccesso = computed(() => persone.value.some((p) => p.accesso))
const passaAccesso = (p: PersonaElenco) =>
  accesso.value === 'tutti' ||
  (accesso.value === 'account' && p.accesso === 'ACCOUNT') ||
  (accesso.value === 'invitati' && p.accesso === 'INVITATO') ||
  (accesso.value === 'senza' && (p.accesso === 'MAI' || p.accesso === 'SCADUTO'))
const ETICHETTE = {
  ACCOUNT: { testo: 'account attivo', tema: 'theme-success' },
  INVITATO: { testo: 'invitato', tema: 'theme-warning' },
  SCADUTO: { testo: 'invito scaduto', tema: 'theme-danger' },
  MAI: { testo: 'mai invitato', tema: 'theme-secondary' },
} as const
function etichettaAccesso(p: PersonaElenco): { testo: string; tema: string } | null {
  if (!p.accesso) return null
  const base = ETICHETTE[p.accesso]
  if (p.accesso === 'INVITATO' && p.invito_valido_fino_al) {
    const giorno = new Date(p.invito_valido_fino_al).toLocaleDateString('it-IT')
    return { ...base, testo: `invitato, valido fino al ${giorno}` }
  }
  if (p.accesso === 'MAI' && p.senza_email) return { ...base, testo: 'mai invitato, senza email' }
  return base
}

const visibili = computed(() => {
  const testo = filtro.value.trim().toLowerCase()
  const trovate = (
    testo
      ? persone.value.filter((p) => `${p.cognome} ${p.nome}`.toLowerCase().includes(testo))
      : persone.value
  ).filter(passaAccesso)
  const perNome = (a: PersonaElenco, b: PersonaElenco) =>
    confronta(a.nome, b.nome) || confronta(a.cognome, b.cognome)
  const perCognome = (a: PersonaElenco, b: PersonaElenco) =>
    confronta(a.cognome, b.cognome) || confronta(a.nome, b.nome)
  const perCodice = (a: PersonaElenco, b: PersonaElenco) =>
    // Who has no codice socio goes last.
    !a.codice_socio !== !b.codice_socio
      ? a.codice_socio
        ? -1
        : 1
      : confronta(a.codice_socio ?? '', b.codice_socio ?? '') || perCognome(a, b)
  const regola =
    ordine.value === 'nome'
      ? perNome
      : ordine.value === 'codice' && props.tipo === 'soci'
        ? perCodice
        : perCognome
  return [...trovate].sort(regola)
})

/** «Nome Cognome» when ordered by name, «Cognome Nome» otherwise (DEC-427). */
const nomeIn = (p: PersonaElenco) =>
  conFigli(ordine.value === 'nome' ? `${p.nome} ${p.cognome}` : `${p.cognome} ${p.nome}`, p.figli)

// Parents with no child in a unit today are left out, unless asked (DEC-449); with a unit
// chosen the list is its members' parents, all active.
const inattivi = ref(false)

async function caricaPersone() {
  const conInattivi = props.tipo === 'genitori' && !unitaScelta.value && inattivi.value
  const chiave = `persone:${props.tipo}:${unitaScelta.value ?? 'tutte'}${conInattivi ? ':inattivi' : ''}`
  const letto = await esegui(() =>
    leggiConCache(chiave, () => api.persone(unitaScelta.value, props.tipo, conInattivi)),
  )
  if (letto) {
    persone.value = letto.dati
    copiaDel.value = letto.copiaDel
  }
}

onMounted(async () => {
  if (sessione.capo) {
    const letto = await esegui(() => leggiConCache('unita', api.unita))
    if (letto) unita.value = letto.dati
  }
  await caricaPersone()
})
watch([unitaScelta, inattivi], caricaPersone)
// The unit, the search and the order stay in the address: back from a person, the list is as
// it was.
watch([unitaScelta, filtro, ordine], ([u, testo, o]) => {
  const query = {
    ...route.query,
    unita: u?.toString(),
    cerca: testo || undefined,
    ordine: o === 'cognome' ? undefined : o,
  }
  if (
    query.unita !== route.query.unita ||
    query.cerca !== route.query.cerca ||
    query.ordine !== route.query.ordine
  )
    router.replace({ query })
})
watch(
  () => props.tipo,
  () => {
    filtro.value = ''
    caricaPersone()
  },
)
watch(
  () => props.tipo,
  (tipo) => (navigazione.elencoPersone = tipo === 'genitori' ? 'genitori' : 'persone'),
  { immediate: true },
)
</script>

<template>
  <section>
    <h1 class="h4 mb-5">{{ tipo === 'soci' ? 'Soci' : 'Genitori' }}</h1>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <CopiaLocale :del="copiaDel" />
    <div class="row g-3 mb-5">
      <div v-if="unita.length" class="col-12">
        <SceltaChip
          v-model="unitaScelta"
          :scelte="[
            { valore: undefined, nome: 'Tutte le unità' },
            ...unita.map((u) => ({ valore: u.id, nome: nomeUnita(u) })),
          ]"
          etichetta="Unità"
        />
      </div>
      <div v-if="!(vedeEta && etaFuture)" class="col-12">
        <input v-model="filtro" class="form-control" type="search" placeholder="Cerca per nome" />
      </div>
      <div v-if="tipo === 'genitori' && !unitaScelta" class="col-12 form-field mb-0">
        <input id="genitori-inattivi" v-model="inattivi" type="checkbox" class="check" />
        <label for="genitori-inattivi">Mostra anche gli inattivi (senza figli in un'unità)</label>
      </div>
      <div
        v-if="tipo === 'genitori' && conAccesso"
        class="col-12 d-flex align-items-center flex-wrap gap-3"
        data-filtro-accesso
      >
        <span class="small fg-2">Accesso</span>
        <SceltaChip
          v-model="accesso"
          :scelte="[
            { valore: 'tutti', nome: 'Tutti' },
            { valore: 'account', nome: 'Con account' },
            { valore: 'invitati', nome: 'Invitati' },
            { valore: 'senza', nome: 'Senza account' },
          ]"
          etichetta="Accesso all'app"
        />
      </div>
      <div
        v-if="!(vedeEta && etaFuture)"
        class="col-12 d-flex align-items-center flex-wrap gap-3"
        data-ordine
      >
        <span class="small fg-2">Ordina per</span>
        <SceltaChip
          v-model="ordine"
          :scelte="[
            { valore: 'cognome', nome: 'Cognome' },
            { valore: 'nome', nome: 'Nome' },
            ...(tipo === 'soci' ? [{ valore: 'codice' as Ordine, nome: 'Codice socio' }] : []),
          ]"
          etichetta="Ordina per"
        />
      </div>
    </div>
    <div v-if="vedeEta && !rubrica.attiva.value && !invitando" class="mb-5">
      <button
        type="button"
        class="btn btn-outline theme-primary btn-sm"
        :aria-pressed="etaFuture"
        @click="etaFuture = !etaFuture"
      >
        {{ etaFuture ? "Torna all'elenco" : 'Età nei prossimi anni' }}
      </button>
    </div>
    <EtaFuture v-if="vedeEta && etaFuture" :unita="unitaScelta" />
    <template v-else>
      <BarraRubrica v-if="!invitando" :rubrica="rubrica" :tutti="visibili.map((p) => p.id)" />
      <InvitiMultipli
        v-if="sessione.capo && !rubrica.attiva.value"
        v-model:attivo="invitando"
        :unita="unitaScelta"
        :tipo="tipo"
      />
      <p v-if="inCorso" class="fg-2">Caricamento…</p>
      <div v-else-if="!invitando" class="list-group">
        <template v-for="p in visibili" :key="p.id">
          <!-- Choosing whom to put in the phone's contacts (DEC-302). -->
          <label
            v-if="rubrica.attiva.value"
            class="list-group-item list-group-item-action d-flex align-items-center gap-3"
          >
            <input
              type="checkbox"
              class="check"
              :checked="rubrica.scelti.value.has(p.id)"
              @change="rubrica.alterna(p.id)"
            />
            <!-- The row ticks the person; the avatar still opens the file (DEC-314). -->
            <Avatar
              :nome="`${p.nome} ${p.cognome}`"
              :scheda="p.id"
              dimensione="sm"
              tenue
              aria-hidden="true"
            />
            <span class="me-auto">{{ nomeIn(p) }}</span>
          </label>
          <RouterLink
            v-else
            :to="{ name: 'persona', params: { id: p.id } }"
            class="list-group-item list-group-item-action d-flex align-items-center gap-3"
          >
            <Avatar :nome="`${p.nome} ${p.cognome}`" dimensione="sm" tenue aria-hidden="true" />
            <!-- The codice socio after the name (and the children), the badge last: the badges
               stay aligned whether a row has a codice or not (#151). -->
            <span class="me-auto"
              >{{ nomeIn(p)
              }}<template v-if="p.codice_socio">
                - <span class="fg-2 small">{{ p.codice_socio }}</span></template
              ></span
            >
            <span
              v-if="etichettaAccesso(p)"
              class="badge"
              :class="etichettaAccesso(p)!.tema"
              data-accesso
              >{{ etichettaAccesso(p)!.testo }}</span
            >
          </RouterLink>
        </template>
        <p v-if="!visibili.length" class="fg-2">
          {{ tipo === 'soci' ? 'Nessun socio.' : 'Nessun genitore.' }}
        </p>
      </div>
    </template>
  </section>
</template>
