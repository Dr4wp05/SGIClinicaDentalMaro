<template>
  <Teleport to="body">
    <div
      v-if="visible"
      class="fixed inset-0 z-[80] flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-sm animate-fade-in"
      @click.self="cerrar"
    >
      <div
        class="bg-white rounded-2xl shadow-2xl w-full animate-slide-up max-h-[90vh] flex flex-col"
        :class="tamanoClase"
      >
        <div class="flex items-start justify-between px-6 py-4 border-b border-slate-100">
          <div>
            <h2 class="text-lg font-bold text-slate-900">{{ titulo }}</h2>
            <p v-if="subtitulo" class="text-xs text-slate-500 mt-0.5">{{ subtitulo }}</p>
          </div>
          <button
            type="button"
            @click="cerrar"
            class="text-slate-400 hover:text-slate-700 transition-colors cursor-pointer p-1 rounded-lg hover:bg-slate-100"
            aria-label="Cerrar"
          >
            <X class="w-5 h-5" />
          </button>
        </div>

        <div class="px-6 py-5 overflow-y-auto">
          <slot />
        </div>

        <div v-if="$slots.footer" class="px-6 py-4 border-t border-slate-100 bg-slate-50/60 rounded-b-2xl">
          <slot name="footer" />
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount } from 'vue'
import { X } from 'lucide-vue-next'

const props = defineProps({
  visible: { type: Boolean, default: false },
  titulo: { type: String, default: '' },
  subtitulo: { type: String, default: '' },
  tamano: { type: String, default: 'md' },
})

const emit = defineEmits(['cerrar'])

const tamanoClase = computed(() => ({
  sm: 'max-w-md',
  md: 'max-w-lg',
  lg: 'max-w-2xl',
  xl: 'max-w-4xl',
}[props.tamano] || 'max-w-lg'))

const cerrar = () => emit('cerrar')

const onKey = (e) => {
  if (e.key === 'Escape' && props.visible) cerrar()
}

onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>
