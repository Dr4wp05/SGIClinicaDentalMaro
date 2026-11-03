<template>
  <div class="proveedores-container p-6 bg-slate-50 min-h-screen">
    <!-- Cabecera -->
    <div class="flex justify-between items-center mb-6">
      <div>
        <h1 class="text-2xl font-bold text-slate-800">Gestión de Proveedores</h1>
        <p class="text-slate-500 text-sm">Administración del catálogo de proveedores de la clínica</p>
      </div>
      <button
        @click="abrirModalProveedor()"
        class="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg text-sm font-medium transition flex items-center gap-2 shadow-sm cursor-pointer"
      >
        <span>+</span> Nuevo Proveedor
      </button>
    </div>

    <!-- Barra de Búsqueda -->
    <div class="bg-white p-4 rounded-xl shadow-sm mb-6 flex flex-wrap gap-4 items-center border border-slate-200">
      <input
        v-model="filtroBusqueda"
        type="text"
        placeholder="Buscar por RUT, nombre, contacto o email..."
        class="flex-1 min-w-[250px] border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
      />
    </div>

    <!-- Mensaje de Carga / Error -->
    <div v-if="store.loading && !store.proveedores.length" class="text-center py-10 text-slate-500">Cargando proveedores...</div>
    <div v-else-if="store.error" class="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded mb-4">
      {{ store.error }}
    </div>

    <!-- Tabla de Proveedores -->
    <div v-else class="bg-white rounded-xl shadow-sm overflow-hidden border border-slate-200">
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="bg-slate-100 text-slate-600 text-xs uppercase tracking-wider border-b border-slate-200">
            <th class="py-3 px-4">RUT Empresa</th>
            <th class="py-3 px-4">Nombre Fantasía</th>
            <th class="py-3 px-4">Contacto</th>
            <th class="py-3 px-4">Email</th>
            <th class="py-3 px-4">Teléfono</th>
            <th class="py-3 px-4 text-right">Acciones</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100 text-sm">
          <tr v-for="prov in proveedoresFiltrados" :key="prov.id" class="hover:bg-slate-50 transition">
            <td class="py-3 px-4 font-mono text-xs text-slate-600">{{ prov.rut_empresa }}</td>
            <td class="py-3 px-4 font-semibold text-slate-800">{{ prov.nombre_fantasia }}</td>
            <td class="py-3 px-4 text-slate-600">{{ prov.contacto_nombre || '—' }}</td>
            <td class="py-3 px-4 text-slate-600">{{ prov.email || '—' }}</td>
            <td class="py-3 px-4 text-slate-600">{{ prov.telefono || '—' }}</td>
            <td class="py-3 px-4 text-right flex justify-end gap-2 items-center">
              <button
                @click="abrirModalProveedor(prov)"
                class="bg-amber-100 hover:bg-amber-200 text-amber-700 text-xs px-2 py-1 rounded border border-amber-300 cursor-pointer"
                title="Editar Proveedor"
              >
                <Pencil class="w-3 h-3" />
              </button>
              <button
                @click="confirmarEliminar(prov)"
                class="bg-rose-100 hover:bg-rose-200 text-rose-700 text-xs px-2 py-1 rounded border border-rose-300 cursor-pointer"
                title="Eliminar Proveedor"
              >
                <Trash2 class="w-3 h-3" />
              </button>
            </td>
          </tr>
          <tr v-if="!proveedoresFiltrados.length">
            <td colspan="6" class="py-8 text-center text-slate-400 italic text-sm">
              No se encontraron proveedores registrados.
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- MODAL NUEVO / EDITAR PROVEEDOR -->
    <div v-if="modalProveedorOpen" class="fixed inset-0 bg-black/50 backdrop-blur-sm flex justify-center items-center z-50 p-4">
      <div class="bg-white rounded-xl shadow-xl w-full max-w-lg p-6">
        <h2 class="text-lg font-bold text-slate-800 mb-4">{{ editandoProveedor ? 'Editar Proveedor' : 'Crear Nuevo Proveedor' }}</h2>

        <form @submit.prevent="guardarProveedor" class="space-y-4">
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-600 mb-1">RUT Empresa *</label>
              <input v-model="formProveedor.rut_empresa" type="text" placeholder="EJ: 76.543.210-K" required class="w-full border border-slate-300 rounded px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-600 mb-1">Nombre Fantasía *</label>
              <input v-model="formProveedor.nombre_fantasia" type="text" required class="w-full border border-slate-300 rounded px-3 py-1.5 text-sm" />
            </div>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-600 mb-1">Nombre de Contacto</label>
            <input v-model="formProveedor.contacto_nombre" type="text" class="w-full border border-slate-300 rounded px-3 py-1.5 text-sm" />
          </div>

          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-600 mb-1">Email</label>
              <input v-model="formProveedor.email" type="email" class="w-full border border-slate-300 rounded px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-600 mb-1">Teléfono</label>
              <input v-model="formProveedor.telefono" type="text" placeholder="+56912345678" class="w-full border border-slate-300 rounded px-3 py-1.5 text-sm" />
            </div>
          </div>

          <div v-if="errorForm" class="text-xs text-red-600 bg-red-50 border border-red-200 p-2 rounded">
            {{ errorForm }}
          </div>

          <div class="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <button type="button" @click="modalProveedorOpen = false" class="px-4 py-2 text-sm text-slate-600 hover:bg-slate-100 rounded cursor-pointer">Cancelar</button>
            <button type="submit" :disabled="store.loading" class="px-4 py-2 text-sm bg-blue-600 text-white rounded hover:bg-blue-700 disabled:opacity-50 cursor-pointer">
              {{ store.loading ? 'Guardando...' : (editandoProveedor ? 'Actualizar Proveedor' : 'Guardar Proveedor') }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Pencil, Trash2 } from 'lucide-vue-next'
import { useInventoryStore } from '@/stores/inventoryStore'

const store = useInventoryStore()

const filtroBusqueda = ref('')
const modalProveedorOpen = ref(false)
const editandoProveedor = ref(false)
const proveedorIdEditar = ref(null)
const errorForm = ref('')

const formProveedor = ref({
  rut_empresa: '',
  nombre_fantasia: '',
  contacto_nombre: '',
  email: '',
  telefono: ''
})

onMounted(async () => {
  await store.fetchProveedores()
})

const proveedoresFiltrados = computed(() => {
  const q = filtroBusqueda.value.toLowerCase().trim()
  if (!q) return store.proveedores
  return store.proveedores.filter(p =>
    (p.rut_empresa || '').toLowerCase().includes(q) ||
    (p.nombre_fantasia || '').toLowerCase().includes(q) ||
    (p.contacto_nombre || '').toLowerCase().includes(q) ||
    (p.email || '').toLowerCase().includes(q)
  )
})

const abrirModalProveedor = (prov = null) => {
  errorForm.value = ''
  if (prov) {
    editandoProveedor.value = true
    proveedorIdEditar.value = prov.id
    formProveedor.value = {
      rut_empresa: prov.rut_empresa,
      nombre_fantasia: prov.nombre_fantasia,
      contacto_nombre: prov.contacto_nombre || '',
      email: prov.email || '',
      telefono: prov.telefono || ''
    }
  } else {
    editandoProveedor.value = false
    proveedorIdEditar.value = null
    formProveedor.value = {
      rut_empresa: '',
      nombre_fantasia: '',
      contacto_nombre: '',
      email: '',
      telefono: ''
    }
  }
  modalProveedorOpen.value = true
}

const guardarProveedor = async () => {
  try {
    errorForm.value = ''
    if (editandoProveedor.value) {
      await store.actualizarProveedor(proveedorIdEditar.value, formProveedor.value)
    } else {
      await store.crearProveedor(formProveedor.value)
    }
    modalProveedorOpen.value = false
  } catch (err) {
    errorForm.value = err.message || 'Error al guardar el proveedor'
  }
}

const confirmarEliminar = async (prov) => {
  if (confirm(`¿Estás seguro que deseas eliminar el proveedor "${prov.nombre_fantasia}"? Esta acción no se puede deshacer.`)) {
    try {
      await store.eliminarProveedor(prov.id)
    } catch (err) {
      alert(err.message || 'Error al eliminar el proveedor.')
    }
  }
}
</script>
