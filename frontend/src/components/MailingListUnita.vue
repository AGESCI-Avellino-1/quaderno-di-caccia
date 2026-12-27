<script setup lang="ts">
import { ref, watch } from 'vue'

import { api, type ListaGoogleUnita } from '@/api/qdc'

// The unit's mailing lists for its staff (DEC-558): where to write, and whom the emails do not
// reach. Who may not see them gets nothing. Online only.
const props = defineProps<{ unita: number }>()
const liste = ref<ListaGoogleUnita[]>([])

watch(
  () => props.unita,
  async (id) => {
    liste.value = []
    try {
      liste.value = await api.gruppiGoogleUnita(id)
    } catch {
      // Not their unit, or offline: nothing to show.
    }
  },
  { immediate: true },
)
</script>

<template>
  <section v-if="liste.length" class="card card-body mb-5">
    <h2 class="h5">Mailing list</h2>
    <p class="small fg-2">
      Scrivi a questi indirizzi dalla tua email: il messaggio arriva a tutti. Chi c'è lo decide
      l'app.
    </p>
    <ul class="list-unstyled mb-0">
      <li v-for="l in liste" :key="l.indirizzo" class="mb-3">
        <div class="small fg-2">{{ l.nome }}</div>
        <a v-if="l.attiva" :href="`mailto:${l.indirizzo}`" class="text-break">{{ l.indirizzo }}</a>
        <template v-else
          ><span class="text-break">{{ l.indirizzo }}</span>
          <span class="small fg-2"> (non ancora attiva)</span></template
        >
        <div v-if="l.senza_indirizzo.length" class="small">
          Senza email, non la ricevono: {{ l.senza_indirizzo.join(', ') }}
        </div>
        <div v-if="l.rifiutati.length" class="small">
          Email non accettata da Google, da controllare: {{ l.rifiutati.join(', ') }}
        </div>
      </li>
    </ul>
  </section>
</template>
