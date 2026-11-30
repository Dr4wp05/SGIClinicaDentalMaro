<template>
  <!-- Indica que la pistola lectora está lista y destella al leer un código -->
  <span
    class="chip select-none transition-colors duration-300"
    :class="leyendo ? '!bg-emerald-500/15 !text-emerald-700 !border-emerald-400/50' : ''"
    :title="'Conecta una pistola lectora (modo teclado) y escanea: no hace falta hacer clic en ningún campo.'"
    role="status"
    aria-live="polite"
  >
    <ScanBarcode class="w-3.5 h-3.5" :class="leyendo ? 'text-emerald-600' : 'text-sky-600'" />
    <span v-if="leyendo" class="tabular-nums">Leído: {{ ultimo }}</span>
    <span v-else>Lector listo</span>
  </span>
</template>

<script setup>
import { ScanBarcode } from 'lucide-vue-next'

defineProps({
  leyendo: { type: Boolean, default: false },
  ultimo: { type: String, default: '' },
})
</script>
