<template>
  <div
    v-if="visible"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
    @click.self="cerrar"
  >
    <div class="w-full max-w-md rounded-xl bg-white shadow-2xl overflow-hidden">
      <div class="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <h3 class="text-base font-semibold text-slate-800">Escanear código</h3>
        <button
          type="button"
          class="rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
          @click="cerrar"
          aria-label="Cerrar"
        >
          <X class="h-5 w-5" />
        </button>
      </div>

      <div class="p-4">
        <div
          id="barcode-scanner-region"
          class="w-full overflow-hidden rounded-lg bg-black"
          style="min-height: 260px;"
        ></div>

        <p v-if="error" class="mt-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">
          {{ error }}
        </p>
        <p v-else class="mt-3 text-center text-sm text-slate-500">
          Apunta la cámara al código de barras o QR.
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import { Html5Qrcode } from 'html5-qrcode'
import { X } from 'lucide-vue-next'

const props = defineProps({
  visible: { type: Boolean, default: false }
})

const emit = defineEmits(['detectado', 'cerrar'])

const error = ref('')
const escaneando = ref(false)
let scanner = null
let detenido = false

const REGION_ID = 'barcode-scanner-region'

const detener = async () => {
  if (detenido) return
  detenido = true
  try {
    if (scanner && escaneando.value) {
      await scanner.stop()
      await scanner.clear()
    }
  } catch (e) {
    // Ignorar errores al detener (puede no haber iniciado)
  } finally {
    escaneando.value = false
  }
}

const cerrar = async () => {
  await detener()
  emit('cerrar')
}

const onScanSuccess = async (decodedText) => {
  await detener()
  emit('detectado', decodedText)
}

const iniciar = async () => {
  error.value = ''
  detenido = false
  try {
    scanner = new Html5Qrcode(REGION_ID)
    await scanner.start(
      { facingMode: 'environment' },
      { fps: 10, qrbox: { width: 250, height: 150 } },
      onScanSuccess,
      () => { /* errores de frame se ignoran */ }
    )
    escaneando.value = true
  } catch (e) {
    const msg = String(e?.message || e || '')
    if (msg.toLowerCase().includes('permission') || msg.toLowerCase().includes('notallowed')) {
      error.value = 'Permiso de cámara denegado. Habilítalo en el navegador para escanear.'
    } else if (msg.toLowerCase().includes('notfound') || msg.toLowerCase().includes('no camera')) {
      error.value = 'No se detectó ninguna cámara disponible en este dispositivo.'
    } else {
      error.value = 'No se pudo iniciar la cámara. Verifica que estés en HTTPS o localhost.'
    }
  }
}

watch(
  () => props.visible,
  async (nuevo) => {
    if (nuevo) {
      // Esperar al siguiente tick para que el div esté en el DOM
      await new Promise((r) => setTimeout(r, 50))
      await iniciar()
    } else {
      await detener()
    }
  },
  { immediate: true }
)

onBeforeUnmount(() => {
  detener()
})
</script>
