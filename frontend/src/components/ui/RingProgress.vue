<template>
  <div class="relative inline-flex items-center justify-center" :style="{ width: `${tamano}px`, height: `${tamano}px` }">
    <svg :width="tamano" :height="tamano" class="-rotate-90">
      <circle
        :cx="c" :cy="c" :r="r"
        fill="none"
        :stroke="pista"
        :stroke-width="grosor"
      />
      <circle
        :cx="c" :cy="c" :r="r"
        fill="none"
        :stroke="color"
        :stroke-width="grosor"
        stroke-linecap="round"
        :stroke-dasharray="circ"
        :stroke-dashoffset="offset"
        class="ring-progress"
      />
    </svg>
    <div class="absolute inset-0 flex flex-col items-center justify-center text-center">
      <slot :valor="animado" />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useCountUp } from '@/composables/useCountUp'

const props = defineProps({
  porcentaje: { type: Number, default: 0 },
  tamano: { type: Number, default: 140 },
  grosor: { type: Number, default: 10 },
  color: { type: String, default: '#ffffff' },
  pista: { type: String, default: 'rgba(255,255,255,0.22)' },
})

const c = computed(() => props.tamano / 2)
const r = computed(() => (props.tamano - props.grosor) / 2)
const circ = computed(() => 2 * Math.PI * r.value)

// El arco y el número crecen juntos desde el valor anterior
const animado = useCountUp(() => Math.max(0, Math.min(100, props.porcentaje)), { duration: 1400 })
const offset = computed(() => circ.value * (1 - animado.value / 100))
</script>

<style scoped>
.ring-progress {
  filter: drop-shadow(0 0 6px rgba(255, 255, 255, 0.45));
}
</style>
