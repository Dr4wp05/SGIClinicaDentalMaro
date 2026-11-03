<template>
  <div class="p-6 md:p-8 max-w-7xl mx-auto space-y-8">
    <div>
      <h1 class="page-title">Reportes de Inventario</h1>
      <p class="page-subtitle">Métricas financieras, pérdidas por merma y rotación de productos</p>
    </div>

    <!-- Carga inicial -->
    <div v-if="store.loading" class="flex items-center justify-center gap-3 py-12 text-slate-500 text-sm">
      <Loader2 class="w-4 h-4 animate-spin" />
      Cargando reporte de inventario...
    </div>

    <template v-else>
      <!-- KPIs Financieros -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div class="card p-6 space-y-2">
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Capital Inmovilizado</p>
            <div class="p-2 bg-brand-50 rounded-lg text-brand-600">
              <Wallet class="w-4 h-4" />
            </div>
          </div>
          <p class="text-3xl font-bold text-slate-900">${{ formatoMoneda(store.reporteFinanciero.capital_inmovilizado) }}</p>
          <p class="text-xs text-slate-400">Valor actual en bodega sobre {{ store.reporteFinanciero.total_lotes_activos }} lotes activos</p>
        </div>

        <div class="card p-6 space-y-2">
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Pérdidas por Merma</p>
            <div class="p-2 bg-rose-50 rounded-lg text-rose-600">
              <TrendingDown class="w-4 h-4" />
            </div>
          </div>
          <p class="text-3xl font-bold text-rose-600">${{ formatoMoneda(store.reporteFinanciero.perdida_mermas) }}</p>
          <p class="text-xs text-slate-400">Costo total por desperdicios y vencimientos</p>
        </div>

        <div class="card p-6 space-y-2">
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Eficiencia de Inventario</p>
            <div class="p-2 bg-emerald-50 rounded-lg text-emerald-600">
              <TrendingUp class="w-4 h-4" />
            </div>
          </div>
          <p class="text-3xl font-bold text-emerald-600">{{ calcularEficiencia }}%</p>
          <p class="text-xs text-slate-400">Relación de capital activo vs pérdidas acumuladas</p>
        </div>
      </div>

      <!-- Tableros Secundarios -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        
        <!-- Top Rotación de Insumos -->
        <div class="card overflow-hidden flex flex-col h-full">
          <div class="card-header">
            <h2 class="font-bold text-slate-800 text-base">Top 5 Mayor Rotación (Consumo)</h2>
          </div>

          <EmptyState
            v-if="store.reporteRotacion.length === 0"
            :icono="BarChart3"
            titulo="Sin datos de rotación"
            descripcion="Aún no hay consumos registrados para calcular la rotación de insumos."
          />

          <div v-else class="divide-y divide-slate-100 flex-grow">
            <div v-for="(item, index) in store.reporteRotacion" :key="index" class="p-4 flex items-center justify-between hover:bg-slate-50 transition-colors">
              <div class="flex items-center gap-3">
                <span class="w-7 h-7 rounded-full bg-brand-100 text-brand-700 font-bold text-xs flex items-center justify-center">
                  {{ index + 1 }}
                </span>
                <span class="font-medium text-slate-800 text-sm">{{ item.producto }}</span>
              </div>
              <span class="text-sm font-semibold text-slate-600">{{ item.total_consumido }} unidades</span>
            </div>
          </div>
        </div>

        <!-- Proyección de Vencimientos -->
        <div class="card overflow-hidden flex flex-col h-full">
          <div class="card-header flex justify-between items-center">
            <h2 class="font-bold text-slate-800 text-base">Próximos a Vencer (30 días)</h2>
            <span class="badge-warning">
              {{ store.alertasVencimientos.length }} Lotes
            </span>
          </div>

          <EmptyState
            v-if="store.alertasVencimientos.length === 0"
            :icono="CalendarCheck"
            titulo="Todo en orden"
            descripcion="No hay insumos próximos a vencer en los siguientes 30 días."
          />

          <div v-else class="divide-y divide-slate-100 flex-grow max-h-80 overflow-y-auto">
            <div v-for="lote in store.alertasVencimientos" :key="lote.id" class="p-4 flex items-center justify-between hover:bg-slate-50 transition-colors">
              <div class="flex items-center gap-3">
                <div class="w-2 h-2 rounded-full bg-amber-500"></div>
                <div>
                  <p class="font-medium text-slate-800 text-sm">{{ lote.producto_nombre }}</p>
                  <p class="text-xs text-slate-500 font-mono">Lote: {{ lote.numero_lote }}</p>
                </div>
              </div>
              <div class="text-right">
                <p class="text-sm font-semibold text-slate-700">{{ lote.cantidad_actual }} un.</p>
                <p class="text-xs text-amber-600 font-medium">Vence: {{ formatoFecha(lote.fecha_vencimiento) }}</p>
              </div>
            </div>
          </div>
        </div>

      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { Loader2, Wallet, TrendingDown, TrendingUp, BarChart3, CalendarCheck } from 'lucide-vue-next'
import { useInventoryStore } from '@/stores/inventoryStore'
import EmptyState from '@/components/ui/EmptyState.vue'

const store = useInventoryStore()

const formatoMoneda = (valor) => {
  return Number(valor || 0).toLocaleString('es-CL')
}

// Formateamos para que "YYYY-MM-DD" no sufra desfase de zona horaria
const formatoFecha = (strFecha) => {
  if (!strFecha) return '—'
  const [year, month, day] = strFecha.split('-')
  return `${day}/${month}/${year}`
}

const calcularEficiencia = computed(() => {
  const cap = store.reporteFinanciero.capital_inmovilizado || 0
  const mer = store.reporteFinanciero.perdida_mermas || 0
  if (cap === 0) return 100
  const ratio = ((cap - mer) / cap) * 100
  return Math.max(0, ratio).toFixed(1)
})

onMounted(() => {
  store.fetchReportesBI()
})
</script>
