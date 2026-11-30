<template>
  <Teleport to="body">
    <Transition name="modal">
    <div
      v-if="state.visible"
      class="fixed inset-0 z-[90] flex items-center justify-center p-4 bg-ink-950/50"
      @click.self="responder(false)"
    >
      <div class="modal-panel bg-white/95 border border-white/80 rounded-[28px] shadow-2xl w-full max-w-md p-6">
        <div class="flex items-start gap-4">
          <div
            class="flex-shrink-0 w-11 h-11 rounded-2xl flex items-center justify-center"
            :class="state.variante === 'danger' ? 'bg-rose-50 text-rose-600 border border-rose-100' : 'bg-sky-50 text-sky-600 border border-sky-100'"
          >
            <AlertTriangle v-if="state.variante === 'danger'" class="w-5 h-5" />
            <HelpCircle v-else class="w-5 h-5" />
          </div>
          <div class="flex-1">
            <h3 class="text-base font-bold text-slate-900">{{ state.titulo }}</h3>
            <p v-if="state.mensaje" class="text-sm text-slate-600 mt-1.5 leading-relaxed">{{ state.mensaje }}</p>
          </div>
        </div>

        <div class="flex justify-end gap-3 mt-6">
          <button type="button" class="btn-secondary" @click="responder(false)">
            {{ state.textoCancelar }}
          </button>
          <button
            type="button"
            :class="state.variante === 'danger' ? 'btn-danger' : 'btn-primary'"
            @click="responder(true)"
          >
            {{ state.textoConfirmar }}
          </button>
        </div>
      </div>
    </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { AlertTriangle, HelpCircle } from 'lucide-vue-next'
import { useConfirm } from '@/composables/useConfirm'

const { state, responder } = useConfirm()
</script>
