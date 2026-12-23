<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import {
  api,
  euro,
  type ArticoloShop,
  type DaDoveShop,
  type GestioneShop,
  type RichiestaStaffShop,
} from '@/api/qdc'
import NuovaRichiestaShop from '@/components/NuovaRichiestaShop.vue'
import ProvenienzaShop from '@/components/ProvenienzaShop.vue'
import RichiestaUnitaShop from '@/components/RichiestaUnitaShop.vue'
import { useErrore } from '@/composables/useErrore'
import { leggiGiustificativo } from '@/offline/giustificativo'
import { useSessioneStore } from '@/stores/sessione'

// The staff's side of the ScoutShop orders (DEC-485…DEC-488): confirm (price, when the family
// pays), cancel until ordered, order several at once with the amount really paid, mark ready
// and delivered. The capigruppo see every unit and may order for the group. The unit's own
// requests (DEC-497), the list for the order (DEC-500) and the items missing at the shop, with
// what the shop gave back (DEC-502). Several requests confirmed at once (DEC-534). The
// pieces taken from the stocks, which may split a request in two (DEC-543). Several ready or
// delivered at once (DEC-544). Online only.
const props = defineProps<{ catalogo: ArticoloShop[] }>()
const { errore, inCorso, esegui } = useErrore()
const sessione = useSessioneStore()
const dati = ref<GestioneShop | null>(null)
const ancheChiuse = ref(false)
const esito = ref('')
const oggi = () => new Date().toLocaleDateString('sv')
const traDueSettimane = () => new Date(Date.now() + 14 * 86400000).toLocaleDateString('sv')

async function carica() {
  dati.value = (await esegui(() => api.gestioneShop(ancheChiuse.value))) ?? null
}
watch(ancheChiuse, carica, { immediate: true })
async function ricarica() {
  await carica()
  await sessione.carica() // the menu counter
}

const STATI = ['INVIATA', 'CONFERMATA', 'ORDINATA', 'PRONTA', 'CONSEGNATA', 'ANNULLATA'] as const
const TITOLI: Record<string, string> = {
  INVIATA: 'Da confermare',
  DEPOSITO: 'Confermate, dal deposito',
  CONFERMATA: 'Confermate, da ordinare',
  ORDINATA: 'Ordinate',
  PRONTA: 'Pronte per il ritiro',
  CONSEGNATA: 'Consegnate',
  ANNULLATA: 'Annullate',
}
interface Sezione {
  chiave: string
  stato: (typeof STATI)[number]
  richieste: RichiestaStaffShop[]
}
const perStato = computed(() =>
  STATI.flatMap((stato): Sezione[] => {
    const richieste = (dati.value?.richieste ?? []).filter((r) => r.stato === stato)
    if (stato !== 'CONFERMATA') return [{ chiave: stato, stato, richieste }]
    // Those served from the stock wait for no order (DEC-543).
    return [
      { chiave: 'DEPOSITO', stato, richieste: richieste.filter((r) => r.dal_deposito) },
      { chiave: stato, stato, richieste: richieste.filter((r) => !r.dal_deposito) },
    ]
  }).filter((s) => s.richieste.length),
)

// --- One request ------------------------------------------------------------------------
const aperta = reactive({
  id: 0,
  azione: '' as '' | 'conferma' | 'annulla' | 'prezzo' | 'provenienza',
  quando_pagare: 'SUBITO',
  scadenza: traDueSettimane(),
  prezzo: '',
  motivo: '',
  daDove: { unita: 0, gruppo: 0 } as DaDoveShop,
})
// What the app proposes: the unit's stock, then the group's (DEC-543).
const proposta = (r: RichiestaStaffShop): DaDoveShop => ({
  unita: r.provenienza?.da_unita ?? 0,
  gruppo: r.provenienza?.da_gruppo ?? 0,
})
const inDeposito = (r: RichiestaStaffShop) =>
  !!r.provenienza && r.provenienza.liberi_unita + r.provenienza.liberi_gruppo > 0
function apri(r: RichiestaStaffShop, azione: typeof aperta.azione) {
  Object.assign(aperta, {
    id: r.id,
    azione,
    quando_pagare: 'SUBITO',
    scadenza: traDueSettimane(),
    prezzo: r.prezzo,
    motivo: '',
    daDove: proposta(r),
  })
}
async function fatto(promessa: () => Promise<unknown>, messaggio: string) {
  esito.value = ''
  if ((await esegui(promessa)) === undefined) return
  aperta.id = 0
  esito.value = messaggio
  await ricarica()
}
function conferma(r: RichiestaStaffShop) {
  return fatto(
    () =>
      api.confermaShop(r.id, {
        quando_pagare: aperta.quando_pagare,
        scadenza: aperta.quando_pagare === 'SUBITO' ? aperta.scadenza : null,
        prezzo: aperta.prezzo,
        ...(r.provenienza ? { da_dove: aperta.daDove } : {}),
      }),
    'Richiesta confermata: la famiglia riceve un avviso.',
  )
}
const annulla = (r: RichiestaStaffShop) =>
  fatto(() => api.annullaShop(r.id, aperta.motivo), 'Richiesta annullata.')
const cambiaPrezzo = (r: RichiestaStaffShop) =>
  fatto(() => api.prezzoShop(r.id, aperta.prezzo, aperta.motivo), 'Prezzo cambiato.')
const pronta = (r: RichiestaStaffShop) =>
  fatto(
    () => api.prontaShop(r.id),
    r.della_unita
      ? 'Segnata pronta.'
      : r.divisa
        ? 'Segnata pronta: la famiglia riceve un avviso quando ci sono tutti i pezzi.'
        : 'Segnata pronta: la famiglia riceve un avviso.',
  )
const consegnata = (r: RichiestaStaffShop) =>
  fatto(
    () => api.consegnataShop(r.id),
    r.per_deposito
      ? 'Arrivata: i pezzi sono in deposito.'
      : r.della_unita
        ? 'Segnata consegnata.'
        : 'Segnata consegnata: la famiglia riceve un avviso.',
  )
const cambiaDaDove = (r: RichiestaStaffShop) =>
  fatto(() => api.provenienzaShop(r.id, aperta.daDove), 'Cambiato da dove si prendono i pezzi.')
const mancante = (r: RichiestaStaffShop) =>
  fatto(
    () => api.mancanteShop(r.id),
    r.della_unita
      ? 'Segnata mancante: torna tra le richieste da ordinare.'
      : 'Segnata mancante: la famiglia riceve un avviso e sceglie se aspettare o annullare.',
  )
const aspetta = (r: RichiestaStaffShop) =>
  fatto(() => api.sceltaShop(r.id, 'ASPETTA'), "Segnato: si aspetta che l'articolo torni.")
const SCELTE: Record<string, string> = {
  '': 'da decidere se aspettare o annullare',
  ASPETTA: 'si aspetta che torni disponibile',
  ANNULLA: 'la famiglia vuole annullarla: restituisci la quota dalla ricevuta, poi annulla',
}

// --- Several ready or delivered at once (DEC-544): one email per family -------------------------
const daSegnare = reactive<Record<number, boolean>>({})
const puoEsserePronta = (r: RichiestaStaffShop) =>
  (r.stato === 'ORDINATA' && !r.per_deposito) ||
  (r.stato === 'CONFERMATA' && !!r.dal_deposito && !r.della_unita)
const consegnabile = (r: RichiestaStaffShop) =>
  r.stato === 'ORDINATA' || r.stato === 'PRONTA' || (r.stato === 'CONFERMATA' && !!r.dal_deposito)
const spuntate = (richieste: RichiestaStaffShop[]) => richieste.filter((r) => daSegnare[r.id])
function scegliDaSegnare(richieste: RichiestaStaffShop[], si: boolean) {
  for (const r of richieste) daSegnare[r.id] = si
}
async function segnaInsieme(
  richieste: RichiestaStaffShop[],
  chiamata: (ids: number[]) => Promise<unknown>,
  cosa: [string, string],
) {
  const n = richieste.length
  await fatto(
    () => chiamata(richieste.map((r) => r.id)),
    `${n === 1 ? `Una richiesta segnata ${cosa[0]}` : `${n} richieste segnate ${cosa[1]}`}` +
      (richieste.every((r) => r.della_unita) ? '.' : ': ogni famiglia riceve un solo avviso.'),
  )
  if (esito.value) for (const r of richieste) delete daSegnare[r.id]
}
const segnaPronte = (richieste: RichiestaStaffShop[]) =>
  segnaInsieme(richieste, api.pronteShop, ['pronta', 'pronte'])
const segnaConsegnate = (richieste: RichiestaStaffShop[]) =>
  segnaInsieme(richieste, api.consegneShop, ['consegnata', 'consegnate'])

// --- Several confirmed at once (DEC-534): one fee per person, one email per family -------------
const daConfermare = reactive<Record<number, boolean>>({})
const confermabili = computed(() =>
  (dati.value?.richieste ?? []).filter((r) => r.stato === 'INVIATA'),
)
const scelteConferma = computed(() => confermabili.value.filter((r) => daConfermare[r.id]))
const multipla = reactive({
  aperta: false,
  quando_pagare: 'SUBITO',
  scadenza: traDueSettimane(),
  prezzi: {} as Record<number, string>,
  daDove: {} as Record<number, DaDoveShop>,
})
function scegliDaConfermare(si: boolean) {
  for (const r of confermabili.value) daConfermare[r.id] = si
}
// A request ticked while the form is open gets its price too.
watch(
  scelteConferma,
  (scelte) => {
    for (const r of scelte) {
      multipla.prezzi[r.id] ??= r.prezzo
      multipla.daDove[r.id] ??= proposta(r)
    }
    if (!scelte.length) multipla.aperta = false
  },
  { immediate: true },
)
function apriMultipla() {
  Object.assign(multipla, {
    aperta: true,
    quando_pagare: 'SUBITO',
    scadenza: traDueSettimane(),
    prezzi: Object.fromEntries(scelteConferma.value.map((r) => [r.id, r.prezzo])),
    daDove: Object.fromEntries(scelteConferma.value.map((r) => [r.id, proposta(r)])),
  })
}
const totaleScelta = (r: RichiestaStaffShop) => Number(multipla.prezzi[r.id] || 0) * r.quantita
const perPersona = computed(() => {
  const totali = new Map<string, number>()
  for (const r of scelteConferma.value)
    totali.set(r.persona, (totali.get(r.persona) ?? 0) + totaleScelta(r))
  return [...totali]
})
async function confermaMultipla() {
  const n = scelteConferma.value.length
  await fatto(
    () =>
      api.confermaMolteShop({
        richieste: scelteConferma.value.map((r) => ({
          id: r.id,
          prezzo: Number(multipla.prezzi[r.id]).toFixed(2),
          ...(r.provenienza ? { da_dove: multipla.daDove[r.id]! } : {}),
        })),
        quando_pagare: multipla.quando_pagare,
        scadenza: multipla.quando_pagare === 'SUBITO' ? multipla.scadenza : null,
      }),
    n === 1
      ? 'Richiesta confermata: la famiglia riceve un avviso.'
      : `${n} richieste confermate: ogni famiglia riceve un solo avviso, con una quota per persona.`,
  )
  if (esito.value) {
    multipla.aperta = false
    for (const chiave of Object.keys(daConfermare)) delete daConfermare[Number(chiave)]
  }
}

// --- What the shop gave back for the missing items (DEC-502) -----------------------------------
const rimborso = reactive({ id: 0, importo: '', data: oggi(), cassa_id: null as number | null })
const casseRimborso = ref<{ id: number; nome: string }[]>([])
async function apriRimborso(o: GestioneShop['ordini_da_rimborsare'][number]) {
  Object.assign(rimborso, { id: o.id, importo: o.proposta, data: oggi(), cassa_id: null })
  casseRimborso.value = (await esegui(() => api.casseShop(o.unita_id === null, o.unita_id))) ?? []
  rimborso.cassa_id = casseRimborso.value[0]?.id ?? null
}
async function registraRimborso() {
  if (rimborso.cassa_id === null) return
  await fatto(
    () =>
      api.rimborsoOrdineShop(rimborso.id, {
        importo: Number(rimborso.importo).toFixed(2),
        data: rimborso.data,
        cassa_id: rimborso.cassa_id!,
      }),
    "Rimborso registrato: in prima nota riduce l'uscita dell'ordine.",
  )
  rimborso.id = 0
}

// --- The order ----------------------------------------------------------------------------
const scelte = reactive<Record<number, boolean>>({})
// What can go in an order: as the list for the order counts it (DEC-500, DEC-502, DEC-506).
const ordinabile = (r: RichiestaStaffShop) =>
  r.stato === 'CONFERMATA' && r.scelta_mancante !== 'ANNULLA' && !r.dal_deposito
const ordinabili = computed(() => (dati.value?.richieste ?? []).filter(ordinabile))
const daOrdinare = computed(() => ordinabili.value.filter((r) => scelte[r.id]))
const somma = (richieste: RichiestaStaffShop[]) =>
  richieste.reduce((t, r) => t + Number(r.totale), 0)
// "Tutte" leaves out what is missing at the shop: ticked by hand when it is back (DEC-512).
function scegliTutte(si: boolean) {
  for (const r of ordinabili.value) scelte[r.id] = si && !r.mancante_il
}
const piuUnita = computed(() => new Set(daOrdinare.value.map((r) => r.unita_id)).size > 1)
const ordine = reactive({
  data: oggi(),
  importo: '',
  cassa_id: null as number | null,
  del_gruppo: false,
  giustificativo: '',
})
const casse = ref<{ id: number; nome: string }[]>([])
watch(
  () => [daOrdinare.value.length, piuUnita.value, ordine.del_gruppo] as const,
  async () => {
    ordine.importo = somma(daOrdinare.value).toFixed(2)
    if (piuUnita.value) ordine.del_gruppo = true
    const primo = daOrdinare.value[0]
    if (!primo) return
    casse.value =
      (await esegui(() =>
        api.casseShop(ordine.del_gruppo, ordine.del_gruppo ? null : primo.unita_id),
      )) ?? []
    if (!casse.value.some((c) => c.id === ordine.cassa_id))
      ordine.cassa_id = casse.value[0]?.id ?? null
  },
)
async function scegliFattura(evento: Event) {
  const file = (evento.target as HTMLInputElement).files?.[0]
  ordine.giustificativo = file ? ((await esegui(() => leggiGiustificativo(file))) ?? '') : ''
}
async function ordina() {
  if (ordine.cassa_id === null) return
  await fatto(
    () =>
      api.ordinaShop({
        richieste: daOrdinare.value.map((r) => r.id),
        data: ordine.data,
        importo: Number(ordine.importo).toFixed(2),
        cassa_id: ordine.cassa_id!,
        del_gruppo: ordine.del_gruppo,
        giustificativo: ordine.giustificativo,
      }),
    "Ordine registrato: l'uscita è in prima nota.",
  )
  for (const chiave of Object.keys(scelte)) delete scelte[Number(chiave)]
}

const data = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
const perChi = computed(() =>
  (dati.value?.soci ?? []).map((s) => ({ id: s.id, nome: `${s.nome} (${s.unita})` })),
)
</script>

<template>
  <section v-if="dati">
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <RouterLink
      v-if="dati.richieste.some((r) => r.stato === 'CONFERMATA')"
      :to="{ name: 'scoutshop-elenco' }"
      class="btn btn-sm btn-outline theme-primary mb-3"
    >
      Elenco per l'ordine
    </RouterLink>
    <div class="form-field mb-3">
      <input id="shop-chiuse" v-model="ancheChiuse" type="checkbox" class="check" />
      <label for="shop-chiuse" class="small">Anche le consegnate e le annullate</label>
    </div>
    <p v-if="!perStato.length" class="small fg-2">Nessuna richiesta aperta.</p>

    <section v-for="{ chiave, stato, richieste } in perStato" :key="chiave" class="mb-5">
      <h2 class="h6">{{ TITOLI[chiave] }} ({{ richieste.length }})</h2>
      <!-- Several confirmed at once (DEC-534). -->
      <div v-if="stato === 'INVIATA'" class="d-flex flex-wrap align-items-center gap-3 mb-3 small">
        <span v-if="scelteConferma.length">
          Spuntate: <strong>{{ scelteConferma.length }}</strong>
        </span>
        <button
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          @click="scegliDaConfermare(true)"
        >
          Tutte
        </button>
        <button
          type="button"
          class="btn btn-sm btn-outline theme-secondary"
          :disabled="!scelteConferma.length"
          @click="scegliDaConfermare(false)"
        >
          Nessuna
        </button>
        <button
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="!scelteConferma.length || multipla.aperta"
          @click="apriMultipla"
        >
          Conferma le spuntate…
        </button>
      </div>
      <!-- Right under its button: after a long list it opened out of sight (#192). -->
      <form
        v-if="stato === 'INVIATA' && multipla.aperta && scelteConferma.length"
        class="card card-body mb-3"
        @submit.prevent="confermaMultipla"
      >
        <h3 class="h6">Conferma {{ scelteConferma.length }} richieste</h3>
        <p class="form-text">
          Ogni persona ha una sola quota «Rimborso acquisti ScoutShop» con il totale dei suoi
          articoli; ogni famiglia riceve un solo avviso con tutto quello che hai confermato.
        </p>
        <ul class="list-group mb-3">
          <li
            v-for="r in scelteConferma"
            :key="r.id"
            class="list-group-item d-flex flex-wrap align-items-center gap-3 small"
          >
            <span class="flex-grow-1">
              <strong>{{ r.persona }}</strong> · {{ r.nome_articolo }} {{ r.taglia }}
              <template v-if="r.quantita > 1"> ×{{ r.quantita }}</template>
            </span>
            <label class="visually-hidden" :for="`prezzo-multipla-${r.id}`"
              >Prezzo al pezzo di {{ r.nome_articolo }} per {{ r.persona }} (€)</label
            >
            <input
              :id="`prezzo-multipla-${r.id}`"
              v-model="multipla.prezzi[r.id]"
              type="number"
              step="0.01"
              min="0"
              class="form-control form-control-sm w-auto"
              required
            />
            <span>{{ euro(totaleScelta(r)) }}</span>
            <ProvenienzaShop
              v-if="inDeposito(r) && multipla.daDove[r.id]"
              v-model="multipla.daDove[r.id]!"
              :richiesta="r"
              class="w-100"
            />
          </li>
        </ul>
        <p class="small mb-3">
          <template v-for="([persona, totale], i) in perPersona" :key="persona"
            ><template v-if="i"> · </template>{{ persona }}: <strong>{{ euro(totale) }}</strong>
          </template>
        </p>
        <div class="row g-3 align-items-end">
          <div class="col-6 md:col-4">
            <label class="form-label small" for="quando-multipla">La famiglia paga</label>
            <select
              id="quando-multipla"
              v-model="multipla.quando_pagare"
              class="form-control form-control-sm"
            >
              <option value="SUBITO">Prima dell'ordine</option>
              <option value="CONSEGNA">Alla consegna</option>
            </select>
          </div>
          <div v-if="multipla.quando_pagare === 'SUBITO'" class="col-6 md:col-3">
            <label class="form-label small" for="scadenza-multipla">Entro il</label>
            <input
              id="scadenza-multipla"
              v-model="multipla.scadenza"
              type="date"
              :min="oggi()"
              class="form-control form-control-sm"
              required
            />
          </div>
          <div class="col-12 d-flex gap-3">
            <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
              Conferma
            </button>
            <button type="button" class="btn btn-sm btn-link" @click="multipla.aperta = false">
              Lascia stare
            </button>
          </div>
        </div>
      </form>
      <!-- The order's total and the choice of all at once (DEC-511, DEC-512). -->
      <div
        v-if="chiave === 'CONFERMATA' && ordinabili.length"
        class="d-flex flex-wrap align-items-center gap-3 mb-3 small"
      >
        <span>
          Da ordinare: <strong>{{ euro(somma(ordinabili)) }}</strong>
          <template v-if="daOrdinare.length">
            · spuntate: <strong>{{ euro(somma(daOrdinare)) }}</strong></template
          >
        </span>
        <button
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          @click="scegliTutte(true)"
        >
          Tutte
        </button>
        <button
          type="button"
          class="btn btn-sm btn-outline theme-secondary"
          :disabled="!daOrdinare.length"
          @click="scegliTutte(false)"
        >
          Nessuna
        </button>
      </div>
      <!-- Several ready or delivered at once (DEC-544). -->
      <div
        v-if="richieste.some(consegnabile)"
        class="d-flex flex-wrap align-items-center gap-3 mb-3 small"
      >
        <button
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          @click="scegliDaSegnare(richieste, true)"
        >
          Tutte
        </button>
        <button
          type="button"
          class="btn btn-sm btn-outline theme-secondary"
          :disabled="!spuntate(richieste).length"
          @click="scegliDaSegnare(richieste, false)"
        >
          Nessuna
        </button>
        <button
          v-if="richieste.some(puoEsserePronta)"
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="inCorso || !spuntate(richieste).some(puoEsserePronta)"
          @click="segnaPronte(spuntate(richieste).filter(puoEsserePronta))"
        >
          Segna pronte per il ritiro ({{ spuntate(richieste).filter(puoEsserePronta).length }})
        </button>
        <button
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="inCorso || !spuntate(richieste).length"
          @click="segnaConsegnate(spuntate(richieste))"
        >
          Segna consegnate ({{ spuntate(richieste).length }})
        </button>
      </div>
      <ul class="list-group">
        <li v-for="r in richieste" :key="r.id" class="list-group-item">
          <div class="d-flex flex-wrap align-items-baseline gap-3">
            <input
              v-if="ordinabile(r)"
              :id="`ordina-${r.id}`"
              v-model="scelte[r.id]"
              type="checkbox"
              class="check"
              :aria-label="`Ordina ${r.nome_articolo} per ${r.persona}`"
            />
            <input
              v-else-if="stato === 'INVIATA'"
              :id="`conferma-${r.id}`"
              v-model="daConfermare[r.id]"
              type="checkbox"
              class="check"
              :aria-label="`Conferma ${r.nome_articolo} per ${r.persona}`"
            />
            <input
              v-else-if="consegnabile(r)"
              :id="`segna-${r.id}`"
              v-model="daSegnare[r.id]"
              type="checkbox"
              class="check"
              :aria-label="`Scegli ${r.nome_articolo} per ${r.persona}`"
            />
            <strong>{{ r.persona }}</strong>
            <span v-if="r.della_unita" class="badge theme-secondary">per l'unità</span>
            <span v-if="r.per_deposito" class="badge theme-info">per il deposito</span>
            <span v-if="r.dal_deposito" class="badge theme-primary"
              >dal deposito · {{ r.nome_deposito }}</span
            >
            <span v-if="r.divisa" class="badge theme-secondary">parte di una richiesta divisa</span>
            <span>
              {{ r.nome_articolo }} {{ r.taglia }}
              <template v-if="r.quantita > 1"> ×{{ r.quantita }}</template>
            </span>
            <span class="ms-auto">{{ euro(r.totale) }}</span>
          </div>
          <div class="small fg-2">
            <template v-if="!r.della_unita">{{ r.unita }} · </template>chiesta il
            {{ data(r.creata_il) }}
            <template v-if="r.dallo_staff && !r.della_unita"> dallo staff</template>
            <template v-if="r.note"> · «{{ r.note }}»</template>
            <template v-if="r.da_pagare !== null">
              · quota {{ r.pagata ? 'pagata' : `da pagare ${euro(r.da_pagare)}`
              }}<template v-if="(r.articoli_nella_quota ?? 0) > 1">
                (in comune con altri {{ (r.articoli_nella_quota ?? 0) - 1 }} articoli)</template
              ></template
            >
            <template v-else-if="r.quando_pagare === 'CONSEGNA'"> · si paga alla consegna</template>
            <template v-if="r.motivo_annullamento"> · {{ r.motivo_annullamento }}</template>
          </div>
          <div v-if="r.mancante_il" class="small fg-danger">
            Mancante allo ScoutShop dal {{ data(r.mancante_il)
            }}<template v-if="!r.della_unita">: {{ SCELTE[r.scelta_mancante] }}</template>
          </div>

          <div v-if="aperta.id !== r.id" class="d-flex flex-wrap gap-1 mt-1">
            <button
              v-if="stato === 'INVIATA'"
              type="button"
              class="btn btn-sm btn-solid theme-primary"
              @click="apri(r, 'conferma')"
            >
              Conferma…
            </button>
            <button
              v-if="puoEsserePronta(r)"
              type="button"
              class="btn btn-sm btn-outline theme-primary"
              :disabled="inCorso"
              @click="pronta(r)"
            >
              Pronta per il ritiro
            </button>
            <button
              v-if="consegnabile(r)"
              type="button"
              class="btn btn-sm btn-outline theme-primary"
              :disabled="inCorso"
              @click="consegnata(r)"
            >
              {{ r.per_deposito ? 'Arrivata: metti in deposito' : 'Consegnata' }}
            </button>
            <button
              v-if="stato === 'CONFERMATA' && r.provenienza && (r.dal_deposito || inDeposito(r))"
              type="button"
              class="btn btn-sm btn-outline theme-primary"
              @click="apri(r, 'provenienza')"
            >
              {{ r.dal_deposito ? 'Cambia da dove…' : 'Prendi dal deposito…' }}
            </button>
            <button
              v-if="
                !r.dal_deposito &&
                ((stato === 'CONFERMATA' && !r.mancante_il) ||
                  stato === 'ORDINATA' ||
                  stato === 'PRONTA')
              "
              type="button"
              class="btn btn-sm btn-outline theme-warning"
              :disabled="inCorso"
              @click="mancante(r)"
            >
              Mancante allo ScoutShop
            </button>
            <button
              v-if="r.mancante_il && !r.della_unita && r.scelta_mancante === ''"
              type="button"
              class="btn btn-sm btn-outline theme-primary"
              :disabled="inCorso"
              @click="aspetta(r)"
            >
              La famiglia aspetta
            </button>
            <button
              v-if="['CONFERMATA', 'ORDINATA', 'PRONTA'].includes(stato)"
              type="button"
              class="btn btn-sm btn-link"
              @click="apri(r, 'prezzo')"
            >
              Cambia prezzo…
            </button>
            <button
              v-if="
                stato === 'INVIATA' ||
                stato === 'CONFERMATA' ||
                (stato === 'PRONTA' && r.dal_deposito)
              "
              type="button"
              class="btn btn-sm btn-link"
              @click="apri(r, 'annulla')"
            >
              Annulla…
            </button>
          </div>

          <form
            v-else-if="aperta.azione === 'conferma'"
            class="row g-3 align-items-end mt-1"
            @submit.prevent="conferma(r)"
          >
            <div class="col-6 md:col-3">
              <label class="form-label small" :for="`prezzo-${r.id}`">Prezzo al pezzo (€)</label>
              <input
                :id="`prezzo-${r.id}`"
                v-model="aperta.prezzo"
                type="number"
                step="0.01"
                min="0"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div class="col-6 md:col-4">
              <label class="form-label small" :for="`quando-${r.id}`">La famiglia paga</label>
              <select
                :id="`quando-${r.id}`"
                v-model="aperta.quando_pagare"
                class="form-control form-control-sm"
              >
                <option value="SUBITO">Prima dell'ordine</option>
                <option value="CONSEGNA">Alla consegna</option>
              </select>
            </div>
            <div v-if="aperta.quando_pagare === 'SUBITO'" class="col-6 md:col-3">
              <label class="form-label small" :for="`scadenza-${r.id}`">Entro il</label>
              <input
                :id="`scadenza-${r.id}`"
                v-model="aperta.scadenza"
                type="date"
                :min="oggi()"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div v-if="inDeposito(r)" class="col-12">
              <ProvenienzaShop v-model="aperta.daDove" :richiesta="r" />
            </div>
            <div class="col-12 d-flex gap-3">
              <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
                Conferma
              </button>
              <button type="button" class="btn btn-sm btn-link" @click="aperta.id = 0">
                Lascia stare
              </button>
            </div>
          </form>

          <form
            v-else-if="aperta.azione === 'provenienza'"
            class="mt-1"
            @submit.prevent="cambiaDaDove(r)"
          >
            <ProvenienzaShop v-model="aperta.daDove" :richiesta="r" />
            <div class="d-flex gap-3 mt-3">
              <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
                Salva
              </button>
              <button type="button" class="btn btn-sm btn-link" @click="aperta.id = 0">
                Lascia stare
              </button>
            </div>
          </form>

          <form
            v-else
            class="row g-3 align-items-end mt-1"
            @submit.prevent="aperta.azione === 'annulla' ? annulla(r) : cambiaPrezzo(r)"
          >
            <div v-if="aperta.azione === 'prezzo'" class="col-6 md:col-3">
              <label class="form-label small" :for="`nuovo-prezzo-${r.id}`"
                >Nuovo prezzo al pezzo (€)</label
              >
              <input
                :id="`nuovo-prezzo-${r.id}`"
                v-model="aperta.prezzo"
                type="number"
                step="0.01"
                min="0"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div class="col-12 md:col-6">
              <label class="form-label small" :for="`motivo-${r.id}`">{{
                r.della_unita ? 'Motivo' : 'Motivo (lo legge la famiglia)'
              }}</label>
              <input
                :id="`motivo-${r.id}`"
                v-model="aperta.motivo"
                maxlength="300"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div class="col-12 d-flex gap-3">
              <button
                type="submit"
                class="btn btn-sm btn-solid"
                :class="aperta.azione === 'annulla' ? 'theme-danger' : 'theme-primary'"
                :disabled="inCorso"
              >
                {{ aperta.azione === 'annulla' ? 'Annulla la richiesta' : 'Cambia il prezzo' }}
              </button>
              <button type="button" class="btn btn-sm btn-link" @click="aperta.id = 0">
                Lascia stare
              </button>
            </div>
          </form>
        </li>
      </ul>
    </section>

    <section v-if="dati.ordini_da_rimborsare.length" class="card card-body mb-5">
      <h2 class="h6">Rimborsi dallo ScoutShop</h2>
      <p class="form-text">
        Ordini già pagati in cui allo ScoutShop mancava qualcosa: quando la cooperativa restituisce
        i soldi, registrali qui. In prima nota diventano un'uscita negativa alla voce «Acquisti per
        ordini ScoutShop», che riduce il costo dell'ordine.
      </p>
      <ul class="list-group">
        <li v-for="o in dati.ordini_da_rimborsare" :key="o.id" class="list-group-item small">
          <div class="d-flex flex-wrap align-items-baseline gap-3">
            <strong>Ordine del {{ data(o.data) }}</strong>
            <span>pagato {{ euro(o.importo) }}</span>
            <span class="fg-2">mancano: {{ o.mancanti.join(', ') }}</span>
            <button
              v-if="rimborso.id !== o.id"
              type="button"
              class="btn btn-sm btn-link ms-auto"
              @click="apriRimborso(o)"
            >
              Registra il rimborso…
            </button>
          </div>
          <form
            v-if="rimborso.id === o.id"
            class="row g-3 align-items-end mt-1"
            @submit.prevent="registraRimborso"
          >
            <div class="col-6 md:col-3">
              <label class="form-label small" :for="`rimborso-importo-${o.id}`"
                >Restituito (€)</label
              >
              <input
                :id="`rimborso-importo-${o.id}`"
                v-model="rimborso.importo"
                type="number"
                step="0.01"
                min="0.01"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div class="col-6 md:col-3">
              <label class="form-label small" :for="`rimborso-data-${o.id}`">Data</label>
              <input
                :id="`rimborso-data-${o.id}`"
                v-model="rimborso.data"
                type="date"
                :max="oggi()"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div class="col-12 md:col-6">
              <label class="form-label small" :for="`rimborso-cassa-${o.id}`">In quale cassa</label>
              <select
                :id="`rimborso-cassa-${o.id}`"
                v-model="rimborso.cassa_id"
                class="form-control form-control-sm"
                required
              >
                <option v-for="c in casseRimborso" :key="c.id" :value="c.id">{{ c.nome }}</option>
              </select>
            </div>
            <div class="col-12 d-flex gap-3">
              <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
                Registra il rimborso
              </button>
              <button type="button" class="btn btn-sm btn-link" @click="rimborso.id = 0">
                Lascia stare
              </button>
            </div>
          </form>
        </li>
      </ul>
    </section>

    <form v-if="daOrdinare.length" class="card card-body mb-5" @submit.prevent="ordina">
      <h2 class="h6">Ordine allo ScoutShop ({{ daOrdinare.length }} richieste)</h2>
      <p class="form-text">
        Scrivi quanto hai pagato davvero allo ScoutShop (con spedizione e sconti): diventa un'uscita
        in prima nota alla voce «Acquisti per ordini ScoutShop». La parte delle richieste per
        l'unità non la rimborsa nessuno: la descrizione dell'uscita dice quant'è.
      </p>
      <div class="row g-3 align-items-end">
        <div v-if="dati.puo_ordinare_per_il_gruppo" class="col-12">
          <div class="form-field">
            <input
              id="shop-gruppo"
              v-model="ordine.del_gruppo"
              type="checkbox"
              class="check"
              :disabled="piuUnita"
            />
            <label for="shop-gruppo" class="small"
              >Ordine del gruppo (più unità insieme, cassa del gruppo)</label
            >
          </div>
        </div>
        <div class="col-6 md:col-3">
          <label class="form-label small" for="ordine-data">Data</label>
          <input
            id="ordine-data"
            v-model="ordine.data"
            type="date"
            :max="oggi()"
            class="form-control form-control-sm"
            required
          />
        </div>
        <div class="col-6 md:col-3">
          <label class="form-label small" for="ordine-importo">Pagato (€)</label>
          <input
            id="ordine-importo"
            v-model="ordine.importo"
            type="number"
            step="0.01"
            min="0.01"
            class="form-control form-control-sm"
            required
          />
        </div>
        <div class="col-12 md:col-6">
          <label class="form-label small" for="ordine-cassa">Da quale cassa</label>
          <select
            id="ordine-cassa"
            v-model="ordine.cassa_id"
            class="form-control form-control-sm"
            required
          >
            <option v-for="c in casse" :key="c.id" :value="c.id">{{ c.nome }}</option>
          </select>
        </div>
        <div class="col-12">
          <label class="form-label small" for="ordine-fattura"
            >Fattura o ricevuta (facoltativa)</label
          >
          <input
            id="ordine-fattura"
            type="file"
            accept="image/*,application/pdf"
            class="form-control form-control-sm"
            @change="scegliFattura"
          />
        </div>
      </div>
      <p v-if="piuUnita && !dati.puo_ordinare_per_il_gruppo" class="small fg-danger mt-1 mb-0">
        Hai scelto richieste di più unità: l'ordine del gruppo lo fanno i capigruppo.
      </p>
      <button
        type="submit"
        class="btn btn-sm btn-solid theme-primary align-self-start mt-3"
        :disabled="inCorso || (piuUnita && !dati.puo_ordinare_per_il_gruppo)"
      >
        Registra l'ordine
      </button>
    </form>

    <NuovaRichiestaShop
      v-if="perChi.length && props.catalogo.length"
      :per-chi="perChi"
      :catalogo="props.catalogo"
      per-una-famiglia
      @inviata="ricarica"
    />
    <RichiestaUnitaShop
      v-if="(dati.unita.length || dati.puo_ordinare_per_il_gruppo) && props.catalogo.length"
      :unita="dati.unita"
      :per-il-gruppo="dati.puo_ordinare_per_il_gruppo"
      :catalogo="props.catalogo"
      @inviata="carica"
    />
  </section>
</template>
