<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

import {
  api,
  euro,
  type AggiornamentoShop,
  type ArticoloShop,
  type ArticoloShopIn,
} from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// The group's one catalog (DEC-484): read from the ScoutShop Campania's site in the
// background (a pause between requests), previewed, applied after a confirmation; any item
// correctable by hand. Kept by the staffs and the capigruppo. Online only.
const emit = defineEmits<{ cambiato: [] }>()
const { errore, inCorso, esegui } = useErrore()
const articoli = ref<ArticoloShop[]>([])
const lettura = ref<AggiornamentoShop | null>(null)
const esito = ref('')
let attesa: ReturnType<typeof setTimeout> | null = null

async function carica() {
  articoli.value = (await esegui(() => api.catalogoShop(true))) ?? []
  lettura.value = (await esegui(() => api.aggiornamentoShop())) ?? null
  if (lettura.value && !lettura.value.finito) attesa = setTimeout(carica, 4000)
}
onMounted(carica)
onBeforeUnmount(() => attesa && clearTimeout(attesa))

async function aggiorna() {
  esito.value = ''
  lettura.value = (await esegui(() => api.aggiornaShopDalSito())) ?? null
  attesa = setTimeout(carica, 4000)
}
async function applica() {
  if (!lettura.value) return
  if (!(await esegui(() => api.applicaAggiornamentoShop(lettura.value!.id)))) return
  esito.value = 'Catalogo aggiornato dal sito.'
  await carica()
  emit('cambiato')
}

// --- By hand: sizes as «XS: 25,90; S: 26,90» -----------------------------------------------
const modifica = ref<(ArticoloShopIn & { id: number | null; testoTaglie: string }) | null>(null)
function apri(a: ArticoloShop | null) {
  modifica.value = a
    ? {
        ...a,
        testoTaglie: a.taglie.map((t) => `${t.taglia}: ${t.prezzo.replace('.', ',')}`).join('; '),
      }
    : {
        id: null,
        nome: '',
        categoria: 'UNIFORME',
        prezzo: '',
        disponibile: true,
        taglie: [],
        attivo: true,
        testoTaglie: '',
      }
}
async function salva() {
  const m = modifica.value!
  const taglie = m.testoTaglie
    .split(';')
    .map((parte) => parte.split(':'))
    .filter(([taglia, prezzo]) => taglia?.trim() && prezzo?.trim())
    .map(([taglia, prezzo]) => ({
      taglia: taglia!.trim(),
      prezzo: prezzo!.trim().replace(',', '.'),
      disponibile: true,
    }))
  const dati: ArticoloShopIn = {
    nome: m.nome,
    categoria: m.categoria,
    prezzo: taglie.length ? null : m.prezzo || null,
    disponibile: m.disponibile,
    taglie,
    attivo: m.attivo,
  }
  const fatto = await esegui(() =>
    m.id === null ? api.nuovoArticoloShop(dati) : api.correggiArticoloShop(m.id, dati),
  )
  if (!fatto) return
  modifica.value = null
  await carica()
  emit('cambiato')
}
</script>

<template>
  <section>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <p class="small fg-2">
      Uno solo per il gruppo: dal sito dello ScoutShop Campania, solo uniformi e distintivi, con
      nome, taglie, prezzo, disponibilità e link alla pagina del prodotto.
    </p>
    <div class="d-flex flex-wrap gap-3 mb-3">
      <button
        type="button"
        class="btn btn-sm btn-solid theme-primary"
        :disabled="inCorso || (lettura !== null && !lettura.finito)"
        @click="aggiorna"
      >
        Aggiorna dal sito
      </button>
      <button type="button" class="btn btn-sm btn-outline theme-primary" @click="apri(null)">
        Aggiungi a mano
      </button>
    </div>

    <div v-if="lettura && !lettura.finito" class="alert theme-info small" role="status">
      <div>Sto leggendo il sito dello ScoutShop: ci vuole qualche minuto.</div>
    </div>
    <div v-else-if="lettura?.errore && !lettura.applicato" class="alert theme-warning small">
      <div>{{ lettura.errore }} Il catalogo resta quello di prima.</div>
    </div>
    <div v-else-if="lettura && !lettura.applicato" class="card card-body mb-5">
      <h2 class="h6">Cosa cambia</h2>
      <ul class="small mb-3">
        <li v-if="lettura.nuovi.length">Nuovi: {{ lettura.nuovi.join(', ') }}</li>
        <li v-for="p in lettura.prezzi" :key="p.nome">
          {{ p.nome }}: da {{ euro(p.prima) }} a {{ euro(p.dopo) }}
        </li>
        <li v-if="lettura.esauriti.length">Esauriti: {{ lettura.esauriti.join(', ') }}</li>
        <li v-if="lettura.tolti.length">Non più sul sito: {{ lettura.tolti.join(', ') }}</li>
        <li
          v-if="
            !lettura.nuovi.length &&
            !lettura.prezzi.length &&
            !lettura.esauriti.length &&
            !lettura.tolti.length
          "
        >
          Nulla: il catalogo è già come il sito.
        </li>
      </ul>
      <p class="form-text">
        Applicando, le correzioni fatte a mano agli articoli del sito si perdono.
      </p>
      <button
        type="button"
        class="btn btn-sm btn-solid theme-primary align-self-start"
        :disabled="inCorso"
        @click="applica"
      >
        Applica
      </button>
    </div>

    <form v-if="modifica" class="card card-body mb-5" @submit.prevent="salva">
      <div class="row g-3">
        <div class="col-12 md:col-8">
          <label class="form-label small" for="art-nome">Nome</label>
          <input
            id="art-nome"
            v-model="modifica.nome"
            class="form-control form-control-sm"
            required
          />
        </div>
        <div class="col-12 md:col-4">
          <label class="form-label small" for="art-categoria">Categoria</label>
          <select
            id="art-categoria"
            v-model="modifica.categoria"
            class="form-control form-control-sm"
          >
            <option value="UNIFORME">Uniforme</option>
            <option value="DISTINTIVI">Distintivi</option>
          </select>
        </div>
        <div class="col-12 md:col-8">
          <label class="form-label small" for="art-taglie">Taglie e prezzi</label>
          <input
            id="art-taglie"
            v-model="modifica.testoTaglie"
            class="form-control form-control-sm"
            placeholder="XS: 25,90; S: 26,90"
          />
          <div class="form-text">Vuoto per un articolo senza taglie: allora scrivi il prezzo.</div>
        </div>
        <div v-if="!modifica.testoTaglie.trim()" class="col-6 md:col-4">
          <label class="form-label small" for="art-prezzo">Prezzo (€)</label>
          <input
            id="art-prezzo"
            v-model="modifica.prezzo"
            type="number"
            step="0.01"
            min="0"
            class="form-control form-control-sm"
            required
          />
        </div>
        <div class="col-12 d-flex flex-wrap gap-5">
          <div class="form-field">
            <input
              id="art-disponibile"
              v-model="modifica.disponibile"
              type="checkbox"
              class="check"
            />
            <label for="art-disponibile" class="small">Disponibile</label>
          </div>
          <div class="form-field">
            <input id="art-attivo" v-model="modifica.attivo" type="checkbox" class="check" />
            <label for="art-attivo" class="small">Nel catalogo (si può chiedere)</label>
          </div>
        </div>
      </div>
      <div class="d-flex gap-3 mt-3">
        <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
          Salva
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="modifica = null">
          Lascia stare
        </button>
      </div>
    </form>

    <ul class="list-group">
      <li v-if="!articoli.length" class="list-group-item small fg-2">
        Il catalogo è vuoto: aggiornalo dal sito.
      </li>
      <li
        v-for="a in articoli"
        :key="a.id"
        class="list-group-item small d-flex flex-wrap align-items-baseline gap-3"
        :class="{ 'fg-2': !a.attivo }"
      >
        <span class="badge theme-secondary">{{
          a.categoria === 'UNIFORME' ? 'Uniforme' : 'Distintivi'
        }}</span>
        <a v-if="a.link" :href="a.link" target="_blank" rel="noopener">{{ a.nome }}</a>
        <span v-else>{{ a.nome }}</span>
        <span>
          {{
            a.taglie.length
              ? a.taglie
                  .map((t) => `${t.taglia} ${euro(t.prezzo)}${t.disponibile ? '' : ' (esaurita)'}`)
                  .join(' · ')
              : euro(a.prezzo ?? '0')
          }}
        </span>
        <span v-if="!a.attivo" class="badge theme-warning">fuori catalogo</span>
        <span v-if="a.corretto_a_mano" class="badge theme-info">corretto a mano</span>
        <button type="button" class="btn btn-sm btn-link py-0 ms-auto" @click="apri(a)">
          Correggi
        </button>
      </li>
    </ul>
  </section>
</template>
