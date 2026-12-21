<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { api, euro, type OrdinePaypal } from '@/api/qdc'
import Icona from '@/components/Icona.vue'
import { useErrore } from '@/composables/useErrore'

// Back from PayPal (DEC-533): the page asks the server to take the money the family approved
// and says how it went. Were it closed too early, PayPal's own notification does the same.
const props = defineProps<{ riferimento: string }>()
const rotta = useRoute()
const { errore, inCorso, esegui } = useErrore()
const ordine = ref<OrdinePaypal | null>(null)

const OGNI = 4_000
const VOLTE = 8
let attesa: ReturnType<typeof setTimeout> | undefined

async function concludi() {
  const annullato = 'annullato' in rotta.query
  const letto = await esegui(() =>
    annullato
      ? api.annullaOrdinePaypal(props.riferimento)
      : api.catturaOrdinePaypal(props.riferimento),
  )
  if (letto) ordine.value = letto
}

/** PayPal has not answered yet: look again for half a minute, then leave it to the server. */
function ricontrolla(volte: number) {
  if (!volte || ordine.value?.stato !== 'IN_CORSO') return
  attesa = setTimeout(async () => {
    const letto = await api.ordinePaypal(props.riferimento).catch(() => null)
    if (letto) ordine.value = letto
    ricontrolla(volte - 1)
  }, OGNI)
}

onMounted(async () => {
  await concludi()
  ricontrolla(VOLTE)
})
onUnmounted(() => clearTimeout(attesa))

const esito = computed(() => {
  const o = ordine.value
  switch (o?.stato) {
    case 'COMPLETATO':
      return {
        tema: 'success',
        titolo: 'Pagamento riuscito',
        testo: `Hai pagato ${euro(o.totale)}. La ricevuta n. ${o.ricevuta} ti arriva per email e la trovi tra le tue quote.`,
      }
    case 'SOSPESO':
      return {
        tema: 'warning',
        titolo: 'Pagamento in sospeso',
        testo:
          'PayPal deve ancora confermare il pagamento: può volerci qualche giorno. Intanto le quote sono in verifica; non pagarle di nuovo. La ricevuta arriva quando PayPal conferma.',
      }
    case 'IN_CORSO':
      return {
        tema: 'warning',
        titolo: 'Stiamo aspettando PayPal',
        testo:
          "PayPal non ha ancora risposto. Puoi chiudere questa pagina: non pagare di nuovo, l'app ricontrolla da sola e la ricevuta ti arriva per email.",
      }
    case 'DA_SISTEMARE':
      return {
        tema: 'warning',
        titolo: 'Pagamento da controllare',
        testo:
          "L'app non ha potuto registrare il pagamento. I capi sono già stati avvisati e lo controllano: non pagare di nuovo.",
      }
    case 'CREATO':
      return {
        tema: 'warning',
        titolo: 'Pagamento non completato',
        testo: o.problema || 'Il pagamento su PayPal non è stato completato.',
      }
    case 'RIFIUTATO':
      return {
        tema: 'danger',
        titolo: 'Pagamento non riuscito',
        testo: `${o.problema} Le quote restano da pagare.`,
      }
    case 'SISTEMATO':
      return { tema: 'success', titolo: 'Pagamento chiuso', testo: o.problema }
    default:
      return {
        tema: 'warning',
        titolo: 'Pagamento annullato',
        testo: o?.problema || 'Non hai pagato niente: le quote restano da pagare.',
      }
  }
})
</script>

<template>
  <section>
    <h1 class="h4 mb-5 d-flex align-items-center gap-3"><Icona nome="paypal" /> PayPal</h1>
    <p v-if="!ordine && inCorso" role="status">Un momento: chiediamo a PayPal com'è andata…</p>
    <template v-if="errore">
      <div class="alert theme-danger" role="alert">
        <div>
          {{ errore }}<br />
          Se su PayPal hai confermato il pagamento, non pagare di nuovo: controlla tra poco nelle
          tue quote.
        </div>
      </div>
      <button
        type="button"
        class="btn btn-solid theme-primary me-3"
        :disabled="inCorso"
        @click="concludi"
      >
        Riprova
      </button>
    </template>
    <template v-if="ordine">
      <div class="alert" :class="`theme-${esito.tema}`" role="status">
        <div>
          <strong>{{ esito.titolo }}</strong><br />
          {{ esito.testo }}
        </div>
      </div>
      <p v-if="ordine.prova" class="small fg-2">
        È l'ambiente di prova di PayPal: non si sono mossi soldi veri.
      </p>
      <a
        v-if="ordine.pagina"
        :href="ordine.pagina"
        class="btn btn-solid theme-primary me-3"
        rel="noreferrer"
        >Torna su PayPal</a
      >
    </template>
    <RouterLink v-if="!inCorso" :to="{ name: 'mie-quote' }" class="btn btn-outline theme-primary"
      >Vai alle mie quote</RouterLink
    >
  </section>
</template>
