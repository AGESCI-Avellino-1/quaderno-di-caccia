<script setup lang="ts">
import Icona from '@/components/Icona.vue'

// The badge of an item of the Progressione (DEC-557). Decorative: the name and the state are
// always written next to it, never said by the colour alone. Without an image a plain mark,
// so that the names stay lined up; the patrols' specialità have a green guidone.
withDefaults(
  defineProps<{
    immagine?: string
    /** Not conquered yet: faded. */
    attenuata?: boolean
    guidone?: boolean
    misura?: 'piccola' | 'media' | 'grande'
  }>(),
  { immagine: '', misura: 'media' },
)
</script>

<template>
  <span class="distintivo" :class="[misura, { attenuata }]" aria-hidden="true">
    <svg v-if="guidone" viewBox="0 0 48 48" class="guidone">
      <rect x="8" y="3" width="3" height="42" rx="1.5" class="asta" />
      <path d="M11 7 L43 17 L11 27 Z" class="drappo" />
    </svg>
    <img v-else-if="immagine" :src="immagine" alt="" loading="lazy" decoding="async" />
    <Icona v-else nome="award" class="vuota" />
  </span>
</template>

<style scoped>
.distintivo {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  width: 3.5rem;
  height: 3.5rem;
}
.piccola {
  width: 2.25rem;
  height: 2.25rem;
}
.grande {
  width: 5.5rem;
  height: 5.5rem;
}
.distintivo img,
.guidone {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
}
.attenuata {
  opacity: 0.45;
  filter: grayscale(0.8);
}
.vuota {
  color: var(--bs-fg-3);
  font-size: 1.5rem;
}
/* The guidone of the patrols' specialità is green, whatever the branch's colour. */
.asta {
  fill: #8a5a2b;
}
.drappo {
  fill: #1e7b3a;
}
</style>
