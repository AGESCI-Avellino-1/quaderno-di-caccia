<script setup lang="ts">
import { ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { api, testoDataParziale, type SentieroUnita } from '@/api/qdc'
import CopiaLocale from '@/components/CopiaLocale.vue'
import ImmagineDistintivo from '@/components/ImmagineDistintivo.vue'
import SimboliSocio from '@/components/SimboliSocio.vue'
import StagioniLC from '@/components/StagioniLC.vue'
import { useErrore } from '@/composables/useErrore'
import { leggiConCache } from '@/offline/cache'

// The unit at a glance (DEC-72), with the specialità and brevetti to confirm (DEC-524); for a branco or cerchio also its stagioni (DEC-183): who has impegni to verify or drafts to agree, in
// alphabetical order, never ranked by "level" (DEC-71, spec §12.2). Cached for meetings
// without network (DEC-95).
const props = defineProps<{ id: number }>()
const { errore, esegui } = useErrore()
const dati = ref<SentieroUnita | null>(null)
const copiaDel = ref<string | null>(null)

watch(
  () => props.id,
  async (id) => {
    const letto = await esegui(() =>
      leggiConCache(`sentiero-unita:${id}`, () => api.sentieroUnita(id)),
    )
    dati.value = letto?.dati ?? null
    copiaDel.value = letto?.copiaDel ?? null
  },
  { immediate: true },
)
</script>

<template>
  <section>
    <div class="d-flex flex-wrap align-items-baseline gap-3">
      <h1 class="h4 mb-1">
        {{
          dati?.branca === 'LC'
            ? 'Pista e sentiero'
            : dati?.branca === 'RS'
              ? 'Strada'
              : 'Sentiero del reparto'
        }}
      </h1>
      <CopiaLocale :del="copiaDel" />
    </div>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <template v-if="dati">
      <p class="small fg-2">
        {{ dati.unita }}. <RouterLink :to="`/unita/${props.id}`">Pagina dell'unità</RouterLink>
        <template v-if="dati.branca === 'EG'">
          ·
          <RouterLink :to="`/unita/${props.id}/imprese`"
            >Imprese e specialità di squadriglia</RouterLink
          >
        </template>
        ·
        <RouterLink :to="`/unita/${props.id}/distintivi`">Distintivi da consegnare</RouterLink>
      </p>
      <StagioniLC v-if="dati.branca === 'LC'" :unita="props.id" />
      <p v-if="!dati.ragazzi.length" class="small">Nessun ragazzo nell'unità.</p>
      <ul v-else class="list-group">
        <li v-for="r in dati.ragazzi" :key="r.persona_id" class="list-group-item">
          <RouterLink
            :to="`/persone/${r.persona_id}/sentiero`"
            class="d-block text-decoration-none"
          >
            <div class="d-flex flex-wrap justify-content-between gap-3">
              <span class="d-flex align-items-center gap-3">
                <ImmagineDistintivo v-if="r.immagine" :immagine="r.immagine" misura="piccola" />
                <strong>{{ r.persona }}</strong>
                <SimboliSocio :simboli="dati.simboli?.[r.persona_id]" />
              </span>
              <span v-if="r.sentiero_aperto" class="small">
                {{ r.tappa }} dal {{ testoDataParziale(r.tappa_dal) }}
              </span>
              <span v-else class="small fg-2">percorso da aprire</span>
            </div>
            <div v-if="r.sentiero_aperto" class="small d-flex flex-wrap gap-3">
              <span v-if="!r.promessa">Promessa da registrare</span>
              <!-- DEC-556 -->
              <span v-if="r.distintivi">
                {{
                  r.distintivi === 1
                    ? '1 distintivo da consegnare'
                    : `${r.distintivi} distintivi da consegnare`
                }}
              </span>
              <span v-if="r.impegni_da_verificare" class="badge theme-warning">
                {{ r.impegni_da_verificare }} da verificare
              </span>
              <span v-if="r.bozze" class="badge theme-secondary">{{ r.bozze }} da concordare</span>
              <!-- Inserted by the E/G or their CSQ (DEC-524). -->
              <span v-if="r.da_confermare" class="badge theme-warning">
                {{
                  r.da_confermare === 1
                    ? '1 specialità o brevetto da confermare'
                    : `${r.da_confermare} specialità o brevetti da confermare`
                }}
              </span>
              <span v-if="dati.branca === 'EG'">
                {{ r.impegni_in_corso }} impegni in corso · {{ r.mete_aperte }} mete ·
                {{ r.specialita }} specialità ·
                {{ r.brevetto ? `brevetto ${r.brevetto}` : 'nessun brevetto' }}
              </span>
              <span v-else-if="dati.branca === 'LC'">
                {{ r.impegni_in_corso }} prede o voli in corso · {{ r.specialita }} specialità
              </span>
              <span v-else>
                {{ r.impegni_in_corso }} impegni in corso · {{ r.mete_aperte }} obiettivi
              </span>
            </div>
          </RouterLink>
        </li>
      </ul>
    </template>
  </section>
</template>
