import { reactive } from 'vue'

const state = reactive({
  visible: false,
  titulo: '',
  mensaje: '',
  textoConfirmar: 'Confirmar',
  textoCancelar: 'Cancelar',
  variante: 'primary',
  resolver: null,
})

export function useConfirm() {
  function confirmar(opciones = {}) {
    return new Promise((resolve) => {
      state.titulo = opciones.titulo || '¿Estás seguro?'
      state.mensaje = opciones.mensaje || ''
      state.textoConfirmar = opciones.textoConfirmar || 'Confirmar'
      state.textoCancelar = opciones.textoCancelar || 'Cancelar'
      state.variante = opciones.variante || 'primary'
      state.resolver = resolve
      state.visible = true
    })
  }

  function responder(valor) {
    if (state.resolver) state.resolver(valor)
    state.visible = false
    state.resolver = null
  }

  return { state, confirmar, responder }
}
