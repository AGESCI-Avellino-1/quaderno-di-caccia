<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api, type AnimaleSquadriglia, type MiaSquadriglia } from '@/api/qdc'
import Avatar from '@/components/Avatar.vue'
import BarraRubrica from '@/components/BarraRubrica.vue'
import ColoriAnimale from '@/components/ColoriAnimale.vue'
import CopiaLocale from '@/components/CopiaLocale.vue'
import DelegaSquadriglia from '@/components/DelegaSquadriglia.vue'
import DistintiviSquadriglia from '@/components/DistintiviSquadriglia.vue'
import ImmagineAnimale from '@/components/ImmagineAnimale.vue'
import IncarichiSquadriglia from '@/components/IncarichiSquadriglia.vue'
import LinkPersonale from '@/components/LinkPersonale.vue'
import SimboliSocio from '@/components/SimboliSocio.vue'
import Telefono from '@/components/Telefono.vue'
import { useErrore } from '@/composables/useErrore'
import { useRubrica } from '@/composables/useRubrica'
import { leggiConCache } from '@/offline/cache'
import { useSessioneStore } from '@/stores/sessione'

// Phones of the patrol (DEC-13): the members see each other's phone, the capo
// squadriglia also the parents'. Kept as an encrypted copy for outings without network.
const { errore, inCorso, esegui } = useErrore()
const squadriglie = ref<MiaSquadriglia[]>([])
const copiaDel = ref<string | null>(null)
const rubrica = useRubrica()
const sessione = useSessioneStore()
// The member whose personal link the CSQ is generating (DEC-309).
const linkPer = ref<number | null>(null)

async function carica() {
  const letto = await esegui(() => leggiConCache('mia-squadriglia', () => api.miaSquadriglia()))
  squadriglie.value = letto?.dati ?? []
  copiaDel.value = letto?.copiaDel ?? null
}
onMounted(carica)

// A new patrol without an animal: its capo squadriglia chooses it, once; the staff is told
// and may correct it for a month (DEC-409). Online only.
const animali = ref<AnimaleSquadriglia[]>([])
const scelto = ref<number | null>(null)
async function caricaAnimali() {
  if (animali.value.length) return
  animali.value = ((await esegui(() => api.animali()))?.animali ?? []).filter((a) => a.attivo)
}
async function scegli(s: MiaSquadriglia) {
  const animale = scelto.value
  if (animale === null) return
  if (await esegui(() => api.scegliAnimaleSquadriglia(s.id, animale))) {
    scelto.value = null
    await carica()
  }
}

const genitoriDi = (s: MiaSquadriglia, id: number) => s.genitori.filter((g) => g.figlio_id === id)
</script>

<template>
  <section>
    <h1 class="h4 mb-5">La mia squadriglia</h1>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <CopiaLocale :del="copiaDel" />
    <p v-if="inCorso && !squadriglie.length" class="fg-2">Caricamento…</p>
    <p v-else-if="!squadriglie.length && !errore" class="fg-2">Non sei in una squadriglia.</p>

    <section v-for="s in squadriglie" :key="s.id" class="card card-body mb-5">
      <div class="d-flex align-items-center gap-3 mb-3">
        <ImmagineAnimale :animale="s.animale" grande />
        <div>
          <h2 class="h5 mb-0">{{ s.nome }}</h2>
          <p class="fg-2 small mb-1">{{ s.reparto }}</p>
          <ColoriAnimale v-if="s.animale" :colori="s.animale.colori" />
        </div>
      </div>
      <!-- Only the person learns it here (DEC-419): the others see the role assigned. -->
      <div v-if="s.equiparato_fino_al" class="alert theme-info small" role="status" data-equiparato>
        <div>
          Fai parte del Consiglio capi: fino al 30 settembre lo staff ti ha dato nell'app gli stessi
          compiti del capo squadriglia. Il tuo incarico non cambia.
        </div>
      </div>
      <form
        v-if="s.sono_capo && s.provvisoria"
        class="card card-body mb-5"
        @submit.prevent="scegli(s)"
      >
        <h3 class="h6">Scegli l'animale della squadriglia</h3>
        <p class="small fg-2">
          Il nome della squadriglia sarà il plurale dell'animale. Puoi sceglierlo una volta sola: lo
          staff riceve un avviso e, se c'è un errore, lo corregge.
        </p>
        <div class="d-flex flex-wrap gap-3">
          <select
            v-model="scelto"
            class="form-control form-control-sm w-auto"
            aria-label="Animale della squadriglia"
            @focus="caricaAnimali"
          >
            <option :value="null" disabled>Scegli l'animale…</option>
            <option v-for="a in animali" :key="a.id" :value="a.id">{{ a.plurale }}</option>
          </select>
          <button
            type="submit"
            class="btn btn-sm btn-solid theme-primary"
            :disabled="inCorso || scelto === null"
          >
            Scegli
          </button>
        </div>
      </form>
      <BarraRubrica
        v-if="s.sono_capo"
        :rubrica="rubrica"
        :tutti="[...s.membri.map((m) => m.id), ...s.genitori.map((g) => g.id)]"
      />
      <ul class="list-group">
        <li v-for="m in s.membri" :key="m.id" class="list-group-item">
          <div class="d-flex flex-wrap align-items-center gap-3">
            <!-- Choosing whom to put in the phone's contacts (DEC-302). -->
            <input
              v-if="s.sono_capo && rubrica.attiva.value"
              type="checkbox"
              class="check"
              :aria-label="`${m.nome} ${m.cognome} in rubrica`"
              :checked="rubrica.scelti.value.has(m.id)"
              @change="rubrica.alterna(m.id)"
            />
            <Avatar
              :nome="`${m.nome} ${m.cognome}`"
              :scheda="m.scheda ? m.id : null"
              dimensione="sm"
              tenue
              aria-hidden="true"
            />
            <RouterLink
              v-if="s.sono_capo"
              :to="{ name: 'persona', params: { id: m.id } }"
              title="Scheda e note"
              ><strong>{{ m.nome }} {{ m.cognome }}</strong></RouterLink
            >
            <strong v-else>{{ m.nome }} {{ m.cognome }}</strong>
            <SimboliSocio :simboli="s.simboli?.[m.id]" />
            <span v-if="m.incarico" class="badge theme-primary">{{ m.incarico }}</span>
            <Telefono
              v-if="m.telefono"
              :numero="m.telefono"
              :di="`${m.nome} ${m.cognome}`"
              class="ms-auto"
            />
            <span v-else class="fg-2 small ms-auto">nessun numero</span>
          </div>
          <div v-if="m.del_genitore && m.telefono" class="fg-2 small">
            numero di {{ m.del_genitore }} (genitore)
          </div>
          <button
            v-if="m.link_attivazione && linkPer !== m.id"
            type="button"
            class="btn btn-link btn-sm p-0"
            @click="linkPer = m.id"
          >
            Link per creare il suo account
          </button>
          <LinkPersonale
            v-if="m.link_attivazione && linkPer === m.id"
            :persona="m.id"
            :nome="m.nome"
            sempre
            class="mt-3"
          />
          <ul v-if="s.sono_capo && genitoriDi(s, m.id).length" class="list-unstyled small mb-0">
            <li v-for="g in genitoriDi(s, m.id)" :key="g.telefono + g.nome">
              <input
                v-if="rubrica.attiva.value"
                type="checkbox"
                class="check me-1"
                :aria-label="`${g.nome} ${g.cognome} in rubrica`"
                :checked="rubrica.scelti.value.has(g.id)"
                @change="rubrica.alterna(g.id)"
              />
              Genitore: {{ g.nome }} {{ g.cognome }} ·
              <Telefono :numero="g.telefono" :di="`${g.nome} ${g.cognome}`" />
            </li>
          </ul>
        </li>
      </ul>
      <p v-if="s.sono_capo" class="form-text mb-0 mt-3">
        Come capo squadriglia vedi anche i numeri dei genitori e quelli che gli altri non vedono.
        Usali solo per la squadriglia.
      </p>
      <DistintiviSquadriglia v-if="s.sono_capo" :squadriglia="s.id" class="mt-5" />
      <IncarichiSquadriglia :squadriglia="s.id" :membri="s.membri" class="mt-5" />
      <DelegaSquadriglia :squadriglia="s.id" :membri="s.membri" />
    </section>
    <p v-if="sessione.profilo?.bozza_squadriglie" class="small">
      <!-- DEC-410 -->
      <RouterLink :to="`/bozze-squadriglie/${sessione.profilo.bozza_squadriglie}`">
        Le squadriglie future
      </RouterLink>
    </p>
    <p v-if="sessione.profilo?.storia_squadriglie" class="small">
      <RouterLink :to="{ name: 'storia-squadriglie' }">Storia delle squadriglie</RouterLink>
    </p>
  </section>
</template>
