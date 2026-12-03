<script setup lang="ts">
import { computed, reactive } from 'vue'

import { api, CATEGORIE_SHOP, euro, type ArticoloShop, type CategoriaShop } from '@/api/qdc'
import SceltaDaElenco from '@/components/SceltaDaElenco.vue'
import { useErrore } from '@/composables/useErrore'
import { ordinaTaglie } from '@/scoutshop/taglie'

// A request to the ScoutShop (DEC-485): a parent for a minor child, an adult member for
// themself, the staff for a family. Article, size, quantity; the price is the catalog's,
// the staff may correct it when confirming.
const props = defineProps<{
  perChi: { id: number; nome: string }[]
  catalogo: ArticoloShop[]
  /** The staff writing for a family: the text says so. */
  perUnaFamiglia?: boolean
}>()
const emit = defineEmits<{ inviata: [] }>()
const { errore, inCorso, esegui } = useErrore()
const modulo = reactive({
  persona_id: props.perChi.length === 1 ? props.perChi[0]!.id : (null as number | null),
  categoria: 'UNIFORME' as CategoriaShop,
  articolo_id: null as number | null,
  taglia: '',
  quantita: 1,
  note: '',
})
const articoli = computed(() => props.catalogo.filter((a) => a.categoria === modulo.categoria))
const articolo = computed(() => props.catalogo.find((a) => a.id === modulo.articolo_id))
// Found by writing (DEC-505): more than 200 items do not fit a drop-down.
const opzioniArticoli = computed(() =>
  articoli.value.map((a) => ({
    id: a.id,
    nome: a.nome,
    dettaglio: a.taglie.length
      ? ''
      : `${euro(a.prezzo ?? '0')}${a.disponibile ? '' : ' · esaurito'}`,
  })),
)
const prezzo = computed(() => {
  const a = articolo.value
  if (!a) return null
  const p = a.taglie.length ? a.taglie.find((t) => t.taglia === modulo.taglia)?.prezzo : a.prezzo
  return p ? Number(p) * modulo.quantita : null
})

async function invia() {
  if (modulo.persona_id === null || modulo.articolo_id === null) return
  const fatta = await esegui(() =>
    api.chiediShop({
      persona_id: modulo.persona_id!,
      articolo_id: modulo.articolo_id!,
      taglia: modulo.taglia,
      quantita: modulo.quantita,
      note: modulo.note,
    }),
  )
  if (!fatta) return
  Object.assign(modulo, { articolo_id: null, taglia: '', quantita: 1, note: '' })
  emit('inviata')
}
</script>

<template>
  <form class="card card-body mb-5" @submit.prevent="invia">
    <h2 class="h6">{{ perUnaFamiglia ? 'Richiesta per una famiglia' : 'Nuova richiesta' }}</h2>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div class="row g-3">
      <div class="col-12 md:col-6">
        <label class="form-label small" for="shop-per">Per chi</label>
        <select
          id="shop-per"
          v-model="modulo.persona_id"
          class="form-control form-control-sm"
          required
        >
          <option v-for="p in perChi" :key="p.id" :value="p.id">{{ p.nome }}</option>
        </select>
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" for="shop-categoria">Cosa</label>
        <select
          id="shop-categoria"
          v-model="modulo.categoria"
          class="form-control form-control-sm"
          @change="modulo.articolo_id = null"
        >
          <option v-for="[c, n] in CATEGORIE_SHOP" :key="c" :value="c">{{ n }}</option>
        </select>
      </div>
      <div class="col-12">
        <label class="form-label small" for="shop-articolo">Articolo</label>
        <SceltaDaElenco
          :id="`shop-articolo`"
          v-model="modulo.articolo_id"
          :opzioni="opzioniArticoli"
          richiesto
          segnaposto="Scrivi: camicia, promessa…"
          nessuno="Nessun articolo trovato."
          avviso="Scegli un articolo dell'elenco."
          @update:model-value="modulo.taglia = ''"
        />
        <a v-if="articolo?.link" :href="articolo.link" target="_blank" rel="noopener" class="small">
          Vedi sul sito dello ScoutShop
        </a>
      </div>
      <div v-if="articolo?.taglie.length" class="col-6 md:col-4">
        <label class="form-label small" for="shop-taglia">Taglia</label>
        <select
          id="shop-taglia"
          v-model="modulo.taglia"
          class="form-control form-control-sm"
          required
        >
          <option v-for="t in ordinaTaglie(articolo.taglie)" :key="t.taglia" :value="t.taglia">
            {{ t.taglia }} · {{ euro(t.prezzo) }}{{ t.disponibile ? '' : ' · esaurita' }}
          </option>
        </select>
      </div>
      <div class="col-6 md:col-2">
        <label class="form-label small" for="shop-quantita">Quantità</label>
        <input
          id="shop-quantita"
          v-model.number="modulo.quantita"
          type="number"
          min="1"
          max="20"
          class="form-control form-control-sm"
          required
        />
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" for="shop-note">Note per lo staff (facoltative)</label>
        <input
          id="shop-note"
          v-model="modulo.note"
          maxlength="300"
          class="form-control form-control-sm"
        />
      </div>
    </div>
    <div class="d-flex flex-wrap align-items-center gap-3 mt-3">
      <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
        Invia la richiesta
      </button>
      <span v-if="prezzo !== null" class="small">Totale {{ euro(String(prezzo)) }}</span>
    </div>
    <p class="form-text mb-0">
      Lo staff conferma la richiesta e ti dice quando pagarla; finché non la conferma puoi
      annullarla.
    </p>
  </form>
</template>
