<template>
  <Teleport to="body">
    <Transition name="modal">
    <div
      v-if="visible"
      class="fixed inset-0 z-[80] flex items-center justify-center p-4 bg-ink-950/50"
      @click.self="cerrar"
    >
      <div
        class="modal-panel bg-white/95 border border-white/80 rounded-[28px] shadow-2xl w-full max-h-[90vh] flex flex-col"
        :class="tamanoClase"
      >
        <div class="flex items-start justify-between px-6 py-4 border-b border-slate-200/50">
          <div>
            <h2 class="text-lg font-bold text-slate-900">{{ titulo }}</h2>
            <p v-if="subtitulo" class="text-xs text-slate-500 mt-0.5">{{ subtitulo }}</p>
          </div>
          <button
            type="button"
            @click="cerrar"
            class="text-slate-400 hover:text-slate-700 transition-all duration-300 cursor-pointer p-1.5 rounded-full hover:bg-slate-100 hover:rotate-90"
            aria-label="Cerrar"
          >
            <X class="w-5 h-5" />
          </button>
        </div>

        <div class="px-6 py-5 overflow-y-auto">
          <slot />
        </div>

        <div v-if="$slots.footer" class="px-6 py-4 border-t border-slate-200/50 bg-white/40 rounded-b-[28px]">
          <slot name="footer" />
        </div>
      </div>
    </div>
    </Transition>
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
