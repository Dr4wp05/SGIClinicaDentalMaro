<template>
  <div class="kits-container p-6 md:p-8 bg-slate-50 min-h-screen">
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
          <tr class="bg-slate-50 text-slate-500 text-xs font-semibold uppercase tracking-wider border-b border-slate-200">
            <th class="py-3 px-4">Nombre</th>
            <th class="py-3 px-4">Descripción</th>
            <th class="py-3 px-4">Insumos</th>
            <th class="py-3 px-4">Estado</th>
            <th class="py-3 px-4 text-right">Acciones</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100 text-sm">
          <tr v-for="kit in kitsFiltrados" :key="kit.id" class="hover:bg-slate-50/60 transition-colors">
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
                  @click="abrirModalInsumos(kit)"
                  class="bg-sky-100 hover:bg-sky-200 text-sky-700 text-xs px-2 py-1 rounded border border-sky-300 cursor-pointer"
                  title="Gestionar Insumos"
                >
                  <ListChecks class="w-3 h-3" />
                </button>
                <button
                  @click="consumirKit(kit)"
                  :disabled="!kit.activo"
                  class="bg-emerald-100 hover:bg-emerald-200 text-emerald-700 text-xs px-2 py-1 rounded border border-emerald-300 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                  title="Consumir Kit (FEFO)"
                >
                  <Play class="w-3 h-3" />
                </button>
                <button
                  @click="abrirModalKit(kit)"
                  class="bg-amber-100 hover:bg-amber-200 text-amber-700 text-xs px-2 py-1 rounded border border-amber-300 cursor-pointer"
                  title="Editar Kit"
                >
                  <Pencil class="w-3 h-3" />
                </button>
                <button
                  v-if="kit.activo"
                  @click="confirmarDesactivar(kit)"
                  class="bg-rose-100 hover:bg-rose-200 text-rose-700 text-xs px-2 py-1 rounded border border-rose-300 cursor-pointer"
                  title="Desactivar Kit"
                >
                  <Trash2 class="w-3 h-3" />
                </button>
              </div>
            </td>
          </tr>
          <tr v-if="!kitsFiltrados.length">
            <td colspan="5" class="py-8 text-center text-slate-400 italic text-sm">
              No se encontraron kits registrados.
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- MODAL NUEVO / EDITAR KIT -->
    <div v-if="modalKitOpen" class="fixed inset-0 bg-slate-900/50 backdrop-blur-sm flex justify-center items-center z-50 p-4">
      <div class="bg-white rounded-2xl shadow-2xl w-full max-w-lg p-6">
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

          <div class="flex justify-end gap-3 pt-5 border-t border-slate-100">
            <button type="button" @click="modalKitOpen = false" class="btn-secondary">Cancelar</button>
            <button type="submit" :disabled="store.loading" class="btn-primary">
              {{ store.loading ? 'Guardando...' : (editandoKit ? 'Actualizar Kit' : 'Guardar Kit') }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- MODAL GESTIÓN DE INSUMOS DEL KIT -->
    <div v-if="modalInsumosOpen" class="fixed inset-0 bg-slate-900/50 backdrop-blur-sm flex justify-center items-center z-50 p-4">
      <div class="bg-white rounded-2xl shadow-2xl w-full max-w-3xl p-6 max-h-[90vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <div>
            <h2 class="text-lg font-bold text-slate-900">Insumos del Kit</h2>
            <p class="text-xs text-slate-500">{{ kitSeleccionado?.nombre }}</p>
          </div>
          <button @click="modalInsumosOpen = false" class="text-slate-400 hover:text-slate-700 cursor-pointer p-1 rounded-lg hover:bg-slate-100">✕</button>
        </div>

        <!-- Formulario agregar insumo -->
        <form @submit.prevent="agregarInsumo" class="bg-slate-50 border border-slate-200 rounded-xl p-4 mb-4 grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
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
          <tbody class="divide-y divide-slate-100 text-sm">
            <tr v-for="ins in insumosKit" :key="ins.id" class="hover:bg-slate-50">
              <td class="py-2 px-3 text-slate-800">{{ ins.producto_nombre || ins.producto }}</td>
              <td class="py-2 px-3 text-slate-600">{{ ins.cantidad_necesaria }}</td>
              <td class="py-2 px-3 text-right">
                <div class="flex justify-end gap-2">
                  <button
                    @click="editarInsumo(ins)"
                    class="bg-amber-50 hover:bg-amber-100 text-amber-700 text-xs px-2 py-1 rounded-lg border border-amber-200 cursor-pointer transition-colors"
                    title="Editar"
                  >
                    <Pencil class="w-3 h-3" />
                  </button>
                  <button
                    @click="eliminarInsumo(ins)"
                    class="bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs px-2 py-1 rounded-lg border border-rose-200 cursor-pointer transition-colors"
                    title="Eliminar"
                  >
                    <Trash2 class="w-3 h-3" />
                  </button>
                </div>
              </td>
            </tr>
            <tr v-if="!insumosKit.length">
              <td colspan="3" class="py-6 text-center text-slate-400 italic text-sm">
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
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Pencil, Trash2, ListChecks, Play } from 'lucide-vue-next'
import { useInventoryStore } from '@/stores/inventoryStore'

const store = useInventoryStore()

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
  if (confirm(`¿Desactivar el kit "${kit.nombre}"? Podrás reactivarlo editándolo.`)) {
    try {
      await store.desactivarKit(kit.id)
      await store.fetchKits()
    } catch (err) {
      alert(err.message || 'Error al desactivar el kit.')
    }
  }
}

const consumirKit = async (kit) => {
  if (!confirm(`¿Consumir el kit "${kit.nombre}"? Se descontará stock de todos sus insumos usando FEFO.`)) return
  try {
    const res = await store.consumirKit(kit.id)
    alert(res?.message || 'Kit consumido correctamente.')
    await Promise.all([store.fetchKits(), store.fetchProductos()])
  } catch (err) {
    alert(err.message || 'Error al consumir el kit.')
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
  if (!confirm('¿Eliminar este insumo del kit?')) return
  try {
    errorInsumo.value = ''
    await store.eliminarInsumoKit(kitSeleccionado.value.id, ins.id)
    await store.fetchKits()
    kitSeleccionado.value = store.kits.find(k => k.id === kitSeleccionado.value.id) || kitSeleccionado.value
  } catch (err) {
    errorInsumo.value = err.message || 'Error al eliminar el insumo del kit'
  }
}
</script>
