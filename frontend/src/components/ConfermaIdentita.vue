<script setup lang="ts">
import { computed, ref } from 'vue'

import { passkey } from '@/api/allauth'
import { api, type FlussoConferma } from '@/api/qdc'
import CampoOtp from '@/components/CampoOtp.vue'
import { useErrore } from '@/composables/useErrore'

// «Conferma che sei tu»: with a way of the account (allauth's reauthentication) or, without the
// authenticator app, with a code by email: no need to log out, which would wipe the device.
// For the technical administrator: updating the server (DEC-446) and the administration panel.
const props = defineProps<{ flussi: FlussoConferma[]; id: string }>()
const emit = defineEmits<{ confermata: [] }>()
const { errore, inCorso, esegui } = useErrore()
const password = ref('')
const codice = ref('')
const codiceEmail = ref('')
const codiceInviato = ref(false)

const con = (tipo: string) =>
  props.flussi.some((f) => f.id === 'mfa_reauthenticate' && f.types?.includes(tipo))
const conPassword = computed(() => props.flussi.some((f) => f.id === 'reauthenticate'))
const conPasskey = computed(() => con('webauthn'))
const conCodice = computed(() => con('totp'))

async function confermaCon(modo: () => Promise<unknown>) {
  const fatto = await esegui(async () => {
    await modo()
    return true
  })
  codice.value = ''
  codiceEmail.value = ''
  if (!fatto) return
  password.value = ''
  emit('confermata')
}
const conLaPassword = () => confermaCon(() => passkey.riautenticaConPassword(password.value))
const conIlCodice = () => confermaCon(() => passkey.riautenticaConCodice(codice.value.trim()))
const conLaPasskey = () => confermaCon(() => passkey.riautenticaConPasskey())
const conLEmail = () => confermaCon(() => api.confermaConCodice(codiceEmail.value.trim()))

async function mandaCodice() {
  const fatto = await esegui(async () => {
    await api.mandaCodiceConferma()
    return true
  })
  if (fatto) codiceInviato.value = true
}
</script>

<template>
  <div>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <form
      v-if="conPassword"
      class="d-flex flex-wrap gap-3 align-items-end mb-3"
      @submit.prevent="conLaPassword"
    >
      <div>
        <label class="form-label small" :for="`${id}-password`">Password</label>
        <input
          :id="`${id}-password`"
          v-model="password"
          type="password"
          autocomplete="current-password"
          class="form-control form-control-sm"
          required
        />
      </div>
      <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
        Conferma
      </button>
    </form>
    <form
      v-if="conCodice"
      class="d-flex flex-wrap gap-3 align-items-end mb-3"
      @submit.prevent="conIlCodice"
    >
      <div>
        <label class="form-label small" :for="`${id}-codice`"
          >Codice dell'app di autenticazione</label
        >
        <input
          :id="`${id}-codice`"
          v-model="codice"
          autocomplete="one-time-code"
          class="form-control form-control-sm"
          required
        />
        <div class="small fg-2">Oppure un codice di recupero.</div>
      </div>
      <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
        Conferma
      </button>
    </form>
    <button
      v-if="conPasskey"
      type="button"
      class="btn btn-sm btn-outline theme-primary mb-3 me-3"
      :disabled="inCorso"
      @click="conLaPasskey"
    >
      Conferma con la passkey
    </button>
    <template v-if="!conCodice">
      <form
        v-if="codiceInviato"
        class="vstack gap-3 mb-3"
        style="max-width: 24rem"
        @submit.prevent="conLEmail"
      >
        <label class="form-label small mb-0" :for="`${id}-email`"
          >Ti abbiamo mandato un codice via email: scrivilo qui. Vale 3 minuti.</label
        >
        <CampoOtp
          :id="`${id}-email`"
          v-model="codiceEmail"
          :lunghezza="8"
          tipo="alphanumeric"
          :gruppi="[4, 4]"
          autocomplete="one-time-code"
          autocapitalize="characters"
          :disabled="inCorso"
          @completo="conLEmail"
        />
      </form>
      <button
        type="button"
        class="btn btn-sm btn-outline theme-primary mb-3"
        :disabled="inCorso"
        @click="mandaCodice"
      >
        {{ codiceInviato ? 'Mandami un altro codice' : 'Mandami un codice via email' }}
      </button>
    </template>
  </div>
</template>
