<script setup lang="ts">
import { computed, reactive } from 'vue'

import { api, CATEGORIE_SHOP, euro, type ArticoloShop, type CategoriaShop } from '@/api/qdc'
import SceltaDaElenco from '@/components/SceltaDaElenco.vue'
import { useErrore } from '@/composables/useErrore'
import { ordinaTaglie } from '@/scoutshop/taglie'

// What a unit, or the group, needs from the ScoutShop (DEC-497): the staff for its units, the
// capigruppo also for the group. Confirmed at once, no fee: it is ordered with the others and
// its cost stays in the order's outflow.
const props = defineProps<{
  unita: { id: number; nome: string }[]
  perIlGruppo: boolean
  catalogo: ArticoloShop[]
}>()
const emit = defineEmits<{ inviata: [] }>()
const { errore, inCorso, esegui } = useErrore()
const modulo = reactive({
  // 0 = the group's own.
  unita_id: props.unita.length === 1 ? props.unita[0]!.id : (null as number | null),
  categoria: 'DISTINTIVI' as CategoriaShop,
  articolo_id: null as number | null,
  taglia: '',
  quantita: 1,
  note: '',
  per_deposito: false,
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
const totale = computed(() => {
  const a = articolo.value
  if (!a) return null
  const p = a.taglie.length ? a.taglie.find((t) => t.taglia === modulo.taglia)?.prezzo : a.prezzo
  return p ? Number(p) * modulo.quantita : null
})

async function invia() {
  if (modulo.unita_id === null || modulo.articolo_id === null) return
  const fatta = await esegui(() =>
    api.chiediPerUnitaShop({
      unita_id: modulo.unita_id || null,
      articolo_id: modulo.articolo_id!,
      taglia: modulo.taglia,
      quantita: modulo.quantita,
      note: modulo.note,
      per_deposito: modulo.per_deposito,
    }),
  )
  if (!fatta) return
  Object.assign(modulo, {
    articolo_id: null,
    taglia: '',
    quantita: 1,
    note: '',
    per_deposito: false,
  })
  emit('inviata')
}
</script>

<template>
  <form class="card card-body mb-5" @submit.prevent="invia">
    <h2 class="h6">Richiesta per l'unità</h2>
    <p class="form-text">
      Il materiale che serve all'unità, per esempio i distintivi da consegnare. Nessuna quota: si
      ordina con le altre richieste e il costo resta nell'uscita dell'ordine.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div class="row g-3">
      <div class="col-12 md:col-6">
        <label class="form-label small" for="unita-per">Per</label>
        <select
          id="unita-per"
          v-model="modulo.unita_id"
          class="form-control form-control-sm"
          required
        >
          <option v-for="u in unita" :key="u.id" :value="u.id">{{ u.nome }}</option>
          <option v-if="perIlGruppo" :value="0">Il gruppo</option>
        </select>
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" for="unita-categoria">Cosa</label>
        <select
          id="unita-categoria"
          v-model="modulo.categoria"
          class="form-control form-control-sm"
          @change="modulo.articolo_id = null"
        >
          <option v-for="[c, n] in CATEGORIE_SHOP" :key="c" :value="c">{{ n }}</option>
        </select>
      </div>
      <div class="col-12">
        <label class="form-label small" for="unita-articolo">Articolo</label>
        <SceltaDaElenco
          :id="`unita-articolo`"
          v-model="modulo.articolo_id"
          :opzioni="opzioniArticoli"
          richiesto
          segnaposto="Scrivi: camicia, promessa…"
          nessuno="Nessun articolo trovato."
          avviso="Scegli un articolo dell'elenco."
          @update:model-value="modulo.taglia = ''"
        />
      </div>
      <div v-if="articolo?.taglie.length" class="col-6 md:col-4">
        <label class="form-label small" for="unita-taglia">Taglia</label>
        <select
          id="unita-taglia"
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
        <label class="form-label small" for="unita-quantita">Quantità</label>
        <input
          id="unita-quantita"
          v-model.number="modulo.quantita"
          type="number"
          min="1"
          max="200"
          class="form-control form-control-sm"
          required
        />
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" for="unita-note">Note (facoltative)</label>
        <input
          id="unita-note"
          v-model="modulo.note"
          maxlength="300"
          class="form-control form-control-sm"
        />
      </div>
      <div class="col-12">
        <div class="form-field">
          <input id="unita-deposito" v-model="modulo.per_deposito" type="checkbox" class="check" />
          <label for="unita-deposito" class="small"
            >Per il deposito: quando arrivano, i pezzi entrano nel deposito</label
          >
        </div>
      </div>
    </div>
    <div class="d-flex flex-wrap align-items-center gap-3 mt-3">
      <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
        Aggiungi alle richieste da ordinare
      </button>
      <span v-if="totale !== null" class="small">Totale {{ euro(String(totale)) }}</span>
    </div>
  </form>
</template>
