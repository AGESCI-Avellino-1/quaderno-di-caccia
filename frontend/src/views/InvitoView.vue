<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { allauth, flussoInSospeso } from '@/api/allauth'
import { api } from '@/api/qdc'
import CampoPassword from '@/components/CampoPassword.vue'
import { useErrore } from '@/composables/useErrore'
import { useSessioneStore } from '@/stores/sessione'

const props = defineProps<{ token: string }>()
const router = useRouter()
const sessione = useSessioneStore()
const { errore, inCorso, esegui } = useErrore()

const invito = ref<{
  email: string
  persona: string
  senza_email?: boolean
  codice_socio?: string
  account_esistente?: boolean
  collegato?: boolean
} | null>(null)
const password = ref('')
const verificaInviata = ref(false)

// Accepting stores the invitation in the server session: sign-up is open only then (DEC-21).
onMounted(async () => {
  invito.value = (await esegui(() => api.accettaInvito(props.token))) ?? null
  // Linked to the account already open (DEC-575): its profile has the person now.
  if (invito.value?.collegato) await sessione.carica()
})

async function registrati() {
  if (!invito.value) return
  const risposta = await esegui(() => allauth.registrati(invito.value!.email, password.value))
  if (!risposta) return
  if (risposta.meta?.is_authenticated) {
    await sessione.carica()
    await router.replace('/')
  } else if (flussoInSospeso(risposta) === 'verify_email') {
    verificaInviata.value = true
  }
}

const provider = (nome: 'google' | 'apple') =>
  esegui(() => allauth.accediConProvider(nome, `${window.location.origin}/`))
</script>

<template>
  <section class="mx-auto" style="max-width: 26rem">
    <h1 class="h4 mb-5">Invito al Quaderno di Caccia</h1>
    <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
    <div v-if="verificaInviata" class="alert theme-success" role="status">
      Ti abbiamo inviato un'email: apri il link per confermare l'indirizzo e completare
      l'iscrizione.
    </div>
    <!-- An account with this address is already there (DEC-575). -->
    <template v-else-if="invito?.collegato">
      <div class="alert theme-success" role="status">
        <div>
          Fatto: il tuo account <strong>{{ invito.email }}</strong> ora è collegato a
          <strong>{{ invito.persona }}</strong>.
        </div>
      </div>
      <RouterLink class="btn btn-solid theme-primary" to="/">Vai all'app</RouterLink>
    </template>
    <template v-else-if="invito?.account_esistente">
      <p>
        L'invito è per <strong>{{ invito.persona }}</strong> e l'indirizzo
        <strong>{{ invito.email }}</strong> ha già un account: non serve crearne un altro.
      </p>
      <p v-if="sessione.autenticato">
        Adesso sei nell'app con un altro account, <strong>{{ sessione.profilo?.email }}</strong>:
        esci, poi riapri il link dell'invito ed entra con {{ invito.email }}.
      </p>
      <template v-else>
        <p>Entra con quell'account: il collegamento si fa da solo.</p>
        <RouterLink class="btn btn-solid theme-primary" :to="{ name: 'accesso' }">
          Entra
        </RouterLink>
      </template>
    </template>
    <template v-else-if="invito">
      <!-- Without an email (DEC-530): the address is internal, one logs in with the code. -->
      <p v-if="invito.senza_email">
        Account per <strong>{{ invito.persona }}</strong>, senza email. Per entrare userai il tuo
        codice socio <strong>{{ invito.codice_socio }}</strong> e la password che scegli qui; poi,
        in «Password e sicurezza», puoi aggiungere l'impronta o il volto del telefono.
      </p>
      <p v-else>
        Account per <strong>{{ invito.persona }}</strong> con l'indirizzo
        <strong>{{ invito.email }}</strong>.
      </p>
      <form class="vstack gap-3" @submit.prevent="registrati">
        <label class="form-label" for="nuova-password">Scegli una password</label>
        <CampoPassword
          id="nuova-password"
          v-model="password"
          robustezza
          autocomplete="new-password"
          minlength="8"
          required
        />
        <button class="btn btn-solid theme-primary" :disabled="inCorso">Crea l'account</button>
      </form>
      <hr v-if="!invito.senza_email" />
      <p v-if="!invito.senza_email" class="small">
        Oppure usa un account esistente con la stessa email:
      </p>
      <div v-if="!invito.senza_email" class="vstack gap-3">
        <button type="button" class="btn btn-outline theme-secondary" @click="provider('google')">
          Continua con Google
        </button>
        <button type="button" class="btn btn-outline theme-secondary" @click="provider('apple')">
          Continua con Apple
        </button>
      </div>
    </template>
  </section>
</template>
