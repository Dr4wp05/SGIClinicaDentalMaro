<template>
  <!-- Versión compacta (sidebar colapsado / login): botón redondo sol ↔ luna -->
  <button
    v-if="compacto"
    type="button"
    class="theme-toggle relative inline-flex items-center justify-center w-10 h-10 rounded-2xl chip !p-0 cursor-pointer hover:scale-105 active:scale-95 transition-transform duration-300 shrink-0"
    :aria-pressed="oscuro"
    aria-label="Cambiar entre modo claro y oscuro"
    :title="oscuro ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro'"
    @click="alternar"
  >
    <Sun class="icon-sun w-[18px] h-[18px] text-amber-500" />
    <Moon class="icon-moon w-[18px] h-[18px] text-indigo-400" />
  </button>

  <!-- Versión completa: interruptor Claro / Oscuro con pastilla deslizante -->
  <button
    v-else
    type="button"
    role="switch"
    :aria-checked="oscuro"
    aria-label="Cambiar entre modo claro y oscuro"
    class="theme-switch theme-toggle relative grid grid-cols-2 w-full h-10 p-1 rounded-2xl cursor-pointer select-none"
    @click="alternar"
  >
    <!-- pastilla que se desliza al lado activo -->
    <span class="thumb absolute top-1 bottom-1 left-1 w-[calc(50%-4px)] rounded-xl" aria-hidden="true"></span>

    <span class="relative z-[1] flex items-center justify-center gap-1.5 text-xs font-semibold transition-colors duration-300"
          :class="oscuro ? 'text-slate-500' : 'text-slate-900'">
      <Sun class="icon-sun-static w-4 h-4" :class="oscuro ? '' : 'text-amber-500'" />
      Claro
    </span>
    <span class="relative z-[1] flex items-center justify-center gap-1.5 text-xs font-semibold transition-colors duration-300"
          :class="oscuro ? 'text-slate-900' : 'text-slate-500'">
      <Moon class="icon-moon-static w-4 h-4" :class="oscuro ? 'text-indigo-400' : ''" />
      Oscuro
    </span>
  </button>
</template>

<script setup>
import { Sun, Moon } from 'lucide-vue-next'
import { useTheme } from '@/composables/useTheme'

defineProps({
  compacto: { type: Boolean, default: false },
})

const { oscuro, alternar } = useTheme()
</script>

<style scoped>
.theme-switch {
  background: rgba(15, 23, 42, 0.06);
  box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.08);
}
.dark .theme-switch {
  background: rgba(2, 6, 23, 0.45);
  box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.4);
}
.thumb {
  background: #fff;
  box-shadow: 0 1px 0 rgba(255, 255, 255, 1) inset, 0 4px 12px -4px rgba(12, 74, 110, 0.35);
  transition: transform 0.55s var(--ease-spring), background-color 0.4s ease;
}
.dark .thumb {
  transform: translateX(100%);
  background: #1e2b45;
  box-shadow: 0 1px 0 rgba(255, 255, 255, 0.06) inset, 0 4px 12px -4px rgba(0, 0, 0, 0.6);
}
/* Los íconos giran al cambiar de tema */
.icon-sun-static,
.icon-moon-static {
  transition: transform 0.6s var(--ease-spring), color 0.3s ease;
}
.dark .icon-sun-static { transform: rotate(90deg) scale(0.85); }
html:not(.dark) .icon-moon-static { transform: rotate(-30deg) scale(0.85); }
</style>
