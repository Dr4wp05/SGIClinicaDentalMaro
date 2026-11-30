<template>
  <div class="p-5 md:p-7 space-y-5 w-full max-w-[1500px] mx-auto">
    <!-- Encabezado: saludo + acciones -->
    <header class="relative z-30 flex flex-wrap items-end justify-between gap-4 pt-1">
      <div>
        <h1 class="page-title">{{ saludo }}, {{ authStore.userName }}</h1>
        <p class="page-subtitle first-letter:uppercase">
          {{ fechaLarga }} ·
          <span :class="totalAlertas > 0 ? 'text-rose-600 font-semibold' : ''">
            {{ totalAlertas > 0 ? `${totalAlertas} ${totalAlertas === 1 ? 'alerta requiere' : 'alertas requieren'} tu atención` : 'todo en orden' }}
          </span>
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <CampanaAlertas />
        <button type="button" class="chip hover:bg-white/90 transition-colors cursor-pointer" :disabled="cargando" @click="cargar(true)">
          <RefreshCw class="w-3.5 h-3.5" :class="cargando ? 'animate-spin' : ''" />
          {{ cargando ? 'Actualizando…' : 'Actualizar' }}
        </button>
        <router-link v-if="authStore.userRole === 'ADMINISTRADOR'" to="/auditoria" class="chip hover:bg-white/90 transition-colors">
          <History class="w-3.5 h-3.5" />
          Auditoría
        </router-link>
        <router-link v-if="puedeGestionar" to="/movimientos" class="btn-dark btn-sm !px-4">
          <Plus class="w-3.5 h-3.5" />
          Registrar movimiento
        </router-link>
      </div>
    </header>

    <!-- Error -->
    <Transition name="fade">
      <div v-if="error" class="glass flex items-start gap-2 p-4 rounded-2xl text-sm text-rose-700 !border-rose-200">
        <AlertCircle class="w-5 h-5 flex-shrink-0 mt-0.5" />
        <span>{{ error }}</span>
      </div>
    </Transition>

    <!-- Fila 1: hero + calendario -->
    <section class="grid grid-cols-1 xl:grid-cols-3 gap-5">
      <!-- Hero con color de marca -->
      <article class="glass-brand relative xl:col-span-2 rounded-[28px] p-6 md:p-7 overflow-hidden">
        <!-- brillo decorativo -->
        <div class="pointer-events-none absolute -top-24 -right-16 w-72 h-72 rounded-full bg-white/15 blur-3xl"></div>

        <div class="relative flex flex-col md:flex-row md:items-center gap-6">
          <div class="flex-1 min-w-0">
            <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-white/20 ring-1 ring-white/30 text-[11px] font-semibold">
              <span class="w-1.5 h-1.5 rounded-full bg-emerald-300 animate-pulse"></span>
              Inventario · {{ totalProductos.toLocaleString('es-CL') }} insumos activos
            </span>

            <h2 class="mt-4 text-[28px] md:text-[34px] leading-[1.1] font-bold tracking-tight">
              Tu bodega está
              <span class="hero-mark">{{ estadoTexto }}</span>
              esta semana
            </h2>
            <p class="mt-2 text-sm text-white/80 max-w-md">
              {{ saludPct }}% de los insumos está sobre su stock mínimo.
              {{ resumen.por_vencer > 0 ? `Hay ${resumen.por_vencer} lotes por vencer en los próximos 30 días.` : 'No hay lotes por vencer en los próximos 30 días.' }}
            </p>

            <dl class="mt-5 grid grid-cols-3 max-w-md divide-x divide-white/25">
              <router-link :to="rutaAlerta('criticos')" class="pr-4 block rounded-xl hover:bg-white/10 transition-colors" title="Ver insumos críticos">
                <dt class="sr-only">Stock crítico</dt>
                <dd class="text-2xl font-bold tabular-nums">{{ critico }}</dd>
                <p class="text-[11px] text-white/75">stock crítico →</p>
              </router-link>
              <router-link :to="rutaAlerta('por_vencer')" class="px-4 block hover:bg-white/10 transition-colors" title="Ver lotes por vencer">
                <dt class="sr-only">Por vencer</dt>
                <dd class="text-2xl font-bold tabular-nums">{{ porVencer }}</dd>
                <p class="text-[11px] text-white/75">por vencer →</p>
              </router-link>
              <router-link :to="rutaAlerta('vencidos')" class="pl-4 block rounded-xl hover:bg-white/10 transition-colors" title="Ver lotes vencidos">
                <dt class="sr-only">Vencidos</dt>
                <dd class="text-2xl font-bold tabular-nums">{{ vencidos }}</dd>
                <p class="text-[11px] text-white/75">vencidos →</p>
              </router-link>
            </dl>

            <div class="mt-6 flex flex-wrap gap-2">
              <router-link
                to="/insumos"
                class="btn btn-sm !px-4 bg-white !text-[#0369a1] hover:!bg-[#f0f9ff] shadow-lg shadow-sky-900/20"
              >
                Ver insumos
                <ArrowUpRight class="w-3.5 h-3.5" />
              </router-link>
              <router-link to="/bi" class="btn btn-sm !px-4 text-white ring-1 ring-white/50 hover:bg-white/15">
                <FileBarChart class="w-3.5 h-3.5" />
                Panel BI
              </router-link>
            </div>
          </div>

          <!-- Anillo de salud con íconos orbitando -->
          <div class="relative mx-auto md:mx-0 shrink-0 w-[210px] h-[210px] flex items-center justify-center">
            <div class="orbit absolute inset-0">
              <span
                v-for="(o, i) in orbitales"
                :key="i"
                class="orbit-item absolute flex items-center justify-center w-9 h-9 rounded-full bg-white/90 text-sky-600 shadow-lg shadow-sky-900/25 ring-2 ring-white/60"
                :style="{ '--a': `${i * 90 + 30}deg` }"
              >
                <component :is="o" class="w-4 h-4" />
              </span>
            </div>
            <RingProgress :key="`ring-${version}`" :porcentaje="saludPct" :tamano="150" :grosor="9">
              <template #default="{ valor }">
                <span class="text-3xl font-bold tabular-nums leading-none">{{ valor }}%</span>
                <span class="mt-1 text-[11px] text-white/80">saludable</span>
              </template>
            </RingProgress>
          </div>
        </div>
      </article>

      <!-- Calendario de vencimientos -->
      <article class="card p-5 flex flex-col">
        <div class="flex items-start justify-between">
          <div class="flex items-center gap-3">
            <span class="text-[44px] leading-none font-bold text-sky-600 tabular-nums">{{ hoy.getDate().toString().padStart(2, '0') }}</span>
            <div>
              <p class="text-sm font-bold text-slate-900 first-letter:uppercase">{{ diaSemana }}</p>
              <p class="text-[11px] text-slate-500 first-letter:uppercase">{{ mesAnio }} · {{ eventosSemana }} vencimientos</p>
            </div>
          </div>
          <span class="icon-box !w-8 !h-8 !rounded-xl bg-white/70 text-slate-500">
            <CalendarDays class="w-4 h-4" />
          </span>
        </div>

        <!-- Franja semanal -->
        <div class="mt-4 grid grid-cols-7 gap-1 text-center">
          <div
            v-for="d in semana"
            :key="d.iso"
            class="relative flex flex-col items-center gap-1 py-2 rounded-xl transition-all duration-300"
            :class="d.esHoy ? 'glass-brand scale-105' : 'hover:bg-white/60'"
          >
            <span class="text-[10px] font-semibold uppercase" :class="d.esHoy ? 'text-white/80' : 'text-slate-400'">{{ d.letra }}</span>
            <span class="text-sm font-bold tabular-nums" :class="d.esHoy ? 'text-white' : 'text-slate-700'">{{ d.numero }}</span>
            <span
              class="w-1 h-1 rounded-full"
              :class="d.eventos ? (d.esHoy ? 'bg-white' : 'bg-rose-500') : 'bg-transparent'"
            ></span>
          </div>
        </div>

        <!-- Próximos vencimientos -->
        <div class="mt-4 space-y-2 flex-1">
          <template v-if="cargando && !proximos.length">
            <div v-for="n in 2" :key="n" class="skeleton h-14"></div>
          </template>
          <TransitionGroup v-else name="list" tag="div" class="space-y-2">
            <div
              v-for="l in proximos"
              :key="l.id"
              class="flex items-center gap-3 rounded-2xl bg-white/65 border border-white/80 px-3 py-2.5"
            >
              <span class="text-[11px] font-semibold text-slate-500 tabular-nums w-10">{{ fechaCorta(l.fecha_vencimiento) }}</span>
              <span class="w-0.5 self-stretch rounded-full" :class="l.dias_restantes <= 7 ? 'bg-rose-500' : 'bg-amber-400'"></span>
              <div class="min-w-0 flex-1">
                <p class="text-xs font-semibold text-slate-900 truncate">{{ l.producto_nombre }}</p>
                <p class="text-[11px] text-slate-500 truncate">Lote {{ l.numero_lote }}</p>
              </div>
              <span
                class="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold"
                :class="l.dias_restantes <= 7 ? 'bg-rose-100 text-rose-700' : 'bg-amber-100 text-amber-700'"
              >
                {{ l.dias_restantes }}d
              </span>
            </div>
            <p v-if="!proximos.length" key="vacio" class="text-xs text-slate-500 text-center py-6">
              Sin vencimientos en los próximos 30 días
            </p>
          </TransitionGroup>
        </div>
      </article>
    </section>

    <!-- Fila 2: KPIs -->
    <section v-if="!hayDatos" class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
      <div v-for="n in 4" :key="n" class="skeleton !rounded-3xl h-[150px]"></div>
    </section>
    <section v-else :key="`kpi-${version}`" class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5 stagger">
      <StatCard
        titulo="Insumos activos"
        descripcion="En catálogo vigente"
        :valor="totalProductos"
        :icono="Package"
        etiqueta="catálogo"
        to="/insumos"
      />
      <StatCard
        titulo="Próximos a vencer"
        descripcion="Lotes en los próximos 30 días"
        :valor="resumen.por_vencer"
        :icono="Clock"
        tono="amber"
        :etiqueta="resumen.por_vencer > 0 ? 'revisar' : 'ok'"
      />
      <StatCard
        titulo="Capital en bodega"
        :descripcion="`${financiero.total_lotes_activos || 0} lotes activos`"
        :valor="Number(financiero.capital_inmovilizado) || 0"
        prefijo="$"
        :icono="Wallet"
        :serie="evolucion.entradas?.valores"
        :etiqueta="variacion(evolucion.entradas?.valores)"
        destacada
        to="/bi"
      />
      <StatCard
        titulo="Consumo del mes"
        descripcion="Valor consumido en procedimientos"
        :valor="ultimo(evolucion.consumos?.valores)"
        prefijo="$"
        :icono="TrendingUp"
        tono="emerald"
        :serie="evolucion.consumos?.valores"
        :etiqueta="variacion(evolucion.consumos?.valores)"
      />
    </section>

    <!-- Fila 3: alertas detalladas + rotación -->
    <section class="grid grid-cols-1 xl:grid-cols-3 gap-5">
      <!-- Stock crítico -->
      <article class="card overflow-hidden flex flex-col">
        <header class="flex items-center justify-between px-5 pt-5 pb-3">
          <div class="flex items-center gap-3">
            <span class="icon-box !w-9 !h-9 !rounded-xl bg-rose-100/80 text-rose-600"><AlertCircle class="w-4 h-4" /></span>
            <div>
              <h2 class="text-sm font-bold text-slate-900">Stock crítico</h2>
              <p class="text-[11px] text-slate-500">Bajo el mínimo requerido</p>
            </div>
          </div>
          <span class="badge-danger">{{ resumen.detalle_stock_critico.length }}</span>
        </header>
        <div class="flex-1 px-3 pb-3">
          <div v-if="cargando && !resumen.detalle_stock_critico.length" class="space-y-2 px-2">
            <div v-for="n in 3" :key="n" class="skeleton h-12"></div>
          </div>
          <EmptyState
            v-else-if="!resumen.detalle_stock_critico.length"
            titulo="Sin stock crítico"
            descripcion="Todos los insumos están sobre su mínimo."
            :icono="CheckCircle2"
          />
          <TransitionGroup v-else name="list" tag="ul" class="max-h-80 overflow-y-auto space-y-1">
            <li
              v-for="p in resumen.detalle_stock_critico"
              :key="p.id"
              class="px-3 py-2.5 rounded-2xl hover:bg-white/60 transition-colors"
            >
              <div class="flex items-center justify-between gap-3">
                <div class="min-w-0">
                  <p class="text-sm font-semibold text-slate-800 truncate">{{ p.nombre }}</p>
                  <p class="text-[11px] text-slate-500 truncate">
                    {{ p.categoria_nombre || 'Sin categoría' }}<span v-if="p.proveedor_nombre"> · {{ p.proveedor_nombre }}</span>
                  </p>
                </div>
                <p class="text-xs font-bold text-rose-600 tabular-nums shrink-0">{{ p.stock_total }} / {{ p.stock_minimo }}</p>
              </div>
              <div class="mt-2 h-1.5 rounded-full bg-rose-100 overflow-hidden">
                <div
                  class="bar-fill h-full rounded-full bg-gradient-to-r from-rose-400 to-rose-600"
                  :style="{ width: barras ? `${Math.min(100, (p.stock_total / (p.stock_minimo || 1)) * 100)}%` : '0%' }"
                ></div>
              </div>
            </li>
          </TransitionGroup>
        </div>
        <footer class="px-5 py-3 border-t border-white/70">
          <router-link :to="rutaAlerta('criticos')" class="link-arrow">Gestionar insumos críticos</router-link>
        </footer>
      </article>

      <!-- Próximos a vencer -->
      <article class="card overflow-hidden flex flex-col">
        <header class="flex items-center justify-between px-5 pt-5 pb-3">
          <div class="flex items-center gap-3">
            <span class="icon-box !w-9 !h-9 !rounded-xl bg-amber-100/80 text-amber-600"><Clock class="w-4 h-4" /></span>
            <div>
              <h2 class="text-sm font-bold text-slate-900">Próximos a vencer</h2>
              <p class="text-[11px] text-slate-500">Lotes en los próximos 30 días</p>
            </div>
          </div>
          <span class="badge-warning">{{ resumen.detalle_por_vencer.length }}</span>
        </header>
        <div class="flex-1 px-3 pb-3">
          <div v-if="cargando && !resumen.detalle_por_vencer.length" class="space-y-2 px-2">
            <div v-for="n in 3" :key="n" class="skeleton h-12"></div>
          </div>
          <EmptyState
            v-else-if="!resumen.detalle_por_vencer.length"
            titulo="Sin vencimientos próximos"
            descripcion="No hay lotes que expiren en 30 días."
            :icono="CheckCircle2"
          />
          <TransitionGroup v-else name="list" tag="ul" class="max-h-80 overflow-y-auto space-y-1">
            <li
              v-for="l in resumen.detalle_por_vencer"
              :key="l.id"
              class="px-3 py-2.5 rounded-2xl flex items-center justify-between gap-3 hover:bg-white/60 transition-colors"
            >
              <div class="min-w-0">
                <p class="text-sm font-semibold text-slate-800 truncate">{{ l.producto_nombre }}</p>
                <p class="text-[11px] text-slate-500 truncate">
                  Lote {{ l.numero_lote }} · {{ l.cantidad_actual }} {{ l.unidad_medida || 'u.' }}
                </p>
              </div>
              <div class="text-right shrink-0">
                <span class="badge" :class="badgeVencimiento(l.dias_restantes)">{{ l.dias_restantes }} días</span>
                <p class="text-[11px] text-slate-500 mt-1 tabular-nums">{{ formatFecha(l.fecha_vencimiento) }}</p>
              </div>
            </li>
          </TransitionGroup>
        </div>
        <footer class="px-5 py-3 border-t border-white/70">
          <router-link :to="rutaAlerta('por_vencer')" class="link-arrow">Ver lotes por vencer</router-link>
        </footer>
      </article>

      <!-- Top 5 rotación -->
      <article class="card overflow-hidden flex flex-col">
        <header class="flex items-center gap-3 px-5 pt-5 pb-3">
          <span class="icon-box !w-9 !h-9 !rounded-xl bg-sky-100/80 text-sky-600"><BarChart3 class="w-4 h-4" /></span>
          <div>
            <h2 class="text-sm font-bold text-slate-900">Top 5 mayor rotación</h2>
            <p class="text-[11px] text-slate-500">Más consumidos en procedimientos</p>
          </div>
        </header>
        <div class="flex-1 px-5 pb-5">
          <div v-if="cargando && !rotacion.length" class="space-y-3">
            <div v-for="n in 5" :key="n" class="skeleton h-9"></div>
          </div>
          <EmptyState
            v-else-if="!rotacion.length"
            titulo="Sin datos de rotación"
            descripcion="Aún no hay consumos registrados."
            :icono="BarChart3"
          />
          <ol v-else class="space-y-3.5">
            <li v-for="(item, i) in rotacion" :key="item.producto">
              <div class="flex items-center justify-between gap-3 text-xs">
                <span class="flex items-center gap-2 min-w-0">
                  <span
                    class="flex items-center justify-center w-5 h-5 rounded-full text-[10px] font-bold shrink-0"
                    :class="i === 0 ? 'glass-brand' : 'bg-white/80 text-slate-600 ring-1 ring-slate-200/70'"
                  >{{ i + 1 }}</span>
                  <span class="font-semibold text-slate-800 truncate">{{ item.producto }}</span>
                </span>
                <span class="font-semibold text-slate-500 tabular-nums shrink-0">{{ item.total_consumido }} u.</span>
              </div>
              <div class="mt-1.5 h-2 rounded-full bg-sky-100/80 overflow-hidden">
                <div
                  class="bar-fill h-full rounded-full bg-gradient-to-r from-sky-400 to-sky-600"
                  :style="{ width: barras ? `${(item.total_consumido / maxRotacion) * 100}%` : '0%', transitionDelay: `${i * 80}ms` }"
                ></div>
              </div>
            </li>
          </ol>
        </div>
      </article>
    </section>

    <!-- Lotes vencidos con stock -->
    <Transition name="fade">
      <article v-if="resumen.detalle_vencidos.length" class="card overflow-hidden !border-rose-200/80">
        <header class="flex items-center justify-between px-5 py-4 bg-rose-50/60 border-b border-rose-100/80">
          <div class="flex items-center gap-3">
            <span class="icon-box !w-9 !h-9 !rounded-xl bg-rose-500 text-white animate-pulse-ring"><AlertTriangle class="w-4 h-4" /></span>
            <div>
              <h2 class="text-sm font-bold text-rose-800">Lotes vencidos con stock</h2>
              <p class="text-[11px] text-rose-600">Requieren acción inmediata: retirar o registrar merma</p>
            </div>
          </div>
          <div class="flex items-center gap-2">
            <span class="badge-danger">{{ resumen.detalle_vencidos.length }}</span>
            <router-link v-if="puedeGestionar" :to="rutaAlerta('vencidos')" class="btn-danger btn-sm">Retirar lotes</router-link>
          </div>
        </header>
        <TransitionGroup name="list" tag="ul" class="grid grid-cols-1 md:grid-cols-2 gap-1 p-3 max-h-64 overflow-y-auto">
          <li
            v-for="l in resumen.detalle_vencidos"
            :key="l.id"
            class="px-3 py-2.5 rounded-2xl flex items-center justify-between gap-3 hover:bg-white/60 transition-colors"
          >
            <div class="min-w-0">
              <p class="text-sm font-semibold text-slate-800 truncate">{{ l.producto_nombre }}</p>
              <p class="text-[11px] text-slate-500 truncate">
                Lote {{ l.numero_lote }} · {{ l.cantidad_actual }} {{ l.unidad_medida || 'u.' }}
              </p>
            </div>
            <div class="text-right shrink-0">
              <span class="badge-danger">Hace {{ Math.abs(l.dias_restantes) }} días</span>
              <p class="text-[11px] text-slate-500 mt-1 tabular-nums">{{ formatFecha(l.fecha_vencimiento) }}</p>
            </div>
          </li>
        </TransitionGroup>
      </article>
    </Transition>

    <!-- Accesos rápidos -->
    <section>
      <h2 class="text-[11px] font-bold text-slate-500 uppercase tracking-[0.14em] mb-3 px-1">Acciones rápidas</h2>
      <div class="grid grid-cols-2 md:grid-cols-4 gap-4 stagger">
        <router-link
          v-for="a in accesos"
          :key="a.to"
          :to="a.to"
          class="card card-lift group p-5 flex items-center gap-4"
        >
          <span
            class="icon-box !w-11 !h-11 transition-transform duration-500 group-hover:scale-110 group-hover:-rotate-6"
            :class="a.tono"
          >
            <component :is="a.icono" class="w-5 h-5" />
          </span>
          <div class="min-w-0 flex-1">
            <p class="font-bold text-slate-900 text-sm truncate">{{ a.titulo }}</p>
            <p class="text-[11px] text-slate-500 truncate">{{ a.desc }}</p>
          </div>
          <ArrowUpRight class="w-4 h-4 text-slate-400 transition-all duration-300 group-hover:text-sky-600 group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
        </router-link>
      </div>
    </section>
  </div>
</template>

<script>
// Caché a nivel de módulo: evita volver a 0 al regresar al Dashboard
let cacheTotalProductos = 0
</script>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import {
  Package, Clock, AlertCircle, ArrowLeftRight, Boxes, FileBarChart, CheckCircle2,
  AlertTriangle, TrendingUp, BarChart3, RefreshCw, History, Plus, ArrowUpRight,
  CalendarDays, Wallet, Truck, Syringe,
} from 'lucide-vue-next'
import { useInventoryStore } from '@/stores/inventoryStore'
import { useAuthStore } from '@/stores/authStore'
import EmptyState from '@/components/ui/EmptyState.vue'
import CampanaAlertas from '@/components/CampanaAlertas.vue'
import StatCard from '@/components/ui/StatCard.vue'
import RingProgress from '@/components/ui/RingProgress.vue'
import { useCountUp } from '@/composables/useCountUp'
import api from '@/api/axios'

const store = useInventoryStore()
const authStore = useAuthStore()

const totalProductos = ref(cacheTotalProductos)
const cargando = ref(true) // arranca en true para no mostrar tarjetas vacías antes de la primera carga
const error = ref(null)
const barras = ref(false) // dispara la animación de las barras tras cada carga
const version = ref(0) // se incrementa solo al pulsar "Actualizar" para repetir las animaciones

const resumen = computed(() => store.resumenAlertas)
// Si ya hay datos en memoria (visita previa), se muestran de inmediato sin esqueleto
const hayDatos = computed(() => totalProductos.value > 0 || store.evolucionBI.etiquetas?.length > 0 || !cargando.value)
const financiero = computed(() => store.reporteFinanciero)
const evolucion = computed(() => store.evolucionBI)
const rotacion = computed(() => (store.reporteRotacion || []).slice(0, 5))
const maxRotacion = computed(() => Math.max(1, ...rotacion.value.map(r => Number(r.total_consumido) || 0)))

const puedeGestionar = computed(() => ['ADMINISTRADOR', 'BODEGA'].includes(authStore.userRole))
// Las alertas con acción solo están disponibles para administración y bodega
const rutaAlerta = (tipo) => (puedeGestionar.value ? { path: '/alertas', query: { tipo } } : '/')

// ---- Fecha y saludo ----
const hoy = new Date()
const saludo = computed(() => {
  const h = hoy.getHours()
  if (h < 12) return 'Buenos días'
  if (h < 20) return 'Buenas tardes'
  return 'Buenas noches'
})
const fechaLarga = hoy.toLocaleDateString('es-CL', { weekday: 'long', day: 'numeric', month: 'long' })
const diaSemana = hoy.toLocaleDateString('es-CL', { weekday: 'long' })
const mesAnio = hoy.toLocaleDateString('es-CL', { month: 'long', year: 'numeric' })

const isoLocal = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

const semana = computed(() => {
  const lunes = new Date(hoy)
  lunes.setDate(hoy.getDate() - ((hoy.getDay() + 6) % 7))
  const fechas = new Set(resumen.value.detalle_por_vencer.map(l => l.fecha_vencimiento))
  return Array.from({ length: 7 }, (_, i) => {
    const d = new Date(lunes)
    d.setDate(lunes.getDate() + i)
    const iso = isoLocal(d)
    return {
      iso,
      numero: d.getDate(),
      letra: d.toLocaleDateString('es-CL', { weekday: 'narrow' }),
      esHoy: iso === isoLocal(hoy),
      eventos: fechas.has(iso),
    }
  })
})
const eventosSemana = computed(() => semana.value.filter(d => d.eventos).length)

const proximos = computed(() =>
  [...resumen.value.detalle_por_vencer].sort((a, b) => a.dias_restantes - b.dias_restantes).slice(0, 3),
)

// ---- Salud del inventario ----
const totalAlertas = computed(() =>
  (resumen.value.stock_critico || 0) + (resumen.value.por_vencer || 0) + (resumen.value.vencidos || 0),
)
const saludPct = computed(() => {
  const total = totalProductos.value
  if (!total) return 0
  return Math.round(Math.max(0, ((total - (resumen.value.stock_critico || 0)) / total) * 100))
})
const estadoTexto = computed(() => {
  if (!totalProductos.value) return 'lista'
  if (saludPct.value >= 90) return 'en excelente forma'
  if (saludPct.value >= 70) return 'en buena forma'
  return 'pidiendo reposición'
})

const critico = useCountUp(() => resumen.value.stock_critico)
const porVencer = useCountUp(() => resumen.value.por_vencer)
const vencidos = useCountUp(() => resumen.value.vencidos ?? resumen.value.detalle_vencidos.length)

const orbitales = [Package, Syringe, Truck, Boxes]

// ---- Helpers ----
const ultimo = (arr) => Number(arr?.[arr.length - 1]) || 0
const variacion = (arr) => {
  if (!arr || arr.length < 2) return ''
  const a = Number(arr[arr.length - 2]) || 0
  const b = Number(arr[arr.length - 1]) || 0
  if (!a) return ''
  const pct = ((b - a) / a) * 100
  return `${pct >= 0 ? '+' : ''}${pct.toFixed(0)}%`
}

const formatFecha = (fecha) => {
  if (!fecha) return '—'
  const [y, m, d] = fecha.split('-')
  return `${d}/${m}/${y}`
}
const fechaCorta = (fecha) => {
  if (!fecha) return '—'
  const [, m, d] = fecha.split('-')
  return `${d}/${m}`
}

const badgeVencimiento = (dias) => {
  if (dias <= 7) return 'bg-rose-50/80 text-rose-700 border-rose-200/80'
  if (dias <= 15) return 'bg-amber-50/80 text-amber-700 border-amber-200/80'
  return 'bg-yellow-50/80 text-yellow-700 border-yellow-200/80'
}

const accesos = [
  { to: '/insumos',     titulo: 'Insumos',          desc: 'Catálogo y lotes',     icono: Package,        tono: 'bg-sky-100/80 text-sky-600' },
  { to: '/movimientos', titulo: 'Movimientos',      desc: 'Entradas y salidas',   icono: ArrowLeftRight, tono: 'bg-indigo-100/80 text-indigo-600' },
  { to: '/kits',        titulo: 'Kits quirúrgicos', desc: 'Armado y consumo',     icono: Boxes,          tono: 'bg-emerald-100/80 text-emerald-600' },
  { to: '/bi',          titulo: 'Panel BI',         desc: 'Métricas y finanzas',  icono: FileBarChart,   tono: 'bg-violet-100/80 text-violet-600' },
]

// ---- Carga ----
const fetchTotalProductos = async () => {
  const response = await api.get('productos/')
  // Si la API usa paginación devuelve count, si no, se usa la longitud del arreglo
  totalProductos.value = response.data.count ?? response.data.length
  cacheTotalProductos = totalProductos.value
}

const cargar = async (manual = false) => {
  cargando.value = true
  error.value = null
  barras.value = false
  try {
    await Promise.all([
      store.fetchResumenAlertas(),
      store.fetchReportesBI(),
      store.fetchEvolucionBI(),
      fetchTotalProductos(),
    ])
    if (store.error) error.value = store.error
  } catch (err) {
    console.error(err)
    error.value = 'Error al cargar datos del dashboard'
  } finally {
    cargando.value = false
    if (manual === true) version.value++
    await nextTick()
    requestAnimationFrame(() => { barras.value = true })
  }
}

onMounted(() => cargar())
</script>

<style scoped>
.bar-fill {
  transition: width 1.1s var(--ease-out-expo);
}

.link-arrow {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.75rem;
  font-weight: 600;
  color: #0369a1;
  transition: color 0.2s ease;
}
.link-arrow:hover {
  color: #0c4a6e;
}
.link-arrow::after {
  content: '→';
  transition: transform 0.3s var(--ease-out-expo);
}
.link-arrow:hover::after {
  transform: translateX(3px);
}

/* Resalte del estado en el titular: subrayado suave que se dibuja al entrar */
.hero-mark {
  position: relative;
  white-space: nowrap;
  background-image: linear-gradient(rgba(255, 255, 255, 0.28), rgba(255, 255, 255, 0.28));
  background-repeat: no-repeat;
  background-position: 0 88%;
  background-size: 100% 0.32em;
  border-radius: 4px;
  animation: mark-in 1s var(--ease-out-expo) 0.4s backwards;
}
@keyframes mark-in {
  from { background-size: 0% 0.32em; }
}

/* Íconos que orbitan lentamente alrededor del anillo */
.orbit {
  animation: spin 40s linear infinite;
}
.orbit-item {
  left: 50%;
  top: 50%;
  margin: -18px 0 0 -18px;
  transform: rotate(var(--a)) translateY(-100px) rotate(calc(-1 * var(--a)));
}
.orbit-item > * {
  animation: spin 40s linear infinite reverse;
}
@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
