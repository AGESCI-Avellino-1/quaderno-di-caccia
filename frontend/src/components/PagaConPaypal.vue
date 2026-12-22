<script setup lang="ts">
import { computed, ref } from 'vue'

import { api, euro, type Quota } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { maggiorazionePaypal, quotaPaypal, type RegolaPaypal } from '@/quote/paypal'
import { inImpersonazione } from '@/sicurezza/impersonazione'

// Paying inside the app (DEC-533): the family chooses among the open fees, each for all that
// is left, sees what is added on top (PayPal's exact fee, or the group's rule: `regola`,
// DEC-539) and goes to PayPal. Online only.
const props = defineProps<{
  quote: Quota[]
  percentuale: string
  fissa: string
  regola?: RegolaPaypal | null
}>()
const { errore, inCorso, esegui } = useErrore()
const tolte = ref<number[]>([])
const uscita = ref(false)
const comeUnAltro = inImpersonazione()

const scelte = computed(() => props.quote.filter((q) => !tolte.value.includes(q.id)))
const importo = computed(() => scelte.value.reduce((s, q) => s + Number(q.residuo), 0))
const aggiunta = computed(() =>
  props.regola
    ? maggiorazionePaypal(importo.value, props.regola)
    : quotaPaypal(importo.value, props.percentuale, props.fissa),
)

function cambia(id: number, scelta: boolean) {
  tolte.value = scelta ? tolte.value.filter((t) => t !== id) : [...tolte.value, id]
}

async function paga() {
  const ordine = await esegui(() => api.creaOrdinePaypal(scelte.value.map((q) => q.id)))
  if (!ordine) return
  uscita.value = true
  window.location.assign(ordine.pagina)
}
</script>

<template>
  <form class="mt-1" @submit.prevent="paga">
    <fieldset v-if="quote.length > 1" class="mb-3">
      <legend class="small fg-2 mb-1">Quali quote vuoi pagare</legend>
      <div v-for="q in quote" :key="q.id" class="form-field">
        <input
          :id="`paypal-${q.id}`"
          class="check"
          type="checkbox"
          :checked="!tolte.includes(q.id)"
          @change="cambia(q.id, ($event.target as HTMLInputElement).checked)"
        />
        <label :for="`paypal-${q.id}`"
          >{{ q.persona }}: {{ q.descrizione }}, {{ euro(q.residuo) }}</label
        >
      </div>
    </fieldset>
    <p v-if="scelte.length && aggiunta" class="small mb-1">
      Quote {{ euro(importo) }} + {{ regola ? 'per i costi di PayPal' : 'commissione di PayPal' }}
      {{ euro(aggiunta) }}
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <button
      type="submit"
      class="btn btn-sm btn-solid theme-primary"
      :disabled="inCorso || uscita || !scelte.length || comeUnAltro"
    >
      <template v-if="uscita">Ti portiamo su PayPal…</template>
      <template v-else-if="!scelte.length">Scegli almeno una quota</template>
      <template v-else>Paga {{ euro(importo + aggiunta) }} con PayPal</template>
    </button>
    <p v-if="comeUnAltro" class="form-text mb-0">
      Mentre usi l'app come un'altra persona non si può pagare.
    </p>
    <p v-else class="form-text mb-0">
      Paghi sul sito di PayPal, con il tuo conto o con una carta, poi torni qui. La ricevuta arriva
      da sola.
    </p>
  </form>
</template>
