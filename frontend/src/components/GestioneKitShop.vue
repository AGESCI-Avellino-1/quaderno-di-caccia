<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import {
  api,
  nomeCategoriaShop,
  type ArticoloShop,
  type KitShop,
  type KitShopIn,
  type VoceShop,
} from '@/api/qdc'
import SceltaDaElenco from '@/components/SceltaDaElenco.vue'
import type { Opzione } from '@/components/sceltaDaElenco'
import { useErrore } from '@/composables/useErrore'
import { prezzoDa } from '@/scoutshop/taglie'

// The kits (DEC-498, DEC-499): what a member needs, prepared by the staff for its units and by
// the capigruppo also for a branch or the whole group. Not a discount: a list the family
// chooses from. Optional = it may be bought elsewhere (a blue wool jumper). A line is an item or
// a generic item, «Camicia», whose version the family chooses (DEC-505); both found by writing.
const props = defineProps<{ catalogo: ArticoloShop[] }>()
const { errore, inCorso, esegui } = useErrore()
const kit = ref<KitShop[]>([])
const unita = ref<{ id: number; nome: string }[]>([])
const capogruppo = ref(false)
const esito = ref('')
const voci = ref<VoceShop[]>([])

async function carica() {
  voci.value = (await esegui(() => api.vociShop(true))) ?? []
  const gestione = await esegui(() => api.gestioneShop())
  unita.value = gestione?.unita ?? []
  capogruppo.value = !!gestione?.puo_ordinare_per_il_gruppo
  kit.value = (await esegui(() => api.kitDaGestireShop())) ?? []
}
onMounted(carica)

// --- The form ---------------------------------------------------------------------------------
const aperto = ref<number | 'nuovo' | null>(null)
const modulo = reactive({
  nome: '',
  descrizione: '',
  // "u:<id>", "b:<branca>", "g" (the group)
  di_chi: '',
  per_chi_entra: false,
  righe: [] as {
    articolo_id: number | null
    voce_id: number | null
    // Or text only, what is needed but not on the shop (DEC-508).
    testo: string
    quantita: number
    facoltativo: boolean
  }[],
})
const scelte = computed(() => [
  ...unita.value.map((u) => ({ valore: `u:${u.id}`, nome: u.nome })),
  ...(capogruppo.value
    ? [
        { valore: 'b:LC', nome: 'Branca L/C' },
        { valore: 'b:EG', nome: 'Branca E/G' },
        { valore: 'b:RS', nome: 'Branca R/S' },
        { valore: 'g', nome: 'Tutto il gruppo' },
      ]
    : []),
])
function apri(k: KitShop | null) {
  esito.value = ''
  aperto.value = k ? k.id : 'nuovo'
  Object.assign(modulo, {
    nome: k?.nome ?? '',
    descrizione: k?.descrizione ?? '',
    di_chi: k
      ? k.unita_id
        ? `u:${k.unita_id}`
        : k.branca
          ? `b:${k.branca}`
          : 'g'
      : (scelte.value[0]?.valore ?? ''),
    per_chi_entra: k?.per_chi_entra ?? false,
    righe: (k?.righe ?? []).map((r) => ({
      articolo_id: r.articolo?.id ?? null,
      voce_id: r.voce?.id ?? null,
      testo: r.testo,
      quantita: r.quantita,
      facoltativo: r.facoltativo,
    })),
  })
}
// A copy to change and save as a new kit; nothing is created before «Salva» (DEC-510).
function duplica(k: KitShop) {
  apri(k)
  aperto.value = 'nuovo'
  modulo.nome = `Copia di ${k.nome}`
  esito.value = ''
}
// What may be added: the generic items and the items, «v:3» and «a:5», by writing (DEC-505).
const nuovoArticolo = ref<string | null>(null)
const daAggiungere = computed<Opzione<string>[]>(() => [
  ...voci.value
    .filter((v) => !modulo.righe.some((r) => r.voce_id === v.id))
    .map((v) => ({
      id: `v:${v.id}`,
      nome: v.nome,
      dettaglio: `voce: ${v.articoli.map((a) => a.nome).join(', ')}`,
    })),
  ...props.catalogo
    .filter((a) => !modulo.righe.some((r) => r.articolo_id === a.id))
    .map((a) => ({
      id: `a:${a.id}`,
      nome: a.nome,
      dettaglio: nomeCategoriaShop(a.categoria).toLowerCase(),
    })),
])
function aggiungi() {
  const scelto = nuovoArticolo.value
  if (!scelto) return
  const id = Number(scelto.slice(2))
  modulo.righe.push({
    articolo_id: scelto.startsWith('a:') ? id : null,
    voce_id: scelto.startsWith('v:') ? id : null,
    testo: '',
    quantita: 1,
    facoltativo: false,
  })
  nuovoArticolo.value = null
}
const nuovoTesto = ref('')
function aggiungiTesto() {
  const testo = nuovoTesto.value.trim()
  if (!testo) return
  modulo.righe.push({ articolo_id: null, voce_id: null, testo, quantita: 1, facoltativo: false })
  nuovoTesto.value = ''
}
const voce = (id: number | null) => voci.value.find((v) => v.id === id)
const nomeRiga = (r: (typeof modulo.righe)[number]) =>
  r.testo
    ? r.testo
    : r.voce_id !== null
      ? (voce(r.voce_id)?.nome ?? 'Voce tolta')
      : (articolo(r.articolo_id!)?.nome ?? 'Articolo non più nel catalogo')
function sposta(n: number, verso: -1 | 1) {
  const [riga] = modulo.righe.splice(n, 1)
  modulo.righe.splice(n + verso, 0, riga!)
}
const articolo = (id: number) => props.catalogo.find((a) => a.id === id)

async function salva() {
  const dati: KitShopIn = {
    nome: modulo.nome,
    descrizione: modulo.descrizione,
    unita_id: modulo.di_chi.startsWith('u:') ? Number(modulo.di_chi.slice(2)) : null,
    branca: (modulo.di_chi.startsWith('b:') ? modulo.di_chi.slice(2) : '') as KitShopIn['branca'],
    per_chi_entra: modulo.per_chi_entra,
    righe: modulo.righe,
  }
  const id = aperto.value
  const fatto = await esegui(() =>
    id === 'nuovo' ? api.nuovoKitShop(dati) : api.cambiaKitShop(id as number, dati),
  )
  if (!fatto) return
  await carica()
  aperto.value = null
  esito.value = 'Kit salvato.'
}
async function togli(k: KitShop) {
  esito.value = ''
  if ((await esegui(() => api.togliKitShop(k.id))) === undefined) return
  await carica()
  aperto.value = null
  esito.value = `Kit «${k.nome}» tolto.`
}
</script>

<template>
  <section>
    <p class="fg-2 small">
      Un kit dice cosa serve, per esempio a chi entra nell'unità: le famiglie lo trovano nel
      Negozio, scelgono le taglie e cosa comprare. Segna come facoltativo ciò che si può prendere
      anche altrove (un normale maglione di lana blu); camicia e distintivi si prendono solo allo
      ScoutShop. Non è uno sconto.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>

    <p v-if="!kit.length && aperto === null" class="small fg-2">Nessun kit.</p>
    <ul v-if="kit.length" class="list-group mb-5">
      <li v-for="k in kit" :key="k.id" class="list-group-item">
        <div class="d-flex flex-wrap align-items-baseline gap-3">
          <strong>{{ k.nome }}</strong>
          <span class="small fg-2">{{ k.di_chi }}</span>
          <span v-if="k.per_chi_entra" class="badge theme-info">per chi entra</span>
          <span v-if="aperto !== k.id" class="ms-auto d-flex gap-1">
            <button type="button" class="btn btn-sm btn-link" @click="apri(k)">Modifica</button>
            <button type="button" class="btn btn-sm btn-link" @click="duplica(k)">Duplica</button>
          </span>
        </div>
        <div class="small fg-2">
          <span v-for="(r, n) in k.righe" :key="n"
            >{{ n ? ' · ' : '' }}{{ r.articolo?.nome ?? r.voce?.nome ?? r.testo
            }}<template v-if="r.quantita > 1"> ×{{ r.quantita }}</template
            ><template v-if="r.facoltativo"> (facoltativo)</template></span
          >
        </div>
      </li>
    </ul>

    <button
      v-if="aperto === null && scelte.length && catalogo.length"
      type="button"
      class="btn btn-sm btn-solid theme-primary"
      @click="apri(null)"
    >
      Nuovo kit
    </button>

    <form v-if="aperto !== null" class="card card-body mb-5" @submit.prevent="salva">
      <h2 class="h6">{{ aperto === 'nuovo' ? 'Nuovo kit' : 'Modifica il kit' }}</h2>
      <div class="row g-3">
        <div class="col-12 md:col-6">
          <label class="form-label small" for="kit-nome">Nome</label>
          <input
            id="kit-nome"
            v-model="modulo.nome"
            maxlength="120"
            class="form-control form-control-sm"
            placeholder="Nuovo esploratore, nuova guida…"
            required
          />
        </div>
        <div class="col-12 md:col-6">
          <label class="form-label small" for="kit-di-chi">Per</label>
          <select id="kit-di-chi" v-model="modulo.di_chi" class="form-control form-control-sm">
            <option v-for="s in scelte" :key="s.valore" :value="s.valore">{{ s.nome }}</option>
          </select>
        </div>
        <div class="col-12">
          <label class="form-label small" for="kit-descrizione">Descrizione (facoltativa)</label>
          <input
            id="kit-descrizione"
            v-model="modulo.descrizione"
            maxlength="300"
            class="form-control form-control-sm"
          />
        </div>
        <div class="col-12">
          <div class="form-field">
            <input id="kit-entra" v-model="modulo.per_chi_entra" type="checkbox" class="check" />
            <label for="kit-entra" class="small"
              >Per chi entra: in cima al Negozio per le famiglie di chi è entrato quest'anno</label
            >
          </div>
        </div>
      </div>

      <h3 class="h6 mt-5">Articoli</h3>
      <p v-if="!modulo.righe.length" class="small fg-2">Aggiungi almeno un articolo.</p>
      <ul v-else class="list-group mb-3">
        <li
          v-for="(r, n) in modulo.righe"
          :key="`${r.articolo_id}-${r.voce_id}-${r.testo}`"
          class="list-group-item small d-flex flex-wrap align-items-center gap-3"
        >
          <span class="me-auto">
            <strong>{{ nomeRiga(r) }}</strong>
            <span v-if="r.testo" class="fg-2"> · non dallo ScoutShop, da spuntare</span>
            <span v-else-if="r.voce_id !== null" class="fg-2">
              · la famiglia sceglie tra
              {{
                voce(r.voce_id)
                  ?.articoli.map((a) => a.nome)
                  .join(', ')
              }}</span
            >
            <span v-else-if="articolo(r.articolo_id!)" class="fg-2">
              · {{ prezzoDa(articolo(r.articolo_id!)!) }}</span
            >
          </span>
          <span style="max-width: 6rem">
            <label class="visually-hidden" :for="`kit-quantita-${n}`">Quantità</label>
            <input
              :id="`kit-quantita-${n}`"
              v-model.number="r.quantita"
              type="number"
              min="1"
              max="20"
              class="form-control form-control-sm"
              required
            />
          </span>
          <span class="form-field mb-0">
            <input
              :id="`kit-facoltativo-${n}`"
              v-model="r.facoltativo"
              type="checkbox"
              class="check"
            />
            <label :for="`kit-facoltativo-${n}`">facoltativo</label>
          </span>
          <button
            type="button"
            class="btn btn-sm btn-link px-1"
            :disabled="n === 0"
            aria-label="Sposta su"
            @click="sposta(n, -1)"
          >
            ↑
          </button>
          <button
            type="button"
            class="btn btn-sm btn-link px-1"
            :disabled="n === modulo.righe.length - 1"
            aria-label="Sposta giù"
            @click="sposta(n, 1)"
          >
            ↓
          </button>
          <button type="button" class="btn btn-sm btn-link px-1" @click="modulo.righe.splice(n, 1)">
            Togli
          </button>
        </li>
      </ul>
      <div class="row g-3 align-items-end">
        <div class="col-12 md:col-8">
          <label class="form-label small" for="kit-aggiungi">Aggiungi un articolo o una voce</label>
          <SceltaDaElenco
            id="kit-aggiungi"
            v-model="nuovoArticolo"
            :opzioni="daAggiungere"
            segnaposto="Scrivi: camicia, promessa…"
            nessuno="Nessun articolo trovato."
          />
        </div>
        <div class="col-12 md:col-4">
          <button
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            :disabled="nuovoArticolo === null"
            @click="aggiungi"
          >
            Aggiungi
          </button>
        </div>
      </div>
      <div class="row g-3 align-items-end mt-1">
        <div class="col-12 md:col-8">
          <label class="form-label small" for="kit-testo"
            >Aggiungi una cosa che non è sullo ScoutShop</label
          >
          <input
            id="kit-testo"
            v-model="nuovoTesto"
            maxlength="200"
            class="form-control form-control-sm"
            placeholder="Scarponcini da trekking, fazzoletto del gruppo…"
            @keydown.enter.prevent="aggiungiTesto"
          />
        </div>
        <div class="col-12 md:col-4">
          <button
            type="button"
            class="btn btn-sm btn-outline theme-primary"
            :disabled="!nuovoTesto.trim()"
            @click="aggiungiTesto"
          >
            Aggiungi il testo
          </button>
        </div>
      </div>

      <div class="d-flex flex-wrap gap-3 mt-5">
        <button
          type="submit"
          class="btn btn-sm btn-solid theme-primary"
          :disabled="inCorso || !modulo.righe.length"
        >
          Salva il kit
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="aperto = null">
          Lascia stare
        </button>
        <button
          v-if="aperto !== 'nuovo'"
          type="button"
          class="btn btn-sm btn-link fg-danger ms-auto"
          :disabled="inCorso"
          @click="togli(kit.find((k) => k.id === aperto)!)"
        >
          Togli il kit
        </button>
      </div>
    </form>
  </section>
</template>
