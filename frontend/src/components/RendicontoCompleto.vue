<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import { api, euro, modelloDFile, type RendicontoCompleto } from '@/api/qdc'
import CampoImporto from '@/components/CampoImporto.vue'
import { useErrore } from '@/composables/useErrore'
import { useSessioneStore } from '@/stores/sessione'

// The complete Modello D of a year (DEC-477), as the official form: every section, the
// year before beside it, the results, cash and bank at the start and the end. The PDF/A is
// the one to upload on BuonaStrada; the Excel file is for who copies it on the national app.
// Online only.
const props = defineProps<{ anno: number }>()
const { errore, inCorso, esegui } = useErrore()
const sessione = useSessioneStore()
const dati = ref<RendicontoCompleto | null>(null)

// The year before the cash book, copied by hand from the AGESCI tool's form (DEC-478).
const aMano = reactive({
  aperto: false,
  righe: {} as Record<string, string>,
  cassa: '',
  depositi: '',
})
function apriAMano() {
  const d = dati.value!
  aMano.righe = Object.fromEntries(
    d.sezioni.flatMap((s) =>
      s.righe.map((r) => [`${s.lato}:${r.riga}`, Number(r.precedente) ? r.precedente : '']),
    ),
  )
  aMano.cassa = d.fine.precedente?.cassa ?? ''
  aMano.depositi = d.fine.precedente?.depositi ?? ''
  aMano.aperto = true
}
async function salvaAMano() {
  const righe = Object.fromEntries(
    Object.entries(aMano.righe)
      .filter(([, v]) => Number(v))
      .map(([k, v]) => [k, Number(v).toFixed(2)]),
  )
  const fatto = await esegui(() =>
    api.scriviAnnoAMano(props.anno - 1, {
      righe,
      cassa: Number(aMano.cassa || 0).toFixed(2),
      depositi: Number(aMano.depositi || 0).toFixed(2),
    }),
  )
  if (!fatto) return
  dati.value = fatto
  aMano.aperto = false
}

watch(
  () => props.anno,
  async (anno) => {
    dati.value = (await esegui(() => api.modelloDCompleto(anno))) ?? null
  },
  { immediate: true },
)

const lati = computed(() =>
  dati.value
    ? (['E', 'U'] as const).map((lato) => ({
        lato,
        titolo: lato === 'E' ? 'Entrate' : 'Uscite',
        sezioni: dati.value!.sezioni.filter((s) => s.lato === lato && s.lettera),
        totale: lato === 'E' ? dati.value!.entrate_gestione : dati.value!.uscite_gestione,
      }))
    : [],
)
const investimenti = computed(() =>
  (['U', 'E'] as const).flatMap(
    (lato) => dati.value?.sezioni.filter((s) => s.lato === lato && !s.lettera) ?? [],
  ),
)
</script>

<template>
  <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
  <template v-if="dati">
    <div class="d-flex flex-wrap align-items-center gap-3 mb-3">
      <a :href="modelloDFile(anno, 'pdf')" class="btn btn-sm btn-solid theme-primary">
        Scarica il PDF per BuonaStrada
      </a>
      <a :href="modelloDFile(anno, 'xlsx')" class="btn btn-sm btn-outline theme-primary">
        Scarica in Excel
      </a>
    </div>
    <p class="form-text">
      Modello D dell'anno {{ dati.anno_etichetta }}, con le voci del vademecum
      {{ dati.anno_bilancio }} e l'anno {{ dati.precedente_etichetta }} accanto. Il PDF è in formato
      PDF/A, quello che chiede BuonaStrada. I giroconti non sono né entrate né uscite; le differenze
      di cassa sono tra le uscite A.5 e le entrate A.10.
    </p>
    <div
      v-if="dati.precedente_scrivibile && sessione.profilo?.gestisce_quote"
      class="alert theme-info small"
      role="status"
    >
      <div>
        L'anno {{ dati.precedente_etichetta }} non è in prima nota<template
          v-if="dati.precedente_a_mano"
          >: i suoi totali sono stati scritti a mano</template
        >. Ricopiali dal Modello D del tool bilancio AGESCI.
        <button type="button" class="btn btn-sm btn-link p-0" @click="apriAMano">
          {{ dati.precedente_a_mano ? 'Correggi' : 'Scrivi' }} l'anno
          {{ dati.precedente_etichetta }}
        </button>
      </div>
    </div>
    <form v-if="aMano.aperto" class="card card-body mb-5" @submit.prevent="salvaAMano">
      <h2 class="h6">Totali dell'anno {{ dati.precedente_etichetta }}</h2>
      <template v-for="s in dati.sezioni" :key="`${s.lato}${s.lettera}${s.titolo}`">
        <h3 class="small fw-bold mt-3 mb-1">
          {{ s.lato === 'E' ? 'Entrate' : 'Uscite' }} · {{ s.lettera ? `${s.lettera})` : '' }}
          {{ s.titolo }}
        </h3>
        <div v-for="r in s.righe" :key="r.riga" class="row g-3 align-items-center mb-1">
          <label class="col-8 md:col-9 small" :for="`mano-${s.lato}-${r.riga}`">
            {{ r.numero }}) {{ r.titolo }}
          </label>
          <div class="col-4 md:col-3">
            <CampoImporto
              :id="`mano-${s.lato}-${r.riga}`"
              v-model="aMano.righe[`${s.lato}:${r.riga}`]"
            />
          </div>
        </div>
      </template>
      <h3 class="small fw-bold mt-3 mb-1">Cassa e banca al 30/09/{{ anno - 1 }}</h3>
      <div class="row g-3 align-items-center mb-1">
        <label class="col-8 md:col-9 small" for="mano-cassa">Cassa</label>
        <div class="col-4 md:col-3">
          <CampoImporto id="mano-cassa" v-model="aMano.cassa" />
        </div>
      </div>
      <div class="row g-3 align-items-center mb-3">
        <label class="col-8 md:col-9 small" for="mano-depositi">Depositi bancari e postali</label>
        <div class="col-4 md:col-3">
          <CampoImporto id="mano-depositi" v-model="aMano.depositi" />
        </div>
      </div>
      <div class="d-flex gap-3">
        <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
          Salva
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="aMano.aperto = false">
          Lascia stare
        </button>
      </div>
    </form>
    <div v-if="!dati.quadra" class="alert theme-warning small" role="status">
      <div>
        Saldi di inizio anno più avanzo non danno i saldi di fine anno: c'è un movimento fuori dalla
        prima nota o un saldo iniziale da controllare.
      </div>
    </div>
    <div class="table-responsive">
      <table class="table table-sm small">
        <thead>
          <tr>
            <th></th>
            <th>Voce</th>
            <th class="text-end text-nowrap">{{ dati.anno_etichetta }}</th>
            <th class="text-end text-nowrap">{{ dati.precedente_etichetta }}</th>
          </tr>
        </thead>
        <tbody v-for="l in lati" :key="l.lato">
          <tr>
            <th colspan="4" class="h6">{{ l.titolo }}</th>
          </tr>
          <template v-for="s in l.sezioni" :key="s.lettera">
            <tr class="fw-bold">
              <td>{{ s.lettera }}</td>
              <td colspan="3">{{ s.titolo }}</td>
            </tr>
            <tr v-for="r in s.righe" :key="r.riga" :class="{ 'fg-2': !Number(r.corrente) }">
              <td>{{ r.numero }})</td>
              <td>{{ r.titolo }}</td>
              <td class="text-end text-nowrap">{{ euro(r.corrente) }}</td>
              <td class="text-end text-nowrap">{{ euro(r.precedente) }}</td>
            </tr>
            <tr class="fw-bold">
              <td></td>
              <td>Totale {{ s.lettera }}</td>
              <td class="text-end text-nowrap">{{ euro(s.corrente) }}</td>
              <td class="text-end text-nowrap">{{ euro(s.precedente) }}</td>
            </tr>
          </template>
          <tr class="fw-bold">
            <td></td>
            <td>Totale {{ l.titolo.toLowerCase() }} della gestione</td>
            <td class="text-end text-nowrap">{{ euro(l.totale.corrente) }}</td>
            <td class="text-end text-nowrap">{{ euro(l.totale.precedente) }}</td>
          </tr>
        </tbody>
        <tbody>
          <tr class="fw-bold">
            <td></td>
            <td>Avanzo/disavanzo d'esercizio</td>
            <td class="text-end text-nowrap">{{ euro(dati.avanzo_gestione.corrente) }}</td>
            <td class="text-end text-nowrap">{{ euro(dati.avanzo_gestione.precedente) }}</td>
          </tr>
          <template v-for="s in investimenti" :key="s.titolo">
            <tr class="fw-bold">
              <td></td>
              <td colspan="3">{{ s.titolo }}</td>
            </tr>
            <tr v-for="r in s.righe" :key="r.riga" :class="{ 'fg-2': !Number(r.corrente) }">
              <td>{{ r.numero }})</td>
              <td>{{ r.titolo }}</td>
              <td class="text-end text-nowrap">{{ euro(r.corrente) }}</td>
              <td class="text-end text-nowrap">{{ euro(r.precedente) }}</td>
            </tr>
          </template>
          <tr class="fw-bold">
            <td></td>
            <td>Avanzo/disavanzo da investimenti e disinvestimenti</td>
            <td class="text-end text-nowrap">{{ euro(dati.avanzo_investimenti.corrente) }}</td>
            <td class="text-end text-nowrap">{{ euro(dati.avanzo_investimenti.precedente) }}</td>
          </tr>
          <tr class="fw-bold">
            <td></td>
            <td>Avanzo/disavanzo complessivo</td>
            <td class="text-end text-nowrap">{{ euro(dati.avanzo_complessivo.corrente) }}</td>
            <td class="text-end text-nowrap">{{ euro(dati.avanzo_complessivo.precedente) }}</td>
          </tr>
          <template
            v-for="[quando, testo] in [
              ['inizio', 'Cassa e banca a inizio anno'],
              ['fine', 'Cassa e banca a fine anno'],
            ] as const"
            :key="quando"
          >
            <tr class="fw-bold">
              <td></td>
              <td colspan="3">{{ testo }}</td>
            </tr>
            <tr
              v-for="[chiave, nome] in [
                ['cassa', 'Cassa'],
                ['depositi', 'Depositi bancari e postali (banca e PayPal)'],
              ] as const"
              :key="chiave"
            >
              <td></td>
              <td>{{ nome }}</td>
              <td class="text-end text-nowrap">{{ euro(dati[quando].corrente[chiave]) }}</td>
              <td class="text-end text-nowrap">
                {{ dati[quando].precedente ? euro(dati[quando].precedente![chiave]) : '—' }}
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </template>
</template>
