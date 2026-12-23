<script setup lang="ts">
import { computed, reactive, ref } from 'vue'

import {
  api,
  euro,
  type ArticoloShop,
  type KitShop,
  type PerChiShop,
  type VoceShop,
  type CategoriaShop,
  CATEGORIE_SHOP,
} from '@/api/qdc'
import SceltaVersioneTaglia from '@/components/SceltaVersioneTaglia.vue'
import { useErrore } from '@/composables/useErrore'
import { descriviTaglie } from '@/scoutshop/taglie'
import {
  ALTERNATIVA,
  daValore,
  esaurito,
  prezzoMinimo,
  prezzoUnico,
  sceltaUnica,
} from '@/scoutshop/versioni'

// The family's shop (DEC-485, DEC-496): cards of the catalog in two tabs, a search and,
// for the badges, the branch (by default the child's); a cart for the whole family, each
// line for one member; sending makes one request per line. The cart lives in the page
// only: nothing is kept on the device or the server until it is sent. The kits (DEC-498,
// DEC-499) put several items in the cart at once: the ones not optional already ticked.
// A generic item (DEC-505) is one card, «Camicia», whose version and size are chosen in one
// menu; its versions do not have cards of their own.
const props = defineProps<{
  perChi: PerChiShop[]
  catalogo: ArticoloShop[]
  kit?: KitShop[]
  voci?: VoceShop[]
}>()
const emit = defineEmits<{ inviata: [] }>()
const { errore, inCorso, esegui } = useErrore()

const NOMI_BRANCA: Record<string, string> = { LC: 'L/C', EG: 'E/G', RS: 'R/S' }
const scheda = ref<CategoriaShop>('UNIFORME')
// «Altro» only when the group reads a category into it (DEC-509).
const categorie = computed(() =>
  CATEGORIE_SHOP.filter(([c]) => c !== 'ALTRO' || props.catalogo.some((a) => a.categoria === c)),
)
const cerca = ref('')
const branchePerChi = [...new Set(props.perChi.map((p) => p.branca).filter((b) => b))]
const branca = ref<string>(branchePerChi.length === 1 ? branchePerChi[0]! : '')
const brancheCatalogo = computed(() =>
  Object.keys(NOMI_BRANCA).filter((b) =>
    props.catalogo.some((a) => a.categoria === 'DISTINTIVI' && a.branca === b),
  ),
)

// One card per generic item and per item in none.
interface Scheda {
  chiave: string
  nome: string
  categoria: CategoriaShop
  versioni: ArticoloShop[]
  voce: boolean
  // A version of text only (DEC-508).
  alternativa: string
}
const visibili = computed(() => new Set(props.catalogo.map((a) => a.id)))
const schede = computed<Scheda[]>(() => {
  const nelleVoci = new Set((props.voci ?? []).flatMap((v) => v.articoli.map((a) => a.id)))
  return [
    ...(props.voci ?? [])
      .map((v) => ({
        chiave: `v${v.id}`,
        nome: v.nome,
        categoria: v.categoria,
        versioni: v.articoli.filter((a) => visibili.value.has(a.id)),
        voce: true,
        alternativa: v.alternativa,
      }))
      .filter((s) => s.versioni.length),
    ...props.catalogo
      .filter((a) => !nelleVoci.has(a.id))
      .map((a) => ({
        chiave: `a${a.id}`,
        nome: a.nome,
        categoria: a.categoria,
        versioni: [a],
        voce: false,
        alternativa: '',
      })),
  ].sort((x, y) => x.nome.localeCompare(y.nome, 'it'))
})
const filtrate = computed(() => {
  const parole = cerca.value.trim().toLowerCase().split(/\s+/).filter(Boolean)
  return schede.value.filter(
    (s) =>
      s.categoria === scheda.value &&
      (scheda.value !== 'DISTINTIVI' ||
        !branca.value ||
        s.versioni.some((a) => !a.branca || a.branca === branca.value)) &&
      parole.every(
        (p) =>
          s.nome.toLowerCase().includes(p) ||
          s.versioni.some((a) => a.nome.toLowerCase().includes(p)),
      ),
  )
})
const prezzoDa = (versioni: ArticoloShop[]) => {
  const minimo = prezzoMinimo(versioni)
  if (minimo === null) return ''
  return `${prezzoUnico(versioni) ? '' : 'da '}${euro(String(minimo))}`
}

// --- Choosing from a card -------------------------------------------------------------------
const aperto = ref<string | null>(null)
const scelta = reactive({ valore: '', persona_id: null as number | null, quantita: 1 })
function apri(s: Scheda) {
  aperto.value = s.chiave
  Object.assign(scelta, {
    valore: sceltaUnica(s.versioni, s.alternativa),
    persona_id: props.perChi.length === 1 ? props.perChi[0]!.id : null,
    quantita: 1,
  })
}

// --- The cart --------------------------------------------------------------------------------
interface Riga {
  articolo: ArticoloShop
  taglia: string
  persona_id: number
  quantita: number
  prezzo: number
}
const carrello = ref<Riga[]>([])
const note = ref('')
const esito = ref('')
const totale = computed(() => carrello.value.reduce((t, r) => t + r.prezzo * r.quantita, 0))
const nomeDi = (id: number) => props.perChi.find((p) => p.id === id)?.nome ?? ''

function metti(
  articolo: ArticoloShop,
  taglia: string,
  persona_id: number,
  quantita: number,
  prezzo: number,
) {
  const uguale = carrello.value.find(
    (r) => r.articolo.id === articolo.id && r.taglia === taglia && r.persona_id === persona_id,
  )
  if (uguale) uguale.quantita = Math.min(20, uguale.quantita + quantita)
  else carrello.value.push({ articolo, taglia, persona_id, quantita, prezzo })
}
function aggiungi(s: Scheda) {
  if (scelta.valore === ALTERNATIVA) {
    esito.value = 'Nessuna richiesta: lo prendi altrove.'
    aperto.value = null
    return
  }
  const scelto = daValore(s.versioni, scelta.valore)
  if (scelta.persona_id === null || !scelto) return
  metti(scelto.articolo, scelto.taglia, scelta.persona_id, scelta.quantita, scelto.prezzo)
  esito.value = ''
  aperto.value = null
}

// --- A kit -----------------------------------------------------------------------------------
const kitAperto = ref<number | null>(null)
const sceltaKit = reactive({
  persona_id: null as number | null,
  // For a line of text only, «scelto» is the family's tick: a reminder, never saved.
  righe: [] as { scelto: boolean; valore: string; quantita: number }[],
})
type RigaKit = KitShop['righe'][number]
const versioniDi = (r: RigaKit) => (r.articolo ? [r.articolo] : (r.voce?.articoli ?? []))
const nomeRiga = (r: RigaKit) => r.articolo?.nome ?? r.voce?.nome ?? r.testo
const alternativaDi = (r: RigaKit) => r.voce?.alternativa ?? ''
const nonSceglibile = (r: RigaKit) => !r.testo && versioniDi(r).every(esaurito) && !alternativaDi(r)
function apriKit(k: KitShop) {
  kitAperto.value = k.id
  sceltaKit.persona_id = k.in_evidenza[0] ?? (k.per.length === 1 ? k.per[0]! : null)
  sceltaKit.righe = k.righe.map((r) => ({
    scelto: !r.testo && !r.facoltativo && !nonSceglibile(r),
    valore: sceltaUnica(versioniDi(r), alternativaDi(r)),
    quantita: r.quantita,
  }))
}
function aggiungiKit(k: KitShop) {
  if (sceltaKit.persona_id === null) return
  k.righe.forEach((r, n) => {
    const s = sceltaKit.righe[n]!
    if (r.testo || !s.scelto || nonSceglibile(r) || s.valore === ALTERNATIVA) return
    const scelto = daValore(versioniDi(r), s.valore)
    if (!scelto) return
    metti(scelto.articolo, scelto.taglia, sceltaKit.persona_id!, s.quantita, scelto.prezzo)
  })
  esito.value = ''
  kitAperto.value = null
}

async function invia() {
  const righe = carrello.value.map((r) => ({
    persona_id: r.persona_id,
    articolo_id: r.articolo.id,
    taglia: r.taglia,
    quantita: r.quantita,
    note: note.value,
  }))
  if (!(await esegui(() => api.inviaCarrelloShop(righe)))) return
  carrello.value = []
  note.value = ''
  esito.value = 'Richiesta inviata allo staff.'
  emit('inviata')
}
</script>

<template>
  <section class="mb-5">
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>

    <div v-if="carrello.length" class="card card-body mb-5">
      <h2 class="h6">Il carrello</h2>
      <ul class="list-group mb-3">
        <li
          v-for="(r, n) in carrello"
          :key="n"
          class="list-group-item small d-flex flex-wrap align-items-baseline gap-3"
        >
          <span>
            <strong>{{ r.articolo.nome }}</strong>
            <template v-if="r.taglia"> · taglia {{ r.taglia }}</template>
            <template v-if="r.quantita > 1"> · {{ r.quantita }} pezzi</template>
          </span>
          <span v-if="perChi.length > 1" class="fg-2">per {{ nomeDi(r.persona_id) }}</span>
          <span class="ms-auto">{{ euro(r.prezzo * r.quantita) }}</span>
          <button
            type="button"
            class="btn btn-sm btn-link py-0"
            :aria-label="`Togli ${r.articolo.nome} dal carrello`"
            @click="carrello.splice(n, 1)"
          >
            Togli
          </button>
        </li>
      </ul>
      <label class="form-label small" for="shop-note">Note per lo staff (facoltative)</label>
      <input id="shop-note" v-model="note" maxlength="300" class="form-control form-control-sm" />
      <div class="d-flex flex-wrap align-items-center gap-3 mt-3">
        <button
          type="button"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="inCorso"
          @click="invia"
        >
          Invia la richiesta
        </button>
        <strong class="small">Totale {{ euro(totale) }}</strong>
      </div>
      <p class="form-text mb-0">
        Lo staff conferma la richiesta e ti dice quando pagarla; finché non la conferma puoi
        annullarla. Il carrello non si salva: invialo prima di chiudere.
      </p>
    </div>

    <section v-if="kit?.length" class="mb-5">
      <h2 class="h6">Kit</h2>
      <p class="form-text">
        Quello che serve, preparato dallo staff: scegli le taglie e togli ciò che hai già. Gli
        articoli facoltativi si possono comprare anche altrove.
      </p>
      <div class="row g-3">
        <div
          v-for="k in kit"
          :key="k.id"
          class="col-12"
          :class="{ 'md:col-6': kitAperto !== k.id }"
        >
          <article class="card card-body h-100">
            <h3 class="h6 mb-1">
              {{ k.nome }}
              <span v-if="k.in_evidenza.length" class="badge theme-info ms-1"
                >per chi è appena entrato</span
              >
            </h3>
            <p class="small fg-2 mb-1">
              {{ k.di_chi }}<template v-if="k.descrizione"> · {{ k.descrizione }}</template>
            </p>
            <p v-if="kitAperto !== k.id" class="small mb-3">
              <span v-for="(r, n) in k.righe" :key="n"
                >{{ n ? ' · ' : '' }}{{ nomeRiga(r)
                }}<template v-if="r.quantita > 1"> ×{{ r.quantita }}</template
                ><template v-if="r.facoltativo"> (facoltativo)</template></span
              >
            </p>

            <form v-if="kitAperto === k.id" class="mt-1" @submit.prevent="aggiungiKit(k)">
              <div v-if="k.per.length > 1" class="mb-3" style="max-width: 20rem">
                <label class="form-label small" :for="`kit-per-${k.id}`">Per chi</label>
                <select
                  :id="`kit-per-${k.id}`"
                  v-model="sceltaKit.persona_id"
                  class="form-control form-control-sm"
                  required
                >
                  <option v-for="id in k.per" :key="id" :value="id">{{ nomeDi(id) }}</option>
                </select>
              </div>
              <ul class="list-group mb-3">
                <li
                  v-for="(r, n) in k.righe"
                  :key="n"
                  class="list-group-item small d-flex flex-wrap align-items-center gap-3"
                >
                  <span class="form-field mb-0 me-auto">
                    <input
                      :id="`kit-${k.id}-${n}`"
                      v-model="sceltaKit.righe[n]!.scelto"
                      type="checkbox"
                      class="check"
                      :disabled="nonSceglibile(r)"
                    />
                    <label :for="`kit-${k.id}-${n}`">
                      <strong>{{ nomeRiga(r) }}</strong>
                      <span v-if="r.testo" class="fg-2"> · non dallo ScoutShop</span>
                      <span v-else class="fg-2"> · {{ prezzoDa(versioniDi(r)) }}</span>
                      <span v-if="r.facoltativo" class="fg-2">
                        · facoltativo, si può comprare anche altrove</span
                      >
                      <span v-if="nonSceglibile(r)" class="badge theme-warning ms-1"
                        >non disponibile</span
                      >
                    </label>
                  </span>
                  <template v-if="sceltaKit.righe[n]!.scelto && !r.testo">
                    <span
                      v-if="!sceltaUnica(versioniDi(r), alternativaDi(r))"
                      style="min-width: 12rem"
                    >
                      <label class="visually-hidden" :for="`kit-taglia-${k.id}-${n}`"
                        >Versione e taglia</label
                      >
                      <SceltaVersioneTaglia
                        :id="`kit-taglia-${k.id}-${n}`"
                        v-model="sceltaKit.righe[n]!.valore"
                        :versioni="versioniDi(r)"
                        :alternativa="alternativaDi(r)"
                      />
                    </span>
                    <span style="max-width: 5rem">
                      <label class="visually-hidden" :for="`kit-quantita-${k.id}-${n}`"
                        >Quantità</label
                      >
                      <input
                        :id="`kit-quantita-${k.id}-${n}`"
                        v-model.number="sceltaKit.righe[n]!.quantita"
                        type="number"
                        min="1"
                        max="20"
                        class="form-control form-control-sm"
                        required
                      />
                    </span>
                  </template>
                </li>
              </ul>
              <div class="d-flex flex-wrap gap-3">
                <button
                  type="submit"
                  class="btn btn-sm btn-solid theme-primary"
                  :disabled="!k.righe.some((r, n) => !r.testo && sceltaKit.righe[n]?.scelto)"
                >
                  Aggiungi al carrello
                </button>
                <button type="button" class="btn btn-sm btn-link" @click="kitAperto = null">
                  Lascia stare
                </button>
              </div>
            </form>
            <button
              v-else
              type="button"
              class="btn btn-sm btn-outline theme-primary mt-auto align-self-start"
              @click="apriKit(k)"
            >
              Scegli dal kit
            </button>
          </article>
        </div>
      </div>
    </section>

    <nav class="d-flex flex-wrap gap-3 mb-3" aria-label="Categorie">
      <button
        v-for="[chiave, titolo] in categorie"
        :key="chiave"
        type="button"
        class="btn btn-sm"
        :class="scheda === chiave ? 'btn-solid theme-primary' : 'btn-outline theme-primary'"
        :aria-pressed="scheda === chiave"
        @click="scheda = chiave"
      >
        {{ titolo }}
      </button>
    </nav>
    <div class="row g-3 align-items-end mb-3">
      <div class="col-12 md:col-6">
        <label class="form-label small" for="shop-cerca">Cerca</label>
        <input
          id="shop-cerca"
          v-model="cerca"
          type="search"
          class="form-control form-control-sm"
          placeholder="Camicia, pantalone, specialità…"
        />
      </div>
      <div v-if="scheda === 'DISTINTIVI' && brancheCatalogo.length > 1" class="col-12 md:col-6">
        <label class="form-label small" for="shop-branca">Branca</label>
        <select id="shop-branca" v-model="branca" class="form-control form-control-sm">
          <option value="">Tutte</option>
          <option v-for="b in brancheCatalogo" :key="b" :value="b">{{ NOMI_BRANCA[b] }}</option>
        </select>
      </div>
    </div>

    <p v-if="!filtrate.length" class="small fg-2">Nessun articolo trovato.</p>
    <div class="row g-3">
      <div v-for="s in filtrate" :key="s.chiave" class="col-12 md:col-6 lg:col-4">
        <article class="card card-body h-100">
          <h3 class="h6 mb-1">{{ s.nome }}</h3>
          <div class="small mb-1">
            <strong>{{ prezzoDa(s.versioni) }}</strong>
            <span v-if="!s.voce && s.versioni[0]!.branca" class="badge theme-secondary ms-1">{{
              NOMI_BRANCA[s.versioni[0]!.branca!]
            }}</span>
            <span v-if="s.versioni.every(esaurito)" class="badge theme-warning ms-1">esaurito</span>
            <!-- Only the group's own items, not on the online shop (DEC-543). -->
            <span
              v-if="s.versioni.some((a) => a.del_gruppo && a.in_deposito)"
              class="badge theme-success ms-1"
              >Disponibile in deposito</span
            >
          </div>
          <p v-if="s.voce" class="small fg-2 mb-1">
            {{
              [...s.versioni.map((a) => a.nome), ...(s.alternativa ? [s.alternativa] : [])].join(
                ' · ',
              )
            }}
          </p>
          <p v-else-if="s.versioni[0]!.taglie.length > 1" class="small fg-2 mb-1">
            Taglie {{ descriviTaglie(s.versioni[0]!.taglie) }}
          </p>
          <a
            v-if="!s.voce && s.versioni[0]!.link"
            :href="s.versioni[0]!.link"
            target="_blank"
            rel="noopener"
            class="small mb-3"
          >
            Vedi sul sito dello ScoutShop
          </a>

          <form v-if="aperto === s.chiave" class="mt-auto" @submit.prevent="aggiungi(s)">
            <div v-if="!sceltaUnica(s.versioni, s.alternativa)" class="mb-1">
              <label class="form-label small" :for="`taglia-${s.chiave}`">{{
                s.versioni.length > 1 || s.alternativa ? 'Versione e taglia' : 'Taglia'
              }}</label>
              <SceltaVersioneTaglia
                :id="`taglia-${s.chiave}`"
                v-model="scelta.valore"
                :versioni="s.versioni"
                :alternativa="s.alternativa"
              />
            </div>
            <div v-if="perChi.length > 1" class="mb-1">
              <label class="form-label small" :for="`per-${s.chiave}`">Per chi</label>
              <select
                :id="`per-${s.chiave}`"
                v-model="scelta.persona_id"
                class="form-control form-control-sm"
                required
              >
                <option v-for="p in perChi" :key="p.id" :value="p.id">{{ p.nome }}</option>
              </select>
            </div>
            <div class="mb-3" style="max-width: 8rem">
              <label class="form-label small" :for="`quantita-${s.chiave}`">Quantità</label>
              <input
                :id="`quantita-${s.chiave}`"
                v-model.number="scelta.quantita"
                type="number"
                min="1"
                max="20"
                class="form-control form-control-sm"
                required
              />
            </div>
            <div class="d-flex flex-wrap gap-3">
              <button type="submit" class="btn btn-sm btn-solid theme-primary">
                Aggiungi al carrello
              </button>
              <button type="button" class="btn btn-sm btn-link" @click="aperto = null">
                Lascia stare
              </button>
            </div>
          </form>
          <button
            v-else
            type="button"
            class="btn btn-sm btn-outline theme-primary mt-auto align-self-start"
            @click="apri(s)"
          >
            Scegli
          </button>
        </article>
      </div>
    </div>
  </section>
</template>
