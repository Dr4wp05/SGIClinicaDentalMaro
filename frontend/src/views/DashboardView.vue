<template>
  <div class="p-6 md:p-8 space-y-8 bg-slate-50 min-h-screen w-full">
    <!-- Encabezado -->
    <div>
      <h1 class="page-title">Resumen de Inventario</h1>
      <p class="page-subtitle">Estado del stock en tiempo real · Clínica Dental Maró</p>
    </div>

    <!-- Indicador de carga -->
    <div v-if="store.loading" class="flex items-center gap-3 text-slate-500 text-sm">
      <Loader2 class="w-4 h-4 animate-spin" />
      Cargando métricas en tiempo real...
    </div>

    <!-- Mensaje de error -->
    <div v-else-if="store.error" class="flex items-start gap-2 p-4 bg-rose-50 text-rose-700 rounded-xl text-sm border border-rose-200">
      <AlertCircle class="w-5 h-5 flex-shrink-0 mt-0.5" />
      <span>{{ store.error }}</span>
    </div>

    <template v-else>
      <!-- Tarjetas de Métricas -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div class="card p-6 flex items-center justify-between">
          <div>
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Total Productos</span>
            <p class="text-3xl font-extrabold text-slate-900 mt-1">{{ totalProductos }}</p>
            <p class="text-xs text-slate-400 mt-1">Insumos activos en catálogo</p>
          </div>
          <div class="p-3 bg-brand-50 rounded-xl text-brand-600">
            <Package class="w-6 h-6" />
          </div>
        </div>

        <div class="card p-6 flex items-center justify-between border-amber-200">
          <div>
            <span class="text-xs font-semibold text-amber-600 uppercase tracking-wider">Próximos a Vencer</span>
            <p class="text-3xl font-extrabold text-amber-600 mt-1">{{ store.resumenAlertas.por_vencer }}</p>
            <p class="text-xs text-slate-400 mt-1">Lotes que expiran pronto</p>
          </div>
          <div class="p-3 bg-amber-50 rounded-xl text-amber-600">
            <Clock class="w-6 h-6" />
          </div>
        </div>

        <div class="card p-6 flex items-center justify-between border-rose-200">
          <div>
            <span class="text-xs font-semibold text-rose-600 uppercase tracking-wider">Stock Crítico</span>
            <p class="text-3xl font-extrabold text-rose-600 mt-1">{{ store.resumenAlertas.stock_critico }}</p>
            <p class="text-xs text-slate-400 mt-1">Insumos bajo el mínimo</p>
          </div>
          <div class="p-3 bg-rose-50 rounded-xl text-rose-600">
            <AlertCircle class="w-6 h-6" />
          </div>
        </div>
      </div>

      <!-- Accesos rápidos -->
      <div>
        <h2 class="text-sm font-semibold text-slate-700 uppercase tracking-wider mb-3">Acciones rápidas</h2>
        <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
          <router-link to="/insumos" class="card p-5 hover:border-brand-300 hover:shadow-md transition-all group">
            <div class="p-2.5 bg-brand-50 rounded-lg text-brand-600 w-fit mb-3 group-hover:bg-brand-100 transition-colors">
              <Package class="w-5 h-5" />
            </div>
            <p class="font-semibold text-slate-800 text-sm">Ver Insumos</p>
            <p class="text-xs text-slate-500 mt-0.5">Catálogo y lotes</p>
          </router-link>

          <router-link to="/movimientos" class="card p-5 hover:border-brand-300 hover:shadow-md transition-all group">
            <div class="p-2.5 bg-sky-50 rounded-lg text-sky-600 w-fit mb-3 group-hover:bg-sky-100 transition-colors">
              <ArrowLeftRight class="w-5 h-5" />
            </div>
            <p class="font-semibold text-slate-800 text-sm">Movimientos</p>
            <p class="text-xs text-slate-500 mt-0.5">Entradas y salidas</p>
          </router-link>

          <router-link to="/kits" class="card p-5 hover:border-brand-300 hover:shadow-md transition-all group">
            <div class="p-2.5 bg-emerald-50 rounded-lg text-emerald-600 w-fit mb-3 group-hover:bg-emerald-100 transition-colors">
              <Boxes class="w-5 h-5" />
            </div>
            <p class="font-semibold text-slate-800 text-sm">Kits Quirúrgicos</p>
            <p class="text-xs text-slate-500 mt-0.5">Armado y consumo</p>
          </router-link>

          <router-link to="/reportes" class="card p-5 hover:border-brand-300 hover:shadow-md transition-all group">
            <div class="p-2.5 bg-violet-50 rounded-lg text-violet-600 w-fit mb-3 group-hover:bg-violet-100 transition-colors">
              <FileBarChart class="w-5 h-5" />
            </div>
            <p class="font-semibold text-slate-800 text-sm">Reportes</p>
            <p class="text-xs text-slate-500 mt-0.5">Métricas y BI</p>
          </router-link>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Package, Clock, AlertCircle, Loader2, ArrowLeftRight, Boxes, FileBarChart } from 'lucide-vue-next'
import { useInventoryStore } from '@/stores/inventoryStore'
import api from '@/api/axios'

const store = useInventoryStore()
const totalProductos = ref(0)

const fetchTotalProductos = async () => {
  try {
    const response = await api.get('productos/')
    // Si la API usa paginación devuelve count, si no, se usa la longitud del arreglo
    totalProductos.value = response.data.count ?? response.data.length
  } catch (err) {
    console.error('Error al obtener el total de productos:', err)
  }
}

onMounted(() => {
  store.cargarDashboard()
  fetchTotalProductos()
})
</script>
