<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import {
  api,
  annoDelGiorno,
  euro,
  giustificativoMovimento,
  ricevutaPdf,
  nomeUnita,
  PERCORSO_MOVIMENTI,
  type Cassa,
  type Evento,
  type CassaIn,
  type Credito,
  type MetodoPagamento,
  type Pagamento,
  type SoldiPerUnita,
  type SoldiUnita,
  type ModelloD,
  type Movimento,
  type Unita,
  type Verifica,
  type VoceModelloD,
} from '@/api/qdc'
import CampoImporto from '@/components/CampoImporto.vue'
import CensimentiDaVersare from '@/components/CensimentiDaVersare.vue'
import CopiaLocale from '@/components/CopiaLocale.vue'
import ElencoCrediti from '@/components/ElencoCrediti.vue'
import RendicontoCompleto from '@/components/RendicontoCompleto.vue'
import SpeseCapi from '@/components/SpeseCapi.vue'
import { useErrore } from '@/composables/useErrore'
import { leggiConCache } from '@/offline/cache'
import { leggiGiustificativo } from '@/offline/giustificativo'
import { scrivi } from '@/offline/outbox'
import { useSessioneStore } from '@/stores/sessione'

// Cash book (DEC-85…DEC-88): the Co.Ca. sees every box, an R/S treasurer their unit's.
// Boxes, categories and movements are cached for offline use; a movement recorded
// offline waits in the queue with its photo. Never edited: reversed with a reason.
const sessione = useSessioneStore()
const { errore, inCorso, esegui } = useErrore()
const gestisce = computed(() => !!sessione.profilo?.gestisce_quote)

const annoCorrente = (() => {
  const oggi = new Date()
  return oggi.getMonth() >= 9 ? oggi.getFullYear() + 1 : oggi.getFullYear()
})()
const anno = ref(annoCorrente)
const etichetta = (fine: number) => `${fine - 1}/${String(fine).slice(-2)}`
const oggi = () => new Date().toLocaleDateString('sv')
const data = (iso: string) => new Date(iso).toLocaleDateString('it-IT')

const casse = ref<Cassa[]>([])
const voci = ref<VoceModelloD[]>([])
const unita = ref<Unita[]>([])
// Events a movement may belong to (a fundraising, a camp): those of the year shown.
const eventi = ref<Evento[]>([])
const scelta = ref<number | null>(null)
const movimenti = ref<Movimento[]>([])
const copiaDel = ref<string | null>(null)
const verifiche = ref<Verifica[]>([])
const rendiconto = ref<ModelloD | null>(null)
const esito = ref('')
const vista = ref<'movimenti' | 'unita' | 'spese' | 'rendiconto' | 'casse'>('movimenti')
// An outflow that took its unit below zero (DEC-463): said, never a block.
const avviso = ref('')

const cassa = computed(() => casse.value.find((c) => c.id === scelta.value) ?? null)
const nomeDellUnita = (id: number | null) =>
  id === null ? 'Gruppo' : (unita.value.find((u) => u.id === id)?.nome ?? '')
const etichettaUnita = (id: number | null) => {
  const trovata = unita.value.find((u) => u.id === id)
  return trovata ? nomeUnita(trovata) : 'Gruppo'
}

// Each unit's money: its part of the bank and PayPal accounts plus its cash (DEC-463).
const soldi = ref<SoldiPerUnita | null>(null)
async function caricaSoldi() {
  try {
    soldi.value = (await leggiConCache('soldi-per-unita', () => api.soldiPerUnita())).dati
  } catch {
    soldi.value = null
  }
}
const nomeRiga = (r: SoldiUnita) =>
  r.unita_ids.length ? r.unita_ids.map((id) => etichettaUnita(id)).join(' e ') : 'Gruppo'
const righeSoldi = computed(() => soldi.value?.righe ?? [])
const rigaDi = (unitaId: number | null) =>
  righeSoldi.value.find((r) =>
    unitaId === null ? !r.unita_ids.length : r.unita_ids.includes(unitaId),
  ) ?? null
// Above the movements of a cash box: the money of its unit (or of the group).
const rigaDellaCassa = computed(() =>
  cassa.value?.tipo === 'CONTANTI' ? rigaDi(cassa.value.unita_id) : null,
)
const conPaypal = computed(() => casse.value.some((c) => c.tipo === 'PAYPAL'))

// A part of the bank or PayPal account given to a unit, or back to the group: only whose the
// money is (DEC-463). The group treasurer and the capigruppo; online only.
const contiDelGruppo = computed(() => casse.value.filter((c) => c.tipo !== 'CONTANTI' && c.attiva))
const assegnazione = reactive({
  aperta: false,
  conto_id: null as number | null,
  unita_id: null as number | null,
  al_unita: true,
  importo: '',
  data: oggi(),
  motivo: '',
})
function apriAssegnazione() {
  Object.assign(assegnazione, {
    aperta: true,
    conto_id: contiDelGruppo.value[0]?.id ?? null,
    unita_id: null,
    al_unita: true,
    importo: '',
    data: oggi(),
    motivo: '',
  })
  esito.value = ''
  avviso.value = ''
}
async function assegna() {
  if (assegnazione.conto_id === null || assegnazione.unita_id === null) return
  const fatta = await esegui(() =>
    api.assegnaParteDelConto({
      conto_id: assegnazione.conto_id!,
      unita_id: assegnazione.unita_id!,
      importo: Number(assegnazione.importo).toFixed(2),
      data: assegnazione.data,
      al_unita: assegnazione.al_unita,
      motivo: assegnazione.motivo,
    }),
  )
  if (!fatta) return
  assegnazione.aperta = false
  esito.value = 'Assegnazione registrata.'
  avviso.value = fatta.avviso ?? ''
  await caricaSoldi()
}
// The units of the rows (one per pair with united cash), to choose from.
const unitaAssegnabili = computed(() =>
  righeSoldi.value.filter((r) => r.unita_ids.length).map((r) => r.unita_ids[0]!),
)

// The families' credits (DEC-553), for who keeps the group's fees; online only.
const crediti = ref<Credito[]>([])
const totaleCrediti = computed(() => crediti.value.reduce((s, c) => s + Number(c.residuo), 0))
const creditiDaRimborsare = computed(() => crediti.value.filter((c) => c.da_rimborsare).length)
async function caricaCrediti() {
  if (!gestisce.value) return
  try {
    crediti.value = await api.crediti()
  } catch {
    crediti.value = []
  }
}
async function creditoRimborsato(messaggio: string) {
  esito.value = messaggio
  await Promise.all([caricaCasse(), caricaMovimenti()])
}

async function caricaCasse() {
  void caricaSoldi()
  void caricaCrediti()
  const letto = await esegui(() => leggiConCache('casse', () => api.casse()))
  if (!letto) return
  casse.value = letto.dati
  copiaDel.value = letto.copiaDel
  if (scelta.value === null || !casse.value.some((c) => c.id === scelta.value)) {
    scelta.value = casse.value[0]?.id ?? null
  }
}

async function caricaMovimenti() {
  if (scelta.value === null) return
  const chiave = `movimenti:${scelta.value}:${anno.value}`
  const letto = await esegui(() =>
    leggiConCache(chiave, () => api.movimenti({ cassa: scelta.value!, anno: anno.value })),
  )
  movimenti.value = letto?.dati ?? []
  try {
    verifiche.value = await api.verifiche(scelta.value)
  } catch {
    verifiche.value = []
  }
}

async function caricaRendiconto() {
  try {
    rendiconto.value = await api.modelloD(anno.value)
  } catch {
    rendiconto.value = null // the Co.Ca. only
  }
}

onMounted(async () => {
  await caricaCasse()
  try {
    unita.value = (await leggiConCache('unita', () => api.unita())).dati
  } catch {
    unita.value = []
  }
  await caricaRendiconto()
})
watch([scelta, anno], caricaMovimenti, { immediate: true })
watch(
  anno,
  async (fine) => {
    try {
      const dati = await leggiConCache(`eventi:anno:${fine}`, () =>
        api.eventi({ dal: `${fine - 1}-10-01`, al: `${fine}-09-30`, archiviati: true }),
      )
      eventi.value = dati.dati.filter((e) => !e.riunione && !e.annullato)
    } catch {
      eventi.value = []
    }
  },
  { immediate: true },
)
watch(anno, caricaRendiconto)
watch(vista, (nuova) => {
  esito.value = ''
  avviso.value = ''
  if (nuova === 'rendiconto') void caricaRendiconto()
})

// --- New movement --------------------------------------------------------------------

const nuovo = reactive({
  aperto: false,
  tipo: 'USCITA' as 'ENTRATA' | 'USCITA' | 'GIROCONTO',
  data: oggi(),
  importo: '',
  descrizione: '',
  voce_id: '',
  unita_id: null as number | null,
  cassa_destinazione_id: null as number | null,
  evento_id: null as number | null,
  giustificativo: '',
  nomeFile: '',
})
// The categories of the movement's balance year (DEC-467).
watch(
  () => (nuovo.data ? annoDelGiorno(nuovo.data) : annoCorrente),
  async (annoVoci) => {
    voci.value =
      (
        await esegui(() =>
          leggiConCache(`voci-modello-d:${annoVoci}`, () => api.vociModelloD(annoVoci)),
        )
      )?.dati ?? []
    if (nuovo.voce_id && !voci.value.some((v) => v.id === nuovo.voce_id)) nuovo.voce_id = ''
  },
  { immediate: true },
)
const vociDelTipo = computed(() =>
  voci.value.filter((v) => v.lato === (nuovo.tipo === 'ENTRATA' ? 'E' : 'U')),
)
// A fundraising event's income and costs go to line C.2, occasional fundraising (DEC-476).
watch(
  () => [nuovo.evento_id, nuovo.tipo, voci.value] as const,
  ([evento_id]) => {
    const evento = eventi.value.find((e) => e.id === evento_id)
    if (evento?.tipo !== 'AUTOFINANZIAMENTO' || nuovo.voce_id) return
    nuovo.voce_id = vociDelTipo.value.find((v) => v.riga === 'C.2')?.id ?? ''
  },
)

function apriNuovo() {
  verifica.aperta = false
  Object.assign(nuovo, {
    aperto: true,
    data: oggi(),
    importo: '',
    descrizione: '',
    voce_id: '',
    unita_id: cassa.value?.unita_id ?? null,
    cassa_destinazione_id: null,
    evento_id: null,
    giustificativo: '',
    nomeFile: '',
  })
  esito.value = ''
}

async function scegliFile(
  evento: Event,
  destinazione: { giustificativo: string; nomeFile: string },
) {
  const file = (evento.target as HTMLInputElement).files?.[0]
  if (!file) return
  try {
    destinazione.giustificativo = await leggiGiustificativo(file)
    destinazione.nomeFile = file.name
  } catch (e) {
    errore.value = e instanceof Error ? e.message : 'File non leggibile.'
  }
}

async function registra() {
  if (!cassa.value) return
  const corpo = {
    cassa_id: cassa.value.id,
    tipo: nuovo.tipo,
    data: nuovo.data,
    importo: Number(nuovo.importo).toFixed(2),
    descrizione: nuovo.descrizione,
    voce_id: nuovo.tipo === 'GIROCONTO' ? '' : nuovo.voce_id,
    unita_id: nuovo.unita_id,
    cassa_destinazione_id: nuovo.tipo === 'GIROCONTO' ? nuovo.cassa_destinazione_id : null,
    evento_id: nuovo.tipo === 'GIROCONTO' ? null : nuovo.evento_id,
    giustificativo: nuovo.giustificativo,
  }
  const risultato = await esegui(() =>
    scrivi({
      metodo: 'POST',
      percorso: PERCORSO_MOVIMENTI,
      corpo,
      // Stored in clear in the queue: no names, no descriptions.
      descrizione: `${nuovo.tipo === 'ENTRATA' ? 'Entrata' : nuovo.tipo === 'USCITA' ? 'Uscita' : 'Giroconto'} di ${euro(corpo.importo)} (cassa n. ${corpo.cassa_id})`,
    }),
  )
  if (!risultato) return
  nuovo.aperto = false
  avviso.value = ''
  esito.value = risultato.inCoda
    ? 'Movimento salvato su questo dispositivo: sarà registrato appena torna la rete.'
    : 'Movimento registrato.'
  if (risultato.inCoda) return
  await Promise.all([caricaCasse(), caricaMovimenti(), caricaSoldi()])
  const unitaUscita = cassa.value.tipo === 'CONTANTI' ? cassa.value.unita_id : corpo.unita_id
  const riga = corpo.tipo === 'USCITA' ? rigaDi(unitaUscita) : null
  if (riga?.sotto_zero) {
    avviso.value =
      `Con questa uscita ${nomeRiga(riga)} spende più di quanto ha: ora è a ` +
      `${euro(riga.totale)} (conto, PayPal e cassa contanti). L'uscita è registrata lo stesso.`
  }
}

// --- Reversal and late photo --------------------------------------------------------------

const storno = reactive({ id: 0, motivo: '' })
async function storna() {
  if (!(await esegui(() => api.storna(storno.id, storno.motivo)))) return
  storno.id = 0
  esito.value = 'Movimento stornato.'
  await Promise.all([caricaCasse(), caricaMovimenti()])
}

// A reversed movement made by mistake goes with its reversal (DEC-492); the rest of a
// movement but amount and type changes (DEC-493). Both with a reason, the group only.
const cancellazione = reactive({ id: 0, motivo: '' })
async function cancella() {
  await esegui(() => api.cancellaMovimento(cancellazione.id, cancellazione.motivo))
  if (errore.value) return
  cancellazione.id = 0
  esito.value = 'Movimento e storno cancellati.'
  await Promise.all([caricaCasse(), caricaMovimenti()])
}
const modifica = reactive({
  id: 0,
  tipo: '' as string,
  motivo: '',
  data: '',
  descrizione: '',
  voce_id: '',
  unita_id: null as number | null,
  evento_id: null as number | null,
  cassa_id: 0,
  // A transfer, or a fee payment whose movements go together, keeps its box (DEC-555).
  cambia_cassa: false,
})
// Cash belongs to its unit: the unit is asked only for the other boxes.
const cassaModifica = computed(() => casse.value.find((c) => c.id === modifica.cassa_id) ?? null)
const vociModifica = ref<VoceModelloD[]>([])
async function apriModifica(m: Movimento) {
  Object.assign(modifica, {
    id: m.id,
    tipo: m.tipo,
    motivo: '',
    data: m.data,
    descrizione: m.descrizione,
    voce_id: m.voce_id ?? '',
    unita_id: m.unita_id,
    evento_id: m.evento_id,
    cassa_id: m.cassa_id,
    cambia_cassa: m.tipo !== 'GIROCONTO' && !m.da_quote,
  })
  const lato = m.tipo === 'ENTRATA' ? 'E' : 'U'
  vociModifica.value = ((await esegui(() => api.vociModelloD(annoDelGiorno(m.data)))) ?? []).filter(
    (v) => v.lato === lato,
  )
}
async function salvaModifica() {
  const { id, motivo, data, descrizione, voce_id, unita_id, evento_id, cassa_id } = modifica
  const dati = { motivo, data, descrizione, voce_id, unita_id, evento_id, cassa_id }
  const arrivo = cassa_id === cassa.value?.id ? null : cassaModifica.value
  if (!(await esegui(() => api.modificaMovimento(id, dati)))) return
  modifica.id = 0
  esito.value = arrivo ? `Movimento modificato: ora è in ${arrivo.nome}.` : 'Movimento modificato.'
  await Promise.all([caricaCasse(), caricaMovimenti()])
}

async function fotoDopo(evento: Event, movimento: Movimento) {
  const file = (evento.target as HTMLInputElement).files?.[0]
  if (!file) return
  const contenuto = await esegui(() => leggiGiustificativo(file))
  if (!contenuto) return
  if (await esegui(() => api.aggiungiGiustificativo(movimento.id, contenuto))) {
    await Promise.all([caricaCasse(), caricaMovimenti()])
  }
}

// --- Moving to the right box or unit (DEC-462) ------------------------------------------
// The capigruppo and the group treasurer: online only, all chosen or none.

const scelti = ref<Set<number>>(new Set())
watch([scelta, anno], () => {
  scelti.value = new Set()
  spostamento.aperto = false
})
function scegli(id: number, si: boolean) {
  const nuovi = new Set(scelti.value)
  if (si) nuovi.add(id)
  else nuovi.delete(id)
  scelti.value = nuovi
}
const spostabili = computed(() => movimenti.value.filter((m) => m.spostabile))
const tuttiScelti = computed(
  () => spostabili.value.length > 0 && spostabili.value.every((m) => scelti.value.has(m.id)),
)
function scegliTutti(si: boolean) {
  scelti.value = new Set(si ? spostabili.value.map((m) => m.id) : [])
}
const sceltiConQuote = computed(() =>
  movimenti.value.some((m) => scelti.value.has(m.id) && m.pagamento_id !== null),
)
const spostamento = reactive({
  aperto: false,
  cassa_id: null as number | null,
  unita: 'proposta' as 'proposta' | 'gruppo' | number,
  metodo: '' as MetodoPagamento | '',
  motivo: '',
})
const cassaArrivo = computed(() => casse.value.find((c) => c.id === spostamento.cassa_id) ?? null)
function apriSpostamento() {
  Object.assign(spostamento, {
    aperto: true,
    cassa_id: null,
    unita: 'proposta',
    metodo: '',
    motivo: '',
  })
  esito.value = ''
}
async function sposta() {
  if (spostamento.cassa_id === null) return
  const unitaScelta = spostamento.unita
  const fatto = await esegui(() =>
    api.spostaMovimenti({
      movimenti: [...scelti.value],
      cassa_id: spostamento.cassa_id!,
      motivo: spostamento.motivo,
      unita_proposta: unitaScelta === 'proposta',
      unita_id: typeof unitaScelta === 'number' ? unitaScelta : null,
      metodo: spostamento.metodo || null,
    }),
  )
  if (!fatto) return
  spostamento.aperto = false
  scelti.value = new Set()
  esito.value =
    fatto.spostati === 1 ? 'Movimento spostato.' : `${fatto.spostati} movimenti spostati.`
  await Promise.all([caricaCasse(), caricaMovimenti()])
}

// The receipt behind a fee income, to who sees those fees.
const ricevute = ref<Record<number, Pagamento | null>>({})
const ricevutaAperta = ref<number | null>(null)
async function mostraRicevuta(id: number) {
  if (ricevutaAperta.value === id) {
    ricevutaAperta.value = null
    return
  }
  if (!(id in ricevute.value)) {
    ricevute.value = { ...ricevute.value, [id]: (await esegui(() => api.pagamento(id))) ?? null }
  }
  ricevutaAperta.value = id
}

// --- Cash check (DEC-11) --------------------------------------------------------------------

const verifica = reactive({ aperta: false, data: oggi(), saldo_contato: '', motivo: '' })
const puoVerificare = computed(
  () => !!cassa.value?.puo_registrare && (cassa.value.unita_id !== null || gestisce.value),
)
async function registraVerifica() {
  if (!cassa.value) return
  const fatta = await esegui(() =>
    api.verificaCassa(cassa.value!.id, {
      data: verifica.data,
      saldo_contato: Number(verifica.saldo_contato).toFixed(2),
      motivo: verifica.motivo,
    }),
  )
  if (!fatta) return
  verifica.aperta = false
  esito.value = Number(fatta.differenza)
    ? `Verifica registrata, con una rettifica di ${euro(fatta.differenza)}.`
    : 'Verifica registrata: il saldo torna.'
  await Promise.all([caricaCasse(), caricaMovimenti()])
}

// --- Expenses paid by capi (DEC-86) --------------------------------------------------------

async function speseCambiate() {
  await Promise.all([caricaCasse(), caricaMovimenti(), sessione.carica()])
}

// --- Cash boxes (the group) -------------------------------------------------------------

// Fee payments with no movement: recorded before the boxes were set up, or with no box
// for them (DEC-152, DEC-468). Said on every tab to who keeps the group's cash.
const fuori = ref<{ pagamenti: number; importo: string } | null>(null)
const cassaRiporto = ref<number | null>(null)
watch(
  [vista, gestisce],
  async () => {
    if (!gestisce.value) return
    try {
      fuori.value = await api.fuoriPrimaNota()
    } catch {
      fuori.value = null // offline: said again when back online
    }
  },
  { immediate: true },
)
async function riporta() {
  const esitoRiporto = await esegui(() => api.riportaInPrimaNota(cassaRiporto.value))
  if (!esitoRiporto) return
  esito.value = `${esitoRiporto.riportati} pagamenti riportati in prima nota.`
  fuori.value = (await esegui(() => api.fuoriPrimaNota())) ?? null
  await caricaCasse()
}

const modificaCassa = ref<
  (CassaIn & { id: number | null; ha_movimenti?: boolean; saldoPrima?: string }) | null
>(null)
// A wrong initial balance is corrected also after the first movements, with a reason; the
// date no longer changes (DEC-491).
const saldoCorretto = computed(
  () =>
    !!modificaCassa.value?.ha_movimenti &&
    Number(modificaCassa.value.saldo_iniziale) !== Number(modificaCassa.value.saldoPrima),
)
function apriCassa(c: Cassa | null) {
  modificaCassa.value = c
    ? {
        ...c,
        saldo_iniziale: c.saldo_iniziale ?? '',
        saldoPrima: c.saldo_iniziale ?? '',
        motivo_saldo: '',
      }
    : {
        id: null,
        nome: '',
        tipo: 'CONTANTI',
        unita_id: null,
        saldo_iniziale: '0',
        data_saldo_iniziale: oggi(),
        attiva: true,
      }
}
async function salvaCassa() {
  const dati = modificaCassa.value
  if (!dati) return
  const corpo: CassaIn = {
    nome: dati.nome,
    tipo: dati.tipo,
    unita_id: dati.tipo === 'CONTANTI' ? dati.unita_id : null,
    saldo_iniziale: dati.saldo_iniziale,
    data_saldo_iniziale: dati.data_saldo_iniziale,
    attiva: dati.attiva,
    motivo_saldo: dati.motivo_saldo ?? '',
  }
  const fatto = await esegui(() =>
    dati.id ? api.modificaCassa(dati.id, corpo) : api.creaCassa(corpo),
  )
  if (!fatto) return
  modificaCassa.value = null
  await caricaCasse()
}

// The group's accounts (bank, PayPal, DEC-254) have no unit: it is on each movement.
const nomeTipo = (tipo: string) => (tipo === 'PAYPAL' ? 'Conto PayPal' : 'Conto bancario')
</script>

<template>
  <section>
    <div class="d-flex flex-wrap align-items-center gap-3 mb-3">
      <h1 class="h4 mb-0">Prima nota</h1>
      <RouterLink
        v-if="gestisce"
        :to="{ name: 'banca' }"
        class="btn btn-sm btn-outline theme-primary"
      >
        Estratto conto
      </RouterLink>
      <div class="d-flex align-items-center gap-1">
        <button
          type="button"
          class="btn btn-sm btn-link"
          aria-label="Anno precedente"
          @click="anno--"
        >
          ‹
        </button>
        <span>Anno {{ etichetta(anno) }}</span>
        <button
          type="button"
          class="btn btn-sm btn-link"
          aria-label="Anno successivo"
          @click="anno++"
        >
          ›
        </button>
      </div>
      <CopiaLocale :del="copiaDel" />
    </div>
    <nav class="d-flex flex-wrap gap-3 mb-5" aria-label="Sezioni della prima nota">
      <button
        v-for="[chiave, titolo] in [
          ['movimenti', 'Movimenti'],
          ...(righeSoldi.length ? [['unita', 'Per unità']] : []),
          ['spese', 'Spese da rimborsare'],
          ...(rendiconto ? [['rendiconto', 'Rendiconto']] : []),
          ...(gestisce ? [['casse', 'Casse']] : []),
        ]"
        :key="chiave"
        type="button"
        class="btn btn-sm"
        :class="vista === chiave ? 'btn-solid theme-primary' : 'btn-outline theme-primary'"
        @click="vista = chiave as typeof vista"
      >
        {{ titolo }}
      </button>
    </nav>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <div v-if="avviso" class="alert theme-warning small" role="status">
      <div>{{ avviso }}</div>
    </div>
    <div v-if="fuori?.pagamenti && vista !== 'casse'" class="alert theme-warning small">
      <div>
        {{ fuori.pagamenti }} pagamenti di quote ({{ euro(fuori.importo) }}) non sono in prima nota:
        non c'era una cassa adatta.
        <button type="button" class="btn btn-sm btn-link p-0" @click="vista = 'casse'">
          Riportali dalla scheda Casse</button
        >.
      </div>
    </div>

    <!-- Each unit's money (DEC-463) -->
    <template v-if="vista === 'unita' && soldi">
      <p class="form-text">
        I soldi di ogni unità: la sua parte del conto bancario<template v-if="conPaypal">
          e di PayPal</template
        >
        (i movimenti dell'unità dal {{ data(soldi.dal) }}) più la sua cassa contanti. Un'unità sotto
        zero ha speso più di quanto aveva.
      </p>
      <div class="overflow-x-auto">
        <table class="table table-sm align-middle">
          <thead>
            <tr>
              <th scope="col">Unità</th>
              <th scope="col" class="text-end text-nowrap">Conto</th>
              <th v-if="conPaypal" scope="col" class="text-end text-nowrap">PayPal</th>
              <th scope="col" class="text-end text-nowrap">Cassa</th>
              <th scope="col" class="text-end text-nowrap">Totale</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in righeSoldi" :key="r.unita_ids.join('-') || 'gruppo'">
              <th scope="row" class="fw-normal">
                {{ nomeRiga(r) }}
                <span v-if="r.sotto_zero" class="badge theme-danger">Sotto zero</span>
              </th>
              <td class="text-end text-nowrap">{{ euro(r.conto) }}</td>
              <td v-if="conPaypal" class="text-end text-nowrap">{{ euro(r.paypal) }}</td>
              <td class="text-end text-nowrap">{{ euro(r.cassa) }}</td>
              <td class="text-end text-nowrap fw-bold" :class="{ 'fg-danger': r.sotto_zero }">
                {{ euro(r.totale) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <button
        v-if="soldi.puo_assegnare && contiDelGruppo.length && !assegnazione.aperta"
        type="button"
        class="btn btn-sm btn-outline theme-primary mb-5"
        @click="apriAssegnazione"
      >
        Assegna una parte del conto
      </button>
      <form v-if="assegnazione.aperta" class="border rounded p-5 mb-5" @submit.prevent="assegna">
        <p class="form-text">
          Nessun soldo si muove: cambia solo di chi è una parte del conto. Per correggere,
          registrane una al contrario.
        </p>
        <div class="row g-3">
          <div class="md:col-6">
            <label class="form-label small" for="ass-verso">Verso</label>
            <select
              id="ass-verso"
              v-model="assegnazione.al_unita"
              class="form-control form-control-sm"
            >
              <option :value="true">Dal gruppo all'unità</option>
              <option :value="false">Dall'unità al gruppo</option>
            </select>
          </div>
          <div class="md:col-6">
            <label class="form-label small" for="ass-unita">Unità</label>
            <select
              id="ass-unita"
              v-model="assegnazione.unita_id"
              class="form-control form-control-sm"
              required
            >
              <option :value="null" disabled>Scegli…</option>
              <option v-for="id in unitaAssegnabili" :key="id" :value="id">
                {{ nomeRiga(rigaDi(id)!) }}
              </option>
            </select>
          </div>
          <div v-if="contiDelGruppo.length > 1" class="md:col-4">
            <label class="form-label small" for="ass-conto">Conto</label>
            <select
              id="ass-conto"
              v-model="assegnazione.conto_id"
              class="form-control form-control-sm"
              required
            >
              <option v-for="c in contiDelGruppo" :key="c.id" :value="c.id">{{ c.nome }}</option>
            </select>
          </div>
          <div class="md:col-4">
            <label class="form-label small" for="ass-importo">Importo</label>
            <CampoImporto id="ass-importo" v-model="assegnazione.importo" min="0.01" required />
          </div>
          <div class="md:col-4">
            <label class="form-label small" for="ass-data">Data</label>
            <input
              id="ass-data"
              v-model="assegnazione.data"
              type="date"
              :min="soldi.dal"
              :max="oggi()"
              class="form-control form-control-sm"
              required
            />
          </div>
          <div class="col-12">
            <label class="form-label small" for="ass-motivo">Motivo</label>
            <input
              id="ass-motivo"
              v-model="assegnazione.motivo"
              class="form-control form-control-sm"
              required
            />
          </div>
        </div>
        <div class="d-flex gap-3 mt-3">
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Assegna
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="assegnazione.aperta = false">
            Annulla
          </button>
        </div>
      </form>

      <template v-if="soldi.assegnazioni.length">
        <h2 class="h6">Parti del conto assegnate</h2>
        <ul class="list-group mb-5">
          <li v-for="a in soldi.assegnazioni" :key="a.id" class="list-group-item small">
            {{ data(a.data) }} · {{ euro(a.importo) }} di «{{ a.conto }}»
            {{ a.al_unita ? 'dal gruppo a' : 'al gruppo da' }}
            {{ rigaDi(a.unita_id) ? nomeRiga(rigaDi(a.unita_id)!) : etichettaUnita(a.unita_id) }}
            · {{ a.motivo }}<template v-if="a.registrata_da"> · {{ a.registrata_da }}</template>
          </li>
        </ul>
      </template>
    </template>

    <!-- Movements of one box -->
    <template v-if="vista === 'movimenti'">
      <p v-if="!casse.length && !inCorso" class="fg-2">
        Nessuna cassa configurata.<template v-if="gestisce">
          Aggiungile nella sezione Casse.</template
        >
      </p>
      <div class="row g-3 mb-5">
        <div v-for="c in casse" :key="c.id" class="col-12 md:col-4">
          <button
            type="button"
            class="card card-body h-100 w-100 text-start"
            :class="{ 'border-primary': c.id === scelta }"
            :aria-pressed="c.id === scelta"
            @click="scelta = c.id"
          >
            <strong>{{ c.nome }}</strong>
            <span class="small fg-2">{{
              c.tipo === 'CONTANTI' ? etichettaUnita(c.unita_id) : nomeTipo(c.tipo)
            }}</span>
            <span v-if="c.saldo !== null">Saldo {{ euro(c.saldo) }}</span>
            <span v-if="Number(c.crediti)" class="small fg-2"
              >di cui {{ euro(c.crediti!) }} a credito delle famiglie</span
            >
            <span v-if="c.senza_giustificativo" class="badge theme-warning align-self-start">
              {{
                c.senza_giustificativo === 1
                  ? '1 uscita senza giustificativo'
                  : `${c.senza_giustificativo} uscite senza giustificativo`
              }}
            </span>
            <span v-if="c.verifica_superata" class="badge theme-warning align-self-start"
              >Da verificare di nuovo</span
            >
            <span v-if="!c.attiva" class="badge theme-secondary align-self-start">Non attiva</span>
          </button>
        </div>
      </div>

      <details v-if="crediti.length" class="card card-body mb-5" :open="creditiDaRimborsare > 0">
        <summary>
          Crediti delle famiglie: <strong>{{ euro(totaleCrediti) }}</strong>
          <span v-if="creditiDaRimborsare" class="badge theme-warning ms-1"
            >{{ creditiDaRimborsare }} da rimborsare</span
          >
        </summary>
        <p class="small fg-2 mt-3">
          Soldi di quote già pagate, lasciati per le prossime: sono nei saldi, ma restano delle
          famiglie. L'app li usa da sola.
        </p>
        <ElencoCrediti
          :crediti="crediti"
          :casse="casse.filter((c) => c.puo_registrare && c.attiva)"
          @fatto="creditoRimborsato"
        />
      </details>

      <template v-if="cassa">
        <p v-if="rigaDellaCassa" class="small mb-3">
          Soldi di {{ nomeRiga(rigaDellaCassa) }}:
          <strong :class="{ 'fg-danger': rigaDellaCassa.sotto_zero }">{{
            euro(rigaDellaCassa.totale)
          }}</strong>
          (conto {{ euro(rigaDellaCassa.conto)
          }}<template v-if="conPaypal">, PayPal {{ euro(rigaDellaCassa.paypal) }}</template
          >, cassa {{ euro(rigaDellaCassa.cassa) }})
          <span v-if="rigaDellaCassa.sotto_zero" class="badge theme-danger">Sotto zero</span>
        </p>
        <div v-if="cassa.verifica_superata" class="alert theme-warning small" role="status">
          <div>
            Il saldo di «{{ cassa.nome }}» non corrisponde più ai soldi contati nella verifica del
            {{ data(cassa.verifica_superata) }}: dopo è stato registrato o stornato un movimento con
            una data precedente. Conta i soldi e fai una nuova verifica di cassa.
          </div>
        </div>
        <div class="d-flex flex-wrap gap-3 mb-3">
          <button
            v-if="cassa.puo_registrare && !nuovo.aperto"
            type="button"
            class="btn btn-sm btn-solid theme-primary"
            @click="apriNuovo"
          >
            Registra un movimento
          </button>
          <button
            v-if="puoVerificare && !verifica.aperta"
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            @click="
              Object.assign(verifica, { aperta: true, data: oggi(), saldo_contato: '', motivo: '' })
            "
          >
            Verifica di cassa
          </button>
        </div>

        <form v-if="nuovo.aperto" class="border rounded p-5 mb-5" @submit.prevent="registra">
          <div class="row g-3">
            <div class="md:col-4">
              <label class="form-label small" for="mov-tipo">Tipo</label>
              <select id="mov-tipo" v-model="nuovo.tipo" class="form-control form-control-sm">
                <option value="USCITA">Uscita</option>
                <option value="ENTRATA">Entrata</option>
                <option value="GIROCONTO">Giroconto verso un'altra cassa</option>
              </select>
            </div>
            <div class="md:col-4">
              <label class="form-label small" for="mov-data">Data</label>
              <input
                id="mov-data"
                v-model="nuovo.data"
                type="date"
                :max="oggi()"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div class="md:col-4">
              <label class="form-label small" for="mov-importo">Importo</label>
              <CampoImporto id="mov-importo" v-model="nuovo.importo" min="0.01" required />
            </div>
            <div class="col-12">
              <label class="form-label small" for="mov-descrizione">Descrizione</label>
              <input
                id="mov-descrizione"
                v-model="nuovo.descrizione"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div v-if="nuovo.tipo !== 'GIROCONTO'" class="col-12">
              <label class="form-label small" for="mov-voce">Voce del Modello D</label>
              <select
                id="mov-voce"
                v-model="nuovo.voce_id"
                class="form-control form-control-sm"
                required
              >
                <option value="" disabled>Scegli…</option>
                <option v-for="v in vociDelTipo" :key="v.id" :value="v.id">
                  {{ v.riga }} · {{ v.nome }}
                </option>
              </select>
            </div>
            <div v-else class="md:col-6">
              <label class="form-label small" for="mov-destinazione">Verso la cassa</label>
              <select
                id="mov-destinazione"
                v-model="nuovo.cassa_destinazione_id"
                class="form-control form-control-sm"
                required
              >
                <option
                  v-for="c in casse.filter((x) => x.id !== cassa!.id && x.attiva)"
                  :key="c.id"
                  :value="c.id"
                >
                  {{ c.nome }}
                </option>
              </select>
            </div>
            <div v-if="nuovo.tipo !== 'GIROCONTO' && eventi.length" class="md:col-6">
              <label class="form-label small" for="mov-evento">Per l'evento (facoltativo)</label>
              <select
                id="mov-evento"
                v-model="nuovo.evento_id"
                class="form-control form-control-sm"
              >
                <option :value="null">Nessuno</option>
                <option v-for="e in eventi" :key="e.id" :value="e.id">
                  {{ e.titolo }} ({{ new Date(e.inizio).toLocaleDateString('it-IT') }})
                </option>
              </select>
            </div>
            <div v-if="cassa.tipo !== 'CONTANTI'" class="md:col-6">
              <label class="form-label small" for="mov-unita">Per l'unità</label>
              <select id="mov-unita" v-model="nuovo.unita_id" class="form-control form-control-sm">
                <option :value="null">Gruppo</option>
                <option v-for="u in unita" :key="u.id" :value="u.id">{{ nomeUnita(u) }}</option>
              </select>
            </div>
            <div class="col-12">
              <label class="form-label small" for="mov-foto">
                Foto dello scontrino o della fattura (facoltativa)
              </label>
              <input
                id="mov-foto"
                type="file"
                accept="image/*,application/pdf"
                capture="environment"
                class="form-control form-control-sm"
                @change="scegliFile($event, nuovo)"
              />
              <div v-if="nuovo.tipo === 'USCITA' && !nuovo.giustificativo" class="form-text">
                Senza giustificativo l'uscita resta segnalata finché non lo aggiungi.
              </div>
            </div>
          </div>
          <div class="d-flex gap-3 mt-3">
            <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
              Registra
            </button>
            <button type="button" class="btn btn-sm btn-link" @click="nuovo.aperto = false">
              Annulla
            </button>
          </div>
        </form>

        <form
          v-if="verifica.aperta"
          class="border rounded p-5 mb-5"
          @submit.prevent="registraVerifica"
        >
          <p class="form-text">
            Conta i soldi (o guarda l'estratto conto) e scrivi quanto c'è: se non torna con il saldo
            dell'app, la differenza diventa una rettifica con il motivo che indichi.
          </p>
          <div class="row g-3">
            <div class="md:col-4">
              <label class="form-label small" for="ver-data">Data</label>
              <input
                id="ver-data"
                v-model="verifica.data"
                type="date"
                :max="oggi()"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div class="md:col-4">
              <label class="form-label small" for="ver-contato">Saldo contato</label>
              <CampoImporto id="ver-contato" v-model="verifica.saldo_contato" required />
            </div>
            <div class="md:col-4">
              <label class="form-label small" for="ver-motivo">Motivo di una differenza</label>
              <input
                id="ver-motivo"
                v-model="verifica.motivo"
                class="form-control form-control-sm"
              />
            </div>
          </div>
          <div class="d-flex gap-3 mt-3">
            <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
              Registra la verifica
            </button>
            <button type="button" class="btn btn-sm btn-link" @click="verifica.aperta = false">
              Annulla
            </button>
          </div>
        </form>

        <p v-if="!movimenti.length && !inCorso" class="fg-2">
          Nessun movimento nell'anno {{ etichetta(anno) }}.
        </p>
        <div v-if="spostabili.length" class="d-flex flex-wrap align-items-center gap-3 mb-3">
          <div class="form-field mb-0">
            <input
              id="sposta-tutti"
              type="checkbox"
              class="check"
              :checked="tuttiScelti"
              @change="scegliTutti(($event.target as HTMLInputElement).checked)"
            />
            <label for="sposta-tutti" class="small">Scegli tutti</label>
          </div>
          <button
            v-if="scelti.size && !spostamento.aperto"
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            @click="apriSpostamento"
          >
            Sposta in… ({{ scelti.size }})
          </button>
        </div>
        <form v-if="spostamento.aperto" class="border rounded p-5 mb-5" @submit.prevent="sposta">
          <p class="form-text">
            Per un movimento finito nella cassa o nell'unità sbagliata: cambiano solo la cassa e
            l'unità, importo e data restano. I movimenti di uno stesso pagamento si spostano
            insieme. Il cambio resta nel registro delle modifiche con il motivo.
          </p>
          <div class="row g-3">
            <div class="md:col-6">
              <label class="form-label small" for="sposta-cassa">Nella cassa</label>
              <select
                id="sposta-cassa"
                v-model="spostamento.cassa_id"
                class="form-control form-control-sm"
                required
              >
                <option :value="null" disabled>Scegli…</option>
                <option v-for="c in casse.filter((x) => x.attiva)" :key="c.id" :value="c.id">
                  {{ c.nome }}{{ c.id === cassa.id ? " (la stessa: cambia solo l'unità)" : '' }}
                </option>
              </select>
            </div>
            <div v-if="cassaArrivo && cassaArrivo.tipo !== 'CONTANTI'" class="md:col-6">
              <label class="form-label small" for="sposta-unita">Per l'unità</label>
              <select
                id="sposta-unita"
                v-model="spostamento.unita"
                class="form-control form-control-sm"
              >
                <option value="proposta">Quella dell'evento o quella che aveva</option>
                <option value="gruppo">Gruppo</option>
                <option v-for="u in unita" :key="u.id" :value="u.id">{{ nomeUnita(u) }}</option>
              </select>
            </div>
            <div v-else-if="cassaArrivo" class="md:col-6 small fg-2 align-self-end">
              In una cassa contanti il movimento è di {{ etichettaUnita(cassaArrivo.unita_id) }}.
            </div>
            <div v-if="sceltiConQuote" class="md:col-6">
              <label class="form-label small" for="sposta-metodo">
                Come hanno pagato le quote
              </label>
              <select
                id="sposta-metodo"
                v-model="spostamento.metodo"
                class="form-control form-control-sm"
              >
                <option value="">Lascia com'è</option>
                <option value="CONTANTI">Contanti</option>
                <option value="BONIFICO">Bonifico</option>
                <option value="CARTA">Carta o POS</option>
                <option value="PAYPAL">PayPal</option>
                <option value="ALTRO">Altro</option>
              </select>
              <div class="form-text">La ricevuta riscaricata riporta il modo corretto.</div>
            </div>
            <div class="col-12">
              <label class="form-label small" for="sposta-motivo">Perché li sposti?</label>
              <input
                id="sposta-motivo"
                v-model="spostamento.motivo"
                class="form-control form-control-sm"
                required
              />
            </div>
          </div>
          <div class="d-flex gap-3 mt-3">
            <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
              Sposta
            </button>
            <button type="button" class="btn btn-sm btn-link" @click="spostamento.aperto = false">
              Annulla
            </button>
          </div>
        </form>
        <ul class="list-group mb-5">
          <li v-for="m in movimenti" :key="m.id" class="list-group-item">
            <div class="d-flex flex-wrap justify-content-between gap-3">
              <span class="d-flex align-items-start gap-3">
                <input
                  v-if="m.spostabile"
                  :id="`scegli-${m.id}`"
                  type="checkbox"
                  class="check mt-1"
                  :aria-label="`Scegli ${m.descrizione} del ${data(m.data)}`"
                  :checked="scelti.has(m.id)"
                  @change="scegli(m.id, ($event.target as HTMLInputElement).checked)"
                />
                <span :class="{ 'text-decoration-line-through': m.stornato }">
                  {{ data(m.data) }} · {{ m.descrizione }}
                </span>
              </span>
              <strong
                :class="
                  Number(m.cassa_id === cassa.id ? m.effetto : m.importo) < 0 ? 'fg-danger' : ''
                "
              >
                {{ euro(m.cassa_id === cassa.id ? m.effetto : m.importo) }}
              </strong>
            </div>
            <div class="small fg-2">
              {{ m.tipo_nome }}
              <template v-if="m.voce_riga"> · {{ m.voce_riga }} {{ m.voce_nome }}</template>
              <template v-if="m.cassa_destinazione">
                ·
                {{
                  m.cassa_id === cassa.id ? `verso ${m.cassa_destinazione}` : `da ${m.cassa}`
                }}</template
              >
              <template v-if="cassa.tipo !== 'CONTANTI'">
                · {{ nomeDellUnita(m.unita_id) }}</template
              >
              <template v-if="m.evento"> · {{ m.evento }}</template>
              <template v-if="m.registrato_da"> · {{ m.registrato_da }}</template>
            </div>
            <div v-if="m.ricevuta" class="small">
              Ricevuta n. {{ m.ricevuta }} · {{ m.metodo_nome }}
              <button
                v-if="m.puo_vedere_pagamento"
                type="button"
                class="btn btn-sm btn-link"
                :aria-expanded="ricevutaAperta === m.pagamento_id"
                @click="mostraRicevuta(m.pagamento_id!)"
              >
                {{ ricevutaAperta === m.pagamento_id ? 'Nascondi' : 'Dettaglio' }}
              </button>
            </div>
            <div
              v-if="ricevutaAperta === m.pagamento_id && m.pagamento_id && ricevute[m.pagamento_id]"
              class="small border rounded p-3 my-1"
            >
              <div>Ha pagato {{ ricevute[m.pagamento_id]!.versato_da }}</div>
              <ul class="mb-1">
                <li v-for="r in ricevute[m.pagamento_id]!.righe" :key="r.quota_id">
                  {{ r.persona }}: {{ r.descrizione }}, {{ euro(r.importo) }}
                </li>
              </ul>
              <a :href="ricevutaPdf(m.pagamento_id)" download>Scarica la ricevuta</a>
            </div>
            <div v-if="m.motivo_spostamento" class="small fg-2">
              Spostato: {{ m.motivo_spostamento }}
            </div>
            <div v-if="m.storno_di" class="small">
              Storno<template v-if="m.motivo_storno">: {{ m.motivo_storno }}</template>
            </div>
            <div class="d-flex flex-wrap align-items-center gap-3 small">
              <a v-if="m.ha_giustificativo" :href="giustificativoMovimento(m.id)" target="_blank">
                Giustificativo
              </a>
              <template v-else-if="m.senza_giustificativo">
                <span class="badge theme-warning">Senza giustificativo</span>
                <label v-if="cassa.puo_registrare" class="btn btn-sm btn-link mb-0">
                  Aggiungi foto
                  <input
                    type="file"
                    accept="image/*,application/pdf"
                    capture="environment"
                    class="d-none"
                    @change="fotoDopo($event, m)"
                  />
                </label>
              </template>
              <button
                v-if="
                  cassa.puo_registrare &&
                  !m.stornato &&
                  m.tipo !== 'RETTIFICA' &&
                  !m.storno_di &&
                  !m.da_quote &&
                  m.cassa_id === cassa.id
                "
                type="button"
                class="btn btn-sm btn-link"
                @click="Object.assign(storno, { id: m.id, motivo: '' })"
              >
                Storna
              </button>
              <button
                v-if="m.modificabile && m.cassa_id === cassa.id"
                type="button"
                class="btn btn-sm btn-link"
                @click="apriModifica(m)"
              >
                Modifica…
              </button>
              <button
                v-if="m.cancellabile && m.cassa_id === cassa.id"
                type="button"
                class="btn btn-sm btn-link"
                @click="Object.assign(cancellazione, { id: m.id, motivo: '' })"
              >
                Cancella…
              </button>
            </div>
            <form
              v-if="cancellazione.id === m.id"
              class="d-flex flex-wrap align-items-end gap-3 mt-3"
              @submit.prevent="cancella"
            >
              <div class="flex-grow-1">
                <label class="form-label small" :for="`cancella-${m.id}`"
                  >Perché lo cancelli?</label
                >
                <input
                  :id="`cancella-${m.id}`"
                  v-model="cancellazione.motivo"
                  class="form-control form-control-sm"
                  required
                />
              </div>
              <button type="submit" class="btn btn-sm btn-solid theme-danger" :disabled="inCorso">
                Cancella movimento e storno
              </button>
              <button type="button" class="btn btn-sm btn-link" @click="cancellazione.id = 0">
                Lascia stare
              </button>
              <div class="form-text w-100">
                Per un movimento creato per errore e già stornato: spariscono tutti e due, i saldi
                non cambiano; il motivo resta nel registro delle modifiche.
              </div>
            </form>
            <form
              v-if="modifica.id === m.id"
              class="row g-3 align-items-end mt-1"
              @submit.prevent="salvaModifica"
            >
              <div class="col-6 md:col-3">
                <label class="form-label small" :for="`mod-data-${m.id}`">Data</label>
                <input
                  :id="`mod-data-${m.id}`"
                  v-model="modifica.data"
                  type="date"
                  class="form-control form-control-sm"
                  required
                />
              </div>
              <div class="col-12 md:col-9">
                <label class="form-label small" :for="`mod-descr-${m.id}`">Descrizione</label>
                <input
                  :id="`mod-descr-${m.id}`"
                  v-model="modifica.descrizione"
                  maxlength="300"
                  class="form-control form-control-sm"
                  required
                />
              </div>
              <div v-if="modifica.tipo !== 'GIROCONTO'" class="col-12 md:col-6">
                <label class="form-label small" :for="`mod-voce-${m.id}`">Voce del Modello D</label>
                <select
                  :id="`mod-voce-${m.id}`"
                  v-model="modifica.voce_id"
                  class="form-control form-control-sm"
                  required
                >
                  <option v-for="v in vociModifica" :key="v.id" :value="v.id">
                    {{ v.riga }} · {{ v.nome }}
                  </option>
                </select>
              </div>
              <div v-if="modifica.cambia_cassa" class="col-12 md:col-6">
                <label class="form-label small" :for="`mod-cassa-${m.id}`">Cassa</label>
                <select
                  :id="`mod-cassa-${m.id}`"
                  v-model="modifica.cassa_id"
                  class="form-control form-control-sm"
                  required
                >
                  <option
                    v-for="c in casse.filter((x) => x.attiva || x.id === m.cassa_id)"
                    :key="c.id"
                    :value="c.id"
                  >
                    {{ c.nome }}
                  </option>
                </select>
              </div>
              <div v-if="(cassaModifica ?? cassa).tipo !== 'CONTANTI'" class="col-6 md:col-3">
                <label class="form-label small" :for="`mod-unita-${m.id}`">Unità</label>
                <select
                  :id="`mod-unita-${m.id}`"
                  v-model="modifica.unita_id"
                  class="form-control form-control-sm"
                >
                  <option :value="null">Gruppo</option>
                  <option v-for="u in unita" :key="u.id" :value="u.id">{{ nomeUnita(u) }}</option>
                </select>
              </div>
              <div class="col-6 md:col-3">
                <label class="form-label small" :for="`mod-evento-${m.id}`">Evento</label>
                <select
                  :id="`mod-evento-${m.id}`"
                  v-model="modifica.evento_id"
                  class="form-control form-control-sm"
                >
                  <option :value="null">Nessuno</option>
                  <option v-for="e in eventi" :key="e.id" :value="e.id">{{ e.titolo }}</option>
                </select>
              </div>
              <div class="col-12">
                <label class="form-label small" :for="`mod-motivo-${m.id}`"
                  >Perché lo modifichi?</label
                >
                <input
                  :id="`mod-motivo-${m.id}`"
                  v-model="modifica.motivo"
                  maxlength="300"
                  class="form-control form-control-sm"
                  required
                />
              </div>
              <div class="col-12 d-flex gap-3">
                <button
                  type="submit"
                  class="btn btn-sm btn-solid theme-primary"
                  :disabled="inCorso"
                >
                  Salva
                </button>
                <button type="button" class="btn btn-sm btn-link" @click="modifica.id = 0">
                  Lascia stare
                </button>
              </div>
              <div class="col-12 form-text">
                Importo e tipo non cambiano: per quelli storna il movimento. La data resta nell'anno
                associativo e non supera una verifica di cassa; il motivo resta nel registro delle
                modifiche.
              </div>
            </form>
            <form
              v-if="storno.id === m.id"
              class="d-flex flex-wrap align-items-end gap-3 mt-3"
              @submit.prevent="storna"
            >
              <div class="flex-grow-1">
                <label class="form-label small" :for="`storno-${m.id}`">Perché lo storni?</label>
                <input
                  :id="`storno-${m.id}`"
                  v-model="storno.motivo"
                  class="form-control form-control-sm"
                  required
                />
              </div>
              <button type="submit" class="btn btn-sm btn-solid theme-danger" :disabled="inCorso">
                Storna
              </button>
              <button type="button" class="btn btn-sm btn-link" @click="storno.id = 0">
                Lascia stare
              </button>
              <div class="form-text w-100">
                Lo storno corregge un errore: ha la data del movimento, così restano nello stesso
                anno.
              </div>
            </form>
          </li>
        </ul>

        <template v-if="verifiche.length">
          <h2 class="h6">Verifiche di cassa</h2>
          <ul class="list-group">
            <li v-for="v in verifiche" :key="v.id" class="list-group-item small">
              {{ data(v.data) }}: contati {{ euro(v.saldo_contato) }}, nell'app
              {{ euro(v.saldo_app) }}
              <template v-if="Number(v.differenza)">
                · differenza {{ euro(v.differenza) }} ({{ v.motivo }})</template
              >
              <template v-if="v.registrata_da"> · {{ v.registrata_da }}</template>
            </li>
          </ul>
        </template>
      </template>
    </template>

    <!-- Expenses paid by capi -->
    <SpeseCapi v-if="vista === 'spese'" :casse="casse" :unita="unita" @cambiato="speseCambiate" />

    <!-- The complete Modello D (DEC-477) -->
    <template v-if="vista === 'rendiconto' && rendiconto">
      <RendicontoCompleto :anno="anno" />
      <h2 class="h6">Saldi di oggi</h2>
      <ul class="list-group">
        <li
          v-for="c in rendiconto.saldi"
          :key="c.id"
          class="list-group-item d-flex justify-content-between"
        >
          {{ c.nome }} <strong>{{ c.saldo === null ? '—' : euro(c.saldo) }}</strong>
        </li>
      </ul>
    </template>

    <!-- Cash boxes (the group) -->
    <template v-if="vista === 'casse' && gestisce">
      <CensimentiDaVersare
        :anno="anno"
        :casse="casse.filter((c) => c.attiva)"
        @versati="caricaCasse"
      />
      <p class="form-text">
        Un conto bancario per il gruppo (le unità si indicano su ogni movimento, anche quelli con la
        carta) e una cassa contanti per unità. Dopo i primi movimenti il saldo iniziale si corregge
        solo scrivendo il motivo, e la sua data non cambia più.
      </p>
      <div v-if="fuori?.pagamenti" class="alert theme-warning small">
        <div>
          {{ fuori.pagamenti }} pagamenti di quote ({{ euro(fuori.importo) }}) non sono in prima
          nota: sono stati registrati quando non c'era una cassa adatta (prima di configurare le
          casse, o con PayPal senza la sua cassa). Crea la cassa che manca o scegline una.
          <form class="d-flex flex-wrap align-items-end gap-3 mt-3" @submit.prevent="riporta">
            <div>
              <label class="form-label small" for="riporto-cassa">In quale cassa</label>
              <select
                id="riporto-cassa"
                v-model="cassaRiporto"
                class="form-control form-control-sm"
              >
                <option :value="null">
                  Automatica: contanti nella cassa dell'unità, il resto nel conto
                </option>
                <option v-for="c in casse" :key="c.id" :value="c.id">{{ c.nome }}</option>
              </select>
            </div>
            <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
              Riportali in prima nota
            </button>
          </form>
        </div>
      </div>
      <button
        v-if="!modificaCassa"
        type="button"
        class="btn btn-sm btn-outline theme-primary mb-3"
        @click="apriCassa(null)"
      >
        Nuova cassa
      </button>
      <form v-if="modificaCassa" class="border rounded p-5 mb-5" @submit.prevent="salvaCassa">
        <div class="row g-3">
          <div class="md:col-6">
            <label class="form-label small" for="cassa-nome">Nome</label>
            <input
              id="cassa-nome"
              v-model="modificaCassa.nome"
              class="form-control form-control-sm"
              required
            />
          </div>
          <div class="md:col-6">
            <label class="form-label small" for="cassa-tipo">Tipo</label>
            <select
              id="cassa-tipo"
              v-model="modificaCassa.tipo"
              class="form-control form-control-sm"
            >
              <option value="CONTANTI">Contanti</option>
              <option value="BANCA">Conto bancario</option>
              <option value="PAYPAL">Conto PayPal</option>
            </select>
          </div>
          <div v-if="modificaCassa.tipo === 'CONTANTI'" class="md:col-6">
            <label class="form-label small" for="cassa-unita">Unità</label>
            <select
              id="cassa-unita"
              v-model="modificaCassa.unita_id"
              class="form-control form-control-sm"
            >
              <option :value="null">Gruppo</option>
              <option v-for="u in unita" :key="u.id" :value="u.id">{{ nomeUnita(u) }}</option>
            </select>
          </div>
          <div class="md:col-3">
            <label class="form-label small" for="cassa-saldo">Saldo iniziale</label>
            <CampoImporto id="cassa-saldo" v-model="modificaCassa.saldo_iniziale" required />
          </div>
          <div class="md:col-3">
            <label class="form-label small" for="cassa-data">Alla data</label>
            <input
              id="cassa-data"
              v-model="modificaCassa.data_saldo_iniziale"
              type="date"
              class="form-control form-control-sm"
              :disabled="modificaCassa.ha_movimenti"
              required
            />
          </div>
          <div v-if="saldoCorretto" class="col-12">
            <label class="form-label small" for="cassa-motivo"
              >Perché correggi il saldo iniziale?</label
            >
            <input
              id="cassa-motivo"
              v-model="modificaCassa.motivo_saldo"
              maxlength="300"
              class="form-control form-control-sm"
              required
            />
            <div class="form-text">
              Il motivo resta nel registro delle modifiche. Se la cassa ha già una verifica, il
              saldo si corregge con una verifica nuova.
            </div>
          </div>
          <div class="col-12 form-field">
            <div class="switch">
              <input
                id="cassa-attiva"
                v-model="modificaCassa.attiva"
                type="checkbox"
                role="switch"
              />
            </div>
            <label for="cassa-attiva">Attiva</label>
          </div>
        </div>
        <div class="d-flex gap-3 mt-3">
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Salva
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="modificaCassa = null">
            Annulla
          </button>
        </div>
      </form>
      <ul class="list-group">
        <li
          v-for="c in casse"
          :key="c.id"
          class="list-group-item d-flex justify-content-between align-items-center"
        >
          <span>
            {{ c.nome }}
            <span class="small fg-2">
              · {{ c.tipo === 'CONTANTI' ? etichettaUnita(c.unita_id) : nomeTipo(c.tipo) }}
              <template v-if="c.saldo_iniziale !== null"
                >· saldo iniziale {{ euro(c.saldo_iniziale) }} al
                {{ data(c.data_saldo_iniziale) }}</template
              >
            </span>
          </span>
          <button type="button" class="btn btn-sm btn-link" @click="apriCassa(c)">Modifica</button>
        </li>
      </ul>
    </template>
  </section>
</template>
