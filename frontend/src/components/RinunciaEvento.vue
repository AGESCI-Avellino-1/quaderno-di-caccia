<script setup lang="ts">
import { computed, reactive } from 'vue'

import { api, euro, type Cassa, type RinunciaPossibile } from '@/api/qdc'
import CampoImporto from '@/components/CampoImporto.vue'
import { useErrore } from '@/composables/useErrore'

// Who paid an event and no longer takes part (DEC-553): how much goes back, how much stays as a
// credit for the next fees; the group keeps the rest and nothing more is due. One step, online.
const props = defineProps<{ persona: number; rinunce: RinunciaPossibile[]; casse: Cassa[] }>()
const emit = defineEmits<{ fatto: [messaggio: string] }>()
const { errore, inCorso, esegui } = useErrore()

const oggi = () => new Date().toLocaleDateString('sv')
const modulo = reactive({
  evento: 0,
  rimborso: '',
  credito: '',
  motivo: '',
  data: oggi(),
  // A box, null = the payment's, or PayPal.
  da: null as number | null | 'paypal',
})
const scelta = computed(() => props.rinunce.find((r) => r.evento_id === modulo.evento) ?? null)
const centesimi = (v: string) => Math.round((Number(v) || 0) * 100)
const trattenuto = computed(
  () =>
    (centesimi(scelta.value?.pagato ?? '0') -
      centesimi(modulo.rimborso) -
      centesimi(modulo.credito)) /
    100,
)
const nienteDaDare = computed(() => centesimi(modulo.rimborso) + centesimi(modulo.credito) <= 0)

function apri(r: RinunciaPossibile) {
  Object.assign(modulo, {
    evento: r.evento_id,
    rimborso: '',
    credito: r.pagato,
    motivo: '',
    data: oggi(),
    da: Number(r.su_paypal) > 0 ? 'paypal' : null,
  })
}

async function conferma() {
  const suPaypal = modulo.da === 'paypal' && centesimi(modulo.rimborso) > 0
  const fatto = await esegui(() =>
    api.rinuncia({
      persona_id: props.persona,
      evento_id: modulo.evento,
      rimborso: (centesimi(modulo.rimborso) / 100).toFixed(2),
      credito: (centesimi(modulo.credito) / 100).toFixed(2),
      motivo: modulo.motivo,
      data: suPaypal ? null : modulo.data,
      cassa_id: modulo.da === 'paypal' ? null : modulo.da,
      su_paypal: suPaypal,
    }),
  )
  if (!fatto) return
  modulo.evento = 0
  emit('fatto', "Fatto: per l'evento non deve più niente. La famiglia riceve un'email.")
}
</script>

<template>
  <h3 class="h6 mt-5">Se non partecipa più a un evento pagato</h3>
  <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
  <ul class="list-group">
    <li v-for="r in rinunce" :key="r.evento_id" class="list-group-item">
      <div class="d-flex flex-wrap align-items-baseline gap-3">
        <span>{{ r.evento }} · pagati {{ euro(r.pagato) }}</span>
        <span v-if="!r.partecipa" class="badge theme-secondary">non partecipa</span>
        <button
          v-if="modulo.evento !== r.evento_id"
          type="button"
          class="btn btn-sm btn-link py-0"
          @click="apri(r)"
        >
          {{ r.puo_rimborsare ? 'Rimborsa o lascia a credito' : 'Lascia a credito' }}
        </button>
      </div>
      <form v-if="modulo.evento === r.evento_id" class="row g-3 mt-1" @submit.prevent="conferma">
        <div v-if="r.buonacaccia" class="col-12">
          <div class="alert theme-warning small mb-0" role="status">
            <div>
              Evento su BuonaCaccia:
              {{
                r.anticipata
                  ? 'il gruppo ha già pagato la quota a chi organizza.'
                  : 'la quota può essere già stata pagata a chi organizza.'
              }}
              Controlla prima se i soldi tornano al gruppo, e annulla l'iscrizione anche lì.
            </div>
          </div>
        </div>
        <div v-if="r.puo_rimborsare" class="col-6 md:col-3">
          <label class="form-label small" :for="`rin-rimborso-${r.evento_id}`">
            Rimborsato alla famiglia
          </label>
          <CampoImporto
            :id="`rin-rimborso-${r.evento_id}`"
            v-model="modulo.rimborso"
            min="0"
            :max="r.pagato"
          />
        </div>
        <div class="col-6 md:col-3">
          <label class="form-label small" :for="`rin-credito-${r.evento_id}`">
            A credito per le prossime quote
          </label>
          <CampoImporto
            :id="`rin-credito-${r.evento_id}`"
            v-model="modulo.credito"
            min="0"
            :max="r.pagato"
          />
        </div>
        <div class="col-12 md:col-3">
          <span class="small d-block">Resta al gruppo</span>
          <strong :class="{ 'fg-danger': trattenuto < 0 }" data-trattenuto>{{
            euro(trattenuto)
          }}</strong>
        </div>
        <template v-if="Number(modulo.rimborso) > 0">
          <div class="col-12 md:col-6">
            <label class="form-label small" :for="`rin-da-${r.evento_id}`">
              Da dove esce il rimborso
            </label>
            <select
              :id="`rin-da-${r.evento_id}`"
              v-model="modulo.da"
              class="form-control form-control-sm"
            >
              <option v-if="Number(r.su_paypal) > 0" value="paypal">
                Su PayPal, a chi ha pagato (fino a {{ euro(r.su_paypal) }})
              </option>
              <option :value="null">La cassa in cui è entrato il pagamento</option>
              <option v-for="c in casse" :key="c.id" :value="c.id">{{ c.nome }}</option>
            </select>
          </div>
          <div v-if="modulo.da !== 'paypal'" class="col-12 md:col-3">
            <label class="form-label small" :for="`rin-data-${r.evento_id}`">Rimborsato il</label>
            <input
              :id="`rin-data-${r.evento_id}`"
              v-model="modulo.data"
              type="date"
              class="form-control form-control-sm"
              :max="oggi()"
              required
            />
          </div>
        </template>
        <div class="col-12">
          <label class="form-label small" :for="`rin-motivo-${r.evento_id}`">Motivo</label>
          <input
            :id="`rin-motivo-${r.evento_id}`"
            v-model="modulo.motivo"
            class="form-control form-control-sm"
            maxlength="300"
            :aria-describedby="`rin-aiuto-${r.evento_id}`"
            required
          />
          <div :id="`rin-aiuto-${r.evento_id}`" class="form-text">
            La famiglia lo riceve per email e resta tra i dati delle quote: non scrivere notizie
            sulla salute.
          </div>
        </div>
        <div class="col-12 form-text">
          <template v-if="r.partecipa && !r.buonacaccia">Risulterà che non partecipa. </template>
          Per l'evento non dovrà più niente. L'app usa il credito da sola per le prossime quote
          della famiglia, anche dei fratelli: non scade.
          <template v-if="!r.puo_rimborsare">
            Per un rimborso in denaro rivolgiti al tesoriere di gruppo o ai capigruppo.
          </template>
        </div>
        <div class="col-12 d-flex gap-3">
          <button
            type="submit"
            class="btn btn-sm btn-solid theme-primary"
            :disabled="inCorso || trattenuto < 0 || nienteDaDare"
          >
            Conferma
          </button>
          <button type="button" class="btn btn-sm btn-link" @click="modulo.evento = 0">
            Lascia stare
          </button>
        </div>
      </form>
    </li>
  </ul>
</template>
