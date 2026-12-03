<script setup lang="ts">
import { computed, reactive, ref } from 'vue'

import { api, euro, type ArticoloShop, type KitShop, type PerChiShop } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { descriviTaglie, ordinaTaglie, prezzoDa } from '@/scoutshop/taglie'

// The family's shop (DEC-485, DEC-496): cards of the catalog in two tabs, a search and,
// for the badges, the branch (by default the child's); a cart for the whole family, each
// line for one member; sending makes one request per line. The cart lives in the page
// only: nothing is kept on the device or the server until it is sent. The kits (DEC-498,
// DEC-499) put several items in the cart at once: the ones not optional already ticked.
const props = defineProps<{
  perChi: PerChiShop[]
  catalogo: ArticoloShop[]
  kit?: KitShop[]
}>()
const emit = defineEmits<{ inviata: [] }>()
const { errore, inCorso, esegui } = useErrore()

const NOMI_BRANCA: Record<string, string> = { LC: 'L/C', EG: 'E/G', RS: 'R/S' }
const scheda = ref<'UNIFORME' | 'DISTINTIVI'>('UNIFORME')
const cerca = ref('')
const branchePerChi = [...new Set(props.perChi.map((p) => p.branca).filter((b) => b))]
const branca = ref<string>(branchePerChi.length === 1 ? branchePerChi[0]! : '')
const brancheCatalogo = computed(() =>
  Object.keys(NOMI_BRANCA).filter((b) =>
    props.catalogo.some((a) => a.categoria === 'DISTINTIVI' && a.branca === b),
  ),
)

const articoli = computed(() => {
  const parole = cerca.value.trim().toLowerCase().split(/\s+/).filter(Boolean)
  return props.catalogo.filter(
    (a) =>
      a.categoria === scheda.value &&
      (scheda.value !== 'DISTINTIVI' || !branca.value || !a.branca || a.branca === branca.value) &&
      parole.every((p) => a.nome.toLowerCase().includes(p)),
  )
})
const esaurito = (a: ArticoloShop) =>
  a.taglie.length ? a.taglie.every((t) => !t.disponibile) : !a.disponibile

// --- Choosing an item ------------------------------------------------------------------------
const aperto = ref<number | null>(null)
const scelta = reactive({ taglia: '', persona_id: null as number | null, quantita: 1 })
function apri(a: ArticoloShop) {
  aperto.value = a.id
  Object.assign(scelta, {
    taglia: '',
    persona_id: props.perChi.length === 1 ? props.perChi[0]!.id : null,
    quantita: 1,
  })
}
function prezzoScelto(a: ArticoloShop): number | null {
  const p = a.taglie.length ? a.taglie.find((t) => t.taglia === scelta.taglia)?.prezzo : a.prezzo
  return p ? Number(p) : null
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

function aggiungi(a: ArticoloShop) {
  const prezzo = prezzoScelto(a)
  if (scelta.persona_id === null || prezzo === null) return
  const uguale = carrello.value.find(
    (r) =>
      r.articolo.id === a.id && r.taglia === scelta.taglia && r.persona_id === scelta.persona_id,
  )
  if (uguale) uguale.quantita = Math.min(20, uguale.quantita + scelta.quantita)
  else
    carrello.value.push({
      articolo: a,
      taglia: scelta.taglia,
      persona_id: scelta.persona_id,
      quantita: scelta.quantita,
      prezzo,
    })
  esito.value = ''
  aperto.value = null
}

// --- A kit -----------------------------------------------------------------------------------
const kitAperto = ref<number | null>(null)
const sceltaKit = reactive({
  persona_id: null as number | null,
  righe: [] as { scelto: boolean; taglia: string; quantita: number }[],
})
const nonSceglibile = (a: ArticoloShop) => !a.attivo || esaurito(a)
function apriKit(k: KitShop) {
  kitAperto.value = k.id
  sceltaKit.persona_id = k.in_evidenza[0] ?? (k.per.length === 1 ? k.per[0]! : null)
  sceltaKit.righe = k.righe.map((r) => ({
    scelto: !r.facoltativo && !nonSceglibile(r.articolo),
    taglia: '',
    quantita: r.quantita,
  }))
}
function aggiungiKit(k: KitShop) {
  if (sceltaKit.persona_id === null) return
  k.righe.forEach((r, n) => {
    const s = sceltaKit.righe[n]!
    if (!s.scelto || nonSceglibile(r.articolo)) return
    const p = r.articolo.taglie.length
      ? r.articolo.taglie.find((t) => t.taglia === s.taglia)?.prezzo
      : r.articolo.prezzo
    if (!p) return
    carrello.value.push({
      articolo: r.articolo,
      taglia: s.taglia,
      persona_id: sceltaKit.persona_id!,
      quantita: s.quantita,
      prezzo: Number(p),
    })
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
              <span v-for="(r, n) in k.righe" :key="r.articolo.id"
                >{{ n ? ' · ' : '' }}{{ r.articolo.nome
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
                  :key="r.articolo.id"
                  class="list-group-item small d-flex flex-wrap align-items-center gap-3"
                >
                  <span class="form-field mb-0 me-auto">
                    <input
                      :id="`kit-${k.id}-${n}`"
                      v-model="sceltaKit.righe[n]!.scelto"
                      type="checkbox"
                      class="check"
                      :disabled="nonSceglibile(r.articolo)"
                    />
                    <label :for="`kit-${k.id}-${n}`">
                      <strong>{{ r.articolo.nome }}</strong>
                      <span class="fg-2"> · {{ prezzoDa(r.articolo) }}</span>
                      <span v-if="r.facoltativo" class="fg-2">
                        · facoltativo, si può comprare anche altrove</span
                      >
                      <span v-if="!r.articolo.attivo" class="badge theme-warning ms-1"
                        >non più disponibile</span
                      >
                      <span v-else-if="esaurito(r.articolo)" class="badge theme-warning ms-1"
                        >esaurito</span
                      >
                    </label>
                  </span>
                  <template v-if="sceltaKit.righe[n]!.scelto">
                    <span v-if="r.articolo.taglie.length" style="min-width: 8rem">
                      <label class="visually-hidden" :for="`kit-taglia-${k.id}-${n}`">Taglia</label>
                      <select
                        :id="`kit-taglia-${k.id}-${n}`"
                        v-model="sceltaKit.righe[n]!.taglia"
                        class="form-control form-control-sm"
                        required
                      >
                        <option value="" disabled>Taglia…</option>
                        <option
                          v-for="t in ordinaTaglie(r.articolo.taglie)"
                          :key="t.taglia"
                          :value="t.taglia"
                        >
                          {{ t.taglia }} · {{ euro(t.prezzo)
                          }}{{ t.disponibile ? '' : ' · esaurita' }}
                        </option>
                      </select>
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
                  :disabled="!sceltaKit.righe.some((s) => s.scelto)"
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
        v-for="[chiave, titolo] in [
          ['UNIFORME', 'Uniforme'],
          ['DISTINTIVI', 'Distintivi'],
        ] as const"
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

    <p v-if="!articoli.length" class="small fg-2">Nessun articolo trovato.</p>
    <div class="row g-3">
      <div v-for="a in articoli" :key="a.id" class="col-12 md:col-6 lg:col-4">
        <article class="card card-body h-100">
          <h3 class="h6 mb-1">{{ a.nome }}</h3>
          <div class="small mb-1">
            <strong>{{ prezzoDa(a) }}</strong>
            <span v-if="a.branca" class="badge theme-secondary ms-1">{{
              NOMI_BRANCA[a.branca]
            }}</span>
            <span v-if="esaurito(a)" class="badge theme-warning ms-1">esaurito</span>
          </div>
          <p v-if="a.taglie.length > 1" class="small fg-2 mb-1">
            Taglie {{ descriviTaglie(a.taglie) }}
          </p>
          <a v-if="a.link" :href="a.link" target="_blank" rel="noopener" class="small mb-3">
            Vedi sul sito dello ScoutShop
          </a>

          <form v-if="aperto === a.id" class="mt-auto" @submit.prevent="aggiungi(a)">
            <div v-if="a.taglie.length" class="mb-1">
              <label class="form-label small" :for="`taglia-${a.id}`">Taglia</label>
              <select
                :id="`taglia-${a.id}`"
                v-model="scelta.taglia"
                class="form-control form-control-sm"
                required
              >
                <option v-for="t in ordinaTaglie(a.taglie)" :key="t.taglia" :value="t.taglia">
                  {{ t.taglia }} · {{ euro(t.prezzo) }}{{ t.disponibile ? '' : ' · esaurita' }}
                </option>
              </select>
            </div>
            <div v-if="perChi.length > 1" class="mb-1">
              <label class="form-label small" :for="`per-${a.id}`">Per chi</label>
              <select
                :id="`per-${a.id}`"
                v-model="scelta.persona_id"
                class="form-control form-control-sm"
                required
              >
                <option v-for="p in perChi" :key="p.id" :value="p.id">{{ p.nome }}</option>
              </select>
            </div>
            <div class="mb-3" style="max-width: 8rem">
              <label class="form-label small" :for="`quantita-${a.id}`">Quantità</label>
              <input
                :id="`quantita-${a.id}`"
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
            @click="apri(a)"
          >
            Scegli
          </button>
        </article>
      </div>
    </div>
  </section>
</template>
