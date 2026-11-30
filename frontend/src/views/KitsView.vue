<template>
  <div class="kits-container p-5 md:p-7 max-w-[1500px] mx-auto">
    <!-- Cabecera -->
    <div class="flex flex-col md:flex-row md:justify-between md:items-center gap-4 mb-6">
      <div>
        <h1 class="page-title">Kits Quirúrgicos</h1>
        <p class="page-subtitle">Armado y consumo automatizado de kits por procedimiento (FEFO)</p>
      </div>
      <button
        @click="abrirModalKit()"
        class="btn-primary"
      >
        <span>+</span> Nuevo Kit
      </button>
    </div>

    <!-- Barra de Búsqueda -->
    <div class="card p-4 mb-6 flex flex-wrap gap-3 items-center">
      <input
        v-model="filtroBusqueda"
        type="text"
        placeholder="Buscar kit por nombre o descripción..."
        class="input flex-1 min-w-[250px]"
      />
    </div>

    <!-- Mensaje de Carga / Error -->
    <div v-if="store.loading && !store.kits.length" class="text-center py-10 text-slate-500">Cargando kits...</div>
    <div v-else-if="store.error" class="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded mb-4">
      {{ store.error }}
    </div>

    <!-- Tabla de Kits -->
    <div v-else class="card overflow-hidden">
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="bg-white/45 text-slate-500 text-xs font-semibold uppercase tracking-wider border-b border-slate-200">
            <th class="py-3 px-4">Nombre</th>
            <th class="py-3 px-4">Descripción</th>
            <th class="py-3 px-4">Insumos</th>
            <th class="py-3 px-4">Estado</th>
            <th class="py-3 px-4 text-right">Acciones</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-200/50 text-sm">
          <tr v-for="kit in kitsFiltrados" :key="kit.id" class="hover:bg-white/55 transition-colors">
            <td class="py-3 px-4 font-semibold text-slate-800">{{ kit.nombre }}</td>
            <td class="py-3 px-4 text-slate-600">{{ kit.descripcion || '—' }}</td>
            <td class="py-3 px-4 text-slate-600">
              <span class="badge-neutral">{{ (kit.insumos || []).length }} insumo(s)</span>
            </td>
            <td class="py-3 px-4">
              <span :class="kit.activo ? 'badge-success' : 'badge-neutral'">
                {{ kit.activo ? 'Activo' : 'Inactivo' }}
              </span>
            </td>
            <td class="py-3 px-4 text-right">
              <div class="flex justify-end gap-2 items-center">
                <button
                  @click="abrirDisponibilidad(kit)"
                  class="btn-secondary btn-sm"
                  title="Ver cuántos kits se pueden armar"
                >
                  <Gauge class="w-3.5 h-3.5 text-sky-600" /> Disponibilidad
                </button>
                <button
                  @click="abrirModalInsumos(kit)"
                  class="btn-icon btn-icon-info"
                  title="Gestionar Insumos"
                >
                  <ListChecks class="w-4 h-4" />
                </button>
                <button
                  @click="consumirKit(kit)"
                  :disabled="!kit.activo"
                  class="btn-icon btn-icon-success"
                  title="Consumir Kit (FEFO)"
                >
                  <Play class="w-4 h-4" />
                </button>
                <button
                  @click="abrirModalKit(kit)"
                  class="btn-icon btn-icon-warning"
                  title="Editar Kit"
                >
                  <Pencil class="w-4 h-4" />
                </button>
                <button
                  v-if="kit.activo"
                  @click="confirmarDesactivar(kit)"
                  class="btn-icon btn-icon-danger"
                  title="Desactivar Kit"
                >
                  <Trash2 class="w-4 h-4" />
                </button>
              </div>
            </td>
          </tr>
          <tr v-if="!kitsFiltrados.length">
            <td colspan="5" class="py-8 text-center text-slate-400 text-sm">
              No se encontraron kits registrados.
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- MODAL NUEVO / EDITAR KIT -->
    <Transition name="modal">
    <div v-if="modalKitOpen" class="fixed inset-0 bg-ink-950/50 flex justify-center items-center z-50 p-4">
      <div class="bg-white/95 rounded-[28px] border border-white/80 shadow-2xl modal-panel w-full max-w-lg p-6">
        <h2 class="text-lg font-bold text-slate-900 mb-4">{{ editandoKit ? 'Editar Kit' : 'Crear Nuevo Kit' }}</h2>

        <form @submit.prevent="guardarKit" class="space-y-4">
          <div>
            <label class="label">Nombre del Kit *</label>
            <input v-model="formKit.nombre" type="text" placeholder="Ej: Kit Endodoncia" required class="input" />
          </div>

          <div>
            <label class="label">Descripción</label>
            <textarea v-model="formKit.descripcion" rows="3" class="input"></textarea>
          </div>

          <div class="flex items-center gap-2">
            <input id="kit-activo" v-model="formKit.activo" type="checkbox" class="rounded border-slate-300" />
            <label for="kit-activo" class="text-sm text-slate-700">Kit activo</label>
          </div>

          <div v-if="errorForm" class="flex items-start gap-2 text-sm text-rose-700 bg-rose-50 border border-rose-200 p-3 rounded-xl">
            <span>{{ errorForm }}</span>
          </div>

          <div class="flex justify-end gap-3 pt-5 border-t border-slate-200/50">
            <button type="button" @click="modalKitOpen = false" class="btn-secondary">Cancelar</button>
            <button type="submit" :disabled="store.loading" class="btn-primary">
              {{ store.loading ? 'Guardando...' : (editandoKit ? 'Actualizar Kit' : 'Guardar Kit') }}
            </button>
          </div>
        </form>
      </div>
    </div>
    </Transition>

    <!-- MODAL GESTIÓN DE INSUMOS DEL KIT -->
    <Transition name="modal">
    <div v-if="modalInsumosOpen" class="fixed inset-0 bg-ink-950/50 flex justify-center items-center z-50 p-4">
      <div class="bg-white/95 rounded-[28px] border border-white/80 shadow-2xl modal-panel w-full max-w-3xl p-6 max-h-[90vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <div>
            <h2 class="text-lg font-bold text-slate-900">Insumos del Kit</h2>
            <p class="text-xs text-slate-500">{{ kitSeleccionado?.nombre }}</p>
          </div>
          <button @click="modalInsumosOpen = false" class="text-slate-400 hover:text-slate-700 cursor-pointer p-1 rounded-lg hover:bg-slate-100">✕</button>
        </div>

        <!-- Formulario agregar insumo -->
        <form @submit.prevent="agregarInsumo" class="bg-white/45 border border-white/80 rounded-2xl p-4 mb-4 grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
          <div class="md:col-span-2">
            <label class="label">Producto *</label>
            <select v-model="formInsumo.producto" required class="input">
              <option :value="null" disabled>Seleccione un producto</option>
              <option v-for="p in store.productos" :key="p.id" :value="p.id">
                {{ p.nombre }} ({{ p.codigo_barras || 'sin código' }})
              </option>
            </select>
          </div>
          <div>
            <label class="label">Cantidad *</label>
            <input v-model.number="formInsumo.cantidad_necesaria" type="number" min="1" required class="input" />
          </div>
          <div>
            <button type="submit" :disabled="store.loading" class="btn-primary w-full">
              {{ insumoEditandoId ? 'Actualizar' : 'Agregar' }}
            </button>
          </div>
        </form>

        <!-- Tabla de insumos del kit -->
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="bg-slate-100 text-slate-600 text-xs uppercase tracking-wider border-b border-slate-200">
              <th class="py-2 px-3">Producto</th>
              <th class="py-2 px-3">Cantidad</th>
              <th class="py-2 px-3 text-right">Acciones</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-200/50 text-sm">
            <tr v-for="ins in insumosKit" :key="ins.id" class="hover:bg-white/55">
              <td class="py-2 px-3 text-slate-800">{{ ins.producto_nombre || ins.producto }}</td>
              <td class="py-2 px-3 text-slate-600">{{ ins.cantidad_necesaria }}</td>
              <td class="py-2 px-3 text-right">
                <div class="flex justify-end gap-2">
                  <button
                    @click="editarInsumo(ins)"
                    class="btn-icon btn-icon-warning"
                    title="Editar"
                  >
                    <Pencil class="w-4 h-4" />
                  </button>
                  <button
                    @click="eliminarInsumo(ins)"
                    class="btn-icon btn-icon-danger"
                    title="Eliminar"
                  >
                    <Trash2 class="w-4 h-4" />
                  </button>
                </div>
              </td>
            </tr>
            <tr v-if="!insumosKit.length">
              <td colspan="3" class="py-6 text-center text-slate-400 text-sm">
                Este kit aún no tiene insumos asociados.
              </td>
            </tr>
          </tbody>
        </table>

        <div v-if="errorInsumo" class="mt-3 flex items-start gap-2 text-sm text-rose-700 bg-rose-50 border border-rose-200 p-3 rounded-xl">
          <span>{{ errorInsumo }}</span>
        </div>
      </div>
    </div>
    </Transition>

    <!-- PANEL: DISPONIBILIDAD DEL KIT -->
    <BaseModal
      :visible="!!dispKit"
      :titulo="`Disponibilidad · ${dispKit?.nombre || ''}`"
      subtitulo="Solo cuenta stock utilizable: lotes con saldo, no bloqueados y no vencidos."
      tamano="xl"
      @cerrar="dispKit = null"
    >
      <div v-if="!disp" class="space-y-2"><div v-for="n in 4" :key="n" class="skeleton h-12"></div></div>
      <div v-else class="space-y-5">
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div class="glass-brand rounded-2xl p-4">
            <p class="text-[11px] font-semibold uppercase tracking-wider text-white/80">Kits completos hoy</p>
            <p class="text-4xl font-bold tabular-nums">{{ disp.kits_completos }}</p>
          </div>
          <div class="rounded-2xl bg-white/55 border border-white/80 p-4 md:col-span-2">
            <p class="text-[11px] font-bold uppercase tracking-wider text-slate-400">Limita el siguiente kit</p>
            <p v-if="!disp.limitantes.length" class="text-sm text-slate-500 mt-1">El kit no tiene insumos configurados.</p>
            <ul v-else class="mt-1 space-y-0.5">
              <li v-for="l in disp.limitantes" :key="l.producto_id" class="text-sm">
                <strong class="text-slate-900">{{ l.producto_nombre }}</strong>
                <span class="text-slate-600"> · faltan {{ l.faltan_para_siguiente }} u. para armar el kit {{ disp.kits_completos + 1 }}</span>
              </li>
            </ul>
          </div>
        </div>

        <div class="flex flex-wrap items-end gap-3">
          <div>
            <label class="label" for="kits-solicitados">Kits a preparar</label>
            <input id="kits-solicitados" v-model.number="cantidadKits" type="number" min="1" max="1000" class="input w-32" @change="cargarDisponibilidad" />
          </div>
          <p class="text-sm pb-2" :class="disp.puede_preparar ? 'text-emerald-700' : 'text-amber-700'">
            <component :is="disp.puede_preparar ? CheckCircle2 : AlertTriangle" class="inline w-4 h-4 -mt-0.5" />
            {{ disp.puede_preparar ? `Hay stock para ${cantidadKits} kit(s).` : `Faltan insumos para ${cantidadKits} kit(s).` }}
          </p>
        </div>

        <div class="rounded-2xl border border-white/80 bg-white/40 overflow-x-auto">
          <table class="w-full text-left text-sm">
            <thead class="text-[11px] font-semibold uppercase tracking-wider text-slate-500 border-b border-white/80">
              <tr>
                <th class="px-4 py-2.5">Insumo</th><th class="px-4 py-2.5 text-right">Por kit</th><th class="px-4 py-2.5 text-right">Utilizable</th>
                <th class="px-4 py-2.5 text-right">Alcanza para</th><th class="px-4 py-2.5 text-right">Requerido</th><th class="px-4 py-2.5 text-right">Faltan</th>
                <th class="px-4 py-2.5 text-right">Ya pedido</th><th class="px-4 py-2.5 text-right">A comprar</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-200/50">
              <tr v-for="f in disp.insumos" :key="f.producto_id" :class="f.es_limitante ? 'bg-amber-50/50' : ''">
                <td class="px-4 py-2.5">
                  <p class="font-semibold text-slate-800">{{ f.producto_nombre }} <span v-if="f.es_limitante" class="badge-warning ml-1">limitante</span></p>
                  <p class="text-[11px] text-slate-500">{{ f.proveedor_nombre || 'Sin proveedor habitual' }}</p>
                </td>
                <td class="px-4 py-2.5 text-right tabular-nums">{{ f.cantidad_por_kit }}</td>
                <td class="px-4 py-2.5 text-right tabular-nums">{{ f.stock_utilizable }}</td>
                <td class="px-4 py-2.5 text-right tabular-nums">{{ f.kits_posibles ?? '—' }} kit(s)</td>
                <td class="px-4 py-2.5 text-right tabular-nums">{{ f.requerido }}</td>
                <td class="px-4 py-2.5 text-right tabular-nums font-semibold" :class="f.faltante ? 'text-rose-600' : 'text-slate-400'">{{ f.faltante }}</td>
                <td class="px-4 py-2.5 text-right tabular-nums">{{ f.pedido_pendiente }}</td>
                <td class="px-4 py-2.5 text-right tabular-nums font-bold" :class="f.faltante_neto ? 'text-slate-900' : 'text-slate-400'">{{ f.faltante_neto }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="totalAComprar && sinProveedor.length" class="flex flex-wrap items-center gap-3 rounded-2xl bg-amber-50/70 border border-amber-200/70 px-4 py-3">
          <p class="text-xs text-amber-800 flex-1">Sin proveedor habitual: {{ sinProveedor.join(', ') }}. Elige a quién pedirlos:</p>
          <select v-model="proveedorDefecto" class="input !w-auto">
            <option :value="null">Selecciona proveedor…</option>
            <option v-for="p in store.proveedores" :key="p.id" :value="p.id">{{ p.nombre_fantasia }}</option>
          </select>
        </div>
        <p v-if="errorDisp" class="error-text">{{ errorDisp }}</p>
      </div>
      <template #footer>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <p class="text-xs text-slate-500">Se crea un borrador por proveedor solo con lo que falta, descontando lo ya pedido.</p>
          <div class="flex gap-2">
            <button type="button" class="btn-secondary" @click="dispKit = null">Cerrar</button>
            <button type="button" class="btn-primary" :disabled="!totalAComprar || generandoBorrador || (sinProveedor.length && !proveedorDefecto)" @click="generarBorrador">
              <ShoppingCart class="w-4 h-4" /> {{ generandoBorrador ? 'Creando…' : `Llevar ${totalAComprar} u. a borrador` }}
            </button>
          </div>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Pencil, Trash2, ListChecks, Play, Gauge, CheckCircle2, AlertTriangle, ShoppingCart } from 'lucide-vue-next'
import { useRouter } from 'vue-router'
import { useInventoryStore } from '@/stores/inventoryStore'
import api from '@/api/axios'
import BaseModal from '@/components/ui/BaseModal.vue'
import { useToast } from '@/composables/useToast'
import { useConfirm } from '@/composables/useConfirm'

const store = useInventoryStore()
const { confirmar } = useConfirm()
const toast = useToast()

const filtroBusqueda = ref('')
const modalKitOpen = ref(false)
const editandoKit = ref(false)
const kitIdEditar = ref(null)
const errorForm = ref('')

const formKit = ref({
  nombre: '',
  descripcion: '',
  activo: true
})

const modalInsumosOpen = ref(false)
const kitSeleccionado = ref(null)
const insumoEditandoId = ref(null)
const errorInsumo = ref('')
const formInsumo = ref({
  producto: null,
  cantidad_necesaria: 1
})

onMounted(async () => {
  await Promise.all([
    store.fetchKits(),
    store.fetchProductos()
  ])
})

const kitsFiltrados = computed(() => {
  const q = filtroBusqueda.value.toLowerCase().trim()
  if (!q) return store.kits
  return store.kits.filter(k =>
    (k.nombre || '').toLowerCase().includes(q) ||
    (k.descripcion || '').toLowerCase().includes(q)
  )
})

const insumosKit = computed(() => kitSeleccionado.value?.insumos || [])

const abrirModalKit = (kit = null) => {
  errorForm.value = ''
  if (kit) {
    editandoKit.value = true
    kitIdEditar.value = kit.id
    formKit.value = {
      nombre: kit.nombre,
      descripcion: kit.descripcion || '',
      activo: kit.activo !== false
    }
  } else {
    editandoKit.value = false
    kitIdEditar.value = null
    formKit.value = { nombre: '', descripcion: '', activo: true }
  }
  modalKitOpen.value = true
}

const guardarKit = async () => {
  try {
    errorForm.value = ''
    if (editandoKit.value) {
      await store.actualizarKit(kitIdEditar.value, formKit.value)
    } else {
      await store.crearKit(formKit.value)
    }
    modalKitOpen.value = false
    await store.fetchKits()
  } catch (err) {
    errorForm.value = err.message || 'Error al guardar el kit'
  }
}

const confirmarDesactivar = async (kit) => {
  const ok = await confirmar({ titulo: `¿Desactivar el kit "${kit.nombre}"?`, mensaje: 'Podrás reactivarlo editándolo.', variante: 'danger', textoConfirmar: 'Desactivar' })
  if (!ok) return
  try {
    await store.desactivarKit(kit.id)
    await store.fetchKits()
    toast.success(`Kit "${kit.nombre}" desactivado.`)
  } catch (err) {
    toast.error(err.message || 'Error al desactivar el kit.')
  }
}

const consumirKit = async (kit) => {
  const ok = await confirmar({ titulo: `¿Consumir el kit "${kit.nombre}"?`, mensaje: 'Se descontará stock de todos sus insumos usando FEFO (solo lotes no bloqueados y vigentes).', textoConfirmar: 'Consumir' })
  if (!ok) return
  try {
    const res = await store.consumirKit(kit.id)
    toast.success(res?.message || 'Kit consumido correctamente.')
    await Promise.all([store.fetchKits(), store.fetchProductos()])
  } catch (err) {
    toast.error(err.message || 'Error al consumir el kit.')
  }
}

const abrirModalInsumos = (kit) => {
  kitSeleccionado.value = kit
  insumoEditandoId.value = null
  errorInsumo.value = ''
  formInsumo.value = { producto: null, cantidad_necesaria: 1 }
  modalInsumosOpen.value = true
}

const agregarInsumo = async () => {
  try {
    errorInsumo.value = ''
    if (!formInsumo.value.producto) {
      errorInsumo.value = 'Debes seleccionar un producto.'
      return
    }
    if (insumoEditandoId.value) {
      await store.actualizarInsumoKit(kitSeleccionado.value.id, insumoEditandoId.value, formInsumo.value)
    } else {
      await store.agregarInsumoKit(kitSeleccionado.value.id, formInsumo.value)
    }
    formInsumo.value = { producto: null, cantidad_necesaria: 1 }
    insumoEditandoId.value = null
    await store.fetchKits()
    kitSeleccionado.value = store.kits.find(k => k.id === kitSeleccionado.value.id) || kitSeleccionado.value
  } catch (err) {
    errorInsumo.value = err.message || 'Error al guardar el insumo del kit'
  }
}

const editarInsumo = (ins) => {
  insumoEditandoId.value = ins.id
  formInsumo.value = {
    producto: ins.producto,
    cantidad_necesaria: ins.cantidad_necesaria
  }
}

const eliminarInsumo = async (ins) => {
  if (!(await confirmar({ titulo: '¿Eliminar este insumo del kit?', variante: 'danger', textoConfirmar: 'Eliminar' }))) return
  try {
    errorInsumo.value = ''
    await store.eliminarInsumoKit(kitSeleccionado.value.id, ins.id)
    await store.fetchKits()
    kitSeleccionado.value = store.kits.find(k => k.id === kitSeleccionado.value.id) || kitSeleccionado.value
  } catch (err) {
    errorInsumo.value = err.message || 'Error al eliminar el insumo del kit'
  }
}

// ---- Disponibilidad de kits ----
const router = useRouter()
const dispKit = ref(null)
const disp = ref(null)
const cantidadKits = ref(1)
const errorDisp = ref('')
const proveedorDefecto = ref(null)
const generandoBorrador = ref(false)

const cargarDisponibilidad = async () => {
  errorDisp.value = ''
  cantidadKits.value = Math.max(1, Number(cantidadKits.value) || 1)
  const { data } = await api.get(`kits/${dispKit.value.id}/disponibilidad/`, { params: { cantidad: cantidadKits.value } })
  disp.value = data
}
const abrirDisponibilidad = async (kit) => {
  dispKit.value = kit
  disp.value = null
  cantidadKits.value = 1
  proveedorDefecto.value = null
  if (!store.proveedores.length) store.fetchProveedores()
  await cargarDisponibilidad()
}
const totalAComprar = computed(() => (disp.value?.insumos || []).reduce((a, f) => a + f.faltante_neto, 0))
const sinProveedor = computed(() => (disp.value?.insumos || []).filter(f => f.faltante_neto && !f.proveedor_id).map(f => f.producto_nombre))

const generarBorrador = async () => {
  if (generandoBorrador.value) return
  generandoBorrador.value = true
  errorDisp.value = ''
  try {
    const { data } = await api.post(`kits/${dispKit.value.id}/generar-borrador/`, { cantidad: cantidadKits.value, proveedor: proveedorDefecto.value })
    toast.success(`Borrador(es) creado(s): ${data.ordenes.map(id => `OC-${id}`).join(', ')}`)
    disp.value = data.disponibilidad
    dispKit.value = null
    router.push({ path: '/ordenes-compra', query: { orden: data.ordenes[0] } })
  } catch (err) {
    errorDisp.value = err.response?.data?.error || 'No se pudo crear el borrador.'
  } finally {
    generandoBorrador.value = false
  }
}
</script>
