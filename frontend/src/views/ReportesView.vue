<template>
  <div class="p-5 md:p-7 max-w-[1500px] mx-auto space-y-5 w-full">
    <header class="flex flex-wrap items-end justify-between gap-4 pt-1">
      <div>
        <h1 class="page-title">Panel BI</h1>
        <p class="page-subtitle">Métricas financieras, evolución del inventario y cotización del dólar</p>
      </div>
      <button type="button" class="chip hover:bg-white/90 transition-colors cursor-pointer" :disabled="cargando" @click="cargar(true)">
        <RefreshCw class="w-3.5 h-3.5" :class="cargando ? 'animate-spin' : ''" />
        {{ cargando ? 'Actualizando…' : 'Actualizar datos' }}
      </button>
    </header>

    <!-- KPIs Financieros + Dólar -->
    <section v-if="!hayDatos" class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
      <div v-for="n in 4" :key="n" class="skeleton !rounded-3xl h-[150px]"></div>
    </section>
    <section v-else :key="`kpi-${version}`" class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5 stagger">
      <StatCard
        titulo="Capital inmovilizado"
        :descripcion="`Valor en bodega · ${store.reporteFinanciero.total_lotes_activos || 0} lotes activos`"
        :valor="Number(store.reporteFinanciero.capital_inmovilizado) || 0"
        prefijo="$"
        :icono="Wallet"
        :serie="store.evolucionBI.entradas?.valores"
        destacada
      />
      <StatCard
        titulo="Pérdidas por merma"
        descripcion="Desperdicios y vencimientos"
        :valor="Number(store.reporteFinanciero.perdida_mermas) || 0"
        prefijo="$"
        :icono="TrendingDown"
        tono="rose"
        :serie="store.evolucionBI.mermas?.valores"
      />
      <StatCard
        titulo="Eficiencia de inventario"
        descripcion="Capital activo vs pérdidas"
        :valor="eficiencia"
        :decimales="1"
        sufijo="%"
        :icono="TrendingUp"
        tono="emerald"
        :etiqueta="eficiencia >= 95 ? 'óptima' : eficiencia >= 85 ? 'buena' : 'revisar'"
      />
      <StatCard
        titulo="Dólar observado"
        :descripcion="store.dolar.fecha ? `Al ${formatoFecha(store.dolar.fecha)} · capital ≈ US$ ${equivalenteUSD.toLocaleString('es-CL')}` : 'Cargando cotización…'"
        :valor="Number(store.dolar.valor) || 0"
        :decimales="2"
        prefijo="$"
        :icono="DollarSign"
        tono="violet"
        etiqueta="USD/CLP"
      />
    </section>

    <!-- Gráficos -->
    <section class="grid grid-cols-1 xl:grid-cols-5 gap-5">
      <article class="card p-6 xl:col-span-3">
        <header class="flex items-start justify-between gap-3 mb-4">
          <div>
            <h2 class="text-sm font-bold text-slate-900">Evolución de consumos y mermas</h2>
            <p class="text-[11px] text-slate-500">Últimos 6 meses · valor en $</p>
          </div>
          <span class="badge-info">6 meses</span>
        </header>
        <div class="h-72 relative">
          <Transition name="fade" mode="out-in">
            <div v-if="!chartConsumosData" key="sk" class="skeleton absolute inset-0"></div>
            <Line v-else :key="`l-${version}`" :data="chartConsumosData" :options="opcionesLinea" />
          </Transition>
        </div>
      </article>

      <article class="card p-6 xl:col-span-2">
        <header class="mb-4">
          <h2 class="text-sm font-bold text-slate-900">Valor del inventario por categoría</h2>
          <p class="text-[11px] text-slate-500">Distribución del capital en bodega</p>
        </header>
        <div class="h-72 relative">
          <Transition name="fade" mode="out-in">
            <div v-if="!chartCategoriasData" key="sk" class="skeleton absolute inset-0 !rounded-full mx-auto aspect-square"></div>
            <div v-else :key="`d-${version}`" class="relative h-full">
              <Doughnut :data="chartCategoriasData" :options="opcionesDona" />
              <!-- Total en el centro de la dona -->
              <div class="pointer-events-none absolute inset-0 flex flex-col items-center justify-center pb-10">
                <span class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Total</span>
                <span class="text-lg font-bold text-slate-900 tabular-nums">${{ totalCategorias.toLocaleString('es-CL') }}</span>
              </div>
            </div>
          </Transition>
        </div>
      </article>
    </section>

    <article class="card p-6">
      <header class="flex items-start justify-between gap-3 mb-4">
        <div>
          <h2 class="text-sm font-bold text-slate-900">Entradas vs consumos vs mermas</h2>
          <p class="text-[11px] text-slate-500">Flujo mensual valorizado en $</p>
        </div>
      </header>
      <div class="h-80 relative">
        <Transition name="fade" mode="out-in">
          <div v-if="!chartFlujoData" key="sk" class="skeleton absolute inset-0"></div>
          <Bar v-else :key="`b-${version}`" :data="chartFlujoData" :options="opcionesBarra" />
        </Transition>
      </div>
    </article>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { RefreshCw, Wallet, TrendingDown, TrendingUp, DollarSign } from 'lucide-vue-next'
import { Line, Bar, Doughnut } from 'vue-chartjs'
import { PALETA, degradado, formatoCLP } from '@/lib/chartTheme'
import { useInventoryStore } from '@/stores/inventoryStore'
import StatCard from '@/components/ui/StatCard.vue'

const store = useInventoryStore()
const cargando = ref(false)
// Se incrementa al pulsar "Actualizar" para volver a montar KPIs y gráficos y repetir su animación
const version = ref(0)
const cargadoUnaVez = ref(false)
// Con datos en memoria de una visita previa se muestran de inmediato
const hayDatos = computed(() => cargadoUnaVez.value || store.evolucionBI.etiquetas?.length > 0)

// Formateamos para que "YYYY-MM-DD" no sufra desfase de zona horaria
const formatoFecha = (strFecha) => {
  if (!strFecha) return '—'
  const [year, month, day] = strFecha.split('-')
  return `${day}/${month}/${year}`
}

const eficiencia = computed(() => {
  const cap = Number(store.reporteFinanciero.capital_inmovilizado) || 0
  const mer = Number(store.reporteFinanciero.perdida_mermas) || 0
  if (cap === 0) return 100
  return Math.max(0, ((cap - mer) / cap) * 100)
})

const equivalenteUSD = computed(() => {
  const cap = Number(store.reporteFinanciero.capital_inmovilizado) || 0
  const usd = Number(store.dolar.valor) || 0
  if (!usd) return 0
  return Math.round(cap / usd)
})

const ejeY = {
  beginAtZero: true,
  border: { display: false },
  grid: { color: 'rgba(148, 163, 184, 0.16)' },
  ticks: { callback: (v) => formatoCLP(v), maxTicksLimit: 6 },
}
const ejeX = { border: { display: false }, grid: { display: false } }
const tooltipCLP = { callbacks: { label: (c) => ` ${c.dataset.label}: ${formatoCLP(c.parsed.y ?? c.parsed)}` } }

const opcionesLinea = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index', intersect: false },
  plugins: { legend: { position: 'bottom' }, tooltip: tooltipCLP },
  scales: { y: ejeY, x: ejeX },
  // Las líneas se dibujan de izquierda a derecha, punto por punto
  animations: {
    y: {
      duration: 1000,
      easing: 'easeOutQuart',
      from: (ctx) => (ctx.type === 'data' ? ctx.chart.scales.y?.getPixelForValue(0) : undefined),
      delay: (ctx) => (ctx.type === 'data' && ctx.mode === 'default' ? ctx.dataIndex * 90 : 0),
    },
  },
}

const opcionesBarra = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index', intersect: false },
  plugins: { legend: { position: 'bottom' }, tooltip: tooltipCLP },
  scales: { y: ejeY, x: ejeX },
  datasets: { bar: { categoryPercentage: 0.7, barPercentage: 0.85 } },
  // Las barras crecen en cascada por mes y por serie
  animation: {
    delay: (ctx) => (ctx.type === 'data' && ctx.mode === 'default' ? ctx.dataIndex * 80 + ctx.datasetIndex * 140 : 0),
  },
}

const opcionesDona = {
  responsive: true,
  maintainAspectRatio: false,
  cutout: '68%',
  plugins: {
    legend: { position: 'bottom' },
    tooltip: { callbacks: { label: (c) => ` ${c.label}: ${formatoCLP(c.parsed)}` } },
  },
  animation: { animateRotate: true, animateScale: true, duration: 1300 },
}

const chartConsumosData = computed(() => {
  const ev = store.evolucionBI
  if (!ev.etiquetas?.length) return null
  return {
    labels: ev.etiquetas,
    datasets: [
      {
        label: 'Consumos',
        data: ev.consumos.valores,
        borderColor: '#0ea5e9',
        backgroundColor: degradado('#0ea5e9'),
        pointBackgroundColor: '#0ea5e9',
        tension: 0.4,
        fill: true,
      },
      {
        label: 'Mermas',
        data: ev.mermas.valores,
        borderColor: '#f43f5e',
        backgroundColor: degradado('#f43f5e', 0.22),
        pointBackgroundColor: '#f43f5e',
        tension: 0.4,
        fill: true,
      },
    ],
  }
})

const categorias = computed(() => store.evolucionBI.inventario_por_categoria || [])
const totalCategorias = computed(() => categorias.value.reduce((a, c) => a + (Number(c.valor) || 0), 0))

const chartCategoriasData = computed(() => {
  if (!categorias.value.length) return null
  return {
    labels: categorias.value.map(c => c.categoria),
    datasets: [{ data: categorias.value.map(c => c.valor), backgroundColor: PALETA }],
  }
})

const chartFlujoData = computed(() => {
  const ev = store.evolucionBI
  if (!ev.etiquetas?.length) return null
  return {
    labels: ev.etiquetas,
    datasets: [
      { label: 'Entradas', data: ev.entradas.valores, backgroundColor: '#10b981' },
      { label: 'Consumos', data: ev.consumos.valores, backgroundColor: '#0ea5e9' },
      { label: 'Mermas', data: ev.mermas.valores, backgroundColor: '#f43f5e' },
    ],
  }
})

const cargar = async (manual = false) => {
  cargando.value = true
  try {
    await Promise.all([store.fetchReportesBI(), store.fetchDolar(), store.fetchEvolucionBI()])
  } finally {
    cargando.value = false
    cargadoUnaVez.value = true
    if (manual === true) version.value++
  }
}

onMounted(() => cargar())
</script>
