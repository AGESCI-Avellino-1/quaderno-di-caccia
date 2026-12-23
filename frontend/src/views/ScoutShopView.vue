<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import {
  api,
  euro,
  type ArticoloShop,
  type KitShop,
  type MieRichiesteShop,
  type RichiestaShop,
  type VoceShop,
} from '@/api/qdc'
import CatalogoShop from '@/components/CatalogoShop.vue'
import ChiusuraShop from '@/components/ChiusuraShop.vue'
import DepositoShop from '@/components/DepositoShop.vue'
import ElencoShop from '@/components/ElencoShop.vue'
import GestioneKitShop from '@/components/GestioneKitShop.vue'
import GestioneShop from '@/components/GestioneShop.vue'
import NegozioShop from '@/components/NegozioShop.vue'
import { useErrore } from '@/composables/useErrore'

// Uniforms and lost badges from the ScoutShop Campania (DEC-483…DEC-489): the family asks
// and follows its requests; the staff and the capigruppo handle them and keep the catalog.
// The first badges are the group's, outside the app. Online only. One view per entry of the
// ScoutShop menu (DEC-496), plus the kits (DEC-498) and the list for the order (DEC-500).
// Closed for an update (DEC-504), the families see a message and their requests only.
const props = defineProps<{
  vista: 'negozio' | 'mie' | 'gestione' | 'deposito' | 'catalogo' | 'kit' | 'elenco'
}>()
const { errore, inCorso, esegui } = useErrore()
const mie = ref<MieRichiesteShop | null>(null)
const catalogo = ref<ArticoloShop[]>([])
const kit = ref<KitShop[]>([])
const voci = ref<VoceShop[]>([])
const chiusoPerMe = computed(() => !!mie.value?.chiuso && !mie.value.puo_chiudere)
const esito = ref('')
// The list for the order and the stocks (DEC-543) load by themselves.
const caricaDaSola = computed(() => props.vista === 'elenco' || props.vista === 'deposito')
const TITOLI = {
  negozio: 'Uniformi, distintivi e abbigliamento',
  mie: 'Le mie richieste',
  gestione: 'Richieste da gestire',
  deposito: 'Deposito',
  catalogo: 'Catalogo dello ScoutShop',
  kit: 'Kit',
  elenco: "Elenco per l'ordine",
}

async function carica() {
  if (caricaDaSola.value) return
  mie.value = (await esegui(() => api.mieRichiesteShop())) ?? null
  if (chiusoPerMe.value) return // the message only: nothing new to ask
  if (props.vista !== 'mie') catalogo.value = (await esegui(() => api.catalogoShop())) ?? []
  if (props.vista === 'negozio' && mie.value?.per_chi.length) {
    kit.value = (await esegui(() => api.kitShop())) ?? []
    voci.value = (await esegui(() => api.vociShop())) ?? []
  }
}
onMounted(carica)
watch(() => props.vista, carica)

// An item missing at the shop (DEC-502): the family waits or cancels.
async function scegli(id: number, scelta: 'ASPETTA' | 'ANNULLA') {
  esito.value = ''
  if (!(await esegui(() => api.sceltaShop(id, scelta)))) return
  esito.value =
    scelta === 'ASPETTA'
      ? "Va bene: lo staff la ordina quando l'articolo torna disponibile."
      : 'Scelta inviata allo staff.'
  await carica()
}

async function annulla(id: number) {
  esito.value = ''
  if (!(await esegui(() => api.annullaMiaShop(id)))) return
  esito.value = 'Richiesta annullata.'
  await carica()
}

const inParte = (r: RichiestaShop) => (r.pezzi_mancanti ?? r.quantita) < r.quantita
const data = (iso: string) => new Date(iso).toLocaleDateString('it-IT')
</script>

<template>
  <section style="max-width: 60rem">
    <h1 class="h4 mb-1">{{ TITOLI[vista] }}</h1>
    <p v-if="vista === 'negozio'" class="fg-2 small">
      Un capo dell'uniforme o un distintivo perso da ricomprare, dal catalogo dello ScoutShop
      Campania: scegli, metti nel carrello e invia la richiesta. Lo staff la raccoglie, ordina e te
      la consegna; tu rimborsi il costo con una quota. I distintivi della prima consegna li dà il
      gruppo. Nei kit trovi in una volta quello che serve, per esempio a chi entra. Se allo
      ScoutShop un articolo è esaurito puoi annullare la richiesta (con il rimborso, se l'hai già
      pagata) o aspettare che torni; se intanto il prezzo cambia, lo staff può chiederti di
      integrare.
    </p>
    <ChiusuraShop v-if="mie?.puo_chiudere && !caricaDaSola" @cambiata="carica" />
    <div v-if="chiusoPerMe" class="alert theme-warning" role="status">
      <div>{{ mie!.messaggio_chiusura }}</div>
    </div>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>

    <template v-if="vista === 'negozio' && mie && !chiusoPerMe">
      <NegozioShop
        v-if="mie.per_chi.length && catalogo.length"
        :per-chi="mie.per_chi"
        :catalogo="catalogo"
        :kit="kit"
        :voci="voci"
        @inviata="carica"
      />
      <p v-else-if="mie.per_chi.length && !inCorso" class="small fg-2">
        Il catalogo non è ancora pronto: lo prepara lo staff.
      </p>
      <p v-else-if="!inCorso" class="small fg-2">
        Chiedono i genitori per i figli minorenni e i soci adulti per sé.
      </p>
      <RouterLink v-if="mie.richieste.length" :to="{ name: 'scoutshop-richieste' }" class="small">
        Le mie richieste ({{ mie.richieste.length }})
      </RouterLink>
    </template>

    <template v-if="vista === 'mie' && mie">
      <h2 class="h6">Le richieste</h2>
      <p v-if="!mie.richieste.length" class="small fg-2">Nessuna richiesta.</p>
      <ul class="list-group">
        <li v-for="r in mie.richieste" :key="r.id" class="list-group-item">
          <div class="d-flex flex-wrap align-items-baseline gap-3">
            <strong>{{ r.nome_articolo }} {{ r.taglia }}</strong>
            <span v-if="r.quantita > 1">×{{ r.quantita }}</span>
            <span class="small">per {{ r.persona }}</span>
            <span
              class="badge"
              :class="r.stato === 'ANNULLATA' ? 'theme-secondary' : 'theme-info'"
              >{{ r.stato_nome }}</span
            >
            <span v-if="r.consegnati" class="small"
              >consegnati {{ r.consegnati }} di {{ r.quantita }}</span
            >
            <span class="ms-auto">{{ euro(r.totale) }}</span>
          </div>
          <div class="small fg-2">
            Chiesta il {{ data(r.creata_il) }}
            <template v-if="r.da_pagare !== null">
              ·
              <RouterLink v-if="!r.pagata" to="/mie-quote"
                >da pagare {{ euro(r.da_pagare)
                }}<template v-if="r.scadenza_quota"> entro il {{ data(r.scadenza_quota) }}</template
                ><template v-if="(r.articoli_nella_quota ?? 0) > 1">
                  (in una quota con altri
                  {{ (r.articoli_nella_quota ?? 0) - 1 }} articoli)</template
                ></RouterLink
              >
              <template v-else>pagata</template>
            </template>
            <template v-else-if="r.quando_pagare === 'CONSEGNA'"> · si paga alla consegna</template>
            <template v-if="r.motivo_annullamento"> · {{ r.motivo_annullamento }}</template>
          </div>
          <div v-if="r.mancante_il" class="alert theme-warning small mt-1 mb-0">
            <div>
              <template v-if="r.scelta_mancante === 'ANNULLA'">
                Allo ScoutShop è esaurito e hai chiesto di annullarla: lo staff ti restituisce la
                quota e la annulla.
              </template>
              <template v-else>
                Allo ScoutShop è esaurito dal {{ data(r.mancante_il)
                }}<template v-if="inParte(r)">
                  (mancano {{ r.pezzi_mancanti }} pezzi su {{ r.quantita }})</template
                >.
                {{
                  r.scelta_mancante === 'ASPETTA'
                    ? 'Stai aspettando che torni disponibile: puoi ancora annullarla.'
                    : 'Vuoi aspettare che torni disponibile o annullare la richiesta?'
                }}
                <span class="d-flex flex-wrap gap-3 mt-1">
                  <button
                    v-if="r.scelta_mancante === ''"
                    type="button"
                    class="btn btn-sm btn-solid theme-primary"
                    :disabled="inCorso"
                    @click="scegli(r.id, 'ASPETTA')"
                  >
                    Aspetto
                  </button>
                  <button
                    type="button"
                    class="btn btn-sm btn-outline theme-danger"
                    :disabled="inCorso"
                    @click="scegli(r.id, 'ANNULLA')"
                  >
                    {{
                      r.pagata
                        ? 'Annulla, con il rimborso'
                        : inParte(r)
                          ? 'Annulla i pezzi che mancano'
                          : 'Annulla la richiesta'
                    }}
                  </button>
                </span>
              </template>
            </div>
          </div>
          <button
            v-if="r.puo_annullare"
            type="button"
            class="btn btn-sm btn-link px-0"
            :disabled="inCorso"
            @click="annulla(r.id)"
          >
            Annulla la richiesta
          </button>
        </li>
      </ul>
    </template>

    <template v-if="vista === 'mie' && mie && !mie.richieste.length && mie.per_chi.length">
      <RouterLink :to="{ name: 'scoutshop' }" class="small">Vai al negozio</RouterLink>
    </template>
    <GestioneShop v-if="vista === 'gestione'" :catalogo="catalogo" />
    <CatalogoShop v-if="vista === 'catalogo'" @cambiato="carica" />
    <GestioneKitShop v-if="vista === 'kit' && catalogo.length" :catalogo="catalogo" />
    <p v-else-if="vista === 'kit' && !inCorso" class="small fg-2">
      Prima prepara il catalogo: i kit si fanno con i suoi articoli.
    </p>
    <ElencoShop v-if="vista === 'elenco'" />
    <DepositoShop v-if="vista === 'deposito'" />
  </section>
</template>
