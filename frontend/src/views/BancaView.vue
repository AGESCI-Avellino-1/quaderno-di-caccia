<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'

import {
  api,
  annoDelGiorno,
  euro,
  nomeUnita,
  type Cassa,
  type CarteUnita,
  type ConfermaRiga,
  type RigaBanca,
  type RigheBanca,
  type TransazionePOS,
  type Unita,
  type VoceModelloD,
  type FormatoConto,
} from '@/api/qdc'
import CampoImporto from '@/components/CampoImporto.vue'
import FormatoEstrattoConto from '@/components/FormatoEstrattoConto.vue'
import SezioneApribile from '@/components/SezioneApribile.vue'
import { useErrore } from '@/composables/useErrore'

// The bank statement (DEC-93, DEC-221…DEC-224): the group treasurer and the
// capigruppo load the bank's movements and confirm, line by line, what each one is in
// the cash book. The app proposes; nothing is recorded without a confirmation. Online
// only: the bank's text holds personal data and is never stored on the device. The
// PayPal account loads PayPal's activity the same way (DEC-494); on the bank account,
// Nexi's list of POS payments explains the bank's POS payouts (DEC-495); another bank's
// file is read with the account's own format (DEC-503). The app proposes again what was
// chosen for a line with the same text, and the optional AI a category for the lines without
// one (DEC-513): always confirmed by the treasurer.
const { errore, inCorso, esegui } = useErrore()
const conti = ref<Cassa[]>([])
const casse = ref<Cassa[]>([])
const conto = ref<number | null>(null)
const contoScelto = computed(() => conti.value.find((c) => c.id === conto.value) ?? null)
const suPaypal = computed(() => contoScelto.value?.tipo === 'PAYPAL')
// Where money paid into the account may come from, or go to: a cash box, PayPal, the
// bank (DEC-465, DEC-494); never the account itself.
const altreCasse = computed(() => casse.value.filter((c) => c.id !== conto.value))
const dati = ref<RigheBanca | null>(null)
const carte = ref<CarteUnita | null>(null)
const unita = ref<Unita[]>([])
// The categories of each balance year met in the lines (DEC-467).
const voci = ref<Record<number, VoceModelloD[]>>({})
const esito = ref('')
// An outflow that took its unit below zero (DEC-463): said, never a block.
const avviso = ref('')

onMounted(async () => {
  const tutte = await esegui(() => api.casse())
  if (!tutte) return
  casse.value = tutte.filter((c) => c.attiva)
  conti.value = casse.value.filter((c) => c.tipo === 'BANCA' || c.tipo === 'PAYPAL')
  conto.value = conti.value[0]?.id ?? null
  unita.value = (await esegui(() => api.unita())) ?? []
  carte.value = (await esegui(() => api.carteUnita())) ?? null
  await caricaRighe()
})

// --- Another bank's format (DEC-503) ------------------------------------------------------
const mostraFormato = ref(false)
const formatoConto = ref<FormatoConto | null>(null)
// A format without the balance's column: the balances may be written by hand.
const saldiAMano = computed(
  () =>
    !suPaypal.value && !!formatoConto.value?.formato && !formatoConto.value.formato.colonna_saldo,
)
const saldi = reactive({ saldo_iniziale: '', saldo_finale: '' })
async function caricaFormato() {
  formatoConto.value =
    conto.value !== null && !suPaypal.value
      ? ((await esegui(() => api.formatoConto(conto.value!))) ?? null)
      : null
}

async function caricaRighe() {
  if (conto.value === null) return
  await caricaFormato()
  const letto = await esegui(() => api.righeBanca(conto.value!))
  if (!letto) return
  dati.value = letto
  for (const r of letto.righe) prepara(r)
  daConfermare.value = letto.righe.filter((r) => r.imparata).map((r) => r.id)
  proposteIa.value = new Set([...proposteIa.value].filter((id) => scelte[id]))
  for (const a of new Set(letto.righe.map((r) => annoDelGiorno(r.data)))) {
    if (!voci.value[a]) voci.value[a] = (await esegui(() => api.vociModelloD(a))) ?? []
  }
}

// --- Loading the file -----------------------------------------------------------------
const file = ref<File | null>(null)
async function carica() {
  if (!file.value || conto.value === null) return
  const f = file.value
  const conSaldi: Record<string, string> =
    saldiAMano.value && saldi.saldo_iniziale !== '' && saldi.saldo_finale !== ''
      ? { saldo_iniziale: String(saldi.saldo_iniziale), saldo_finale: String(saldi.saldo_finale) }
      : {}
  const fatto = await esegui(() => api.caricaEstratto(conto.value!, f, conSaldi))
  if (!fatto) return
  saldi.saldo_iniziale = saldi.saldo_finale = ''
  const gia = fatto.righe_gia_presenti
  esito.value =
    fatto.formato === 'pos'
      ? `Caricati ${fatto.righe_nuove} pagamenti con il POS` +
        (gia ? `, ${gia} erano già stati caricati` : '') +
        '.'
      : `Caricate ${fatto.righe_nuove} righe nuove` +
        (gia ? `, ${gia} erano già state caricate` : '') +
        '.'
  if (fatto.abbinate)
    esito.value += ` ${fatto.abbinate} accrediti del POS hanno ritrovato i loro pagamenti.`
  if (fatto.senza_controllo_saldi)
    esito.value += ' Il file non ha i saldi: questa volta il controllo dei saldi è saltato.'
  file.value = null
  await caricaRighe()
}

// --- One line ---------------------------------------------------------------------------
interface Scelta {
  versato_da: string
  importi: Record<number, string>
  famiglia: number
  descrizione: string
  voce_id: string
  unita_id: number | null
  cassa_destinazione_id: number | null
  cassa_origine_id: number | null
}
const scelte = reactive<Record<number, Scelta>>({})

function prepara(r: RigaBanca) {
  const famiglia = r.famiglie[0]
  const prima = scelte[r.id]
  scelte[r.id] = {
    versato_da: r.ordinante,
    famiglia: 0,
    importi: Object.fromEntries(
      (famiglia?.quote ?? []).map((q) => [q.id, Number(q.proposto) ? q.proposto : '']),
    ),
    descrizione: '',
    voce_id: r.uscita?.voce_id ?? '',
    unita_id: r.uscita?.unita_id ?? null,
    cassa_destinazione_id: r.uscita?.cassa_destinazione_id ?? null,
    cassa_origine_id: r.cassa_origine_id,
  }
  const s = scelte[r.id]!
  const ultima = r.imparata
  if (ultima?.azione === 'movimento') {
    Object.assign(s, {
      voce_id: ultima.voce_id,
      unita_id: ultima.unita_id,
      descrizione: ultima.descrizione,
    })
  } else if (ultima?.azione === 'giroconto') {
    s.descrizione = ultima.descrizione
    if (entrata(r)) s.cassa_origine_id = ultima.altra_cassa_id
    else s.cassa_destinazione_id = ultima.altra_cassa_id
  } else if (prima && proposteIa.value.has(r.id)) {
    // The AI's category stays after reloading the lines.
    s.voce_id = prima.voce_id
  }
}

// --- As last time, several lines at once (DEC-513) ------------------------------------------
const daConfermare = ref<number[]>([])
const comeUltimaVolta = computed(() => (dati.value?.righe ?? []).filter((r) => r.imparata))
function cosaFa(r: RigaBanca): string {
  const u = r.imparata!
  if (u.azione === 'giroconto') {
    const altra = casse.value.find((c) => c.id === u.altra_cassa_id)?.nome ?? "un'altra cassa"
    return entrata(r) ? `giroconto da «${altra}»` : `giroconto verso «${altra}»`
  }
  const voce = vociPer(r).find((v) => v.id === u.voce_id)
  const dove = unita.value.find((x) => x.id === u.unita_id)
  return [voce ? `${voce.riga} · ${voce.nome}` : u.voce_id, dove ? nomeUnita(dove) : '']
    .filter(Boolean)
    .join(', ')
}
function corpoUltimaVolta(r: RigaBanca): ConfermaRiga {
  const u = r.imparata!
  if (u.azione === 'giroconto') {
    return entrata(r)
      ? { azione: 'giroconto', descrizione: u.descrizione, cassa_origine_id: u.altra_cassa_id }
      : { azione: 'giroconto', descrizione: u.descrizione, cassa_destinazione_id: u.altra_cassa_id }
  }
  return {
    azione: 'movimento',
    descrizione: u.descrizione,
    voce_id: u.voce_id,
    unita_id: u.unita_id,
  }
}
async function confermaComeUltimaVolta() {
  esito.value = ''
  avviso.value = ''
  const scelte_ = comeUltimaVolta.value.filter((r) => daConfermare.value.includes(r.id))
  let fatte = 0
  const avvisi: string[] = []
  for (const r of scelte_) {
    const fatto = await esegui(() => api.confermaRigaBanca(r.id, corpoUltimaVolta(r)))
    if (!fatto) break
    fatte++
    if (fatto.avviso) avvisi.push(fatto.avviso)
  }
  if (fatte) esito.value = fatte === 1 ? 'Una riga registrata.' : `${fatte} righe registrate.`
  avviso.value = avvisi.join(' ')
  await caricaRighe()
}

// --- The AI's categories for the lines without one (DEC-513) --------------------------------
const proposteIa = ref(new Set<number>())
async function proponiConIa() {
  if (conto.value === null) return
  esito.value = ''
  const fatto = await esegui(() => api.proposteIaBanca(conto.value!))
  if (!fatto) return
  for (const p of fatto.proposte) {
    const s = scelte[p.riga_id]
    if (!s) continue
    s.voce_id = p.voce_id
    proposteIa.value.add(p.riga_id)
  }
  esito.value = fatto.proposte.length
    ? `L'IA ha proposto la voce di ${fatto.proposte.length === 1 ? 'una riga' : `${fatto.proposte.length} righe`}: controllale prima di registrarle.`
    : "L'IA non ha proposte per queste righe."
}

function scegliFamiglia(r: RigaBanca, indice: number) {
  const s = scelte[r.id]!
  s.famiglia = indice
  s.importi = Object.fromEntries(
    r.famiglie[indice]!.quote.map((q) => [q.id, Number(q.proposto) ? q.proposto : '']),
  )
}

const entrata = (r: RigaBanca) => Number(r.importo) > 0
const vociPer = (r: RigaBanca) =>
  (voci.value[annoDelGiorno(r.data)] ?? []).filter((v) => v.lato === (entrata(r) ? 'E' : 'U'))
const unitaVere = computed(() => unita.value.filter((u) => u.tipo !== 'COMUNITA_CAPI'))

async function conferma(r: RigaBanca, corpo: ConfermaRiga, messaggio: string) {
  esito.value = ''
  avviso.value = ''
  const fatto = await esegui(() => api.confermaRigaBanca(r.id, corpo))
  if (!fatto) return
  esito.value = messaggio
  avviso.value = fatto.avviso ?? ''
  await caricaRighe()
}

function pagaQuote(r: RigaBanca) {
  const s = scelte[r.id]!
  const quote = Object.entries(s.importi)
    .filter(([, importo]) => Number(importo) > 0)
    .map(([id, importo]) => ({ quota_id: Number(id), importo: String(importo) }))
  return conferma(
    r,
    { azione: 'quote', quote, versato_da: s.versato_da },
    'Pagamento registrato, con la sua ricevuta.',
  )
}

function nuovoMovimento(r: RigaBanca) {
  const s = scelte[r.id]!
  return conferma(
    r,
    { azione: 'movimento', descrizione: s.descrizione, voce_id: s.voce_id, unita_id: s.unita_id },
    'Movimento registrato in prima nota.',
  )
}

function giroconto(r: RigaBanca) {
  const s = scelte[r.id]!
  return conferma(
    r,
    {
      azione: 'giroconto',
      descrizione: s.descrizione,
      cassa_destinazione_id: s.cassa_destinazione_id,
    },
    'Giroconto registrato.',
  )
}

function girocontoInEntrata(r: RigaBanca) {
  const s = scelte[r.id]!
  return conferma(
    r,
    { azione: 'giroconto', descrizione: s.descrizione, cassa_origine_id: s.cassa_origine_id },
    'Giroconto registrato.',
  )
}

const totaleScelto = (r: RigaBanca) =>
  Object.values(scelte[r.id]?.importi ?? {}).reduce((t, i) => t + (Number(i) || 0), 0)
const commissione = (r: RigaBanca) => Number(r.commissione) !== 0
// What the family paid beyond the fees on PayPal: the "Quota PayPal" (DEC-254).
const quotaPaypal = (r: RigaBanca) => Math.round((Number(r.lordo) - totaleScelto(r)) * 100) / 100
const quoteGiuste = (r: RigaBanca) =>
  totaleScelto(r) > 0 &&
  (suPaypal.value ? quotaPaypal(r) >= 0 : totaleScelto(r) === Number(r.lordo))

// --- The POS payments of a payout (DEC-495): the app proposes, the treasurer may change ---
const posInModifica = ref<number | null>(null)
const posScelti = ref<number[]>([])
const posPossibili = (r: RigaBanca) => [...r.transazioni_pos, ...r.pos_liberi]
const nettoPos = (t: TransazionePOS) => Number(t.importo) - Number(t.commissione)
const sommaScelti = (r: RigaBanca) =>
  Math.round(
    posPossibili(r)
      .filter((t) => posScelti.value.includes(t.id))
      .reduce((somma, t) => somma + nettoPos(t), 0) * 100,
  ) / 100
const posGiusti = (r: RigaBanca) =>
  posScelti.value.length === 0 || sommaScelti(r) === Number(r.importo)

function modificaPos(r: RigaBanca) {
  posInModifica.value = r.id
  posScelti.value = r.transazioni_pos.map((t) => t.id)
}
async function salvaPos(r: RigaBanca) {
  esito.value = ''
  const fatto = await esegui(() => api.cambiaPosRiga(r.id, posScelti.value))
  if (!fatto) return
  posInModifica.value = null
  esito.value = posScelti.value.length
    ? 'Pagamenti del POS cambiati.'
    : "Tolti i pagamenti del POS da quest'accredito."
  await caricaRighe()
}

// --- Cards ------------------------------------------------------------------------------
const carta = reactive({ unita_id: null as number | null, ultime_cifre: '' })
async function aggiungiCarta() {
  if (carta.unita_id === null) return
  const nuove = await esegui(() => api.nuovaCarta(carta.unita_id!, carta.ultime_cifre))
  if (!nuove) return
  carte.value = nuove
  Object.assign(carta, { unita_id: null, ultime_cifre: '' })
}
async function togliCarta(id: number) {
  carte.value = (await esegui(() => api.togliCarta(id))) ?? carte.value
}

const data = (d: string) => new Date(d).toLocaleDateString('it-IT')
</script>

<template>
  <section style="max-width: 60rem">
    <div class="d-flex flex-wrap align-items-center gap-3 mb-1">
      <h1 class="h4 mb-0">Estratto conto</h1>
      <RouterLink :to="{ name: 'cassa' }" class="small">Prima nota</RouterLink>
    </div>
    <p class="fg-2 small">
      Carica i movimenti scaricati dalla banca («Lista movimenti», file Excel) o da PayPal (le
      attività, file CSV) e conferma cosa è ogni riga: un pagamento di quote, un movimento già
      registrato, un versamento, una spesa o un prelievo con la carta di un'unità. Nulla entra in
      prima nota senza la tua conferma.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="avviso" class="alert theme-warning small" role="status">
      <div>{{ avviso }}</div>
    </div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <p v-if="!inCorso && !conti.length" class="small">
      Non c'è un conto bancario o PayPal in prima nota: lo configurano i capigruppo o il tesoriere
      di gruppo.
    </p>

    <template v-if="conti.length">
      <form class="card card-body mb-5" @submit.prevent="carica">
        <div class="row g-3 align-items-end">
          <div v-if="conti.length > 1" class="col-12 md:col-4">
            <label class="form-label small" for="banca-conto">Conto</label>
            <select
              id="banca-conto"
              v-model="conto"
              class="form-control form-control-sm"
              @change="caricaRighe"
            >
              <option v-for="c in conti" :key="c.id" :value="c.id">{{ c.nome }}</option>
            </select>
          </div>
          <div class="col-12 md:col-6">
            <label class="form-label small" for="banca-file">
              {{ suPaypal ? 'File delle attività di PayPal' : 'File della banca o del POS' }}
            </label>
            <input
              id="banca-file"
              type="file"
              accept=".xlsx,.csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv"
              class="form-control form-control-sm"
              required
              @change="file = ($event.target as HTMLInputElement).files?.[0] ?? null"
            />
          </div>
          <div class="col-12 md:col-2">
            <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
              Carica
            </button>
          </div>
        </div>
        <div v-if="saldiAMano" class="row g-3 align-items-end mt-1">
          <div class="col-6 md:col-3">
            <label class="form-label small" for="banca-saldo-iniziale">Saldo iniziale (€)</label>
            <input
              id="banca-saldo-iniziale"
              v-model="saldi.saldo_iniziale"
              type="number"
              step="0.01"
              class="form-control form-control-sm"
            />
          </div>
          <div class="col-6 md:col-3">
            <label class="form-label small" for="banca-saldo-finale">Saldo finale (€)</label>
            <input
              id="banca-saldo-finale"
              v-model="saldi.saldo_finale"
              type="number"
              step="0.01"
              class="form-control form-control-sm"
            />
          </div>
          <p class="col-12 form-text my-0">
            Il file di questa banca non ha i saldi: se li scrivi, l'app controlla che i movimenti
            tornino; altrimenti il controllo si salta.
          </p>
        </div>
        <p class="small fg-2 mt-1 mb-0">
          Le righe già caricate non si ripetono; il file non viene conservato.
          <template v-if="!suPaypal">
            Se il gruppo ha un POS Nexi, carica qui anche l'elenco delle sue transazioni (file CSV):
            l'app ritrova di quali pagamenti è fatto ogni accredito del POS e registra la
            commissione.
          </template>
          <button
            v-if="!suPaypal"
            type="button"
            class="btn btn-sm btn-link px-0"
            @click="mostraFormato = !mostraFormato"
          >
            {{
              mostraFormato
                ? 'Chiudi il formato'
                : formatoConto?.formato
                  ? 'Il formato della banca di questo conto'
                  : "È il file di un'altra banca?"
            }}
          </button>
        </p>
      </form>
      <FormatoEstrattoConto
        v-if="mostraFormato && !suPaypal && conto !== null"
        :cassa="conto"
        @cambiato="caricaFormato"
      />

      <template v-if="dati">
        <div
          v-if="dati.saldo"
          class="alert small"
          :class="Number(dati.saldo.differenza) ? 'theme-warning' : 'theme-success'"
          role="status"
        >
          <div>
            Al {{ data(dati.saldo.al) }} la banca dice {{ euro(dati.saldo.banca) }}, la prima nota
            {{ euro(dati.saldo.prima_nota)
            }}<template v-if="Number(dati.saldo.differenza)">
              : differenza di {{ euro(dati.saldo.differenza) }}, da sistemare confermando le righe
              qui sotto</template
            ><template v-else>: tornano</template>.
          </div>
        </div>

        <section v-if="comeUltimaVolta.length" class="card card-body mb-5">
          <h2 class="h5">Come l'ultima volta ({{ comeUltimaVolta.length }})</h2>
          <p class="small fg-2">
            Righe con lo stesso testo di una già confermata: l'app propone la stessa scelta. Togli
            la spunta a quelle da fare in un altro modo, poi conferma.
          </p>
          <div v-for="r in comeUltimaVolta" :key="r.id" class="form-field">
            <input
              :id="`ultima-${r.id}`"
              v-model="daConfermare"
              type="checkbox"
              class="check"
              :value="r.id"
            />
            <label :for="`ultima-${r.id}`" class="small">
              {{ data(r.data) }} · {{ r.operazione }} · {{ euro(r.importo) }} →
              <strong>{{ cosaFa(r) }}</strong>
            </label>
          </div>
          <div>
            <button
              type="button"
              class="btn btn-sm btn-solid theme-primary mt-3"
              :disabled="inCorso || !daConfermare.length"
              @click="confermaComeUltimaVolta"
            >
              Conferma le spuntate ({{ daConfermare.length }})
            </button>
          </div>
        </section>

        <div class="d-flex flex-wrap align-items-center gap-3 mb-3">
          <h2 class="h5 mb-0">Da confermare ({{ dati.righe.length }})</h2>
          <button
            v-if="dati.ia && dati.righe.length"
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            :disabled="inCorso"
            @click="proponiConIa"
          >
            Proponi le voci con l'IA
          </button>
        </div>
        <p v-if="!dati.righe.length" class="small fg-2">
          Nessuna riga da confermare<template v-if="dati.confermate">
            ({{ dati.confermate }} già in prima nota)</template
          >.
        </p>
        <article v-for="r in dati.righe" :key="r.id" class="card card-body mb-3">
          <div class="d-flex flex-wrap justify-content-between gap-3">
            <div>
              <strong>{{ data(r.data) }} · {{ r.operazione }}</strong>
              <div v-if="r.ordinante" class="small">Da: {{ r.ordinante }}</div>
            </div>
            <strong :class="entrata(r) ? 'fg-success' : ''">{{ euro(r.importo) }}</strong>
          </div>
          <p class="small fg-2 mb-3 text-break">{{ r.dettaglio }}</p>
          <p v-if="r.imparata" class="small mb-3">
            <span class="badge theme-info">come l'ultima volta</span> {{ cosaFa(r) }}
          </p>
          <p v-if="commissione(r)" class="small mb-3">
            {{ entrata(r) ? 'Ricevuti' : 'Pagati' }} {{ euro(r.lordo) }},
            {{ suPaypal ? 'trattenuti da PayPal' : 'commissioni del POS' }}
            {{ euro(-Number(r.commissione)) }}: confermando, la commissione si registra come uscita.
          </p>
          <div v-if="r.transazioni_pos.length || r.pos_liberi.length" class="mb-3">
            <table
              v-if="posInModifica !== r.id && r.transazioni_pos.length"
              class="table table-sm small mb-1"
            >
              <caption class="small">
                Pagamenti con il POS in questo accredito,
                {{
                  r.pos_a_mano ? 'scelti a mano' : "trovati dall'app"
                }}
              </caption>
              <tbody>
                <tr v-for="t in r.transazioni_pos" :key="t.id">
                  <td>{{ data(t.data) }}</td>
                  <td>{{ t.circuito }}</td>
                  <td class="text-end">{{ euro(t.importo) }}</td>
                  <td class="text-end fg-2">commissione {{ euro(t.commissione) }}</td>
                </tr>
              </tbody>
            </table>
            <p v-else-if="posInModifica !== r.id" class="small mb-1">
              Nessun pagamento con il POS abbinato a quest'accredito.
            </p>
            <fieldset v-if="posInModifica === r.id" class="mb-1">
              <legend class="small">Di quali pagamenti con il POS è fatto quest'accredito?</legend>
              <div v-for="t in posPossibili(r)" :key="t.id" class="form-field">
                <input
                  :id="`pos-${r.id}-${t.id}`"
                  v-model="posScelti"
                  type="checkbox"
                  class="check"
                  :value="t.id"
                />
                <label :for="`pos-${r.id}-${t.id}`" class="small">
                  {{ data(t.data) }} · {{ t.circuito }} · {{ euro(t.importo) }} (netto
                  {{ euro(String(nettoPos(t))) }})
                </label>
              </div>
              <p class="small mb-1" :class="posGiusti(r) ? '' : 'fg-danger'">
                Netto scelto {{ euro(String(sommaScelti(r))) }} su {{ euro(r.importo)
                }}<template v-if="!posScelti.length"
                  >: nessun pagamento, l'accredito si registra senza commissione</template
                >.
              </p>
              <div class="d-flex flex-wrap gap-3">
                <button
                  type="button"
                  class="btn btn-sm btn-solid theme-primary"
                  :disabled="inCorso || !posGiusti(r)"
                  @click="salvaPos(r)"
                >
                  Salva
                </button>
                <button type="button" class="btn btn-sm btn-link" @click="posInModifica = null">
                  Lascia stare
                </button>
              </div>
            </fieldset>
            <button v-else type="button" class="btn btn-sm btn-link px-0" @click="modificaPos(r)">
              Cambia i pagamenti del POS
            </button>
          </div>

          <div v-for="(g, n) in r.registrati" :key="n" class="d-flex flex-wrap gap-3 mb-3">
            <span class="small">
              Già in prima nota? {{ g.descrizione }} del {{ data(g.data) }}
            </span>
            <button
              type="button"
              class="btn btn-sm btn-solid theme-primary"
              :disabled="inCorso"
              @click="conferma(r, { azione: 'collega', movimenti: g.movimenti }, 'Collegata.')"
            >
              Sì, è questo
            </button>
          </div>

          <div v-if="entrata(r) && r.famiglie.length && scelte[r.id]" class="mb-3">
            <h3 class="h6">Pagamento di quote</h3>
            <div v-if="r.famiglie.length > 1" class="d-flex flex-wrap gap-1 mb-1">
              <button
                v-for="(f, n) in r.famiglie"
                :key="n"
                type="button"
                class="btn btn-sm"
                :class="scelte[r.id]!.famiglia === n ? 'btn-solid theme-primary' : 'btn-outline'"
                @click="scegliFamiglia(r, n)"
              >
                {{ f.quote[0]?.persona }}
              </button>
            </div>
            <table class="table table-sm small mb-1">
              <tbody>
                <tr v-for="q in r.famiglie[scelte[r.id]!.famiglia]!.quote" :key="q.id">
                  <td>{{ q.persona }}</td>
                  <td>{{ q.descrizione }}</td>
                  <td class="text-end">resta {{ euro(q.residuo) }}</td>
                  <td style="width: 8rem">
                    <CampoImporto
                      v-model="scelte[r.id]!.importi[q.id]"
                      min="0"
                      :max="q.residuo"
                      :aria-label="`Importo per ${q.descrizione} di ${q.persona}`"
                    />
                  </td>
                </tr>
              </tbody>
            </table>
            <div class="d-flex flex-wrap align-items-end gap-3">
              <div>
                <label class="form-label small" :for="`versato-${r.id}`">Versato da</label>
                <input
                  :id="`versato-${r.id}`"
                  v-model="scelte[r.id]!.versato_da"
                  class="form-control form-control-sm"
                />
              </div>
              <span class="small">
                Totale {{ euro(totaleScelto(r)) }} su {{ euro(r.lordo)
                }}<template v-if="suPaypal && totaleScelto(r) > 0 && quotaPaypal(r) > 0"
                  >; {{ euro(quotaPaypal(r)) }} come «Quota PayPal»</template
                >
              </span>
              <button
                type="button"
                class="btn btn-sm btn-solid theme-primary"
                :disabled="inCorso || !quoteGiuste(r)"
                @click="pagaQuote(r)"
              >
                Registra il pagamento
              </button>
            </div>
          </div>

          <div
            v-if="
              !entrata(r) &&
              (r.uscita?.tipo === 'GIROCONTO' || r.imparata?.azione === 'giroconto') &&
              scelte[r.id]
            "
            class="d-flex flex-wrap align-items-end gap-3 mb-3"
          >
            <div>
              <label class="form-label small" :for="`giro-${r.id}`">Giroconto verso</label>
              <select
                :id="`giro-${r.id}`"
                v-model="scelte[r.id]!.cassa_destinazione_id"
                class="form-control form-control-sm"
              >
                <option v-for="c in altreCasse" :key="c.id" :value="c.id">{{ c.nome }}</option>
              </select>
            </div>
            <button
              type="button"
              class="btn btn-sm btn-solid theme-primary"
              :disabled="inCorso || !scelte[r.id]!.cassa_destinazione_id"
              @click="giroconto(r)"
            >
              Registra il giroconto
            </button>
          </div>

          <div
            v-if="entrata(r) && altreCasse.length && scelte[r.id]"
            class="d-flex flex-wrap align-items-end gap-3 mb-3"
          >
            <div>
              <label class="form-label small" :for="`origine-${r.id}`">
                Versamento o trasferimento da
              </label>
              <select
                :id="`origine-${r.id}`"
                v-model="scelte[r.id]!.cassa_origine_id"
                class="form-control form-control-sm"
              >
                <option :value="null">—</option>
                <option v-for="c in altreCasse" :key="c.id" :value="c.id">{{ c.nome }}</option>
              </select>
            </div>
            <button
              type="button"
              class="btn btn-sm btn-outline theme-primary"
              :disabled="inCorso || !scelte[r.id]!.cassa_origine_id"
              @click="girocontoInEntrata(r)"
            >
              Registra il giroconto
            </button>
            <div class="form-text w-100">
              Contanti versati, soldi spostati da PayPal o, sul conto PayPal, presi dalla banca: non
              è un'entrata. Se il giroconto è già in prima nota, lo trovi qui sopra tra quelli da
              collegare.
            </div>
          </div>

          <SezioneApribile
            v-if="scelte[r.id]"
            :titolo="entrata(r) ? 'Altra entrata' : 'Spesa o altra uscita'"
            :aperta="
              (!entrata(r) &&
                r.uscita?.tipo !== 'GIROCONTO' &&
                r.imparata?.azione !== 'giroconto') ||
              r.imparata?.azione === 'movimento' ||
              proposteIa.has(r.id)
            "
          >
            <p v-if="proposteIa.has(r.id)" class="small mb-3">
              <span class="badge theme-warning">proposta dall'IA</span> controlla la voce prima di
              registrare.
            </p>
            <div class="row g-3">
              <div class="col-12 md:col-5">
                <label class="form-label small" :for="`voce-${r.id}`">Voce del Modello D</label>
                <select
                  :id="`voce-${r.id}`"
                  v-model="scelte[r.id]!.voce_id"
                  class="form-control form-control-sm"
                >
                  <option value="">—</option>
                  <option v-for="v in vociPer(r)" :key="v.id" :value="v.id">
                    {{ v.riga }} · {{ v.nome }}
                  </option>
                </select>
              </div>
              <div class="col-12 md:col-3">
                <label class="form-label small" :for="`unita-${r.id}`">Unità</label>
                <select
                  :id="`unita-${r.id}`"
                  v-model="scelte[r.id]!.unita_id"
                  class="form-control form-control-sm"
                >
                  <option :value="null">Gruppo</option>
                  <option v-for="u in unitaVere" :key="u.id" :value="u.id">
                    {{ nomeUnita(u) }}
                  </option>
                </select>
              </div>
              <div class="col-12 md:col-4">
                <label class="form-label small" :for="`descr-${r.id}`">Descrizione</label>
                <input
                  :id="`descr-${r.id}`"
                  v-model="scelte[r.id]!.descrizione"
                  class="form-control form-control-sm"
                  maxlength="300"
                />
              </div>
            </div>
            <button
              type="button"
              class="btn btn-sm btn-outline theme-primary mt-3"
              :disabled="inCorso || !scelte[r.id]!.voce_id"
              @click="nuovoMovimento(r)"
            >
              Registra in prima nota
            </button>
          </SezioneApribile>
        </article>
      </template>

      <section v-if="carte && !suPaypal" class="mt-7">
        <h2 class="h5">Carte delle unità</h2>
        <p class="small fg-2">
          Con le ultime quattro cifre della carta, l'app riconosce l'unità di un prelievo o di un
          pagamento.
        </p>
        <ul class="list-group mb-3">
          <li v-if="!carte.carte.length" class="list-group-item small fg-2">Nessuna carta.</li>
          <li v-for="c in carte.carte" :key="c.id" class="list-group-item small d-flex gap-3">
            <span>…{{ c.ultime_cifre }} · {{ c.unita }}</span>
            <button
              v-if="carte.puo_configurare"
              type="button"
              class="btn btn-sm btn-link py-0"
              :disabled="inCorso"
              @click="togliCarta(c.id)"
            >
              Togli
            </button>
          </li>
        </ul>
        <form
          v-if="carte.puo_configurare"
          class="d-flex flex-wrap align-items-end gap-3"
          @submit.prevent="aggiungiCarta"
        >
          <div>
            <label class="form-label small" for="carta-unita">Unità</label>
            <select id="carta-unita" v-model="carta.unita_id" class="form-control form-control-sm">
              <option v-for="u in unitaVere" :key="u.id" :value="u.id">{{ nomeUnita(u) }}</option>
            </select>
          </div>
          <div>
            <label class="form-label small" for="carta-cifre">Ultime 4 cifre</label>
            <input
              id="carta-cifre"
              v-model="carta.ultime_cifre"
              class="form-control form-control-sm"
              inputmode="numeric"
              pattern="\d{4}"
              maxlength="4"
              required
            />
          </div>
          <button type="submit" class="btn btn-sm btn-outline theme-primary" :disabled="inCorso">
            Aggiungi
          </button>
        </form>
      </section>
    </template>
  </section>
</template>
