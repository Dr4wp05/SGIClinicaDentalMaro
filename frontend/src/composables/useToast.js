import { reactive } from 'vue'

const state = reactive({
  toasts: [],
  nextId: 1,
})

const DURACION_DEFAULT = 4000

function agregar(tipo, mensaje, duracion = DURACION_DEFAULT) {
  const id = state.nextId++
  state.toasts.push({ id, tipo, mensaje })
  if (duracion > 0) {
    setTimeout(() => quitar(id), duracion)
  }
  return id
}

function quitar(id) {
  const idx = state.toasts.findIndex(t => t.id === id)
  if (idx !== -1) state.toasts.splice(idx, 1)
}

export function useToast() {
  return {
    toasts: state.toasts,
    success: (msg, dur) => agregar('success', msg, dur),
    error:   (msg, dur) => agregar('error', msg, dur ?? 6000),
    info:    (msg, dur) => agregar('info', msg, dur),
    warning: (msg, dur) => agregar('warning', msg, dur),
    quitar,
  }
}
