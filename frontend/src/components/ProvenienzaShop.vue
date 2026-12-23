<script setup lang="ts">
import { computed } from 'vue'

import type { DaDoveShop, RichiestaStaffShop } from '@/api/qdc'

// Where a request's pieces come from (DEC-543): the unit's stock, the group's, the rest is to
// order. The app proposes, the staff changes; what is left over splits the request.
const props = defineProps<{ richiesta: RichiestaStaffShop }>()
const scelta = defineModel<DaDoveShop>({ required: true })
const p = computed(() => props.richiesta.provenienza!)
const resto = computed(() => props.richiesta.quantita - scelta.value.unita - scelta.value.gruppo)
const massimo = (liberi: number, altri: number) =>
  Math.max(0, Math.min(liberi, props.richiesta.quantita - altri))
function cambia(campo: keyof DaDoveShop, evento: Event) {
  const pezzi = Math.trunc(Number((evento.target as HTMLInputElement).value)) || 0
  scelta.value = { ...scelta.value, [campo]: Math.max(0, pezzi) }
}
</script>

<template>
  <fieldset class="small">
    <legend class="small fg-2 mb-1">Da dove prendere i pezzi</legend>
    <div class="d-flex flex-wrap align-items-center gap-3">
      <span v-if="p.nome_unita && p.liberi_unita" class="d-flex align-items-center gap-1">
        <input
          :id="`da-unita-${richiesta.id}`"
          :value="scelta.unita"
          type="number"
          min="0"
          :max="massimo(p.liberi_unita, scelta.gruppo)"
          class="form-control form-control-sm"
          style="width: 5rem"
          required
          @input="cambia('unita', $event)"
        />
        <label :for="`da-unita-${richiesta.id}`"
          >dal deposito di {{ p.nome_unita }} ({{ p.liberi_unita }} liberi)</label
        >
      </span>
      <span v-if="p.liberi_gruppo" class="d-flex align-items-center gap-1">
        <input
          :id="`da-gruppo-${richiesta.id}`"
          :value="scelta.gruppo"
          type="number"
          min="0"
          :max="massimo(p.liberi_gruppo, scelta.unita)"
          class="form-control form-control-sm"
          style="width: 5rem"
          required
          @input="cambia('gruppo', $event)"
        />
        <label :for="`da-gruppo-${richiesta.id}`"
          >dal deposito del gruppo ({{ p.liberi_gruppo }} liberi)</label
        >
      </span>
      <span v-if="resto > 0">
        <strong>{{ resto }}</strong>
        {{ richiesta.del_gruppo ? 'in attesa del prossimo acquisto' : 'da ordinare' }}
      </span>
    </div>
  </fieldset>
</template>
