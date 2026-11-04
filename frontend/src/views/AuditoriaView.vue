<template>
  <div class="p-8 space-y-6 bg-slate-50 min-h-screen w-full">
    <!-- Header -->
    <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
      <div>
        <h1 class="text-xl font-bold text-slate-900 tracking-tight">Auditoría del Sistema</h1>
        <p class="text-sm text-slate-500 mt-1">Registro unificado de toda la actividad - Clínica Dental Maró</p>
      </div>
      <button
        @click="exportarExcel"
        :disabled="exportando"
        class="inline-flex items-center justify-center gap-2 px-4 py-2 bg-gradient-to-b from-brand-500 to-brand-600 hover:from-brand-600 hover:to-brand-700 text-white rounded-lg font-medium text-sm transition-all shadow-sm hover:shadow-md cursor-pointer disabled:opacity-50"
      >
        <Download class="w-4 h-4" />
        {{ exportando ? 'Exportando...' : 'Exportar Excel' }}
      </button>
    </div>

    <!-- Filtros -->
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 space-y-3">
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
        <div class="lg:col-span-2">
          <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Buscar</label>
          <div class="relative">
            <Search class="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              v-model="filtros.q"
              @input="debouncedFetch"
              type="text"
              placeholder="Usuario, acción, detalle, IP..."
              class="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Categoría</label>
          <select
            v-model="filtros.categoria"
            @change="fetchLogs(1)"
            class="w-full text-sm border border-slate-300 rounded-lg p-2 focus:ring-2 focus:ring-teal-500 focus:outline-none bg-white"
          >
            <option value="">Todas</option>
            <option v-for="c in categorias" :key="c.value" :value="c.value">{{ c.label }}</option>
          </select>
        </div>

        <div>
          <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Resultado</label>
          <select
            v-model="filtros.resultado"
            @change="fetchLogs(1)"
            class="w-full text-sm border border-slate-300 rounded-lg p-2 focus:ring-2 focus:ring-teal-500 focus:outline-none bg-white"
          >
            <option value="">Todos</option>
            <option value="EXITO">Éxito</option>
            <option value="ERROR">Error</option>
          </select>
        </div>

        <div>
          <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Desde</label>
          <input
            v-model="filtros.desde"
            @change="fetchLogs(1)"
            type="date"
            class="w-full text-sm border border-slate-300 rounded-lg p-2 focus:ring-2 focus:ring-teal-500 focus:outline-none"
          />
        </div>

        <div>
          <label class="block text-xs font-semibold text-slate-600 uppercase mb-1">Hasta</label>
          <input
            v-model="filtros.hasta"
            @change="fetchLogs(1)"
            type="date"
            class="w-full text-sm border border-slate-300 rounded-lg p-2 focus:ring-2 focus:ring-teal-500 focus:outline-none"
          />
        </div>

        <div class="flex items-end">
          <button
            @click="limpiarFiltros"
            class="w-full px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 rounded-lg border border-slate-300 transition-colors cursor-pointer"
          >
            Limpiar filtros
          </button>
        </div>
      </div>
    </div>

    <!-- Tabla -->
    <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
      <div v-if="loading" class="p-8 text-center text-slate-500 text-sm">Cargando registros...</div>
      <div v-else class="overflow-x-auto">
        <table class="w-full text-left text-sm text-slate-600">
          <thead class="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase text-xs tracking-wider">
            <tr>
              <th class="px-4 py-3">Fecha y Hora</th>
              <th class="px-4 py-3">Categoría</th>
              <th class="px-4 py-3">Acción</th>
              <th class="px-4 py-3">Usuario</th>
              <th class="px-4 py-3">Detalle</th>
              <th class="px-4 py-3">Resultado</th>
              <th class="px-4 py-3">IP</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="log in logs" :key="log.id" class="hover:bg-slate-50/50 transition-colors">
              <td class="px-4 py-3 text-xs font-mono text-slate-500 whitespace-nowrap">
                {{ formatearFecha(log.fecha_hora) }}
              </td>
              <td class="px-4 py-3">
                <span :class="badgeCategoria(log.categoria)" class="px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase">
                  {{ log.categoria }}
                </span>
              </td>
              <td class="px-4 py-3 font-semibold text-slate-800 text-xs">{{ log.accion }}</td>
              <td class="px-4 py-3 text-xs">
                <div class="flex flex-col">
                  <span class="font-semibold text-slate-800">{{ log.usuario_nombre || 'Sistema' }}</span>
                  <span class="text-[10px] text-slate-500 uppercase">{{ log.usuario_rol || 'N/A' }}</span>
                </div>
              </td>
              <td class="px-4 py-3 text-xs text-slate-600 max-w-md truncate" :title="log.detalle">
                {{ log.detalle || '—' }}
              </td>
              <td class="px-4 py-3">
                <span :class="log.resultado === 'ERROR' ? 'bg-rose-100 text-rose-800' : 'bg-emerald-100 text-emerald-800'" class="px-2 py-0.5 rounded-full text-[10px] font-semibold">
                  {{ log.resultado }}
                </span>
              </td>
              <td class="px-4 py-3 text-xs font-mono text-slate-500">{{ log.ip || '—' }}</td>
            </tr>
            <tr v-if="logs.length === 0">
              <td colspan="7" class="px-4 py-8 text-center text-slate-400">
                No hay registros que coincidan con los filtros.
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Paginación -->
      <div v-if="totalPaginas > 1" class="flex items-center justify-between px-4 py-3 border-t border-slate-200 bg-slate-50">
        <p class="text-xs text-slate-500">
          Página {{ pagina }} de {{ totalPaginas }} — {{ totalRegistros }} registros
        </p>
        <div class="flex gap-2">
          <button
            @click="fetchLogs(pagina - 1)"
            :disabled="pagina <= 1"
            class="px-3 py-1.5 text-xs font-medium border border-slate-300 rounded-lg hover:bg-white disabled:opacity-40 cursor-pointer"
          >
            Anterior
          </button>
          <button
            @click="fetchLogs(pagina + 1)"
            :disabled="pagina >= totalPaginas"
            class="px-3 py-1.5 text-xs font-medium border border-slate-300 rounded-lg hover:bg-white disabled:opacity-40 cursor-pointer"
          >
            Siguiente
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Search, Download } from 'lucide-vue-next'
import api from '@/api/axios'
import { useToast } from '@/composables/useToast'

const toast = useToast()

const categorias = [
  { value: 'INVENTARIO', label: 'Inventario' },
  { value: 'AUTENTICACION', label: 'Autenticación' },
  { value: 'MONITOREO', label: 'Monitoreo' },
  { value: 'ADMINISTRACION', label: 'Administración' },
  { value: 'SISTEMA', label: 'Sistema' },
]

const filtros = ref({
  q: '',
  categoria: '',
  resultado: '',
  desde: '',
  hasta: '',
})

const logs = ref([])
const loading = ref(false)
const exportando = ref(false)
const pagina = ref(1)
const totalPaginas = ref(1)
const totalRegistros = ref(0)

let debounceTimer = null
const debouncedFetch = () => {
  clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => fetchLogs(1), 400)
}

const construirParams = () => {
  const params = { page: pagina.value }
  if (filtros.value.q) params.search = filtros.value.q
  if (filtros.value.categoria) params.categoria = filtros.value.categoria
  if (filtros.value.resultado) params.resultado = filtros.value.resultado
  if (filtros.value.desde) params.desde = filtros.value.desde
  if (filtros.value.hasta) params.hasta = filtros.value.hasta
  return params
}

const fetchLogs = async (nuevaPagina = pagina.value) => {
  pagina.value = nuevaPagina
  loading.value = true
  try {
    const { data } = await api.get('auditoria/', { params: construirParams() })
    logs.value = data.results || data
    totalRegistros.value = data.count ?? logs.value.length
    // El backend usa PAGE_SIZE=50 por defecto (DRF). Si cambia, ajustar aquí.
    const pageSize = 50
    totalPaginas.value = data.count ? Math.ceil(data.count / pageSize) : 1
  } catch (err) {
    console.error('Error al cargar auditoría:', err)
    toast.error('No se pudo cargar la auditoría.')
  } finally {
    loading.value = false
  }
}

const limpiarFiltros = () => {
  filtros.value = { q: '', categoria: '', resultado: '', desde: '', hasta: '' }
  fetchLogs(1)
}

const exportarExcel = async () => {
  exportando.value = true
  try {
    const params = construirParams()
    delete params.page
    const response = await api.get('auditoria/exportar/', { params, responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([response.data]))
    const a = document.createElement('a')
    a.href = url
    a.download = `auditoria_${new Date().toISOString().slice(0, 10)}.xlsx`
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.URL.revokeObjectURL(url)
  } catch (err) {
    console.error('Error al exportar:', err)
    toast.error('No se pudo exportar la auditoría.')
  } finally {
    exportando.value = false
  }
}

const formatearFecha = (str) => {
  if (!str) return '—'
  return new Date(str).toLocaleString('es-CL', {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit', second: '2-digit'
  })
}

const badgeCategoria = (cat) => {
  switch (cat) {
    case 'INVENTARIO': return 'bg-teal-100 text-teal-800'
    case 'AUTENTICACION': return 'bg-indigo-100 text-indigo-800'
    case 'MONITOREO': return 'bg-sky-100 text-sky-800'
    case 'ADMINISTRACION': return 'bg-amber-100 text-amber-800'
    default: return 'bg-slate-100 text-slate-800'
  }
}

onMounted(() => fetchLogs(1))
</script>
