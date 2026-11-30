import { onBeforeUnmount, onMounted, ref } from 'vue'

/**
 * Lector de códigos tipo "pistola" (USB/Bluetooth en modo teclado HID).
 *
 * Estas pistolas "escriben" el código como un teclado muy rápido y terminan con
 * Enter. Se distinguen de una persona tecleando por la velocidad: los
 * caracteres llegan con menos de ~50 ms entre sí.
 *
 * - Si el foco NO está en un campo de texto, se captura el código y se llama a
 *   `alLeer(codigo)` sin que el usuario tenga que hacer clic en ningún lado.
 * - Si el foco está en un campo de texto, el texto entra normalmente en el campo
 *   y además se llama a `alLeer` al recibir el Enter de la pistola (el campo
 *   queda con el código, como si se hubiera escrito).
 *
 * @param {(codigo: string) => void} alLeer
 * @param {{ minLargo?: number, maxIntervalo?: number }} opciones
 */
export function useLectorCodigo(alLeer, { minLargo = 4, maxIntervalo = 50 } = {}) {
  const ultimoCodigo = ref('')
  const leyendo = ref(false) // para mostrar un indicador visual breve
  let buffer = ''
  let ultimoTiempo = 0
  let rapidas = 0
  let timerIndicador = null

  const esEditable = (el) =>
    el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName))

  const reiniciar = () => {
    buffer = ''
    rapidas = 0
  }

  const onKeydown = (e) => {
    if (e.ctrlKey || e.altKey || e.metaKey) return
    const ahora = performance.now()
    const intervalo = ahora - ultimoTiempo
    ultimoTiempo = ahora

    if (e.key === 'Enter') {
      // Es pistola si la mayoría de las teclas llegaron "en ráfaga"
      const codigo = buffer.trim()
      const esRafaga = codigo.length >= minLargo && rapidas >= codigo.length - 2
      reiniciar()
      if (!esRafaga) return
      // Evita que el Enter envíe formularios o abra cosas por accidente
      e.preventDefault()
      e.stopPropagation()
      ultimoCodigo.value = codigo
      leyendo.value = true
      clearTimeout(timerIndicador)
      timerIndicador = setTimeout(() => (leyendo.value = false), 1200)
      alLeer(codigo)
      return
    }

    if (e.key.length !== 1) return // Shift, Tab, flechas, etc.
    if (intervalo > maxIntervalo) {
      // Pausa larga: empieza una lectura nueva (o es una persona escribiendo)
      buffer = ''
      rapidas = 0
    } else {
      rapidas++
    }
    buffer += e.key
    // Fuera de un campo de texto, la pistola no debe "escribir" en la página
    if (!esEditable(e.target) && intervalo <= maxIntervalo && buffer.length > 1) e.preventDefault()
  }

  onMounted(() => window.addEventListener('keydown', onKeydown, true))
  onBeforeUnmount(() => {
    window.removeEventListener('keydown', onKeydown, true)
    clearTimeout(timerIndicador)
  })

  return { ultimoCodigo, leyendo }
}
