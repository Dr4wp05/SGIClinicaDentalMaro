import { ref } from 'vue'

const CLAVE = 'maro_theme'
const html = document.documentElement

// Estado compartido por todos los botones de tema
const oscuro = ref(html.classList.contains('dark'))

/**
 * Alterna modo claro/oscuro con la misma técnica de Clinvent:
 * durante ~450 ms se activa `theme-switching`, que hace transicionar
 * colores, fondos y bordes de todo el documento de forma armónica.
 */
export function useTheme() {
  const alternar = () => {
    html.classList.add('theme-switching')
    oscuro.value = html.classList.toggle('dark')
    localStorage.setItem(CLAVE, oscuro.value ? 'dark' : 'light')
    window.setTimeout(() => html.classList.remove('theme-switching'), 450)
  }
  return { oscuro, alternar }
}
