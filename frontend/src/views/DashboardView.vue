<template>
  <div class="p-6 md:p-8 space-y-8 bg-slate-50 min-h-screen w-full">
    <!-- Encabezado -->
    <div>
      <h1 class="page-title">Panel de Control</h1>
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
        <div class="card p-6 flex items-center justify-between gap-4">
          <div class="min-w-0">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Total Productos</span>
            <p class="text-3xl font-bold text-slate-900 tracking-tight mt-1">{{ totalProductos }}</p>
            <p class="text-xs text-slate-500 mt-1">Insumos activos en catálogo</p>
          </div>
          <div class="icon-box bg-sky-50 text-sky-600 shrink-0">
            <Package class="w-5 h-5" />
          </div>
        </div>

        <div class="card p-6 flex items-center justify-between gap-4">
          <div class="min-w-0">
            <span class="text-xs font-semibold text-amber-600 uppercase tracking-wider">Próximos a Vencer</span>
            <p class="text-3xl font-bold text-amber-600 tracking-tight mt-1">{{ store.resumenAlertas.por_vencer }}</p>
            <p class="text-xs text-slate-500 mt-1">Lotes que expiran pronto</p>
          </div>
          <div class="icon-box bg-amber-50 text-amber-600 shrink-0">
            <Clock class="w-5 h-5" />
          </div>
        </div>

        <div class="card p-6 flex items-center justify-between gap-4">
          <div class="min-w-0">
            <span class="text-xs font-semibold text-rose-600 uppercase tracking-wider">Stock Crítico</span>
            <p class="text-3xl font-bold text-rose-600 tracking-tight mt-1">{{ store.resumenAlertas.stock_critico }}</p>
            <p class="text-xs text-slate-500 mt-1">Insumos bajo el mínimo</p>
          </div>
          <div class="icon-box bg-rose-50 text-rose-600 shrink-0">
            <AlertCircle class="w-5 h-5" />
          </div>
        </div>
      </div>

      <!-- Panel de Alertas Detalladas -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <!-- Stock Crítico -->
        <div class="card p-0 overflow-hidden">
          <div class="flex items-center justify-between px-5 py-4 border-b border-slate-100">
            <div class="flex items-center gap-2">
              <div class="p-2 bg-rose-50 rounded-lg text-rose-600">
                <AlertCircle class="w-4 h-4" />
              </div>
              <div>
                <h2 class="text-sm font-semibold text-slate-800">Stock Crítico</h2>
                <p class="text-xs text-slate-500">Insumos bajo el mínimo requerido</p>
              </div>
            </div>
            <span class="text-xs font-semibold px-2 py-1 rounded-full bg-rose-100 text-rose-700">
              {{ store.resumenAlertas.detalle_stock_critico.length }}
            </span>
          </div>

          <div v-if="store.resumenAlertas.detalle_stock_critico.length === 0">
            <EmptyState
              titulo="Sin stock crítico"
              descripcion="Todos los insumos están por sobre su stock mínimo."
              :icono="CheckCircle2"
            />
          </div>
          <ul v-else class="divide-y divide-slate-100 max-h-80 overflow-y-auto">
            <li
              v-for="p in store.resumenAlertas.detalle_stock_critico"
              :key="p.id"
              class="px-5 py-3 flex items-center justify-between gap-3 hover:bg-slate-50 transition-colors"
            >
              <div class="min-w-0">
                <p class="text-sm font-medium text-slate-800 truncate">{{ p.nombre }}</p>
                <p class="text-xs text-slate-500 truncate">
                  {{ p.categoria_nombre || 'Sin categoría' }}
                  <span v-if="p.proveedor_nombre"> · {{ p.proveedor_nombre }}</span>
                </p>
              </div>
              <div class="text-right flex-shrink-0">
                <p class="text-sm font-semibold text-rose-600">
                  {{ p.stock_total }} / {{ p.stock_minimo }}
                </p>
                <p class="text-xs text-slate-500">Faltan {{ p.faltante }}</p>
              </div>
            </li>
          </ul>
          <div class="px-5 py-3 border-t border-slate-100 bg-slate-50">
            <router-link to="/insumos" class="text-xs font-semibold text-brand-600 hover:text-brand-700">
              Ver todos los insumos →
            </router-link>
          </div>
        </div>

        <!-- Próximos a Vencer -->
        <div class="card p-0 overflow-hidden">
          <div class="flex items-center justify-between px-5 py-4 border-b border-slate-100">
            <div class="flex items-center gap-2">
              <div class="p-2 bg-amber-50 rounded-lg text-amber-600">
                <Clock class="w-4 h-4" />
              </div>
              <div>
                <h2 class="text-sm font-semibold text-slate-800">Próximos a Vencer</h2>
                <p class="text-xs text-slate-500">Lotes que expiran en los próximos 30 días</p>
              </div>
            </div>
            <span class="text-xs font-semibold px-2 py-1 rounded-full bg-amber-100 text-amber-700">
              {{ store.resumenAlertas.detalle_por_vencer.length }}
            </span>
          </div>

          <div v-if="store.resumenAlertas.detalle_por_vencer.length === 0">
            <EmptyState
              titulo="Sin vencimientos próximos"
              descripcion="No hay lotes que expiren en los próximos 30 días."
              :icono="CheckCircle2"
            />
          </div>
          <ul v-else class="divide-y divide-slate-100 max-h-80 overflow-y-auto">
            <li
              v-for="l in store.resumenAlertas.detalle_por_vencer"
              :key="l.id"
              class="px-5 py-3 flex items-center justify-between gap-3 hover:bg-slate-50 transition-colors"
            >
              <div class="min-w-0">
                <p class="text-sm font-medium text-slate-800 truncate">{{ l.producto_nombre }}</p>
                <p class="text-xs text-slate-500 truncate">
                  Lote {{ l.numero_lote }} · {{ l.cantidad_actual }} {{ l.unidad_medida || 'u.' }}
                </p>
              </div>
              <div class="text-right flex-shrink-0">
                <span
                  class="text-xs font-semibold px-2 py-1 rounded-full"
                  :class="badgeVencimiento(l.dias_restantes)"
                >
                  {{ l.dias_restantes }} días
                </span>
                <p class="text-xs text-slate-500 mt-1">{{ formatFecha(l.fecha_vencimiento) }}</p>
              </div>
            </li>
          </ul>
          <div class="px-5 py-3 border-t border-slate-100 bg-slate-50">
            <router-link to="/bi" class="text-xs font-semibold text-brand-600 hover:text-brand-700">
              Ver panel BI →
            </router-link>
          </div>
        </div>
      </div>

      <!-- Top 5 Mayor Rotación -->
      <div class="card p-0 overflow-hidden">
        <div class="flex items-center justify-between px-5 py-4 border-b border-slate-100">
          <div class="flex items-center gap-2">
            <div class="p-2 bg-brand-50 rounded-lg text-brand-600">
              <TrendingUp class="w-4 h-4" />
            </div>
            <div>
              <h2 class="text-sm font-semibold text-slate-800">Top 5 Mayor Rotación</h2>
              <p class="text-xs text-slate-500">Insumos más consumidos en procedimientos</p>
            </div>
          </div>
        </div>

        <div v-if="store.reporteRotacion.length === 0">
          <EmptyState
            titulo="Sin datos de rotación"
            descripcion="Aún no hay consumos registrados para calcular la rotación."
            :icono="BarChart3"
          />
        </div>
        <ul v-else class="divide-y divide-slate-100">
          <li
            v-for="(item, index) in store.reporteRotacion"
            :key="index"
            class="px-5 py-3 flex items-center justify-between hover:bg-slate-50 transition-colors"
          >
            <div class="flex items-center gap-3">
              <span class="w-7 h-7 rounded-full bg-brand-100 text-brand-700 font-bold text-xs flex items-center justify-center">
                {{ index + 1 }}
              </span>
              <span class="font-medium text-slate-800 text-sm">{{ item.producto }}</span>
            </div>
            <span class="text-sm font-semibold text-slate-600">{{ item.total_consumido }} unidades</span>
          </li>
        </ul>
      </div>

      <!-- Lotes ya vencidos con stock -->
      <div v-if="store.resumenAlertas.detalle_vencidos.length > 0" class="card p-0 overflow-hidden border-rose-300">
        <div class="flex items-center justify-between px-5 py-4 border-b border-rose-100 bg-rose-50">
          <div class="flex items-center gap-2">
            <div class="p-2 bg-rose-100 rounded-lg text-rose-700">
              <AlertTriangle class="w-4 h-4" />
            </div>
            <div>
              <h2 class="text-sm font-semibold text-rose-800">Lotes Vencidos con Stock</h2>
              <p class="text-xs text-rose-600">Requieren acción inmediata: retirar o registrar merma</p>
            </div>
          </div>
          <span class="text-xs font-semibold px-2 py-1 rounded-full bg-rose-200 text-rose-800">
            {{ store.resumenAlertas.detalle_vencidos.length }}
          </span>
        </div>
        <ul class="divide-y divide-rose-100 max-h-64 overflow-y-auto">
          <li
            v-for="l in store.resumenAlertas.detalle_vencidos"
            :key="l.id"
            class="px-5 py-3 flex items-center justify-between gap-3 hover:bg-rose-50/50 transition-colors"
          >
            <div class="min-w-0">
              <p class="text-sm font-medium text-slate-800 truncate">{{ l.producto_nombre }}</p>
              <p class="text-xs text-slate-500 truncate">
                Lote {{ l.numero_lote }} · {{ l.cantidad_actual }} {{ l.unidad_medida || 'u.' }}
              </p>
            </div>
            <div class="text-right flex-shrink-0">
              <span class="text-xs font-semibold px-2 py-1 rounded-full bg-rose-100 text-rose-700">
                Vencido hace {{ Math.abs(l.dias_restantes) }} días
              </span>
              <p class="text-xs text-slate-500 mt-1">{{ formatFecha(l.fecha_vencimiento) }}</p>
            </div>
          </li>
        </ul>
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

          <router-link to="/bi" class="card p-5 hover:border-brand-300 hover:shadow-md transition-all group">
            <div class="p-2.5 bg-violet-50 rounded-lg text-violet-600 w-fit mb-3 group-hover:bg-violet-100 transition-colors">
              <FileBarChart class="w-5 h-5" />
            </div>
            <p class="font-semibold text-slate-800 text-sm">Panel BI</p>
            <p class="text-xs text-slate-500 mt-0.5">Métricas y finanzas</p>
          </router-link>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import {
  Package, Clock, AlertCircle, Loader2, ArrowLeftRight, Boxes,
  FileBarChart, CheckCircle2, AlertTriangle, TrendingUp, BarChart3
} from 'lucide-vue-next'
import { useInventoryStore } from '@/stores/inventoryStore'
import EmptyState from '@/components/ui/EmptyState.vue'
import api from '@/api/axios'

const store = useInventoryStore()
const totalProductos = ref(0)

const formatFecha = (fecha) => {
  if (!fecha) return '—'
  const [y, m, d] = fecha.split('-')
  return `${d}/${m}/${y}`
}

const badgeVencimiento = (dias) => {
  if (dias <= 7) return 'bg-rose-100 text-rose-700'
  if (dias <= 15) return 'bg-amber-100 text-amber-700'
  return 'bg-yellow-50 text-yellow-700'
}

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
  store.fetchReportesBI()
  fetchTotalProductos()
})
</script>
