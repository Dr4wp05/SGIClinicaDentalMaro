<template>
  <div class="p-5 md:p-7 space-y-6 w-full max-w-[1500px] mx-auto">
    <!-- Header -->
    <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
      <div>
        <h1 class="page-title">Movimientos de Inventario</h1>
        <p class="page-subtitle">Historial de entradas, salidas y mermas</p>
      </div>
      <div class="flex items-center gap-2">
        <LectorIndicador :leyendo="lector.leyendo.value" :ultimo="lector.ultimoCodigo.value" />
        <button @click="abrirModal = true" class="btn-primary">
          <ArrowLeftRight class="w-4 h-4" />
          Registrar Movimiento
        </button>
      </div>
    </div>

    <!-- Indicador de Carga -->
    <div v-if="store.loading && !store.movimientos.length" class="text-slate-500 text-sm font-medium">
      Cargando historial de movimientos...
    </div>

    <!-- Tabla Histórica -->
    <div v-else class="card overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-left text-sm text-slate-600">
          <thead class="bg-white/45 border-b border-white/80 text-slate-500 font-semibold uppercase text-xs tracking-wider">
            <tr>
              <th class="px-6 py-4">Fecha y Hora</th>
              <th class="px-6 py-4">Tipo</th>
              <th class="px-6 py-4">Responsable</th>
              <th class="px-6 py-4">Insumo</th>
              <th class="px-6 py-4">Lote</th>
              <th class="px-6 py-4">Cantidad</th>
              <th class="px-6 py-4">Detalle / Motivo</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-200/50">
            <tr v-for="m in store.movimientos" :key="m.id" class="hover:bg-white/55 transition-colors">
              <td class="px-6 py-4 text-xs font-mono text-slate-500">
                {{ formatearFecha(m.fecha_hora) }}
              </td>
              <td class="px-6 py-4">
                <span :class="getBadgeClass(m.tipo_movimiento)" class="px-2.5 py-1 rounded-full text-xs font-semibold">
                  {{ m.tipo_movimiento }}
                </span>
              </td>
              <td class="px-6 py-4">
                <div class="flex flex-col">
                  <span class="font-semibold text-slate-800 text-xs">{{ m.usuario_nombre || 'Sistema' }} {{ m.usuario_apellido || '' }}</span>
                  <span class="text-[10px] text-slate-500 uppercase">{{ m.usuario_rol || 'N/A' }}</span>
                </div>
              </td>
              <td class="px-6 py-4 font-semibold text-slate-800">
                {{ m.lote_detalle?.producto_nombre || '—' }}
              </td>
              <td class="px-6 py-4 text-xs font-mono text-slate-600">
                {{ m.lote_detalle?.numero_lote || m.lote }}
              </td>
              <td class="px-6 py-4 font-bold" :class="m.tipo_movimiento === 'ENTRADA' ? 'text-sky-600' : 'text-rose-600'">
                {{ m.tipo_movimiento === 'ENTRADA' ? '+' : '-' }}{{ m.cantidad }}
              </td>
              <td class="px-6 py-4 text-xs text-slate-500">
                {{ m.motivo_perdida || 'Sin especificación' }}
              </td>
            </tr>
            <tr v-if="store.movimientos.length === 0">
              <td colspan="7" class="px-6 py-8 text-center text-slate-400">
                No hay movimientos registrados en la bitácora.
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Modal Registrar Movimiento / Consumo Kit -->
    <Transition name="modal">
    <div v-if="abrirModal" class="fixed inset-0 bg-ink-950/50 flex items-center justify-center p-4 z-50">
      <div class="bg-white/95 rounded-[28px] border border-white/80 shadow-2xl modal-panel max-w-md w-full p-6 space-y-4">
        
        <div class="flex items-center justify-between border-b border-slate-200/50 pb-3">
          <h3 class="text-lg font-bold text-slate-800">Nuevo Movimiento</h3>
          <button @click="cerrarModal" class="text-slate-400 hover:text-slate-600 text-lg font-bold cursor-pointer">&times;</button>
        </div>

        <!-- Pestañas de Navegación -->
        <div class="flex border-b border-slate-200/60 mb-4">
          <button 
            @click="modoRegistro = 'individual'"
            :class="modoRegistro === 'individual' ? 'border-sky-500 text-sky-600' : 'border-transparent text-slate-500 hover:text-slate-700'"
            class="flex-1 py-2 text-sm font-medium border-b-2 text-center cursor-pointer transition-colors"
          >
            Insumo Individual
          </button>
          <button 
            @click="modoRegistro = 'kit'"
            :class="modoRegistro === 'kit' ? 'border-sky-500 text-sky-600' : 'border-transparent text-slate-500 hover:text-slate-700'"
            class="flex-1 py-2 text-sm font-medium border-b-2 text-center cursor-pointer transition-colors"
          >
            Kit Quirúrgico
          </button>
        </div>

        <!-- Formulario Insumo Individual -->
        <form v-if="modoRegistro === 'individual'" @submit.prevent="guardarMovimiento" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Producto</label>
            <div class="flex gap-2">
              <select v-model="productoSeleccionadoId" @change="alCambiarProducto" required class="flex-1 input">
                <option value="" disabled>Seleccione un producto...</option>
                <option v-for="p in store.productos" :key="p.id" :value="p.id">
                  {{ p.nombre }}
                </option>
              </select>
              <button
                type="button"
                @click="mostrarEscaner = true"
                class="bg-sky-600 hover:bg-sky-700 text-white px-3 rounded-lg text-sm font-medium transition flex items-center gap-1 cursor-pointer"
                title="Escanear con la cámara"
              >
                <ScanLine class="w-4 h-4" />
              </button>
            </div>
            <p class="mt-1 text-[11px] text-slate-500">También puedes escanear con la pistola lectora en cualquier momento.</p>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Lote de Origen/Destino</label>
            <select v-model="form.lote" :disabled="!lotesDisponibles.length" required class="w-full input">
              <option value="" disabled>Seleccione un lote...</option>
              <option v-for="l in lotesDisponibles" :key="l.id" :value="l.id">
                Lote: {{ l.numero_lote }} (Disponible: {{ l.cantidad_actual }})
              </option>
            </select>
            <p v-if="lotesBloqueados" class="mt-1 text-[11px] text-amber-700">
              {{ lotesBloqueados }} lote(s) bloqueado(s) de este insumo no se muestran.
            </p>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Tipo de Operación</label>
            <select v-model="form.tipo_movimiento" required class="w-full input">
              <option value="CONSUMO">Consumo en Procedimiento / Box</option>
              <option value="MERMA_PERDIDA">Pérdida / Extravío / Dañado</option>
              <option value="MERMA_VENCIMIENTO">Vencimiento</option>
              <option value="ENTRADA">Entrada / Reposición</option>
            </select>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Cantidad</label>
            <input type="number" min="1" v-model.number="form.cantidad" required class="w-full input" />
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Observación / Motivo</label>
            <textarea v-model="form.motivo_perdida" rows="2" placeholder="Detalles opcionales..." class="w-full input"></textarea>
          </div>

          <p v-if="errorForm" class="text-xs text-rose-600 font-medium">{{ errorForm }}</p>

          <div class="flex items-center justify-end gap-3 pt-2">
            <button type="button" @click="cerrarModal" class="px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer">Cancelar</button>
            <button type="submit" :disabled="guardando" class="px-4 py-2 text-sm font-medium bg-sky-600 hover:bg-sky-700 text-white rounded-lg transition-colors cursor-pointer">
              {{ guardando ? 'Guardando...' : 'Confirmar Registro' }}
            </button>
          </div>
        </form>

        <!-- Formulario Kit Quirúrgico -->
        <form v-else @submit.prevent="ejecutarConsumoKit" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Kit a Consumir</label>
            <select v-model="kitSeleccionadoId" required class="w-full input">
              <option value="" disabled>Seleccione un Kit...</option>
              <option v-for="k in store.kits" :key="k.id" :value="k.id">
                {{ k.nombre }}
              </option>
            </select>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Observación / Motivo</label>
            <textarea v-model="motivoKit" rows="2" placeholder="Especifique el procedimiento o box..." class="w-full input"></textarea>
          </div>
          
          <div class="bg-sky-50/70 p-3 rounded-2xl border border-sky-100">
            <p class="text-xs text-sky-800">
              <strong>Nota:</strong> Al confirmar, el sistema descontará automáticamente los insumos necesarios aplicando el criterio FEFO (First Expired, First Out).
            </p>
          </div>

          <p v-if="errorForm" class="text-xs text-rose-600 font-medium">{{ errorForm }}</p>

          <div class="flex items-center justify-end gap-3 pt-2">
            <button type="button" @click="cerrarModal" class="px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer">Cancelar</button>
            <button type="submit" :disabled="guardando || !kitSeleccionadoId" class="px-4 py-2 text-sm font-medium bg-sky-600 hover:bg-sky-700 text-white rounded-lg transition-colors cursor-pointer">
              {{ guardando ? 'Procesando...' : 'Consumir Kit' }}
            </button>
          </div>
        </form>

      </div>
    </div>
    </Transition>

    <!-- MODAL ESCÁNER DE CÓDIGOS -->
    <BarcodeScanner
      :visible="mostrarEscaner"
      @detectado="onCodigoDetectado"
      @cerrar="mostrarEscaner = false"
    />
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { ArrowLeftRight, ScanLine } from 'lucide-vue-next'
import { useInventoryStore } from '@/stores/inventoryStore'
import BarcodeScanner from '@/components/BarcodeScanner.vue'
import LectorIndicador from '@/components/ui/LectorIndicador.vue'
import { useToast } from '@/composables/useToast'
import { useLectorCodigo } from '@/composables/useLectorCodigo'

const store = useInventoryStore()
const toastMov = useToast()
const abrirModal = ref(false)
const guardando = ref(false)
const errorForm = ref('')
const mostrarEscaner = ref(false)

// Estado para alternar entre "individual" y "kit"
const modoRegistro = ref('individual')

// Estado Formulario Individual
const productoSeleccionadoId = ref('')
const form = ref({
  lote: '',
  tipo_movimiento: 'CONSUMO',
  cantidad: 1,
  motivo_perdida: ''
})

// Estado Formulario Kit
const kitSeleccionadoId = ref('')
const motivoKit = ref('')

// Hoy en formato AAAA-MM-DD (hora local) para comparar vencimientos
const hoyISO = (() => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` })()

// Lotes seleccionables: nunca bloqueados; para consumo, además con saldo y sin vencer
const lotesDisponibles = computed(() => {
  if (!productoSeleccionadoId.value) return []
  const prod = store.productos.find(p => p.id === productoSeleccionadoId.value)
  const lotes = prod ? prod.lotes || [] : []
  return lotes.filter(l => {
    if (l.bloqueado) return false
    if (form.value.tipo_movimiento === 'CONSUMO') return l.cantidad_actual > 0 && l.fecha_vencimiento >= hoyISO
    return true
  })
})
const lotesBloqueados = computed(() => {
  const prod = store.productos.find(p => p.id === productoSeleccionadoId.value)
  return (prod?.lotes || []).filter(l => l.bloqueado).length
})

const alCambiarProducto = () => {
  form.value.lote = ''
}

const onCodigoDetectado = (codigo) => {
  mostrarEscaner.value = false
  const prod = store.productos.find(p => p.codigo_barras === codigo)
  if (!prod) {
    toastMov.warning(`No se encontró ningún insumo con el código "${codigo}".`)
    return
  }
  abrirModal.value = true // con la pistola, escanear abre directamente el registro
  productoSeleccionadoId.value = prod.id
  form.value.lote = ''
  const primerLote = (prod.lotes || []).find(l => l.cantidad_actual > 0 && !l.bloqueado && l.fecha_vencimiento >= hoyISO)
  if (primerLote) {
    form.value.lote = primerLote.id
  }
}

// Pistola lectora: escanear un insumo abre el registro con el producto y el lote FEFO elegidos
const lector = useLectorCodigo(onCodigoDetectado)

const cerrarModal = () => {
  abrirModal.value = false
  errorForm.value = ''
  modoRegistro.value = 'individual'
  
  productoSeleccionadoId.value = ''
  form.value = { lote: '', tipo_movimiento: 'CONSUMO', cantidad: 1, motivo_perdida: '' }
  
  kitSeleccionadoId.value = ''
  motivoKit.value = ''
}

// Acción Insumo Individual
const guardarMovimiento = async () => {
  errorForm.value = ''
  guardando.value = true
  try {
    await store.registrarMovimiento(form.value)
    cerrarModal()
  } catch (err) {
    errorForm.value = err.message
  } finally {
    guardando.value = false
  }
}

// Acción Consumo Kit
const ejecutarConsumoKit = async () => {
  errorForm.value = ''
  guardando.value = true
  try {
    const kitData = store.kits.find(k => k.id === kitSeleccionadoId.value)
    const motivoFinal = motivoKit.value.trim() !== '' ? motivoKit.value : `Consumo Automático: ${kitData?.nombre || 'Kit'}`
    
    await store.consumirKit(kitSeleccionadoId.value, motivoFinal)
    cerrarModal()
  } catch (err) {
    errorForm.value = err.message
  } finally {
    guardando.value = false
  }
}

const formatearFecha = (strFecha) => {
  if (!strFecha) return '—'
  return new Date(strFecha).toLocaleString('es-CL', {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit'
  })
}

const getBadgeClass = (tipo) => {
  switch (tipo) {
    case 'ENTRADA': return 'bg-sky-100 text-sky-800'
    case 'CONSUMO': return 'bg-sky-100 text-sky-800'
    case 'MERMA_PERDIDA': return 'bg-rose-100 text-rose-800'
    case 'MERMA_VENCIMIENTO': return 'bg-amber-100 text-amber-800'
    default: return 'bg-slate-100 text-slate-800'
  }
}

onMounted(() => {
  store.fetchMovimientos()
  store.fetchProductos()
  store.fetchKits() // Cargamos los kits al montar la vista
})
</script>
