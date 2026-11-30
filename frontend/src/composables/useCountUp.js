import { ref, watch, onBeforeUnmount, unref } from 'vue'

const reduceMotion = () =>
  typeof window !== 'undefined' &&
  window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

// easeOutExpo: arranca rápido y se asienta suavemente en el valor final
const easeOutExpo = (t) => (t === 1 ? 1 : 1 - Math.pow(2, -10 * t))

/**
 * Anima un número desde su valor anterior hasta el nuevo cada vez que cambia.
 * Así, al recargar datos, los contadores "ruedan" hasta el valor actualizado.
 *
 * @param {import('vue').Ref<number>|(() => number)} source  valor objetivo reactivo
 * @param {{ duration?: number, decimals?: number }} opts
 */
export function useCountUp(source, { duration = 1100, decimals = 0 } = {}) {
  const read = () => Number((typeof source === 'function' ? source() : unref(source)) || 0)
  const display = ref(0)
  let frame = null

  const animate = (to) => {
    cancelAnimationFrame(frame)
    const from = display.value
    if (reduceMotion() || from === to) {
      display.value = to
      return
    }
    const start = performance.now()
    const tick = (now) => {
      const t = Math.min(1, (now - start) / duration)
      const v = from + (to - from) * easeOutExpo(t)
      display.value = Number(v.toFixed(decimals))
      if (t < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
  }

  watch(read, (to) => animate(to), { immediate: true })
  onBeforeUnmount(() => cancelAnimationFrame(frame))

  return display
}
