<template>
  <div class="p-6 md:p-8 max-w-7xl mx-auto space-y-8">
    <div>
      <h1 class="text-xl font-bold text-slate-900 tracking-tight">Panel BI · Inteligencia de Negocio</h1>
      <p class="text-sm text-slate-500 mt-1">Métricas financieras, evolución del inventario y cotización del dólar</p>
    </div>

    <!-- Carga inicial -->
    <div v-if="store.loading" class="flex items-center justify-center gap-3 py-12 text-slate-500 text-sm">
      <Loader2 class="w-4 h-4 animate-spin" />
      Cargando reporte de inventario...
    </div>

    <template v-else>
      <!-- KPIs Financieros + Dólar -->
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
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

        <div class="card p-6 space-y-2">
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Dólar Observado</p>
            <div class="p-2 bg-sky-50 rounded-lg text-sky-600">
              <DollarSign class="w-4 h-4" />
            </div>
          </div>
          <p class="text-3xl font-bold text-slate-900">${{ formatoMoneda(store.dolar.valor) }}</p>
          <p class="text-xs text-slate-400">
            <span v-if="store.dolar.fecha">Actualizado: {{ formatoFecha(store.dolar.fecha) }}</span>
            <span v-else>Cargando cotización...</span>
          </p>
          <p class="text-xs text-slate-500 pt-1 border-t border-slate-100">
            Capital ≈ <span class="font-semibold text-slate-700">US$ {{ formatoMoneda(equivalenteUSD) }}</span>
          </p>
        </div>
      </div>

      <!-- Gráficos BI -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div class="card p-6">
          <h2 class="font-bold text-slate-800 text-base mb-4">Evolución de Consumos y Mermas (6 meses)</h2>
          <div class="h-64">
            <Line v-if="chartConsumosData" :data="chartConsumosData" :options="chartOptions" />
          </div>
        </div>

        <div class="card p-6">
          <h2 class="font-bold text-slate-800 text-base mb-4">Valor del Inventario por Categoría</h2>
          <div class="h-64">
            <Doughnut v-if="chartCategoriasData" :data="chartCategoriasData" :options="chartDoughnutOptions" />
          </div>
        </div>
      </div>

      <div class="card p-6">
        <h2 class="font-bold text-slate-800 text-base mb-4">Entradas vs Consumos vs Mermas (valor $)</h2>
        <div class="h-72">
          <Bar v-if="chartFlujoData" :data="chartFlujoData" :options="chartOptions" />
        </div>
      </div>

    </template>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { Loader2, Wallet, TrendingDown, TrendingUp, DollarSign } from 'lucide-vue-next'
import { Line, Bar, Doughnut } from 'vue-chartjs'
import {
  Chart as ChartJS, Title, Tooltip, Legend, Filler,
  LineElement, BarElement, ArcElement, PointElement,
  CategoryScale, LinearScale,
} from 'chart.js'
import { useInventoryStore } from '@/stores/inventoryStore'

ChartJS.register(
  Title, Tooltip, Legend, Filler,
  LineElement, BarElement, ArcElement, PointElement,
  CategoryScale, LinearScale,
)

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

const equivalenteUSD = computed(() => {
  const cap = store.reporteFinanciero.capital_inmovilizado || 0
  const usd = store.dolar.valor || 0
  if (!usd) return 0
  return Math.round(cap / usd)
})

const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { position: 'bottom' } },
  scales: { y: { beginAtZero: true } },
}

const chartDoughnutOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { position: 'right' } },
}

const chartConsumosData = computed(() => {
  const ev = store.evolucionBI
  if (!ev.etiquetas?.length) return null
  return {
    labels: ev.etiquetas,
    datasets: [
      {
        label: 'Consumos ($)',
        data: ev.consumos.valores,
        borderColor: '#0ea5e9',
        backgroundColor: 'rgba(14,165,233,0.15)',
        tension: 0.3,
        fill: true,
      },
      {
        label: 'Mermas ($)',
        data: ev.mermas.valores,
        borderColor: '#f43f5e',
        backgroundColor: 'rgba(244,63,94,0.15)',
        tension: 0.3,
        fill: true,
      },
    ],
  }
})

const chartCategoriasData = computed(() => {
  const cats = store.evolucionBI.inventario_por_categoria || []
  if (!cats.length) return null
  return {
    labels: cats.map(c => c.categoria),
    datasets: [{
      data: cats.map(c => c.valor),
      backgroundColor: [
        '#0ea5e9', '#10b981', '#f59e0b', '#8b5cf6',
        '#ef4444', '#14b8a6', '#f97316', '#6366f1',
      ],
    }],
  }
})

const chartFlujoData = computed(() => {
  const ev = store.evolucionBI
  if (!ev.etiquetas?.length) return null
  return {
    labels: ev.etiquetas,
    datasets: [
      { label: 'Entradas ($)', data: ev.entradas.valores, backgroundColor: '#10b981' },
      { label: 'Consumos ($)', data: ev.consumos.valores, backgroundColor: '#0ea5e9' },
      { label: 'Mermas ($)', data: ev.mermas.valores, backgroundColor: '#f43f5e' },
    ],
  }
})

onMounted(() => {
  store.fetchReportesBI()
  store.fetchDolar()
  store.fetchEvolucionBI()
})
</script>
