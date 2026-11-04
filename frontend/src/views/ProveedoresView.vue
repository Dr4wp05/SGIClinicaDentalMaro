<template>
  <div class="p-6 md:p-8 bg-slate-50 min-h-screen">
    <!-- Cabecera -->
    <div class="flex flex-col md:flex-row md:justify-between md:items-center gap-4 mb-6">
      <div>
        <h1 class="text-xl font-bold text-slate-900 tracking-tight">Gestión de Proveedores</h1>
        <p class="text-sm text-slate-500 mt-1">Administración del catálogo de proveedores de la clínica</p>
      </div>
      <button @click="abrirModalProveedor()" class="btn-primary">
        <Plus class="w-4 h-4" />
        Nuevo Proveedor
      </button>
    </div>

    <!-- Barra de Búsqueda -->
    <div class="card p-4 mb-6">
      <div class="relative">
        <Search class="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
        <input
          v-model="filtroBusqueda"
          type="text"
          placeholder="Buscar por RUT, nombre, contacto o email..."
          class="input pl-9"
        />
      </div>
    </div>

    <!-- Mensaje de Carga / Error -->
    <div v-if="store.loading && !store.proveedores.length" class="flex items-center gap-3 text-slate-500 text-sm py-10 justify-center">
      <Loader2 class="w-4 h-4 animate-spin" />
      Cargando proveedores...
    </div>
    <div v-else-if="store.error" class="flex items-start gap-2 bg-rose-50 border border-rose-200 text-rose-700 px-4 py-3 rounded-xl mb-4 text-sm">
      <AlertCircle class="w-5 h-5 flex-shrink-0 mt-0.5" />
      <span>{{ store.error }}</span>
    </div>

    <!-- Tabla de Proveedores -->
    <div v-else class="card overflow-hidden">
      <table class="table">
        <thead>
          <tr>
            <th>RUT Empresa</th>
            <th>Nombre Fantasía</th>
            <th>Contacto</th>
            <th>Email</th>
            <th>Teléfono</th>
            <th class="text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="prov in proveedoresFiltrados" :key="prov.id">
            <td class="font-mono text-xs text-slate-600">{{ prov.rut_empresa }}</td>
            <td class="font-semibold text-slate-800">{{ prov.nombre_fantasia }}</td>
            <td class="text-slate-600">{{ prov.contacto_nombre || '—' }}</td>
            <td class="text-slate-600">{{ prov.email || '—' }}</td>
            <td class="text-slate-600">{{ prov.telefono || '—' }}</td>
            <td>
              <div class="flex justify-end gap-2">
                <button
                  @click="abrirModalProveedor(prov)"
                  class="btn-sm bg-amber-50 hover:bg-amber-100 text-amber-700 border border-amber-200 rounded-md cursor-pointer inline-flex items-center"
                  title="Editar Proveedor"
                >
                  <Pencil class="w-3.5 h-3.5" />
                </button>
                <button
                  @click="confirmarEliminar(prov)"
                  class="btn-sm bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 rounded-md cursor-pointer inline-flex items-center"
                  title="Eliminar Proveedor"
                >
                  <Trash2 class="w-3.5 h-3.5" />
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>

      <EmptyState
        v-if="!proveedoresFiltrados.length"
        :icono="Truck"
        titulo="Sin proveedores registrados"
        descripcion="Aún no hay proveedores en el sistema. Agrega el primero para empezar a gestionar tus compras."
      >
        <button @click="abrirModalProveedor()" class="btn-primary mt-4">
          <Plus class="w-4 h-4" />
          Agregar primer proveedor
        </button>
      </EmptyState>
    </div>

    <!-- MODAL NUEVO / EDITAR PROVEEDOR -->
    <BaseModal
      :visible="modalProveedorOpen"
      :titulo="editandoProveedor ? 'Editar Proveedor' : 'Nuevo Proveedor'"
      subtitulo="Completa los datos del proveedor"
      @cerrar="modalProveedorOpen = false"
    >
      <form @submit.prevent="guardarProveedor" class="space-y-4">
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label class="label">RUT Empresa *</label>
            <input v-model="formProveedor.rut_empresa" type="text" placeholder="Ej: 76.543.210-K" required class="input" />
          </div>
          <div>
            <label class="label">Nombre Fantasía *</label>
            <input v-model="formProveedor.nombre_fantasia" type="text" placeholder="Ej: Dental Supply SpA" required class="input" />
          </div>
        </div>

        <div>
          <label class="label">Nombre de Contacto</label>
          <input v-model="formProveedor.contacto_nombre" type="text" placeholder="Ej: Juan Pérez" class="input" />
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label class="label">Email</label>
            <input v-model="formProveedor.email" type="email" placeholder="contacto@proveedor.cl" class="input" />
          </div>
          <div>
            <label class="label">Teléfono</label>
            <input v-model="formProveedor.telefono" type="text" placeholder="+56 9 1234 5678" class="input" />
          </div>
        </div>

        <div v-if="errorForm" class="flex items-start gap-2 text-sm text-rose-700 bg-rose-50 border border-rose-200 p-3 rounded-lg">
          <AlertCircle class="w-4 h-4 flex-shrink-0 mt-0.5" />
          <span>{{ errorForm }}</span>
        </div>
      </form>

      <template #footer>
        <div class="flex justify-end gap-3">
          <button type="button" @click="modalProveedorOpen = false" class="btn-secondary">Cancelar</button>
          <button type="button" @click="guardarProveedor" :disabled="store.loading" class="btn-primary">
            {{ store.loading ? 'Guardando...' : (editandoProveedor ? 'Actualizar Proveedor' : 'Guardar Proveedor') }}
          </button>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Pencil, Trash2, Plus, Search, Loader2, AlertCircle, Truck } from 'lucide-vue-next'
import { useInventoryStore } from '@/stores/inventoryStore'
import { useToast } from '@/composables/useToast'
import { useConfirm } from '@/composables/useConfirm'
import BaseModal from '@/components/ui/BaseModal.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

const store = useInventoryStore()
const toast = useToast()
const { confirmar } = useConfirm()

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
      toast.success('Proveedor actualizado correctamente.')
    } else {
      await store.crearProveedor(formProveedor.value)
      toast.success('Proveedor creado correctamente.')
    }
    modalProveedorOpen.value = false
  } catch (err) {
    errorForm.value = err.message || 'No pudimos guardar el proveedor. Revisa los datos e intenta nuevamente.'
  }
}

const confirmarEliminar = async (prov) => {
  const ok = await confirmar({
    titulo: 'Eliminar proveedor',
    mensaje: `¿Estás seguro que deseas eliminar a "${prov.nombre_fantasia}"? Esta acción no se puede deshacer.`,
    textoConfirmar: 'Sí, eliminar',
    variante: 'danger',
  })
  if (!ok) return
  try {
    await store.eliminarProveedor(prov.id)
    toast.success('Proveedor eliminado.')
  } catch (err) {
    toast.error(err.message || 'No pudimos eliminar el proveedor.')
  }
}
</script>
