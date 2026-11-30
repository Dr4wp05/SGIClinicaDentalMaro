<template>
  <component
    :is="to ? 'router-link' : 'div'"
    :to="to"
    class="stat-card group relative flex flex-col justify-between gap-4 p-5 rounded-3xl overflow-hidden card-lift"
    :class="destacada ? 'glass-brand' : 'card'"
  >
    <div class="flex items-start justify-between gap-3">
      <div
        class="flex items-center justify-center w-9 h-9 rounded-xl transition-transform duration-500 group-hover:rotate-[-8deg] group-hover:scale-110"
        :class="destacada ? 'bg-white/20 text-white ring-1 ring-white/30' : tonoIcono"
      >
        <component :is="icono" class="w-[18px] h-[18px]" />
      </div>
      <span
        v-if="etiqueta"
        class="px-2 py-0.5 rounded-full text-[10px] font-bold"
        :class="destacada ? 'bg-white/25 text-white' : tonoEtiqueta"
      >
        {{ etiqueta }}
      </span>
    </div>

    <div class="flex items-end justify-between gap-3">
      <div class="min-w-0">
        <p
          class="text-[28px] leading-none font-bold tracking-tight tabular-nums"
          :class="destacada ? 'text-white' : 'text-slate-900'"
        >
          {{ prefijo }}{{ formateado }}{{ sufijo }}
        </p>
        <p class="mt-2 text-xs font-semibold" :class="destacada ? 'text-white' : 'text-slate-800'">{{ titulo }}</p>
        <p v-if="descripcion" class="text-[11px] truncate" :class="destacada ? 'text-white/75' : 'text-slate-500'">
          {{ descripcion }}
        </p>
      </div>
      <Sparkline
        v-if="serie && serie.length > 1"
        :datos="serie"
        :color="destacada ? '#ffffff' : colorSerie"
        class="shrink-0 mb-1"
      />
    </div>
  </component>
</template>

<script setup>
import { computed } from 'vue'
import Sparkline from '@/components/ui/Sparkline.vue'
import { useCountUp } from '@/composables/useCountUp'

const props = defineProps({
  titulo: { type: String, required: true },
  valor: { type: Number, default: 0 },
  decimales: { type: Number, default: 0 },
  prefijo: { type: String, default: '' },
  sufijo: { type: String, default: '' },
  descripcion: { type: String, default: '' },
  icono: { type: [Object, Function], required: true },
  etiqueta: { type: String, default: '' },
  // brand | amber | rose | emerald | violet
  tono: { type: String, default: 'brand' },
  destacada: { type: Boolean, default: false },
  serie: { type: Array, default: null },
  to: { type: String, default: null },
})

const animado = useCountUp(() => props.valor, { decimals: props.decimales })

const formateado = computed(() =>
  Number(animado.value).toLocaleString('es-CL', {
    minimumFractionDigits: props.decimales,
    maximumFractionDigits: props.decimales,
  }),
)

const TONOS = {
  brand:   { icono: 'bg-sky-100/80 text-sky-600',         etiqueta: 'bg-sky-100 text-sky-700',         color: '#0ea5e9' },
  amber:   { icono: 'bg-amber-100/80 text-amber-600',     etiqueta: 'bg-amber-100 text-amber-700',     color: '#f59e0b' },
  rose:    { icono: 'bg-rose-100/80 text-rose-600',       etiqueta: 'bg-rose-100 text-rose-700',       color: '#f43f5e' },
  emerald: { icono: 'bg-emerald-100/80 text-emerald-600', etiqueta: 'bg-emerald-100 text-emerald-700', color: '#10b981' },
  violet:  { icono: 'bg-violet-100/80 text-violet-600',   etiqueta: 'bg-violet-100 text-violet-700',   color: '#8b5cf6' },
}
const tono = computed(() => TONOS[props.tono] || TONOS.brand)
const tonoIcono = computed(() => tono.value.icono)
const tonoEtiqueta = computed(() => tono.value.etiqueta)
const colorSerie = computed(() => tono.value.color)
</script>

<style scoped>
.stat-card {
  min-height: 150px;
  transition:
    transform 0.45s var(--ease-out-expo),
    box-shadow 0.45s var(--ease-out-expo);
}
.stat-card.glass-brand:hover {
  box-shadow:
    0 1px 0 0 rgba(255, 255, 255, 0.45) inset,
    0 30px 56px -20px rgba(2, 132, 199, 0.7);
}
</style>
