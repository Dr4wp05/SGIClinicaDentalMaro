<template>
  <div class="flex flex-col items-center justify-center text-center py-14 px-6">
    <div class="w-16 h-16 rounded-full bg-slate-100 flex items-center justify-center mb-4">
      <component :is="icono" class="w-8 h-8 text-slate-400" />
    </div>
    <h3 class="text-base font-semibold text-slate-800">{{ titulo }}</h3>
    <p v-if="descripcion" class="text-sm text-slate-500 mt-1 max-w-sm">{{ descripcion }}</p>
    <slot />
  </div>
</template>

<script setup>
import { Inbox } from 'lucide-vue-next'

defineProps({
  titulo: { type: String, default: 'Sin resultados' },
  descripcion: { type: String, default: '' },
  icono: { type: [Object, Function], default: () => Inbox },
})
</script>
