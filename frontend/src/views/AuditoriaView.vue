<template>
  <div class="p-5 md:p-7 space-y-5 w-full max-w-[1500px] mx-auto">
    <!-- Header -->
    <header class="flex flex-col md:flex-row md:items-end justify-between gap-4 pt-1">
      <div>
        <h1 class="page-title">Auditoría y monitoreo</h1>
        <p class="page-subtitle">Seguimiento de la actividad de cada usuario en el sistema</p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          class="chip cursor-pointer transition-colors"
          :class="enVivo ? '!bg-emerald-500/15 !text-emerald-700 !border-emerald-400/40' : 'hover:bg-white/90'"
          :title="enVivo ? 'Actualizando cada 15 segundos' : 'Activar actualización automática'"
          @click="enVivo = !enVivo"
        >
          <span class="relative flex w-2 h-2">
            <span v-if="enVivo" class="absolute inset-0 rounded-full bg-emerald-500 animate-ping opacity-75"></span>
            <span class="relative w-2 h-2 rounded-full" :class="enVivo ? 'bg-emerald-500' : 'bg-slate-400'"></span>
          </span>
          {{ enVivo ? 'En vivo' : 'Pausado' }}
        </button>
        <button type="button" class="chip hover:bg-white/90 transition-colors cursor-pointer" :disabled="refrescando" @click="refrescar()">
          <RefreshCw class="w-3.5 h-3.5" :class="refrescando ? 'animate-spin' : ''" />
          Actualizar
        </button>
        <button @click="exportarExcel" :disabled="exportando" class="btn-primary">
          <Download class="w-4 h-4" />
          {{ exportando ? 'Exportando…' : 'Exportar Excel' }}
        </button>
      </div>
    </header>

    <!-- Rango rápido -->
    <div class="flex flex-wrap items-center gap-2">
      <span class="text-[11px] font-bold uppercase tracking-[0.14em] text-slate-400 mr-1">Período</span>
      <button
        v-for="r in rangos"
        :key="r.id"
        type="button"
        class="px-3.5 py-1.5 rounded-full text-xs font-semibold transition-all duration-300 cursor-pointer"
        :class="rangoActivo === r.id ? 'glass-brand' : 'chip hover:bg-white/90'"
        @click="aplicarRango(r.id)"
      >
        {{ r.etiqueta }}
      </button>
      <span class="w-px h-5 bg-slate-300/60 mx-1" aria-hidden="true"></span>
      <button
        type="button"
        class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-semibold transition-all duration-300 cursor-pointer"
        :class="filtros.grupo === 'inventario_compras' ? 'glass-brand' : 'chip hover:bg-white/90'"
        :aria-pressed="filtros.grupo === 'inventario_compras'"
        @click="filtros.grupo = filtros.grupo ? '' : 'inventario_compras'; aplicarFiltros()"
      >
        <PackageSearch class="w-3.5 h-3.5" /> Cambios de inventario y compras
      </button>
      <Transition name="fade">
        <span v-if="usuarioSeleccionado" class="ml-auto chip !bg-sky-500/10 !border-sky-400/40 !text-sky-800">
          <UserRound class="w-3.5 h-3.5" />
          Viendo a {{ usuarioSeleccionado.nombre }}
          <button type="button" class="ml-1 rounded-full hover:bg-sky-500/20 p-0.5 cursor-pointer" title="Quitar filtro" @click="seleccionarUsuario(null)">
            <X class="w-3 h-3" />
          </button>
        </span>
      </Transition>
    </div>

    <!-- KPIs -->
    <section v-if="!resumen" class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
      <div v-for="n in 4" :key="n" class="skeleton !rounded-3xl h-[150px]"></div>
    </section>
    <section v-else :key="`kpi-${version}`" class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5 stagger">
      <StatCard
        titulo="Eventos registrados"
        :descripcion="descripcionRango"
        :valor="resumen.totales.eventos"
        :icono="Activity"
        :serie="serieTotal"
        destacada
      />
      <StatCard
        titulo="Usuarios activos"
        descripcion="Con actividad en el período"
        :valor="resumen.totales.usuarios"
        :icono="Users"
        tono="violet"
      />
      <StatCard
        titulo="Eventos con error"
        :descripcion="`${porcentajeErrores}% del total`"
        :valor="resumen.totales.errores"
        :icono="ShieldAlert"
        tono="rose"
        :serie="serieErrores"
        :etiqueta="resumen.totales.errores > 0 ? 'revisar' : 'sin errores'"
      />
      <StatCard
        titulo="Accesos fallidos"
        :descripcion="`${resumen.totales.logins_ok} inicios de sesión exitosos`"
        :valor="resumen.totales.logins_error"
        :icono="LockKeyhole"
        tono="amber"
        :etiqueta="resumen.totales.logins_error >= 5 ? 'alerta' : ''"
      />
    </section>

    <!-- Actividad diaria + categorías -->
    <section class="grid grid-cols-1 xl:grid-cols-3 gap-5">
      <article class="card p-6 xl:col-span-2">
        <header class="flex items-start justify-between gap-3 mb-4">
          <div>
            <h2 class="text-sm font-bold text-slate-900">Actividad diaria</h2>
            <p class="text-[11px] text-slate-500">Eventos exitosos vs con error por día</p>
          </div>
          <span class="badge-info">{{ resumen?.serie_diaria?.length || 0 }} días</span>
        </header>
        <div class="h-56 relative">
          <div v-if="!chartActividad" class="skeleton absolute inset-0"></div>
          <Bar v-else :key="`act-${version}`" :data="chartActividad" :options="opcionesActividad" />
        </div>
      </article>

      <article class="card p-6">
        <header class="mb-4">
          <h2 class="text-sm font-bold text-slate-900">Por categoría</h2>
          <p class="text-[11px] text-slate-500">Distribución de eventos · clic para filtrar</p>
        </header>
        <ul class="space-y-3">
          <li v-for="c in categoriasConTotal" :key="c.value">
            <button
              type="button"
              class="w-full text-left group cursor-pointer"
              @click="filtros.categoria = filtros.categoria === c.value ? '' : c.value; aplicarFiltros()"
            >
              <div class="flex items-center justify-between gap-2 text-xs">
                <span class="flex items-center gap-2 font-semibold text-slate-700 group-hover:text-slate-900">
                  <span class="flex items-center justify-center w-6 h-6 rounded-lg" :class="c.tono">
                    <component :is="c.icono" class="w-3.5 h-3.5" />
                  </span>
                  {{ c.label }}
                  <Check v-if="filtros.categoria === c.value" class="w-3.5 h-3.5 text-sky-600" />
                </span>
                <span class="font-bold text-slate-600 tabular-nums">{{ c.total.toLocaleString('es-CL') }}</span>
              </div>
              <div class="mt-1.5 h-1.5 rounded-full bg-slate-200/60 overflow-hidden">
                <div class="bar-fill h-full rounded-full" :class="c.barra" :style="{ width: barras ? `${c.pct}%` : '0%' }"></div>
              </div>
            </button>
          </li>
        </ul>
      </article>
    </section>

    <!-- Usuarios + línea de tiempo -->
    <section class="grid grid-cols-1 xl:grid-cols-3 gap-5 items-start">
      <!-- Actividad por usuario -->
      <article class="card overflow-hidden xl:sticky xl:top-5">
        <header class="flex items-center justify-between px-5 pt-5 pb-3">
          <div>
            <h2 class="text-sm font-bold text-slate-900">Actividad por usuario</h2>
            <p class="text-[11px] text-slate-500">Clic en un usuario para ver solo su rastro</p>
          </div>
          <span class="badge-neutral">{{ resumen?.por_usuario?.length || 0 }}</span>
        </header>
        <div v-if="!resumen" class="px-5 pb-5 space-y-2">
          <div v-for="n in 4" :key="n" class="skeleton h-16"></div>
        </div>
        <EmptyState v-else-if="!resumen.por_usuario.length" titulo="Sin actividad" descripcion="No hay eventos en el período." :icono="Users" />
        <TransitionGroup v-else name="list" tag="ul" class="px-3 pb-3 space-y-1 max-h-[640px] overflow-y-auto">
          <li v-for="u in resumen.por_usuario" :key="u.usuario_id ?? 'sistema'">
            <button
              type="button"
              class="w-full text-left rounded-2xl p-3 transition-all duration-300 cursor-pointer"
              :class="filtros.usuario === u.usuario_id && u.usuario_id
                ? 'bg-white ring-1 ring-sky-400/50 shadow-[0_8px_20px_-12px_rgba(2,132,199,0.5)]'
                : 'hover:bg-white/60'"
              :disabled="!u.usuario_id"
              @click="seleccionarUsuario(filtros.usuario === u.usuario_id ? null : u)"
            >
              <div class="flex items-center gap-3">
                <span class="relative flex items-center justify-center w-10 h-10 rounded-full text-xs font-bold shrink-0" :class="u.usuario_id ? 'glass-brand' : 'bg-slate-200/80 text-slate-600'">
                  {{ iniciales(u.nombre) }}
                  <span
                    v-if="esReciente(u.ultima_actividad)"
                    class="absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full bg-emerald-500 ring-2 ring-white"
                    title="Activo en los últimos 15 minutos"
                  ></span>
                </span>
                <div class="min-w-0 flex-1">
                  <div class="flex items-center justify-between gap-2">
                    <p class="text-sm font-semibold text-slate-900 truncate">{{ u.nombre }}</p>
                    <span class="text-[11px] text-slate-500 shrink-0" :title="fechaCompleta(u.ultima_actividad)">{{ tiempoRelativo(u.ultima_actividad) }}</span>
                  </div>
                  <p class="text-[10px] font-semibold uppercase tracking-wide text-sky-600">{{ u.rol }}</p>
                </div>
              </div>
              <p class="mt-2 text-[11px] text-slate-500 truncate">
                Última acción: <span class="text-slate-700 font-medium">{{ u.ultima_accion || '—' }}</span>
              </p>
              <div class="mt-2 flex items-center gap-2 text-[11px]">
                <span class="badge-neutral !text-[10px]">{{ u.total }} eventos</span>
                <span v-if="u.errores" class="badge-danger !text-[10px]">{{ u.errores }} errores</span>
                <span v-if="u.ultima_ip" class="ml-auto text-slate-400 tabular-nums">{{ u.ultima_ip }}</span>
              </div>
            </button>
          </li>
        </TransitionGroup>
      </article>

      <!-- Línea de tiempo -->
      <article class="card overflow-hidden xl:col-span-2">
        <!-- Filtros -->
        <div class="p-4 border-b border-white/70 space-y-3">
          <div class="grid grid-cols-1 md:grid-cols-12 gap-2.5">
            <div class="relative md:col-span-5">
              <Search class="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input v-model="filtros.q" @input="busquedaDiferida" type="text" placeholder="Buscar acción, detalle, IP…" class="input pl-9" />
            </div>
            <select v-model="filtros.categoria" @change="aplicarFiltros()" class="input md:col-span-3">
              <option value="">Todas las categorías</option>
              <option v-for="c in categorias" :key="c.value" :value="c.value">{{ c.label }}</option>
            </select>
            <select v-model="filtros.resultado" @change="aplicarFiltros()" class="input md:col-span-2">
              <option value="">Todo</option>
              <option value="EXITO">Éxito</option>
              <option value="ERROR">Error</option>
            </select>
            <button type="button" class="btn-secondary md:col-span-2" @click="limpiarFiltros">
              <FilterX class="w-4 h-4" /> Limpiar
            </button>
          </div>
          <div class="grid grid-cols-2 md:grid-cols-12 gap-2.5">
            <label class="md:col-span-3 flex items-center gap-2 text-[11px] font-semibold text-slate-500">
              Desde <input v-model="filtros.desde" @change="rangoActivo = ''; aplicarFiltros()" type="date" class="input !min-h-[36px] !py-1.5" />
            </label>
            <label class="md:col-span-3 flex items-center gap-2 text-[11px] font-semibold text-slate-500">
              Hasta <input v-model="filtros.hasta" @change="rangoActivo = ''; aplicarFiltros()" type="date" class="input !min-h-[36px] !py-1.5" />
            </label>
            <p class="col-span-2 md:col-span-6 self-center text-right text-[11px] text-slate-500">
              {{ totalRegistros.toLocaleString('es-CL') }} registros · página {{ pagina }} de {{ totalPaginas }}
            </p>
          </div>
        </div>

        <!-- Eventos -->
        <div v-if="loading && !logs.length" class="p-5 space-y-2">
          <div v-for="n in 6" :key="n" class="skeleton h-14"></div>
        </div>
        <EmptyState
          v-else-if="!logs.length"
          titulo="Sin registros"
          descripcion="No hay eventos que coincidan con los filtros."
          :icono="ShieldCheck"
        />
        <div v-else class="max-h-[720px] overflow-y-auto" :class="loading ? 'opacity-60 transition-opacity' : 'transition-opacity'">
          <section v-for="grupo in logsPorDia" :key="grupo.dia">
            <h3 class="sticky top-0 z-[2] px-5 py-2 text-[11px] font-bold uppercase tracking-[0.12em] text-slate-500 bg-white/80 backdrop-blur-md border-b border-white/70">
              {{ grupo.titulo }}
              <span class="ml-1 font-semibold normal-case tracking-normal text-slate-400">· {{ grupo.items.length }} eventos</span>
            </h3>
            <ol class="relative px-5 py-2">
              <!-- riel vertical de la línea de tiempo -->
              <span class="absolute left-[39px] top-0 bottom-0 w-px bg-slate-200/80" aria-hidden="true"></span>
              <li
                v-for="log in grupo.items"
                :key="log.id"
                class="evento relative"
                :class="nuevos.has(log.id) ? 'evento-nuevo' : ''"
              >
                <button
                  type="button"
                  class="w-full flex items-start gap-3 py-2.5 text-left rounded-2xl px-2 -mx-2 hover:bg-white/55 transition-colors cursor-pointer"
                  :aria-expanded="expandido === log.id"
                  @click="expandido = expandido === log.id ? null : log.id"
                >
                  <span
                    class="relative z-[1] flex items-center justify-center w-8 h-8 rounded-xl shrink-0 ring-4 ring-[var(--glass-bg-strong)]"
                    :class="log.resultado === 'ERROR' ? 'bg-rose-500 text-white' : infoCategoria(log.categoria).tono"
                  >
                    <component :is="log.resultado === 'ERROR' ? ShieldAlert : infoCategoria(log.categoria).icono" class="w-4 h-4" />
                  </span>
                  <div class="min-w-0 flex-1">
                    <div class="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                      <p class="text-sm font-semibold truncate" :class="log.resultado === 'ERROR' ? 'text-rose-700' : 'text-slate-900'">{{ log.accion }}</p>
                      <span v-if="log.resultado === 'ERROR'" class="badge-danger !text-[10px]">Error</span>
                    </div>
                    <p class="text-[11px] text-slate-500 truncate">
                      <span class="font-semibold text-slate-700">{{ log.usuario_nombre || 'Sistema' }}</span>
                      <span v-if="log.usuario_rol && log.usuario_rol !== 'N/A'"> · {{ log.usuario_rol }}</span>
                      · {{ infoCategoria(log.categoria).label }}
                      <span v-if="log.ip"> · {{ log.ip }}</span>
                    </p>
                  </div>
                  <div class="text-right shrink-0">
                    <p class="text-xs font-semibold text-slate-700 tabular-nums">{{ hora(log.fecha_hora) }}</p>
                    <p class="text-[10px] text-slate-400">{{ tiempoRelativo(log.fecha_hora) }}</p>
                  </div>
                  <ChevronDown class="w-4 h-4 mt-2 text-slate-400 transition-transform duration-300 shrink-0" :class="expandido === log.id ? 'rotate-180' : ''" />
                </button>

                <!-- Detalle expandible -->
                <div class="detalle-wrap" :class="expandido === log.id ? 'abierto' : ''">
                  <div>
                    <dl class="ml-11 mb-3 grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-2 rounded-2xl bg-white/55 border border-white/80 p-4 text-xs">
                      <div class="sm:col-span-2">
                        <dt class="text-[10px] font-bold uppercase tracking-wider text-slate-400">Detalle</dt>
                        <dd class="mt-0.5 text-slate-700 break-words">{{ partes(log.detalle).texto || '—' }}</dd>
                      </div>
                      <div>
                        <dt class="text-[10px] font-bold uppercase tracking-wider text-slate-400">Dispositivo</dt>
                        <dd class="mt-0.5 text-slate-700 flex items-center gap-1.5">
                          <Monitor class="w-3.5 h-3.5 text-slate-400" /> {{ dispositivo(partes(log.detalle).ua) }}
                        </dd>
                      </div>
                      <div>
                        <dt class="text-[10px] font-bold uppercase tracking-wider text-slate-400">Fecha exacta</dt>
                        <dd class="mt-0.5 text-slate-700 tabular-nums">{{ fechaCompleta(log.fecha_hora) }}</dd>
                      </div>
                      <div>
                        <dt class="text-[10px] font-bold uppercase tracking-wider text-slate-400">Dirección IP</dt>
                        <dd class="mt-0.5 text-slate-700 tabular-nums">{{ log.ip || '—' }}</dd>
                      </div>
                      <div>
                        <dt class="text-[10px] font-bold uppercase tracking-wider text-slate-400">ID de registro</dt>
                        <dd class="mt-0.5 text-slate-700 tabular-nums">#{{ log.id }}</dd>
                      </div>
                      <div v-if="log.usuario" class="sm:col-span-2 pt-1">
                        <button
                          type="button"
                          class="btn-secondary btn-sm"
                          @click.stop="seleccionarUsuario({ usuario_id: log.usuario, nombre: log.usuario_nombre })"
                        >
                          <UserRound class="w-3.5 h-3.5" /> Ver todo el rastro de {{ log.usuario_nombre }}
                        </button>
                      </div>
                    </dl>
                  </div>
                </div>
              </li>
            </ol>
          </section>
        </div>

        <!-- Paginación -->
        <div v-if="totalPaginas > 1" class="flex items-center justify-between px-5 py-3 border-t border-white/70">
          <button @click="fetchLogs(pagina - 1)" :disabled="pagina <= 1 || loading" class="btn-secondary btn-sm">
            <ChevronLeft class="w-3.5 h-3.5" /> Anterior
          </button>
          <p class="text-xs text-slate-500 tabular-nums">Página {{ pagina }} de {{ totalPaginas }}</p>
          <button @click="fetchLogs(pagina + 1)" :disabled="pagina >= totalPaginas || loading" class="btn-secondary btn-sm">
            Siguiente <ChevronRight class="w-3.5 h-3.5" />
          </button>
        </div>
      </article>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import {
  Search, Download, RefreshCw, Activity, Users, ShieldAlert, ShieldCheck, LockKeyhole,
  Package, KeyRound, Eye, Settings, Server, Check, X, UserRound, FilterX, ChevronDown,
  ChevronLeft, ChevronRight, Monitor, PackageSearch,
} from 'lucide-vue-next'
import { Bar } from 'vue-chartjs'
import '@/lib/chartTheme'
import api from '@/api/axios'
import { useToast } from '@/composables/useToast'
import StatCard from '@/components/ui/StatCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

const toast = useToast()
const PAGE_SIZE = 50 // AuditoriaPagination.page_size en el backend

// ---- Catálogo de categorías ----
const categorias = [
  { value: 'AUTENTICACION', label: 'Autenticación', icono: KeyRound, tono: 'bg-indigo-100/80 text-indigo-600', barra: 'bg-indigo-500' },
  { value: 'INVENTARIO', label: 'Inventario', icono: Package, tono: 'bg-sky-100/80 text-sky-600', barra: 'bg-sky-500' },
  { value: 'MONITOREO', label: 'Monitoreo', icono: Eye, tono: 'bg-emerald-100/80 text-emerald-600', barra: 'bg-emerald-500' },
  { value: 'ADMINISTRACION', label: 'Administración', icono: Settings, tono: 'bg-amber-100/80 text-amber-600', barra: 'bg-amber-500' },
  { value: 'SISTEMA', label: 'Sistema', icono: Server, tono: 'bg-slate-200/80 text-slate-600', barra: 'bg-slate-400' },
]
const infoCategoria = (v) => categorias.find(c => c.value === v) || categorias[4]

// ---- Estado ----
const filtros = ref({ q: '', categoria: '', resultado: '', usuario: null, desde: '', hasta: '', grupo: '' })
const usuarioSeleccionado = ref(null)
const logs = ref([])
const resumen = ref(null)
const loading = ref(false)
const refrescando = ref(false)
const exportando = ref(false)
const pagina = ref(1)
const totalRegistros = ref(0)
const totalPaginas = computed(() => Math.max(1, Math.ceil(totalRegistros.value / PAGE_SIZE)))
const expandido = ref(null)
const version = ref(0)
const barras = ref(false)
const enVivo = ref(false)
const nuevos = ref(new Set())

// ---- Rangos rápidos ----
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const rangos = [
  { id: 'hoy', etiqueta: 'Hoy', dias: 0 },
  { id: '7d', etiqueta: '7 días', dias: 6 },
  { id: '30d', etiqueta: '30 días', dias: 29 },
  { id: 'todo', etiqueta: 'Todo', dias: null },
]
const rangoActivo = ref('7d')
const aplicarRango = (id, recargar = true) => {
  rangoActivo.value = id
  const r = rangos.find(x => x.id === id)
  if (r.dias === null) {
    filtros.value.desde = ''
    filtros.value.hasta = ''
  } else {
    const hoy = new Date()
    const desde = new Date()
    desde.setDate(hoy.getDate() - r.dias)
    filtros.value.desde = iso(desde)
    filtros.value.hasta = iso(hoy)
  }
  if (recargar) aplicarFiltros()
}
const descripcionRango = computed(() => {
  const r = rangos.find(x => x.id === rangoActivo.value)
  if (r) return r.id === 'todo' ? 'Desde el inicio' : r.id === 'hoy' ? 'Durante el día de hoy' : `Últimos ${r.etiqueta}`
  return 'Período personalizado'
})

// ---- Parámetros compartidos (listado, resumen y exportación) ----
const paramsFiltro = () => {
  const f = filtros.value
  const p = {}
  if (f.q) p.search = f.q
  if (f.categoria) p.categoria = f.categoria
  if (f.resultado) p.resultado = f.resultado
  if (f.usuario) p.usuario = f.usuario
  if (f.desde) p.desde = f.desde
  if (f.hasta) p.hasta = f.hasta
  if (f.grupo) p.grupo = f.grupo
  return p
}

const fetchLogs = async (nuevaPagina = pagina.value, { silencioso = false } = {}) => {
  pagina.value = nuevaPagina
  if (!silencioso) loading.value = true
  try {
    const { data } = await api.get('auditoria/', { params: { ...paramsFiltro(), page: pagina.value } })
    const lista = data.results || data
    // En modo en vivo, se resaltan los eventos que no estaban antes
    if (silencioso && logs.value.length) {
      const antes = new Set(logs.value.map(l => l.id))
      const recien = lista.filter(l => !antes.has(l.id)).map(l => l.id)
      if (recien.length) {
        nuevos.value = new Set(recien)
        setTimeout(() => (nuevos.value = new Set()), 2600)
      }
    }
    logs.value = lista
    totalRegistros.value = data.count ?? lista.length
  } catch (err) {
    console.error('Error al cargar auditoría:', err)
    if (err.response?.status === 403) toast.error('Solo un administrador puede ver la auditoría.')
    else if (!silencioso) toast.error('No se pudo cargar la auditoría.')
  } finally {
    loading.value = false
  }
}

const fetchResumen = async () => {
  try {
    const { data } = await api.get('auditoria/resumen/', { params: paramsFiltro() })
    resumen.value = data
    barras.value = false
    await nextTick()
    requestAnimationFrame(() => (barras.value = true))
  } catch (err) {
    console.error('Error al cargar resumen de auditoría:', err)
  }
}

const aplicarFiltros = () => {
  expandido.value = null
  return Promise.all([fetchLogs(1), fetchResumen()])
}

const refrescar = async ({ silencioso = false } = {}) => {
  refrescando.value = true
  try {
    await Promise.all([fetchLogs(pagina.value, { silencioso: true }), fetchResumen()])
    if (!silencioso) version.value++
  } finally {
    refrescando.value = false
  }
}

let temporizador = null
const busquedaDiferida = () => {
  clearTimeout(temporizador)
  temporizador = setTimeout(aplicarFiltros, 400)
}

const seleccionarUsuario = (u) => {
  usuarioSeleccionado.value = u && u.usuario_id ? u : null
  filtros.value.usuario = usuarioSeleccionado.value?.usuario_id || null
  aplicarFiltros()
}

const limpiarFiltros = () => {
  filtros.value = { q: '', categoria: '', resultado: '', usuario: null, desde: '', hasta: '', grupo: '' }
  usuarioSeleccionado.value = null
  aplicarRango('7d')
}

// ---- Modo en vivo: refresco silencioso cada 15 s ----
let intervalo = null
watch(enVivo, (on) => {
  clearInterval(intervalo)
  if (on) {
    refrescar({ silencioso: true })
    intervalo = setInterval(() => refrescar({ silencioso: true }), 15000)
  }
})
onBeforeUnmount(() => {
  clearInterval(intervalo)
  clearTimeout(temporizador)
})

// ---- Exportación ----
const exportarExcel = async () => {
  exportando.value = true
  try {
    const response = await api.get('auditoria/exportar/', { params: paramsFiltro(), responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([response.data]))
    const a = document.createElement('a')
    a.href = url
    a.download = `auditoria_clinica_maro_${iso(new Date())}.xlsx`
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.URL.revokeObjectURL(url)
    toast.success('Bitácora exportada a Excel.')
  } catch (err) {
    console.error('Error al exportar:', err)
    toast.error('No se pudo exportar la auditoría.')
  } finally {
    exportando.value = false
  }
}

// ---- Derivados para gráficos y listas ----
const serieTotal = computed(() => resumen.value?.serie_diaria.map(d => d.exito + d.error))
const serieErrores = computed(() => resumen.value?.serie_diaria.map(d => d.error))
const porcentajeErrores = computed(() => {
  const t = resumen.value?.totales
  if (!t?.eventos) return 0
  return ((t.errores / t.eventos) * 100).toFixed(1)
})

const categoriasConTotal = computed(() => {
  const mapa = Object.fromEntries((resumen.value?.por_categoria || []).map(c => [c.categoria, c.total]))
  const max = Math.max(1, ...Object.values(mapa))
  return categorias.map(c => ({ ...c, total: mapa[c.value] || 0, pct: ((mapa[c.value] || 0) / max) * 100 }))
})

const chartActividad = computed(() => {
  const serie = resumen.value?.serie_diaria
  if (!serie?.length) return null
  return {
    labels: serie.map(d => {
      const [, m, dd] = d.fecha.split('-')
      return `${dd}/${m}`
    }),
    datasets: [
      { label: 'Exitosos', data: serie.map(d => d.exito), backgroundColor: '#0ea5e9', stack: 'a' },
      { label: 'Con error', data: serie.map(d => d.error), backgroundColor: '#f43f5e', stack: 'a' },
    ],
  }
})
const opcionesActividad = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index', intersect: false },
  plugins: { legend: { position: 'bottom' } },
  scales: {
    x: { stacked: true, grid: { display: false }, border: { display: false } },
    y: { stacked: true, beginAtZero: true, border: { display: false }, grid: { color: 'rgba(148,163,184,0.16)' }, ticks: { precision: 0, maxTicksLimit: 5 } },
  },
  datasets: { bar: { categoryPercentage: 0.7, barPercentage: 0.9 } },
  animation: {
    delay: (ctx) => (ctx.type === 'data' && ctx.mode === 'default' ? ctx.dataIndex * 40 : 0),
  },
}

// Agrupa los eventos por día para la línea de tiempo
const logsPorDia = computed(() => {
  const hoy = iso(new Date())
  const ayer = iso(new Date(Date.now() - 86400000))
  const grupos = []
  for (const log of logs.value) {
    const d = new Date(log.fecha_hora)
    const dia = iso(d)
    let g = grupos[grupos.length - 1]
    if (!g || g.dia !== dia) {
      const titulo = dia === hoy ? 'Hoy' : dia === ayer ? 'Ayer'
        : d.toLocaleDateString('es-CL', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
      g = { dia, titulo, items: [] }
      grupos.push(g)
    }
    g.items.push(log)
  }
  return grupos
})

// ---- Formatos ----
const hora = (s) => new Date(s).toLocaleTimeString('es-CL', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
const fechaCompleta = (s) => (s ? new Date(s).toLocaleString('es-CL', {
  day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit',
}) : '—')

const ahora = ref(Date.now())
const reloj = setInterval(() => (ahora.value = Date.now()), 30000)
onBeforeUnmount(() => clearInterval(reloj))

const tiempoRelativo = (s) => {
  if (!s) return '—'
  const seg = Math.max(0, Math.round((ahora.value - new Date(s).getTime()) / 1000))
  if (seg < 45) return 'justo ahora'
  const min = Math.round(seg / 60)
  if (min < 60) return `hace ${min} min`
  const h = Math.round(min / 60)
  if (h < 24) return `hace ${h} h`
  const d = Math.round(h / 24)
  return d === 1 ? 'ayer' : `hace ${d} días`
}
const esReciente = (s) => s && ahora.value - new Date(s).getTime() < 15 * 60 * 1000

const iniciales = (nombre = '') => nombre.trim().split(/\s+/).slice(0, 2).map(p => p[0]?.toUpperCase() || '').join('') || 'SI'

// El backend anexa " | UA: <user-agent>" al detalle: se separa para mostrarlo legible
const partes = (detalle = '') => {
  const txt = detalle || ''
  const i = txt.lastIndexOf('UA: ')
  if (i === -1) return { texto: txt, ua: '' }
  return { texto: txt.slice(0, i).replace(/\s*\|\s*$/, '').trim(), ua: txt.slice(i + 4).trim() }
}
const dispositivo = (ua) => {
  if (!ua) return 'No informado'
  const nav = /Edg\//.test(ua) ? 'Edge' : /OPR\//.test(ua) ? 'Opera' : /Firefox\//.test(ua) ? 'Firefox'
    : /Chrome\//.test(ua) ? 'Chrome' : /Safari\//.test(ua) ? 'Safari' : /python|curl|axios|PostmanRuntime/i.test(ua) ? 'Cliente API' : 'Navegador'
  const so = /Windows/.test(ua) ? 'Windows' : /Android/.test(ua) ? 'Android' : /iPhone|iPad/.test(ua) ? 'iOS'
    : /Mac OS X/.test(ua) ? 'macOS' : /Linux/.test(ua) ? 'Linux' : 'SO desconocido'
  return `${nav} · ${so}`
}

onMounted(() => {
  aplicarRango('7d', false)
  aplicarFiltros()
})
</script>

<style scoped>
.bar-fill {
  transition: width 1s var(--ease-out-expo);
}

/* Detalle expandible con altura animada (grid 0fr → 1fr) */
.detalle-wrap {
  display: grid;
  grid-template-rows: 0fr;
  transition: grid-template-rows 0.45s var(--ease-out-expo);
}
.detalle-wrap > div {
  overflow: hidden;
}
.detalle-wrap.abierto {
  grid-template-rows: 1fr;
}

/* Eventos nuevos (modo en vivo) */
.evento-nuevo > button {
  animation: evento-nuevo 2.4s var(--ease-out-expo);
}
@keyframes evento-nuevo {
  0% { background-color: rgba(16, 185, 129, 0.22); transform: translateX(-6px); }
  25% { transform: translateX(0); }
  100% { background-color: transparent; }
}
</style>
