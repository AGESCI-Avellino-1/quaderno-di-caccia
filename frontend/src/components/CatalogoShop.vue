<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

import {
  api,
  euro,
  type AggiornamentoShop,
  type ArticoloShop,
  type ArticoloShopIn,
  type TagliaShop,
  type VoceShop,
  type CategoriaShop,
  CATEGORIE_SHOP,
  nomeCategoriaShop,
} from '@/api/qdc'
import CategorieSitoShop from '@/components/CategorieSitoShop.vue'
import SceltaDaElenco from '@/components/SceltaDaElenco.vue'
import SezioneApribile from '@/components/SezioneApribile.vue'
import { useErrore } from '@/composables/useErrore'
import { descriviTaglie } from '@/scoutshop/taglie'

// The group's one catalog (DEC-484): read from the ScoutShop Campania's site in the
// background (a pause between requests), previewed, applied after a confirmation; any item
// correctable by hand. Kept by the staffs and the capigruppo. Online only. The generic items
// (DEC-505) and the group's own items with their stock (DEC-506) are kept here too.
const emit = defineEmits<{ cambiato: [] }>()
const { errore, inCorso, esegui } = useErrore()
const articoli = ref<ArticoloShop[]>([])
const lettura = ref<AggiornamentoShop | null>(null)
const esito = ref('')
let attesa: ReturnType<typeof setTimeout> | null = null

async function carica() {
  articoli.value = (await esegui(() => api.catalogoShop(true))) ?? []
  voci.value = (await esegui(() => api.vociShop(true))) ?? []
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

// The preview, readable (DEC-496): counts in the titles, one line per item.
const prezzoDi = (a: { prezzo: string | null; taglie: TagliaShop[] }) =>
  a.taglie.length ? descriviTaglie(a.taglie) : euro(a.prezzo ?? '0')
const nuoviDi = (categoria: CategoriaShop) =>
  lettura.value?.nuovi.filter((n) => n.categoria === categoria) ?? []
const niente = computed(
  () =>
    !!lettura.value &&
    !lettura.value.nuovi.length &&
    !lettura.value.prezzi.length &&
    !lettura.value.esauriti.length &&
    !lettura.value.tolti.length,
)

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
        del_gruppo: false,
        soglia_scorta: null,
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
    del_gruppo: !!m.del_gruppo,
    soglia_scorta:
      m.del_gruppo && m.soglia_scorta !== null && String(m.soglia_scorta) !== ''
        ? Number(m.soglia_scorta)
        : null,
  }
  const fatto = await esegui(() =>
    m.id === null ? api.nuovoArticoloShop(dati) : api.correggiArticoloShop(m.id, dati),
  )
  if (!fatto) return
  modifica.value = null
  await carica()
  emit('cambiato')
}

// --- The generic items (DEC-505) ------------------------------------------------------------
const voci = ref<VoceShop[]>([])
const voce = ref<{
  id: number | null
  nome: string
  categoria: CategoriaShop
  articoli: number[]
  alternativa: string
} | null>(null)
function apriVoce(v: VoceShop | null) {
  esito.value = ''
  voce.value = v
    ? {
        id: v.id,
        nome: v.nome,
        categoria: v.categoria,
        articoli: v.articoli.map((a) => a.id),
        alternativa: v.alternativa,
      }
    : { id: null, nome: '', categoria: 'UNIFORME', articoli: [], alternativa: '' }
}
// The items of its category not in another generic item.
const versioniPossibili = computed(() => {
  const v = voce.value
  if (!v) return []
  const altrove = new Set(
    voci.value.filter((x) => x.id !== v.id).flatMap((x) => x.articoli.map((a) => a.id)),
  )
  return articoli.value
    .filter((a) => a.categoria === v.categoria && a.attivo && !altrove.has(a.id))
    .map((a) => ({
      id: a.id,
      nome: a.nome,
      dettaglio: a.taglie.length ? descriviTaglie(a.taglie) : '',
    }))
})
async function salvaVoce() {
  const v = voce.value!
  const dati = {
    nome: v.nome,
    categoria: v.categoria,
    articoli: v.articoli,
    alternativa: v.alternativa,
  }
  const fatto = await esegui(() =>
    v.id === null ? api.nuovaVoceShop(dati) : api.cambiaVoceShop(v.id, dati),
  )
  if (!fatto) return
  voce.value = null
  esito.value = `Voce «${fatto.nome}» salvata.`
  await carica()
  emit('cambiato')
}
async function togliVoce(v: VoceShop) {
  if ((await esegui(() => api.togliVoceShop(v.id))) === undefined) return
  voce.value = null
  esito.value = `Voce «${v.nome}» tolta.`
  await carica()
}

// --- The stock of the group's own items (DEC-506) -------------------------------------------
const correzione = ref<{ id: number; quantita: string; motivo: string } | null>(null)
async function correggiScorta() {
  const c = correzione.value!
  const fatto = await esegui(() => api.scortaShop(c.id, Number(c.quantita), c.motivo))
  if (!fatto) return
  correzione.value = null
  esito.value = `Scorta di «${fatto.nome}»: ${fatto.scorta} pezzi.`
  await carica()
}
</script>

<template>
  <section>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <p class="small fg-2">
      Uno solo per il gruppo: dal sito dello ScoutShop Campania, le categorie che scegli qui sotto,
      con nome, taglie, prezzo, disponibilità e link alla pagina del prodotto. Ogni notte l'app
      legge il sito e aggiorna da sola prezzi e disponibilità; gli articoli nuovi li aggiungi tu da
      qui (i capigruppo ricevono un'email) e quelli corretti a mano restano come sono.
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
    <SezioneApribile titolo="Categorie lette dal sito" class="mb-3">
      <CategorieSitoShop />
    </SezioneApribile>

    <div v-if="lettura && !lettura.finito" class="alert theme-info small" role="status">
      <div>Sto leggendo il sito dello ScoutShop: ci vuole qualche minuto.</div>
    </div>
    <div v-else-if="lettura?.errore && !lettura.applicato" class="alert theme-warning small">
      <div>{{ lettura.errore }} Il catalogo resta quello di prima.</div>
    </div>
    <div v-else-if="lettura && !lettura.applicato" class="card card-body mb-5">
      <template v-if="lettura.primo">
        <h2 class="h6">Primo caricamento dal sito</h2>
        <p class="small mb-3">
          Il catalogo è vuoto: applicando entrano
          {{
            CATEGORIE_SHOP.map(([c, n]) => `${nuoviDi(c).length} di ${n.toLowerCase()}`).join(', ')
          }}.
        </p>
        <SezioneApribile
          v-for="[categoria, titolo] in CATEGORIE_SHOP"
          :key="categoria"
          :titolo="`${titolo} (${nuoviDi(categoria).length})`"
          class="mb-1"
        >
          <table class="table table-sm small mb-0">
            <tbody>
              <tr v-for="(n, k) in nuoviDi(categoria)" :key="k">
                <td>{{ n.nome }}</td>
                <td>{{ prezzoDi(n) }}</td>
              </tr>
            </tbody>
          </table>
        </SezioneApribile>
      </template>
      <template v-else>
        <h2 class="h6">
          {{ lettura.automatico ? 'Dalla lettura di stanotte, da guardare' : 'Cosa cambia' }}
        </h2>
        <p v-if="lettura.automatico" class="small">
          Prezzi e disponibilità sono già aggiornati. Restano gli articoli nuovi e quelli corretti a
          mano: applicando entrano i nuovi e le correzioni a mano lasciano il posto al sito.
        </p>
        <p v-if="niente" class="small">Nulla: il catalogo è già come il sito.</p>
        <SezioneApribile
          v-if="lettura.nuovi.length"
          :titolo="`Articoli nuovi (${lettura.nuovi.length})`"
          class="mb-1"
        >
          <table class="table table-sm small mb-0">
            <tbody>
              <tr v-for="(n, k) in lettura.nuovi" :key="k">
                <td>{{ n.nome }}</td>
                <td>{{ prezzoDi(n) }}</td>
              </tr>
            </tbody>
          </table>
        </SezioneApribile>
        <SezioneApribile
          v-if="lettura.prezzi.length"
          :titolo="`Prezzi cambiati (${lettura.prezzi.length})`"
          class="mb-1"
        >
          <ul class="small mb-0">
            <li v-for="p in lettura.prezzi" :key="p.nome">
              {{ p.nome }}: da {{ euro(p.prima) }} a {{ euro(p.dopo) }}
            </li>
          </ul>
        </SezioneApribile>
        <SezioneApribile
          v-if="lettura.esauriti.length"
          :titolo="`Esauriti (${lettura.esauriti.length})`"
          class="mb-1"
        >
          <ul class="small mb-0">
            <li v-for="e in lettura.esauriti" :key="e">{{ e }}</li>
          </ul>
        </SezioneApribile>
        <SezioneApribile
          v-if="lettura.tolti.length"
          :titolo="`Non più sul sito (${lettura.tolti.length})`"
          class="mb-1"
        >
          <ul class="small mb-0">
            <li v-for="t in lettura.tolti" :key="t">{{ t }}</li>
          </ul>
        </SezioneApribile>
      </template>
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
            <option v-for="[c, n] in CATEGORIE_SHOP" :key="c" :value="c">{{ n }}</option>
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
          <div
            v-if="modifica.id === null || !articoli.find((a) => a.id === modifica!.id)?.link"
            class="form-field"
          >
            <input id="art-gruppo" v-model="modifica.del_gruppo" type="checkbox" class="check" />
            <label for="art-gruppo" class="small"
              >Articolo del gruppo (comprato in blocco, consegnato dalla scorta)</label
            >
          </div>
        </div>
        <div v-if="modifica.del_gruppo" class="col-6 md:col-4">
          <label class="form-label small" for="art-soglia">Da ricomprare sotto (pezzi)</label>
          <input
            id="art-soglia"
            v-model="modifica.soglia_scorta"
            type="number"
            min="0"
            class="form-control form-control-sm"
          />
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

    <section class="mb-5">
      <h2 class="h6">Voci generiche</h2>
      <p class="form-text">
        Una voce raccoglie le versioni dello stesso capo, per esempio «Camicia» con uomo, donna e
        junior: il Negozio e i kit mostrano la voce e la famiglia sceglie versione e taglia.
      </p>
      <ul v-if="voci.length" class="list-group mb-3">
        <li
          v-for="v in voci"
          :key="v.id"
          class="list-group-item small d-flex flex-wrap align-items-baseline gap-3"
        >
          <strong>{{ v.nome }}</strong>
          <span class="fg-2">{{
            [...v.articoli.map((a) => a.nome), ...(v.alternativa ? [v.alternativa] : [])].join(
              ' · ',
            )
          }}</span>
          <button type="button" class="btn btn-sm btn-link py-0 ms-auto" @click="apriVoce(v)">
            Modifica
          </button>
        </li>
      </ul>
      <button
        v-if="!voce"
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        @click="apriVoce(null)"
      >
        Nuova voce
      </button>
      <form v-else class="card card-body" @submit.prevent="salvaVoce">
        <div class="row g-3">
          <div class="col-12 md:col-8">
            <label class="form-label small" for="voce-nome">Nome</label>
            <input
              id="voce-nome"
              v-model="voce.nome"
              maxlength="120"
              class="form-control form-control-sm"
              placeholder="Camicia, Pantalone corto, Maglione…"
              required
            />
          </div>
          <div class="col-12 md:col-4">
            <label class="form-label small" for="voce-categoria">Categoria</label>
            <select
              id="voce-categoria"
              v-model="voce.categoria"
              class="form-control form-control-sm"
              @change="voce.articoli = []"
            >
              <option v-for="[c, n] in CATEGORIE_SHOP" :key="c" :value="c">{{ n }}</option>
            </select>
          </div>
          <div class="col-12">
            <label class="form-label small" for="voce-versioni">Versioni</label>
            <SceltaDaElenco
              id="voce-versioni"
              v-model="voce.articoli"
              :opzioni="versioniPossibili"
              multipla
              segnaposto="Scrivi: camicia…"
              nessuno="Nessun articolo trovato."
            />
          </div>
          <div class="col-12">
            <label class="form-label small" for="voce-alternativa"
              >Versione di solo testo (facoltativa)</label
            >
            <input
              id="voce-alternativa"
              v-model="voce.alternativa"
              maxlength="200"
              class="form-control form-control-sm"
              placeholder="Maglione di lana blu, comprato altrove"
            />
            <div class="form-text">
              Una scelta in più per la famiglia, per ciò che va bene anche fuori dallo ScoutShop:
              non va nel carrello.
            </div>
          </div>
        </div>
        <div class="d-flex flex-wrap gap-3 mt-3">
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Salva la voce
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="voce = null">
            Lascia stare
          </button>
          <button
            v-if="voce.id !== null"
            type="button"
            class="btn btn-sm btn-link fg-danger ms-auto"
            :disabled="inCorso"
            @click="togliVoce(voci.find((v) => v.id === voce!.id)!)"
          >
            Togli la voce
          </button>
        </div>
      </form>
    </section>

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
        <span class="badge theme-secondary">{{ nomeCategoriaShop(a.categoria) }}</span>
        <a v-if="a.link" :href="a.link" target="_blank" rel="noopener">{{ a.nome }}</a>
        <span v-else>{{ a.nome }}</span>
        <span>{{ a.taglie.length ? `Taglie ${prezzoDi(a)}` : prezzoDi(a) }}</span>
        <span v-if="!a.attivo" class="badge theme-warning">fuori catalogo</span>
        <span v-if="a.corretto_a_mano" class="badge theme-info">corretto a mano</span>
        <span v-if="a.del_gruppo" class="badge theme-primary">del gruppo</span>
        <span v-if="a.del_gruppo"
          >scorta {{ a.scorta }} pezzi<template v-if="a.soglia_scorta !== null">
            (si ricompra sotto {{ a.soglia_scorta }})</template
          ></span
        >
        <button
          v-if="a.del_gruppo"
          type="button"
          class="btn btn-sm btn-link py-0"
          @click="correzione = { id: a.id, quantita: '', motivo: '' }"
        >
          Correggi la scorta
        </button>
        <button type="button" class="btn btn-sm btn-link py-0 ms-auto" @click="apri(a)">
          Correggi
        </button>
        <form
          v-if="correzione?.id === a.id"
          class="row g-3 align-items-end w-100"
          @submit.prevent="correggiScorta"
        >
          <div class="col-6 md:col-3">
            <label class="form-label small" :for="`scorta-${a.id}`">Pezzi (− per togliere)</label>
            <input
              :id="`scorta-${a.id}`"
              v-model="correzione.quantita"
              type="number"
              class="form-control form-control-sm"
              required
            />
          </div>
          <div class="col-12 md:col-6">
            <label class="form-label small" :for="`scorta-motivo-${a.id}`">Motivo</label>
            <input
              :id="`scorta-motivo-${a.id}`"
              v-model="correzione.motivo"
              maxlength="300"
              class="form-control form-control-sm"
              placeholder="Conteggio in sede, pezzi persi…"
              required
            />
          </div>
          <div class="col-12 md:col-3 d-flex gap-3">
            <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
              Salva
            </button>
            <button type="button" class="btn btn-sm btn-link" @click="correzione = null">
              Lascia stare
            </button>
          </div>
        </form>
      </li>
    </ul>
  </section>
</template>
