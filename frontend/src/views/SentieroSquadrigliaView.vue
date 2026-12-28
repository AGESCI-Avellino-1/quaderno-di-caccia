<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api, type SentieroSquadriglia } from '@/api/qdc'
import CopiaLocale from '@/components/CopiaLocale.vue'
import ImmagineDistintivo from '@/components/ImmagineDistintivo.vue'
import SimboliSocio from '@/components/SimboliSocio.vue'
import { useErrore } from '@/composables/useErrore'
import { leggiConCache } from '@/offline/cache'

// The CSQ's patrol at a glance (DEC-564): each member leads straight to their Sentiero. Kept on
// the device for the meetings without network.
const { errore, esegui } = useErrore()
const squadriglie = ref<SentieroSquadriglia[] | null>(null)
const copiaDel = ref<string | null>(null)

onMounted(async () => {
  const letto = await esegui(() =>
    leggiConCache('sentiero-squadriglia', () => api.sentieroSquadriglia()),
  )
  squadriglie.value = letto?.dati ?? null
  copiaDel.value = letto?.copiaDel ?? null
})
</script>

<template>
  <section>
    <div class="d-flex flex-wrap align-items-baseline gap-3 mb-3">
      <h1 class="h4 mb-0">Il Sentiero della mia squadriglia</h1>
      <CopiaLocale :del="copiaDel" />
    </div>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <p v-if="squadriglie && !squadriglie.length" class="fg-2">
      Questa pagina è del capo squadriglia.
    </p>
    <section v-for="s in squadriglie ?? []" :key="s.squadriglia_id" class="mb-5">
      <h2 class="h5">{{ s.squadriglia }}</h2>
      <p class="small fg-2">Tocca un nome per aprire il suo Sentiero.</p>
      <ul class="list-group">
        <li v-for="r in s.ragazzi" :key="r.persona_id" class="list-group-item">
          <RouterLink
            :to="`/persone/${r.persona_id}/sentiero`"
            class="d-block text-decoration-none"
          >
            <div class="d-flex flex-wrap align-items-center justify-content-between gap-3">
              <span class="d-flex align-items-center gap-3">
                <ImmagineDistintivo v-if="r.immagine" :immagine="r.immagine" misura="piccola" />
                <strong>{{ r.persona }}</strong>
                <SimboliSocio :simboli="s.simboli?.[r.persona_id]" />
              </span>
              <span v-if="r.sentiero_aperto" class="small">{{ r.tappa }}</span>
              <span v-else class="small fg-2">percorso da aprire</span>
            </div>
            <div v-if="r.sentiero_aperto" class="small">
              {{
                r.impegni_in_corso === 1
                  ? '1 impegno in corso'
                  : `${r.impegni_in_corso} impegni in corso`
              }}
              · {{ r.specialita }} specialità
            </div>
          </RouterLink>
        </li>
      </ul>
    </section>
  </section>
</template>
