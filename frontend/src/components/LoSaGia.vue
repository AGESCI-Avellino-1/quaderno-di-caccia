<script setup lang="ts">
// The staff records a conquest: does the ragazzo know already? (DEC-556)
const saputo = defineModel<boolean>({ required: true })
defineProps<{ id: string }>()
</script>

<template>
  <div class="form-field w-100">
    <input :id="id" v-model="saputo" type="checkbox" class="check" />
    <label class="small" :for="id">
      Il ragazzo o la ragazza lo sa già.
      <span class="fg-2"
        >Se non lo segni, resta tra i distintivi non ancora comunicati: lo vedono solo i capi.</span
      >
    </label>
  </div>
</template>
