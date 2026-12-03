<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { api, type ArticoloShop, type KitShop, type KitShopIn } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { prezzoDa } from '@/scoutshop/taglie'

// The kits (DEC-498, DEC-499): what a member needs, prepared by the staff for its units and by
// the capigruppo also for a branch or the whole group. Not a discount: a list the family
// chooses from. Optional = it may be bought elsewhere (a blue wool jumper).
const props = defineProps<{ catalogo: ArticoloShop[] }>()
const { errore, inCorso, esegui } = useErrore()
const kit = ref<KitShop[]>([])
const unita = ref<{ id: number; nome: string }[]>([])
const capogruppo = ref(false)
const esito = ref('')

async function carica() {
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
  righe: [] as { articolo_id: number; quantita: number; facoltativo: boolean }[],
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
      articolo_id: r.articolo.id,
      quantita: r.quantita,
      facoltativo: r.facoltativo,
    })),
  })
}
const nuovoArticolo = ref<number | null>(null)
const daAggiungere = computed(() =>
  props.catalogo.filter((a) => !modulo.righe.some((r) => r.articolo_id === a.id)),
)
function aggiungi() {
  if (nuovoArticolo.value === null) return
  modulo.righe.push({ articolo_id: nuovoArticolo.value, quantita: 1, facoltativo: false })
  nuovoArticolo.value = null
}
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
          <button
            v-if="aperto !== k.id"
            type="button"
            class="btn btn-sm btn-link ms-auto"
            @click="apri(k)"
          >
            Modifica
          </button>
        </div>
        <div class="small fg-2">
          <span v-for="(r, n) in k.righe" :key="r.articolo.id"
            >{{ n ? ' · ' : '' }}{{ r.articolo.nome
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
          :key="r.articolo_id"
          class="list-group-item small d-flex flex-wrap align-items-center gap-3"
        >
          <span class="me-auto">
            <strong>{{ articolo(r.articolo_id)?.nome ?? 'Articolo non più nel catalogo' }}</strong>
            <span v-if="articolo(r.articolo_id)" class="fg-2">
              · {{ prezzoDa(articolo(r.articolo_id)!) }}</span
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
          <label class="form-label small" for="kit-aggiungi">Aggiungi un articolo</label>
          <select id="kit-aggiungi" v-model="nuovoArticolo" class="form-control form-control-sm">
            <option :value="null">Scegli…</option>
            <optgroup label="Uniforme">
              <option
                v-for="a in daAggiungere.filter((x) => x.categoria === 'UNIFORME')"
                :key="a.id"
                :value="a.id"
              >
                {{ a.nome }}
              </option>
            </optgroup>
            <optgroup label="Distintivi">
              <option
                v-for="a in daAggiungere.filter((x) => x.categoria === 'DISTINTIVI')"
                :key="a.id"
                :value="a.id"
              >
                {{ a.nome }}
              </option>
            </optgroup>
          </select>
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
