<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { api, type Dispositivo } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { biometriaForseDisponibile } from '@/sicurezza/biometria'
import {
  biometriaAttiva,
  cancella,
  conVecchiaPasskey,
  disattivaBiometria,
  stato,
} from '@/sicurezza/cassaforte'
import ImpersonazioniMie from '@/components/ImpersonazioniMie.vue'
import PasskeyAccesso from '@/components/PasskeyAccesso.vue'
import { inImpersonazione } from '@/sicurezza/impersonazione'
import { useSessioneStore } from '@/stores/sessione'

// Own devices; a capogruppo or the technical administrator can see and disconnect anyone's
// lost phone (DEC-23, DEC-97; policy.puo_revocare_dispositivi_altrui).
const sessione = useSessioneStore()
const router = useRouter()
const { errore, inCorso, esegui } = useErrore()
const dispositivi = ref<Dispositivo[]>([])
const tutti = ref(false)
const daConfermare = ref<string | null>(null)
const biometriaPossibile = ref(false)
// Read again after every change of the fingerprint unlock (biometriaAttiva).
const vecchiaPasskey = computed(() => biometriaAttiva.value && conVecchiaPasskey())
const nomeQuesto = computed(
  () => dispositivi.value.find((d) => d.corrente)?.nome ?? 'Questo dispositivo',
)

async function carica() {
  dispositivi.value = (await esegui(() => api.dispositivi(tutti.value))) ?? []
}

onMounted(async () => {
  biometriaPossibile.value = await biometriaForseDisponibile()
  await carica()
})
watch(tutti, carica)

async function scollega(d: Dispositivo) {
  const fatto = await esegui(() => api.revocaDispositivo(d.id))
  daConfermare.value = null
  if (!fatto) return
  if (d.corrente) {
    await cancella('revocato')
    return
  }
  await carica()
}

const confermaAltri = ref(false)
const usciti = ref(false)
async function esciDagliAltri() {
  usciti.value = false
  const fatto = await esegui(() => api.esciDagliAltriDispositivi())
  confermaAltri.value = false
  if (!fatto) return
  usciti.value = true
  await carica()
}

const data = (iso: string) => new Date(iso).toLocaleString('it-IT')
</script>

<template>
  <section>
    <h1 class="h4 mb-5">Password e sicurezza</h1>

    <div class="card card-body mb-5">
      <h2 class="h6">Questo dispositivo</h2>
      <p v-if="stato === 'solo_online'" class="small mb-3">
        Nessun dato salvato qui: l'app funziona solo con la rete.
      </p>
      <template v-else>
        <p class="small mb-3">
          Dati salvati qui cifrati, sbloccabili con il PIN{{
            biometriaAttiva ? ' o con impronta o volto' : ''
          }}.
        </p>
        <p
          v-if="stato === 'sbloccata' && biometriaPossibile && !biometriaAttiva"
          class="small fg-2 mb-3"
        >
          Per sbloccare con impronta o volto crea una passkey su questo dispositivo, qui sotto.
        </p>
        <p v-if="vecchiaPasskey" class="small fg-2 mb-3">
          L'impronta usa ancora la vecchia passkey di sblocco: crea una passkey su questo
          dispositivo, qui sotto, e ne avrai una sola, per entrare e per sbloccare.
        </p>
      </template>
      <div class="d-flex flex-wrap gap-3">
        <button
          v-if="biometriaAttiva"
          type="button"
          class="btn btn-sm btn-outline theme-secondary"
          @click="disattivaBiometria()"
        >
          Disattiva impronta o volto
        </button>
        <button
          type="button"
          class="btn btn-sm btn-outline theme-secondary"
          @click="router.push({ name: 'protezione', query: { prossima: '/dispositivi' } })"
        >
          {{ stato === 'solo_online' ? 'Attiva la protezione con PIN' : 'Cambia PIN' }}
        </button>
      </div>
    </div>

    <PasskeyAccesso v-if="!inImpersonazione()" :nome-predefinito="nomeQuesto" />
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <div
      v-if="sessione.capogruppo || sessione.profilo?.amministratore_tecnico"
      class="form-field mb-3"
    >
      <div class="switch"><input id="tutti" v-model="tutti" type="checkbox" role="switch" /></div>
      <label for="tutti">Tutti i dispositivi del gruppo</label>
    </div>
    <p v-if="inCorso" class="fg-2">Caricamento…</p>
    <ul class="list-group">
      <li v-for="d in dispositivi" :key="d.id" class="list-group-item">
        <div class="d-flex flex-wrap align-items-center gap-3">
          <strong>{{ d.nome }}</strong>
          <span v-if="d.corrente" class="badge theme-primary">questo</span>
          <span v-if="d.solo_online" class="badge theme-secondary">solo online</span>
          <span v-if="d.revocato_il" class="badge theme-secondary">scollegato</span>
          <span v-if="tutti" class="small fg-2">{{ d.utente }}</span>
          <span class="small fg-2 ms-auto">ultimo collegamento {{ data(d.ultimo_contatto) }}</span>
        </div>
        <div v-if="!d.revocato_il" class="mt-3">
          <template v-if="daConfermare === d.id">
            <span class="small me-3">
              {{
                d.solo_online
                  ? 'Lì l’app esce subito e per rientrare serve un nuovo accesso.'
                  : 'I dati su quel dispositivo verranno cancellati al prossimo collegamento.'
              }}
              Cambia anche il link del calendario.
            </span>
            <button
              type="button"
              class="btn btn-sm btn-solid theme-danger me-1"
              @click="scollega(d)"
            >
              Scollega
            </button>
            <button type="button" class="btn btn-sm btn-link" @click="daConfermare = null">
              Annulla
            </button>
          </template>
          <button
            v-else
            type="button"
            class="btn btn-sm btn-outline theme-danger"
            @click="daConfermare = d.id"
          >
            Scollega…
          </button>
        </div>
      </li>
      <li v-if="!dispositivi.length && !inCorso" class="list-group-item fg-2">
        Nessun dispositivo registrato.
      </li>
    </ul>

    <div v-if="!inImpersonazione()" class="mt-3">
      <div v-if="usciti" class="alert theme-success small" role="status">
        <div>Sei uscito da tutti gli altri dispositivi e browser.</div>
      </div>
      <template v-if="confermaAltri">
        <span class="small me-3">
          Resti dentro solo qui. Gli altri telefoni, computer e browser dovranno rientrare e i dati
          salvati lì si cancellano.
        </span>
        <button
          type="button"
          class="btn btn-sm btn-solid theme-danger me-1"
          :disabled="inCorso"
          @click="esciDagliAltri"
        >
          Esci dagli altri
        </button>
        <button type="button" class="btn btn-sm btn-link" @click="confermaAltri = false">
          Annulla
        </button>
      </template>
      <button
        v-else
        type="button"
        class="btn btn-sm btn-outline theme-danger"
        @click="confermaAltri = true"
      >
        Esci da tutti gli altri dispositivi…
      </button>
    </div>

    <ImpersonazioniMie class="mt-5" />
  </section>
</template>
