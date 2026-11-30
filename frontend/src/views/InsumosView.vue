<template>
  <div class="insumos-container p-5 md:p-7 max-w-[1500px] mx-auto">
    <!-- Cabecera -->
    <div class="flex flex-col md:flex-row md:justify-between md:items-center gap-4 mb-6">
      <div>
        <h1 class="page-title">Gestión de Insumos y Lotes</h1>
        <p class="page-subtitle">Administración del catálogo de productos y recepciones de stock</p>
      </div>
      <div class="flex gap-3 items-center">
        <!-- Acciones Carga Masiva y Exportación -->
        <button 
          @click="descargarExcel" 
          class="btn-secondary"
        >
          <Download class="w-4 h-4" />
          Exportar Excel
        </button>

        <button 
          @click="mostrarModalImportar = true" 
          class="btn-secondary"
        >
          <Upload class="w-4 h-4" />
          Importar Excel
        </button>

        <!-- Acciones Manuales -->
        <button 
          @click="abrirModalLote()" 
          class="btn-success"
        >
          <span>+</span> Ingresar Lote
        </button>
        <button 
          @click="abrirModalProducto()" 
          class="btn-primary"
        >
          <span>+</span> Nuevo Insumo
        </button>
      </div>
    </div>

    <!-- Barra de Búsqueda y Filtros -->
    <div class="card p-4 mb-6 flex flex-wrap gap-3 items-center">
      <input 
        v-model="filtroBusqueda" 
        type="text" 
        placeholder="Buscar por nombre, código o marca..." 
        class="input flex-1 min-w-[250px]"
      />
      <button
        @click="mostrarEscaner = true"
        class="btn-secondary"
        title="Escanear código de barras"
      >
        <ScanLine class="w-4 h-4" />
        Cámara
      </button>
      <LectorIndicador :leyendo="lector.leyendo.value" :ultimo="lector.ultimoCodigo.value" />
      <select 
        v-model="filtroCategoria" 
        class="input w-auto min-w-[200px]"
      >
        <option value="">Todas las Categorías</option>
        <option v-for="cat in store.categorias" :key="cat.id" :value="cat.id">
          {{ cat.nombre }}
        </option>
      </select>
    </div>

    <!-- Mensaje de Carga / Error -->
    <div v-if="store.loading && !store.productos.length" class="text-center py-10 text-slate-500">Cargando inventario...</div>
    <div v-else-if="store.error" class="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded mb-4">
      {{ store.error }}
    </div>

    <!-- Tabla de Insumos -->
    <div v-else class="card overflow-hidden">
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="bg-white/45 text-slate-500 text-xs font-semibold uppercase tracking-wider border-b border-slate-200">
            <th class="py-3 px-4">Código</th>
            <th class="py-3 px-4">Insumo</th>
            <th class="py-3 px-4">Categoría</th>
            <th class="py-3 px-4">U. Medida</th>
            <th class="py-3 px-4 text-center">Stock Actual</th>
            <th class="py-3 px-4 text-center">Stock Mínimo</th>
            <th class="py-3 px-4 text-center">Estado Stock</th>
            <th class="py-3 px-4 text-right">Acciones</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-200/50 text-sm">
          <template v-for="prod in productosFiltrados" :key="prod.id">
            <tr class="hover:bg-white/55 transition-colors">
              <td class="py-3 px-4 font-mono text-xs text-slate-500">{{ prod.codigo_barras }}</td>
              <td class="py-3 px-4 font-semibold text-slate-800">
                {{ prod.nombre }}
                <span v-if="prod.marca" class="block text-xs font-normal text-slate-400">{{ prod.marca }}</span>
              </td>
              <td class="py-3 px-4 text-slate-600">{{ prod.categoria_nombre || 'Sin Categoría' }}</td>
              <td class="py-3 px-4 text-slate-600 capitalize">{{ prod.unidad_medida }}</td>
              <td class="py-3 px-4 text-center font-bold text-slate-800">{{ prod.stock_total }}</td>
              <td class="py-3 px-4 text-center text-slate-500">{{ prod.stock_minimo }}</td>
              <td class="py-3 px-4 text-center">
                <span :class="prod.stock_total <= prod.stock_minimo ? 'badge-danger' : 'badge-success'">
                  {{ prod.stock_total <= prod.stock_minimo ? 'Crítico' : 'Normal' }}
                </span>
              </td>
              <td class="py-3 px-4">
                <div class="flex justify-end gap-2 items-center">
                <button 
                  @click="toggleDetalleLotes(prod.id)" 
                  class="text-sky-700 hover:text-sky-900 text-xs font-medium underline cursor-pointer"
                >
                  {{ loteDesplegado === prod.id ? 'Ocultar Lotes' : 'Ver Lotes (' + (prod.lotes ? prod.lotes.length : 0) + ')' }}
                </button>
                <button 
                  @click="abrirModalLote(prod)" 
                  class="btn-secondary btn-sm"
                  title="Ingresar nuevo lote"
                >
                  + Lote
                </button>
                
                <!-- Acciones de Edición y Desactivación (RF01) -->
                <button 
                  @click="abrirModalProducto(prod)" 
                  class="btn-icon btn-icon-warning"
                  title="Editar Insumo"
                >
                  <Pencil class="w-4 h-4" />
                </button>
                <button 
                  @click="confirmarDesactivar(prod)" 
                  class="btn-icon btn-icon-danger"
                  title="Desactivar Insumo (Soft Delete)"
                >
                  <Trash2 class="w-4 h-4" />
                </button>
                </div>
              </td>
            </tr>

            <!-- Desglose de Lotes del Producto -->
            <tr v-if="loteDesplegado === prod.id" class="bg-white/40 border-b border-slate-200">
              <td colspan="8" class="p-4">
                <div class="bg-white/70 p-3 rounded-2xl border border-white/80">
                  <h4 class="text-xs font-bold text-slate-700 uppercase mb-2">Detalle de Lotes Asociados</h4>
                  <table v-if="prod.lotes && prod.lotes.length" class="w-full text-xs text-left">
                    <thead>
                      <tr class="text-slate-400 border-b border-slate-200/50">
                        <th class="py-1">Nº Lote</th>
                        <th class="py-1">F. Compra</th>
                        <th class="py-1">F. Vencimiento</th>
                        <th class="py-1">Costo Unit.</th>
                        <th class="py-1 text-center">Cant. Inicial</th>
                        <th class="py-1 text-center">Cant. Actual</th>
                        <th class="py-1 text-center">Agotado</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr v-for="lote in prod.lotes" :key="lote.id" class="border-b border-slate-50">
                        <td class="py-1.5 font-mono text-slate-600">{{ lote.numero_lote }}</td>
                        <td class="py-1.5 text-slate-600">{{ lote.fecha_compra }}</td>
                        <td class="py-1.5 text-slate-600 font-medium" :class="esPorVencer(lote.fecha_vencimiento) ? 'text-amber-600 font-bold' : ''">
                          {{ lote.fecha_vencimiento }}
                        </td>
                        <td class="py-1.5 text-slate-600">${{ Number(lote.costo_unitario).toLocaleString() }}</td>
                        <td class="py-1.5 text-center text-slate-500">{{ lote.cantidad_inicial }}</td>
                        <td class="py-1.5 text-center font-bold text-slate-700">{{ lote.cantidad_actual }}</td>
                        <td class="py-1.5 text-center">
                          <span :class="lote.agotado ? 'text-red-500 font-semibold' : 'text-emerald-500 font-semibold'">
                            {{ lote.agotado ? 'Sí' : 'No' }}
                          </span>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                  <p v-else class="text-xs text-slate-400">No existen lotes registrados para este insumo.</p>
                </div>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <!-- MODAL NUEVO / EDITAR PRODUCTO -->
    <Transition name="modal">
    <div v-if="modalProductoOpen" class="fixed inset-0 bg-ink-950/50 flex justify-center items-center z-50 p-4">
      <div class="bg-white/95 rounded-[28px] border border-white/80 shadow-2xl modal-panel w-full max-w-lg p-6">
        <h2 class="text-lg font-bold text-slate-900 mb-4">{{ editandoProducto ? 'Editar Insumo' : 'Crear Nuevo Insumo' }}</h2>
        
        <form @submit.prevent="guardarProducto" class="space-y-4">
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="label">Código de Barras *</label>
              <input v-model="formProducto.codigo_barras" type="text" required :disabled="editandoProducto" class="input disabled:bg-slate-100 disabled:text-slate-500" />
            </div>
            <div>
              <label class="label">Nombre Insumo *</label>
              <input v-model="formProducto.nombre" type="text" required class="input" />
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="label">Marca</label>
              <input v-model="formProducto.marca" type="text" class="input" />
            </div>
            <div>
              <label class="label">Categoría *</label>
              <select v-model="formProducto.categoria" required class="input">
                <option value="" disabled>Seleccione Categoria</option>
                <option v-for="cat in store.categorias" :key="cat.id" :value="cat.id">{{ cat.nombre }}</option>
              </select>
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="label">Proveedor Habitual</label>
              <select v-model="formProducto.proveedor_habitual" class="input">
                <option :value="null">Ninguno / Sin definir</option>
                <option v-for="prov in store.proveedores" :key="prov.id" :value="prov.id">{{ prov.nombre_fantasia }}</option>
              </select>
            </div>
            <div>
              <label class="label">Unidad de Medida *</label>
              <select v-model="formProducto.unidad_medida" required class="input">
                <option value="caja">Caja</option>
                <option value="cartucho">Cartucho</option>
                <option value="frasco">Frasco</option>
                <option value="tubo">Tubo</option>
                <option value="kit">Kit</option>
                <option value="unidad">Unidad</option>
              </select>
            </div>
          </div>

          <div>
            <label class="label">Stock Mínimo Crítico *</label>
            <input v-model.number="formProducto.stock_minimo" type="number" min="0" required class="input" />
          </div>

          <div v-if="errorForm" class="flex items-start gap-2 text-sm text-rose-700 bg-rose-50 border border-rose-200 p-3 rounded-xl">
            <span>{{ errorForm }}</span>
          </div>

          <div class="flex justify-end gap-3 pt-5 border-t border-slate-200/50">
            <button type="button" @click="modalProductoOpen = false" class="btn-secondary">Cancelar</button>
            <button type="submit" :disabled="store.loading" class="btn-primary">
              {{ store.loading ? 'Guardando...' : (editandoProducto ? 'Actualizar Insumo' : 'Guardar Insumo') }}
            </button>
          </div>
        </form>
      </div>
    </div>
    </Transition>

    <!-- MODAL NUEVO LOTE -->
    <Transition name="modal">
    <div v-if="modalLoteOpen" class="fixed inset-0 bg-ink-950/50 flex justify-center items-center z-50 p-4">
      <div class="bg-white/95 rounded-[28px] border border-white/80 shadow-2xl modal-panel w-full max-w-lg p-6">
        <h2 class="text-lg font-bold text-slate-900 mb-4">Ingresar Nuevo Lote de Stock</h2>
        
        <form @submit.prevent="guardarLote" class="space-y-4">
          <div>
            <label class="label">Producto / Insumo *</label>
            <select v-model="formLote.producto" required class="input">
              <option value="" disabled>Seleccionar Producto</option>
              <option v-for="prod in store.productos" :key="prod.id" :value="prod.id">
                {{ prod.nombre }} ({{ prod.codigo_barras }})
              </option>
            </select>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="label">Número de Lote *</label>
              <input v-model="formLote.numero_lote" type="text" placeholder="EJ: L-2026-001" required class="input" />
            </div>
            <div>
              <label class="label">Cantidad Inicial *</label>
              <input v-model.number="formLote.cantidad_inicial" type="number" min="1" required class="input" />
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="label">Fecha Compra *</label>
              <input v-model="formLote.fecha_compra" type="date" required class="input" />
            </div>
            <div>
              <label class="label">Fecha Vencimiento *</label>
              <input v-model="formLote.fecha_vencimiento" type="date" required class="input" />
            </div>
          </div>

          <div>
            <label class="label">Costo Unitario ($)</label>
            <input v-model.number="formLote.costo_unitario" type="number" step="0.01" min="0" class="input" />
          </div>

          <div v-if="errorForm" class="flex items-start gap-2 text-sm text-rose-700 bg-rose-50 border border-rose-200 p-3 rounded-xl">
            <span>{{ errorForm }}</span>
          </div>

          <div class="flex justify-end gap-3 pt-5 border-t border-slate-200/50">
            <button type="button" @click="modalLoteOpen = false" class="btn-secondary">Cancelar</button>
            <button type="submit" :disabled="store.loading" class="btn-success">
              {{ store.loading ? 'Guardando...' : 'Guardar Lote' }}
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

    <!-- MODAL CARGA MASIVA DESDE EXCEL -->
    <Transition name="modal">
    <div v-if="mostrarModalImportar" class="fixed inset-0 bg-ink-950/50 flex items-center justify-center p-4 z-50">
      <div class="bg-white/95 rounded-[28px] border border-white/80 shadow-2xl modal-panel max-w-md w-full p-6 space-y-4">
        <h3 class="text-lg font-bold text-slate-900">Carga Masiva desde Excel</h3>
        <p class="text-xs text-slate-500">Selecciona una plantilla .xlsx con las columnas requeridas: Nombre, Categoria, StockMinimo, Lote, FechaVencimiento, CostoUnitario, CantidadInicial.</p>

        <input 
          type="file" 
          ref="fileInput" 
          accept=".xlsx, .xls" 
          class="block w-full text-sm text-slate-500 file:mr-4 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-sm file:font-semibold file:bg-sky-50 file:text-sky-700 hover:file:bg-sky-100 cursor-pointer" 
        />

        <div v-if="cargandoImportacion" class="text-xs text-sky-600 font-medium">
          Procesando e importando archivo Excel...
        </div>

        <div class="flex justify-end gap-3 pt-5 border-t border-slate-200/50">
          <button @click="mostrarModalImportar = false" class="btn-secondary">Cancelar</button>
          <button @click="subirArchivo" :disabled="cargandoImportacion" class="btn-primary">
            {{ cargandoImportacion ? 'Importando...' : 'Subir e Importar' }}
          </button>
        </div>
      </div>
    </div>
    </Transition>

  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Download, Upload, Pencil, Trash2, ScanLine } from 'lucide-vue-next'
import { useInventoryStore } from '@/stores/inventoryStore'
import BarcodeScanner from '@/components/BarcodeScanner.vue'
import LectorIndicador from '@/components/ui/LectorIndicador.vue'
import { useLectorCodigo } from '@/composables/useLectorCodigo'
import { useToast } from '@/composables/useToast'
import { useConfirm } from '@/composables/useConfirm'

const store = useInventoryStore()
const toastLector = useToast()
const { confirmar } = useConfirm()

const filtroBusqueda = ref('')
const filtroCategoria = ref('')
const loteDesplegado = ref(null)

const modalProductoOpen = ref(false)
const editandoProducto = ref(false)
const productoIdEditar = ref(null)

const modalLoteOpen = ref(false)
const mostrarModalImportar = ref(false)
const mostrarEscaner = ref(false)
const cargandoImportacion = ref(false)
const fileInput = ref(null)
const errorForm = ref('')

const formProducto = ref({
  codigo_barras: '',
  nombre: '',
  marca: '',
  categoria: '',
  proveedor_habitual: null,
  unidad_medida: 'unidad',
  stock_minimo: 5
})

const formLote = ref({
  producto: '',
  numero_lote: '',
  fecha_compra: new Date().toISOString().split('T')[0],
  fecha_vencimiento: '',
  costo_unitario: 0,
  cantidad_inicial: 10
})

onMounted(async () => {
  await Promise.all([
    store.fetchProductos(),
    store.fetchCategorias(),
    store.fetchProveedores()
  ])
})

// Filtrar los productos (solo los activos se muestran)
const productosFiltrados = computed(() => {
  return store.productos.filter(p => {
    // Primero, verificamos que esté activo (soft-delete)
    if(p.activo === false) return false

    const coincideNombre = p.nombre.toLowerCase().includes(filtroBusqueda.value.toLowerCase()) ||
                           p.codigo_barras.toLowerCase().includes(filtroBusqueda.value.toLowerCase()) ||
                           (p.marca && p.marca.toLowerCase().includes(filtroBusqueda.value.toLowerCase()))
    
    const coincideCat = filtroCategoria.value === '' || p.categoria === Number(filtroCategoria.value)
    
    return coincideNombre && coincideCat
  })
})

const toggleDetalleLotes = (id) => {
  loteDesplegado.value = loteDesplegado.value === id ? null : id
}

// Abrir modal de Producto (sirve para Crear o Editar)
const abrirModalProducto = (prod = null) => {
  errorForm.value = ''
  if (prod) {
    // MODO EDICIÓN
    editandoProducto.value = true
    productoIdEditar.value = prod.id
    formProducto.value = {
      codigo_barras: prod.codigo_barras,
      nombre: prod.nombre,
      marca: prod.marca || '',
      categoria: prod.categoria,
      proveedor_habitual: prod.proveedor_habitual,
      unidad_medida: prod.unidad_medida,
      stock_minimo: prod.stock_minimo
    }
  } else {
    // MODO CREACIÓN
    editandoProducto.value = false
    productoIdEditar.value = null
    formProducto.value = {
      codigo_barras: '',
      nombre: '',
      marca: '',
      categoria: store.categorias.length ? store.categorias[0].id : '',
      proveedor_habitual: null,
      unidad_medida: 'unidad',
      stock_minimo: 5
    }
  }
  modalProductoOpen.value = true
}

const abrirModalLote = (producto = null) => {
  errorForm.value = ''
  formLote.value = {
    producto: producto ? producto.id : (store.productos.length ? store.productos[0].id : ''),
    numero_lote: '',
    fecha_compra: new Date().toISOString().split('T')[0],
    fecha_vencimiento: '',
    costo_unitario: 0,
    cantidad_inicial: 10
  }
  modalLoteOpen.value = true
}

// Acción de Crear o Actualizar Producto
const guardarProducto = async () => {
  try {
    errorForm.value = ''
    if (editandoProducto.value) {
        await store.actualizarProducto(productoIdEditar.value, formProducto.value)
    } else {
        await store.crearProducto(formProducto.value)
    }
    modalProductoOpen.value = false
  } catch (err) {
    errorForm.value = err.message || 'Error al guardar el insumo'
  }
}

// Acción Soft-Delete
const confirmarDesactivar = async (prod) => {
  const ok = await confirmar({
    titulo: `¿Desactivar el insumo "${prod.nombre}"?`,
    mensaje: 'Ya no aparecerá en el catálogo, pero su historial se mantendrá.',
    variante: 'danger', textoConfirmar: 'Desactivar',
  })
  if (!ok) return
  try {
    await store.desactivarProducto(prod.id)
    toastLector.success(`Insumo "${prod.nombre}" desactivado.`)
  } catch (err) {
    toastLector.error(err.message || 'Error al desactivar el insumo.')
  }
}

const guardarLote = async () => {
  try {
    errorForm.value = ''
    await store.crearLote(formLote.value)
    modalLoteOpen.value = false
  } catch (err) {
    errorForm.value = err.message || 'Error al guardar el lote'
  }
}

// Exportar usando Axios y el Store
const descargarExcel = async () => {
  try {
    await store.exportarExcel()
  } catch (err) {
    toastLector.error(err.message || 'Error al exportar inventario.')
  }
}

// Importar usando Axios y el Store
const subirArchivo = async () => {
  const file = fileInput.value?.files[0]
  if (!file) return toastLector.warning('Por favor selecciona un archivo Excel (.xlsx).')

  cargandoImportacion.value = true
  
  try {
    const data = await store.importarExcel(file)
    toastLector.success(data.message || 'Importación completada con éxito.')
    mostrarModalImportar.value = false
  } catch (err) {
    toastLector.error(err.message || 'Error de conexión al importar el archivo Excel.')
  } finally {
    cargandoImportacion.value = false
    if (fileInput.value) {
      fileInput.value.value = '' // Limpiar el input file
    }
  }
}

const onCodigoDetectado = (codigo) => {
  mostrarEscaner.value = false
  filtroBusqueda.value = codigo
  const prod = store.productos.find(p => p.codigo_barras === codigo)
  if (prod) {
    loteDesplegado.value = prod.id
  } else {
    toastLector.warning(`No se encontró ningún insumo con el código "${codigo}".`)
  }
}

// Pistola lectora: misma acción que la cámara (cámara y pistola conviven)
const lector = useLectorCodigo(onCodigoDetectado)

const esPorVencer = (fechaStr) => {
  if (!fechaStr) return false
  const fecha = new Date(fechaStr)
  const hoy = new Date()
  const limite = new Date()
  limite.setDate(hoy.getDate() + 30)
  return fecha >= hoy && fecha <= limite
}
</script>
