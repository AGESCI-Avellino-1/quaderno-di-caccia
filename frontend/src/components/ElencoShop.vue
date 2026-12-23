<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import { api, euro, type ElencoShop } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// The list for the order (DEC-500): the confirmed requests still to order, by item and size,
// with whom each is for; what is no longer on the ScoutShop at the end. Printed from the page.
const { errore, inCorso, esegui } = useErrore()
const unita = ref<{ id: number; nome: string }[]>([])
const tuttoIlGruppo = ref(false)
const scelta = ref<number | null>(null)
const elenco = ref<ElencoShop | null>(null)

onMounted(async () => {
  const gestione = await esegui(() => api.gestioneShop())
  unita.value = gestione?.unita ?? []
  tuttoIlGruppo.value = !!gestione?.puo_ordinare_per_il_gruppo
  await carica()
})
async function carica() {
  elenco.value = (await esegui(() => api.elencoShop(scelta.value))) ?? null
}
watch(scelta, carica)

const disponibili = computed(() => (elenco.value?.righe ?? []).filter((r) => r.disponibile))
const mancanti = computed(() => (elenco.value?.righe ?? []).filter((r) => !r.disponibile))
const prezzi = (p: string[]) => p.map((x) => euro(x)).join(' / ')
const oggi = new Date().toLocaleDateString('it-IT')
const stampa = () => window.print()
</script>

<template>
  <section>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div class="qdc-non-stampare row g-3 align-items-end mb-5">
      <div v-if="unita.length > 1 || tuttoIlGruppo" class="col-12 md:col-6">
        <label class="form-label small" for="elenco-unita">Di quale unità</label>
        <select id="elenco-unita" v-model="scelta" class="form-control form-control-sm">
          <option :value="null">
            {{ tuttoIlGruppo ? 'Tutto il gruppo' : 'Tutte le tue unità' }}
          </option>
          <option v-for="u in unita" :key="u.id" :value="u.id">{{ u.nome }}</option>
        </select>
      </div>
      <div class="col-12 md:col-6">
        <button
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          :disabled="inCorso || !elenco?.righe.length"
          @click="stampa"
        >
          Stampa
        </button>
      </div>
    </div>

    <template v-if="elenco">
      <p class="small">
        <strong>{{ elenco.titolo }}</strong> · richieste confermate da ordinare al {{ oggi }} ·
        totale {{ euro(elenco.totale) }}
      </p>
      <p v-if="!elenco.righe.length && !elenco.da_ricomprare.length" class="small fg-2">
        Niente da ordinare.
      </p>
      <section v-if="elenco.da_ricomprare.length" class="mb-5">
        <h2 class="h6">Da ricomprare per il deposito</h2>
        <ul class="small">
          <li
            v-for="d in elenco.da_ricomprare"
            :key="`${d.deposito}|${d.nome_articolo}|${d.taglia}`"
          >
            {{ d.nome_articolo }} {{ d.taglia }} · {{ d.deposito }}: {{ d.scorta }} pezzi
            liberi<template v-if="d.in_arrivo">, {{ d.in_arrivo }} in arrivo</template> (si ricompra
            sotto {{ d.soglia }})
          </li>
        </ul>
      </section>

      <template
        v-for="[titolo, righe] in [
          ['Da ordinare', disponibili],
          ['Non più disponibili sullo ScoutShop', mancanti],
        ] as const"
        :key="titolo"
      >
        <section v-if="righe.length" class="mb-5">
          <h2 class="h6">{{ titolo }}</h2>
          <table class="table table-sm small">
            <thead>
              <tr>
                <th scope="col">Articolo</th>
                <th scope="col">Taglia</th>
                <th scope="col" class="text-end">Quantità</th>
                <th scope="col" class="text-end">Prezzo</th>
                <th scope="col" class="text-end">Totale</th>
              </tr>
            </thead>
            <tbody>
              <template v-for="r in righe" :key="`${r.nome_articolo}|${r.taglia}`">
                <tr>
                  <td>
                    <strong>{{ r.nome_articolo }}</strong>
                    <span v-if="!r.disponibile" class="badge theme-warning ms-1"
                      >non disponibile</span
                    >
                  </td>
                  <td>{{ r.taglia || '—' }}</td>
                  <td class="text-end">{{ r.quantita }}</td>
                  <td class="text-end">{{ prezzi(r.prezzi) }}</td>
                  <td class="text-end">{{ euro(r.totale) }}</td>
                </tr>
                <tr>
                  <td colspan="5" class="fg-2 border-top-0 pt-0">
                    <span v-for="(p, n) in r.per_chi" :key="n"
                      >{{ n ? ' · ' : '' }}{{ p.nome
                      }}<template v-if="p.unita"> ({{ p.unita }})</template
                      ><template v-if="p.quantita > 1"> ×{{ p.quantita }}</template
                      ><template v-if="p.mancante_il">
                        (mancava dal
                        {{ new Date(p.mancante_il).toLocaleDateString('it-IT') }})</template
                      ></span
                    >
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </section>
      </template>
    </template>
  </section>
</template>
