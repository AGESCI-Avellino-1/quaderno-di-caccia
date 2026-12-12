<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { api } from '@/api/qdc'
import CampoPassword from '@/components/CampoPassword.vue'
import { useErrore } from '@/composables/useErrore'

// The ragazzo opens their personal link (DEC-309): birth date, their own email, then the
// app sends there the invitation to create the account. A lupetto/coccinella or an
// esploratore/guida may choose «Non ho un'email» and goes on at once; who already has an
// account without an email gets a new password from a new link (DEC-530).
const props = defineProps<{ codice: string; segreto: string }>()
const router = useRouter()
const { errore, inCorso, esegui } = useErrore()
const nome = ref<string | null>(null)
const senzaEmailPossibile = ref(false)
const nuovaPassword = ref(false)
const dataNascita = ref('')
const email = ref('')
const senzaEmail = ref(false)
const password = ref('')
const inviataA = ref<string | null>(null)
const passwordCambiata = ref(false)

onMounted(async () => {
  const aperto = await esegui(() => api.apriLinkAttivazione(props.codice, props.segreto))
  nome.value = aperto?.nome ?? null
  senzaEmailPossibile.value = !!aperto?.senza_email
  nuovaPassword.value = !!aperto?.nuova_password
})

async function conferma() {
  const fatto = await esegui(() =>
    api.usaLinkAttivazione({
      codice_socio: props.codice,
      segreto: props.segreto,
      data_nascita: dataNascita.value,
      email: senzaEmail.value ? '' : email.value.trim(),
      senza_email: senzaEmail.value,
    }),
  )
  if (!fatto) return
  if (fatto.link) {
    // No email: on to the invitation at once, nothing is sent anywhere.
    await router.push(new URL(fatto.link).pathname)
  } else {
    inviataA.value = fatto.email
  }
}

async function cambiaPassword() {
  const fatto = await esegui(() =>
    api.passwordDaLink({
      codice_socio: props.codice,
      segreto: props.segreto,
      data_nascita: dataNascita.value,
      password: password.value,
    }),
  )
  if (fatto) passwordCambiata.value = true
}
</script>

<template>
  <section class="mx-auto" style="max-width: 26rem">
    <h1 class="h4 mb-5">{{ nuovaPassword ? 'Una nuova password' : 'Crea il tuo account' }}</h1>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <div v-if="inviataA" class="alert theme-success" role="status">
      <div>
        Ti abbiamo mandato un'email a <strong>{{ inviataA }}</strong>: aprila e tocca il link per
        creare l'account. Non la trovi? Guarda nella posta indesiderata, oppure riapri questo link e
        scrivi l'indirizzo giusto.
      </div>
    </div>
    <div v-else-if="passwordCambiata" class="alert theme-success" role="status">
      <div>
        Fatto. Ora entra con il tuo codice socio <strong>{{ codice }}</strong> e la nuova password.
        <RouterLink to="/accesso">Vai all'accesso</RouterLink>
      </div>
    </div>
    <form
      v-else-if="nome"
      class="vstack gap-3"
      @submit.prevent="nuovaPassword ? cambiaPassword() : conferma()"
    >
      <p v-if="nuovaPassword">
        Ciao <strong>{{ nome }}</strong>, con questo link scegli una nuova password per entrare
        nell'app. Prima conferma che sei tu.
      </p>
      <p v-else>
        Ciao <strong>{{ nome }}</strong>, questo è il tuo link per entrare nell'app del gruppo.
        Prima conferma che sei tu.
      </p>
      <div>
        <label class="form-label" for="attiva-nascita">La tua data di nascita</label>
        <input
          id="attiva-nascita"
          v-model="dataNascita"
          type="date"
          class="form-control"
          required
        />
      </div>
      <template v-if="nuovaPassword">
        <div>
          <label class="form-label" for="attiva-password">Nuova password</label>
          <CampoPassword
            id="attiva-password"
            v-model="password"
            robustezza
            autocomplete="new-password"
            minlength="8"
            required
          />
        </div>
      </template>
      <template v-else>
        <div v-if="!senzaEmail">
          <label class="form-label" for="attiva-email">La tua email</label>
          <input
            id="attiva-email"
            v-model="email"
            type="email"
            class="form-control"
            autocomplete="email"
            required
          />
          <div class="form-text small">
            Deve essere tua, non di un genitore: ti arriva lì il link per creare l'account.
          </div>
        </div>
        <div v-if="senzaEmailPossibile" class="form-field">
          <input id="attiva-senza-email" v-model="senzaEmail" type="checkbox" class="check" />
          <label for="attiva-senza-email">Non ho un'email</label>
        </div>
        <p v-if="senzaEmail" class="small fg-2 mb-0">
          Entrerai con il tuo codice socio <strong>{{ codice }}</strong> e una password che scegli
          tra poco, oppure con l'impronta o il volto del telefono. Se la dimentichi, chiedi ai capi
          un nuovo link.
        </p>
      </template>
      <button type="submit" class="btn btn-solid theme-primary" :disabled="inCorso">
        {{ nuovaPassword ? 'Salva la password' : 'Continua' }}
      </button>
    </form>
  </section>
</template>
