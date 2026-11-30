<template>
  <svg
    :viewBox="`0 0 ${ancho} ${alto}`"
    :width="ancho"
    :height="alto"
    class="overflow-visible"
    aria-hidden="true"
  >
    <defs>
      <linearGradient :id="gradId" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" :stop-color="color" stop-opacity="0.28" />
        <stop offset="100%" :stop-color="color" stop-opacity="0" />
      </linearGradient>
    </defs>
    <!-- :key fuerza a redibujar la animación cada vez que cambian los datos -->
    <g :key="firma">
      <path :d="area" :fill="`url(#${gradId})`" class="spark-area" />
      <path
        :d="linea"
        fill="none"
        :stroke="color"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
        pathLength="100"
        class="spark-line"
      />
      <circle :cx="ultimo.x" :cy="ultimo.y" r="3" :fill="color" class="spark-dot" />
    </g>
  </svg>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  datos: { type: Array, default: () => [] },
  color: { type: String, default: '#0ea5e9' },
  ancho: { type: Number, default: 88 },
  alto: { type: Number, default: 32 },
})

const gradId = `spark-${Math.random().toString(36).slice(2, 9)}`

const puntos = computed(() => {
  const d = props.datos.length > 1 ? props.datos.map(Number) : [0, 0]
  const min = Math.min(...d)
  const max = Math.max(...d)
  const rango = max - min || 1
  const pad = 3
  return d.map((v, i) => ({
    x: (i / (d.length - 1)) * props.ancho,
    y: pad + (1 - (v - min) / rango) * (props.alto - pad * 2),
  }))
})

// Curva suave (Catmull-Rom → Bézier) para que la línea se vea orgánica
const linea = computed(() => {
  const p = puntos.value
  let d = `M ${p[0].x},${p[0].y}`
  for (let i = 0; i < p.length - 1; i++) {
    const p0 = p[i - 1] || p[i]
    const p1 = p[i]
    const p2 = p[i + 1]
    const p3 = p[i + 2] || p2
    const c1x = p1.x + (p2.x - p0.x) / 6
    const c1y = p1.y + (p2.y - p0.y) / 6
    const c2x = p2.x - (p3.x - p1.x) / 6
    const c2y = p2.y - (p3.y - p1.y) / 6
    d += ` C ${c1x},${c1y} ${c2x},${c2y} ${p2.x},${p2.y}`
  }
  return d
})

const area = computed(() => `${linea.value} L ${props.ancho},${props.alto} L 0,${props.alto} Z`)
const ultimo = computed(() => puntos.value[puntos.value.length - 1])
const firma = computed(() => props.datos.join(','))
</script>

<style scoped>
.spark-line {
  stroke-dasharray: 100;
  animation: draw-line 1.4s var(--ease-out-expo) 0.2s backwards;
  --len: 100;
}
.spark-area {
  animation: fadeIn 1s ease 0.6s backwards;
}
.spark-dot {
  animation: fadeIn 0.4s ease 1.2s backwards;
}
</style>
