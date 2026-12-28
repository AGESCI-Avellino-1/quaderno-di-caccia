<script setup lang="ts">
// An event on BuonaCaccia nobody goes to is out of the capi's calendar (DEC-567): said at once,
// with the way back next to it.
defineProps<{ inCorso?: boolean }>()
const emit = defineEmits<{ rimetti: [] }>()
</script>

<template>
  <div class="alert theme-info small mb-5" role="status">
    <div>
      <p class="mb-3"><slot /></p>
      <button
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        :disabled="inCorso"
        @click="emit('rimetti')"
      >
        Rimetti nel calendario
      </button>
    </div>
  </div>
</template>
