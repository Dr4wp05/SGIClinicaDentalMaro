<template>
  <div class="fixed top-4 right-4 z-[100] flex flex-col gap-2 w-full max-w-sm pointer-events-none">
    <TransitionGroup
      enter-active-class="animate-slide-up"
      leave-active-class="animate-fade-in"
    >
      <div
        v-for="t in toasts"
        :key="t.id"
        class="pointer-events-auto flex items-start gap-3 p-4 rounded-xl shadow-lg border bg-white animate-slide-up"
        :class="clasePorTipo(t.tipo)"
        role="alert"
      >
        <component :is="iconoPorTipo(t.tipo)" class="w-5 h-5 flex-shrink-0 mt-0.5" />
        <p class="flex-1 text-sm font-medium leading-snug">{{ t.mensaje }}</p>
        <button
          @click="quitar(t.id)"
          class="text-slate-400 hover:text-slate-700 transition-colors cursor-pointer"
          aria-label="Cerrar notificación"
        >
          <X class="w-4 h-4" />
        </button>
      </div>
    </TransitionGroup>
  </div>
</template>

<script setup>
import { CheckCircle2, AlertCircle, Info, AlertTriangle, X } from 'lucide-vue-next'
import { useToast } from '@/composables/useToast'

const { toasts, quitar } = useToast()

const clasePorTipo = (tipo) => ({
  success: 'border-emerald-200 bg-emerald-50 text-emerald-900',
  error:   'border-rose-200 bg-rose-50 text-rose-900',
  warning: 'border-amber-200 bg-amber-50 text-amber-900',
  info:    'border-sky-200 bg-sky-50 text-sky-900',
}[tipo] || 'border-slate-200 bg-white text-slate-900')

const iconoPorTipo = (tipo) => ({
  success: CheckCircle2,
  error:   AlertCircle,
  warning: AlertTriangle,
  info:    Info,
}[tipo] || Info)
</script>
