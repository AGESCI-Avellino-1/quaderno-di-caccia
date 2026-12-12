<script setup lang="ts">
import { ref } from 'vue'

import { api } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// In R/S an email is always required (DEC-530): who entered without one is asked for it at
// every visit; confirmed, it becomes the account's address. Never a block.
const { errore, inCorso, esegui } = useErrore()
const email = ref('')
const inviata = ref(false)

async function invia() {
  if (await esegui(() => api.emailPropria(email.value.trim()))) inviata.value = true
}
</script>

<template>
  <div class="alert theme-warning small" role="status">
    <div class="w-100">
      <template v-if="inviata">
        Ti abbiamo mandato un'email a <strong>{{ email }}</strong>: apri il link per confermarla. Da
        allora entrerai con questa email.
      </template>
      <template v-else>
        <p class="mb-1">
          In clan e in noviziato serve la tua email: scrivila qui, ti mandiamo un link per
          confermarla.
        </p>
        <form class="d-flex flex-wrap gap-1" @submit.prevent="invia">
          <label class="visually-hidden" for="email-propria">La tua email</label>
          <input
            id="email-propria"
            v-model="email"
            type="email"
            class="form-control form-control-sm w-auto flex-grow-1"
            autocomplete="email"
            required
          />
          <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
            Invia
          </button>
        </form>
        <div v-if="errore" class="mt-1" role="alert">{{ errore }}</div>
      </template>
    </div>
  </div>
</template>
