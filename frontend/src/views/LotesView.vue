<template>
  <div class="p-5 md:p-7 space-y-5 w-full max-w-[1500px] mx-auto">
    <header class="flex flex-col md:flex-row md:items-end justify-between gap-4 pt-1">
      <div>
        <h1 class="page-title">Trazabilidad y conteo</h1>
        <p class="page-subtitle">Busca o escanea un lote para ver su historia, bloquearlo o contarlo</p>
      </div>
      <nav class="flex gap-2" role="tablist">
        <button
          v-for="t in [{ id: 'traza', label: 'Trazabilidad', icono: ScanSearch }, { id: 'conteos', label: 'Conteos físicos', icono: ClipboardCheck }]"
          :key="t.id" type="button" role="tab" :aria-selected="pestana === t.id"
          class="inline-flex items-center gap-2 px-4 py-2 rounded-full text-sm font-semibold transition-all duration-300 cursor-pointer"
          :class="pestana === t.id ? 'glass-brand' : 'chip hover:bg-white/90'"
          @click="pestana = t.id"
        >
          <component :is="t.icono" class="w-4 h-4" /> {{ t.label }}
          <span v-if="t.id === 'conteos' && pendientes" class="px-1.5 rounded-full text-[11px] font-bold bg-amber-400 text-amber-950">{{ pendientes }}</span>
        </button>
      </nav>
    </header>

    <!-- Buscador -->
    <div class="card p-4">
      <form class="flex flex-col md:flex-row gap-2.5" @submit.prevent="buscar">
        <div class="relative flex-1">
          <Search class="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input v-model="q" type="text" class="input pl-9" placeholder="Número de lote, código de barras o nombre del insumo…" @input="buscarDiferido" />
        </div>
        <button type="button" class="btn-secondary" @click="escaner = true"><ScanLine class="w-4 h-4" /> Cámara</button>
        <LectorIndicador class="self-center" :leyendo="lector.leyendo.value" :ultimo="lector.ultimoCodigo.value" />
        <button type="submit" class="btn-primary"><Search class="w-4 h-4" /> Buscar</button>
      </form>
      <TransitionGroup v-if="resultados.length && !seleccion" name="list" tag="ul" class="mt-3 grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-2">
        <li v-for="r in resultados" :key="r.id">
          <button type="button" class="w-full text-left rounded-2xl p-3 bg-white/55 border border-white/80 hover:bg-white/85 transition-colors cursor-pointer" @click="abrirLote(r.id)">
            <div class="flex items-center justify-between gap-2">
              <span class="font-bold text-slate-900 tabular-nums">{{ r.numero_lote }}</span>
              <span v-if="r.bloqueado" class="badge-warning"><Lock class="w-3 h-3" /> Bloqueado</span>
              <span v-else class="text-xs font-semibold text-slate-600 tabular-nums">{{ r.cantidad_actual }} u.</span>
            </div>
            <p class="text-xs text-slate-500 truncate">{{ r.producto_nombre }} · vence {{ fecha(r.fecha_vencimiento) }}</p>
          </button>
        </li>
      </TransitionGroup>
      <p v-else-if="buscado && !resultados.length && !seleccion" class="mt-3 text-sm text-slate-500">Sin resultados para “{{ q }}”.</p>
    </div>

    <BarcodeScanner :visible="escaner" @cerrar="escaner = false" @detectado="alEscanear" />

    <!-- ===================== TRAZABILIDAD ===================== -->
    <template v-if="pestana === 'traza'">
      <div v-if="cargandoLote" class="grid grid-cols-1 xl:grid-cols-3 gap-5"><div v-for="n in 3" :key="n" class="skeleton h-48 !rounded-3xl"></div></div>
      <EmptyState v-else-if="!seleccion" titulo="Selecciona un lote" descripcion="Busca por número de lote o escanea el código de barras del insumo." :icono="ScanSearch" />

      <div v-else class="space-y-5">
        <!-- Ficha del lote -->
        <article class="card p-6 relative overflow-hidden">
          <div class="flex flex-col lg:flex-row lg:items-start justify-between gap-5">
            <div class="min-w-0">
              <div class="flex flex-wrap items-center gap-2">
                <h2 class="text-2xl font-bold text-slate-900 tabular-nums">Lote {{ seleccion.numero_lote }}</h2>
                <span v-if="seleccion.bloqueado" class="badge-warning"><Lock class="w-3 h-3" /> Bloqueado</span>
                <span v-if="seleccion.vencido" class="badge-danger">Vencido</span>
                <span v-else-if="seleccion.dias_para_vencer <= 30" class="badge-warning">Vence en {{ seleccion.dias_para_vencer }} días</span>
                <span v-else class="badge-success">Vigente</span>
              </div>
              <p class="text-sm text-slate-600 mt-1">{{ seleccion.producto.nombre }} · código {{ seleccion.producto.codigo_barras }}</p>
              <p v-if="seleccion.bloqueado" class="mt-2 text-xs text-amber-800 bg-amber-50/80 border border-amber-200/70 rounded-xl px-3 py-2">
                Bloqueado por {{ seleccion.bloqueado_por }} el {{ fechaHora(seleccion.fecha_bloqueo) }}: {{ seleccion.motivo_bloqueo }}
              </p>
            </div>
            <div v-if="puedeGestionar" class="flex flex-wrap gap-2 shrink-0">
              <button type="button" class="btn-secondary btn-sm" @click="abrirConteo"><ClipboardCheck class="w-3.5 h-3.5" /> Registrar conteo</button>
              <button v-if="!seleccion.bloqueado" type="button" class="btn-secondary btn-sm" @click="abrirAccion('bloquear')"><Lock class="w-3.5 h-3.5 text-amber-600" /> Bloquear</button>
              <button v-else type="button" class="btn-secondary btn-sm" @click="abrirAccion('desbloquear')"><LockOpen class="w-3.5 h-3.5 text-emerald-600" /> Desbloquear</button>
              <button v-if="seleccion.saldo.actual > 0" type="button" class="btn-danger btn-sm" @click="abrirAccion('retirar')"><PackageX class="w-3.5 h-3.5" /> Retirar</button>
            </div>
          </div>

          <dl class="mt-5 grid grid-cols-2 lg:grid-cols-4 gap-3">
            <div class="rounded-2xl bg-white/55 border border-white/80 p-3">
              <dt class="text-[10px] font-bold uppercase tracking-wider text-slate-400">Saldo</dt>
              <dd class="text-xl font-bold text-slate-900 tabular-nums">{{ seleccion.saldo.actual }} <span class="text-xs font-medium text-slate-500">/ {{ seleccion.saldo.inicial }} {{ seleccion.producto.unidad_medida }}</span></dd>
            </div>
            <div class="rounded-2xl bg-white/55 border border-white/80 p-3">
              <dt class="text-[10px] font-bold uppercase tracking-wider text-slate-400">Vencimiento</dt>
              <dd class="text-xl font-bold text-slate-900 tabular-nums">{{ fecha(seleccion.fecha_vencimiento) }}</dd>
            </div>
            <div class="rounded-2xl bg-white/55 border border-white/80 p-3">
              <dt class="text-[10px] font-bold uppercase tracking-wider text-slate-400">Origen</dt>
              <dd class="text-sm font-semibold text-slate-900">
                <router-link v-if="seleccion.origen.orden_id" :to="{ path: '/ordenes-compra', query: { orden: seleccion.origen.orden_id } }" class="text-sky-700 hover:underline">
                  OC-{{ seleccion.origen.orden_id }}
                </router-link>
                <span v-else>Ingreso directo</span>
                <span class="block text-xs font-medium text-slate-500 truncate">{{ seleccion.origen.proveedor || 'Proveedor no registrado' }}</span>
              </dd>
            </div>
            <div class="rounded-2xl bg-white/55 border border-white/80 p-3">
              <dt class="text-[10px] font-bold uppercase tracking-wider text-slate-400">Compra</dt>
              <dd class="text-sm font-semibold text-slate-900 tabular-nums">{{ fecha(seleccion.origen.fecha_compra) }}
                <span class="block text-xs font-medium text-slate-500">${{ Math.round(seleccion.origen.costo_unitario).toLocaleString('es-CL') }} c/u</span>
              </dd>
            </div>
          </dl>
        </article>

        <div class="grid grid-cols-1 xl:grid-cols-3 gap-5 items-start">
          <!-- Línea de tiempo -->
          <article class="card p-6 xl:col-span-2">
            <h3 class="text-sm font-bold text-slate-900 mb-1">Historia del lote</h3>
            <p class="text-[11px] text-slate-500 mb-4">Recepción, movimientos, consumos en kits, bloqueos y conteos, en orden cronológico</p>
            <EmptyState v-if="!eventos.length" titulo="Sin movimientos" descripcion="Este lote aún no registra movimientos." :icono="History" />
            <ol v-else class="relative space-y-1">
              <span class="absolute left-[15px] top-2 bottom-2 w-px bg-slate-200/80" aria-hidden="true"></span>
              <li v-for="(e, i) in eventos" :key="i" class="relative flex gap-3 py-2">
                <span class="relative z-[1] flex items-center justify-center w-8 h-8 rounded-xl shrink-0 ring-4 ring-[var(--glass-bg)]" :class="e.tono">
                  <component :is="e.icono" class="w-4 h-4" />
                </span>
                <div class="min-w-0 flex-1">
                  <div class="flex flex-wrap items-baseline justify-between gap-x-3">
                    <p class="text-sm font-semibold text-slate-900">{{ e.titulo }}</p>
                    <p class="text-[11px] text-slate-500 tabular-nums">{{ fechaHora(e.fecha) }}</p>
                  </div>
                  <p class="text-xs text-slate-600">{{ e.detalle }}</p>
                  <p v-if="e.usuario" class="text-[11px] text-slate-400">por {{ e.usuario }}</p>
                </div>
              </li>
            </ol>
          </article>

          <!-- Resumen lateral -->
          <aside class="space-y-5">
            <article class="card p-5">
              <h3 class="text-sm font-bold text-slate-900 mb-3">Consumos en kits</h3>
              <p v-if="!seleccion.consumos_kit.length" class="text-xs text-slate-500">Sin consumos en kits registrados.</p>
              <ul v-else class="space-y-2">
                <li v-for="(c, i) in seleccion.consumos_kit" :key="i" class="text-xs flex justify-between gap-2">
                  <span class="text-slate-700 truncate">{{ c.detalle }}</span>
                  <span class="font-bold text-slate-900 tabular-nums shrink-0">−{{ c.cantidad }}</span>
                </li>
              </ul>
            </article>
            <article class="card p-5">
              <h3 class="text-sm font-bold text-slate-900 mb-3">Conteos físicos</h3>
              <p v-if="!seleccion.conteos.length" class="text-xs text-slate-500">Sin conteos.</p>
              <ul v-else class="space-y-2">
                <li v-for="c in seleccion.conteos" :key="c.id" class="text-xs">
                  <div class="flex justify-between gap-2">
                    <span class="text-slate-700">Sistema {{ c.cantidad_sistema }} → contado {{ c.cantidad_contada }}</span>
                    <span :class="estadoConteo(c.estado).badge">{{ estadoConteo(c.estado).label }}</span>
                  </div>
                  <p class="text-slate-400">{{ fechaHora(c.fecha_conteo) }} · {{ c.contado_por_nombre }}</p>
                </li>
              </ul>
            </article>
          </aside>
        </div>
      </div>
    </template>

    <!-- ===================== CONTEOS ===================== -->
    <section v-else class="card overflow-hidden">
      <div class="flex flex-wrap items-center justify-between gap-3 px-5 py-4 border-b border-white/70">
        <div class="flex gap-1.5">
          <button v-for="f in filtrosConteo" :key="f.id" type="button" class="px-3 py-1.5 rounded-full text-xs font-semibold cursor-pointer transition-colors"
                  :class="filtroConteo === f.id ? 'glass-brand' : 'chip hover:bg-white/90'" @click="filtroConteo = f.id; cargarConteos()">{{ f.label }}</button>
        </div>
        <p class="text-[11px] text-slate-500">El stock solo cambia cuando un administrador aprueba el conteo.</p>
      </div>
      <div v-if="cargandoConteos && !conteos.length" class="p-5 space-y-2"><div v-for="n in 3" :key="n" class="skeleton h-14"></div></div>
      <EmptyState v-else-if="!conteos.length" titulo="Sin conteos" descripcion="Registra un conteo desde la ficha de un lote." :icono="ClipboardCheck" />
      <div v-else class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <thead class="bg-white/45 border-b border-white/80 text-slate-500 font-semibold uppercase text-[11px] tracking-wider">
            <tr>
              <th class="px-5 py-3">Lote</th><th class="px-5 py-3 text-right">Sistema</th><th class="px-5 py-3 text-right">Contado</th>
              <th class="px-5 py-3 text-right">Diferencia</th><th class="px-5 py-3">Motivo · responsable</th><th class="px-5 py-3">Estado</th><th class="px-5 py-3 text-right"></th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-200/50">
            <tr v-for="c in conteos" :key="c.id" class="hover:bg-white/55 transition-colors">
              <td class="px-5 py-3">
                <button type="button" class="font-bold text-sky-700 hover:underline cursor-pointer tabular-nums" @click="pestana = 'traza'; abrirLote(c.lote)">{{ c.numero_lote }}</button>
                <p class="text-[11px] text-slate-500">{{ c.producto_nombre }}</p>
              </td>
              <td class="px-5 py-3 text-right tabular-nums">{{ c.cantidad_sistema }}</td>
              <td class="px-5 py-3 text-right tabular-nums font-semibold">{{ c.cantidad_contada }}</td>
              <td class="px-5 py-3 text-right tabular-nums font-bold" :class="c.diferencia < 0 ? 'text-rose-600' : c.diferencia > 0 ? 'text-emerald-600' : 'text-slate-500'">
                {{ c.diferencia > 0 ? '+' : '' }}{{ c.diferencia }}
              </td>
              <td class="px-5 py-3 text-xs">
                <p class="text-slate-700">{{ c.motivo }}</p>
                <p class="text-slate-400">{{ c.contado_por_nombre }} · {{ fechaHora(c.fecha_conteo) }}</p>
                <p v-if="c.revisado_por_nombre" class="text-slate-400">Revisó {{ c.revisado_por_nombre }}{{ c.comentario_revision ? `: ${c.comentario_revision}` : '' }}</p>
              </td>
              <td class="px-5 py-3"><span :class="estadoConteo(c.estado).badge">{{ estadoConteo(c.estado).label }}</span></td>
              <td class="px-5 py-3">
                <div v-if="c.estado === 'PENDIENTE' && esAdmin" class="flex justify-end gap-1.5">
                  <button type="button" class="btn-success btn-sm" :disabled="revisando === c.id" @click="revisar(c, true)"><Check class="w-3.5 h-3.5" /> Aprobar</button>
                  <button type="button" class="btn-secondary btn-sm" :disabled="revisando === c.id" @click="revisar(c, false)"><X class="w-3.5 h-3.5" /> Rechazar</button>
                </div>
                <p v-else-if="c.estado === 'PENDIENTE'" class="text-[11px] text-slate-400 text-right">Espera aprobación de un administrador</p>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- Modal: bloquear / desbloquear / retirar -->
    <BaseModal :visible="!!accion" :titulo="tituloAccion" tamano="sm" @cerrar="accion = null">
      <form id="form-lote-accion" class="space-y-3" @submit.prevent="confirmarAccion">
        <p class="text-sm text-slate-600">{{ descripcionAccion }}</p>
        <label class="label" for="motivo-lote">Motivo *</label>
        <textarea id="motivo-lote" v-model="motivo" rows="3" class="input" required minlength="5"></textarea>
        <p v-if="errorAccion" class="error-text">{{ errorAccion }}</p>
      </form>
      <template #footer>
        <div class="flex justify-end gap-2">
          <button type="button" class="btn-secondary" @click="accion = null">Cancelar</button>
          <button type="submit" form="form-lote-accion" :disabled="enviando" :class="accion === 'retirar' ? 'btn-danger' : 'btn-primary'">
            {{ enviando ? 'Guardando…' : 'Confirmar' }}
          </button>
        </div>
      </template>
    </BaseModal>

    <!-- Modal: conteo físico -->
    <BaseModal :visible="conteoAbierto" :titulo="`Conteo físico · lote ${seleccion?.numero_lote || ''}`" subtitulo="Queda pendiente hasta que un administrador lo apruebe." tamano="sm" @cerrar="conteoAbierto = false">
      <form id="form-conteo" class="space-y-4" @submit.prevent="guardarConteo">
        <div class="grid grid-cols-2 gap-3">
          <div class="rounded-2xl bg-white/55 border border-white/80 p-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-slate-400">En sistema</p>
            <p class="text-2xl font-bold text-slate-900 tabular-nums">{{ seleccion?.saldo.actual }}</p>
          </div>
          <div>
            <label class="label" for="cantidad-contada">Cantidad contada *</label>
            <input id="cantidad-contada" v-model.number="formConteo.cantidad" type="number" min="0" step="1" class="input text-lg font-bold" required />
          </div>
        </div>
        <Transition name="fade">
          <p v-if="formConteo.cantidad !== '' && formConteo.cantidad !== null" class="text-sm font-semibold rounded-xl px-3 py-2"
             :class="difConteo === 0 ? 'bg-emerald-50/80 text-emerald-700' : 'bg-amber-50/80 text-amber-800'">
            Diferencia con el sistema: {{ difConteo > 0 ? '+' : '' }}{{ difConteo }} u.
          </p>
        </Transition>
        <div>
          <label class="label" for="motivo-conteo">Motivo / observación *</label>
          <textarea id="motivo-conteo" v-model="formConteo.motivo" rows="2" class="input" required minlength="5" placeholder="Ej: Conteo mensual de bodega"></textarea>
        </div>
        <p class="text-[11px] text-slate-500">Responsable: <strong>{{ authStore.userName }}</strong></p>
        <p v-if="errorConteo" class="error-text">{{ errorConteo }}</p>
      </form>
      <template #footer>
        <div class="flex justify-end gap-2">
          <button type="button" class="btn-secondary" @click="conteoAbierto = false">Cancelar</button>
          <button type="submit" form="form-conteo" class="btn-primary" :disabled="enviando">{{ enviando ? 'Guardando…' : 'Registrar conteo' }}</button>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Search, ScanLine, ScanSearch, ClipboardCheck, Lock, LockOpen, PackageX, History, Check, X,
  PackagePlus, PackageMinus, ArrowLeftRight, Boxes, SlidersHorizontal, Trash2,
} from 'lucide-vue-next'
import api from '@/api/axios'
import { useAuthStore } from '@/stores/authStore'
import { useToast } from '@/composables/useToast'
import BaseModal from '@/components/ui/BaseModal.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import BarcodeScanner from '@/components/BarcodeScanner.vue'
import LectorIndicador from '@/components/ui/LectorIndicador.vue'
import { useLectorCodigo } from '@/composables/useLectorCodigo'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const toast = useToast()

const esAdmin = computed(() => authStore.userRole === 'ADMINISTRADOR')
const puedeGestionar = computed(() => ['ADMINISTRADOR', 'BODEGA'].includes(authStore.userRole))

const pestana = ref(route.query.pestana === 'conteos' ? 'conteos' : 'traza')
const q = ref(route.query.codigo || '')
const resultados = ref([])
const buscado = ref(false)
const escaner = ref(false)
const seleccion = ref(null)
const cargandoLote = ref(false)

// ---- Búsqueda ----
let t = null
const buscarDiferido = () => { clearTimeout(t); seleccion.value = null; t = setTimeout(buscar, 350) }
const buscar = async () => {
  if (!q.value.trim()) { resultados.value = []; buscado.value = false; return }
  const { data } = await api.get('lotes/buscar/', { params: { q: q.value.trim() } })
  resultados.value = data
  buscado.value = true
  if (data.length === 1) abrirLote(data[0].id)
}
const alEscanear = (codigo) => { escaner.value = false; clearTimeout(t); q.value = codigo; seleccion.value = null; buscar() }
// Pistola lectora: escanear en cualquier momento abre el lote
const lector = useLectorCodigo(alEscanear)

const abrirLote = async (id) => {
  cargandoLote.value = true
  try {
    const { data } = await api.get('lotes/trazabilidad/', { params: { id } })
    seleccion.value = data[0]
    router.replace({ query: { ...route.query, id, codigo: undefined } })
  } catch (err) {
    toast.error(err.response?.data?.error || 'No se pudo cargar el lote.')
  } finally {
    cargandoLote.value = false
  }
}

// ---- Línea de tiempo unificada ----
const TIPO_MOV = {
  ENTRADA: { icono: PackagePlus, tono: 'bg-emerald-100/80 text-emerald-600' },
  CONSUMO: { icono: PackageMinus, tono: 'bg-sky-100/80 text-sky-600' },
  TRASLADO: { icono: ArrowLeftRight, tono: 'bg-indigo-100/80 text-indigo-600' },
  MERMA_PERDIDA: { icono: Trash2, tono: 'bg-rose-100/80 text-rose-600' },
  MERMA_VENCIMIENTO: { icono: Trash2, tono: 'bg-rose-100/80 text-rose-600' },
  AJUSTE: { icono: SlidersHorizontal, tono: 'bg-amber-100/80 text-amber-600' },
}
const eventos = computed(() => {
  const s = seleccion.value
  if (!s) return []
  const lista = s.movimientos.map(m => ({
    fecha: m.fecha,
    titulo: `${m.tipo_display} · ${m.cantidad > 0 && m.tipo !== 'ENTRADA' && m.tipo !== 'AJUSTE' ? '−' : m.cantidad > 0 ? '+' : ''}${m.cantidad} u.`,
    detalle: m.motivo || '—',
    usuario: m.usuario,
    ...(m.tipo === 'CONSUMO' && (m.motivo || '').toLowerCase().startsWith('consumo de ')
      ? { icono: Boxes, tono: 'bg-violet-100/80 text-violet-600' }
      : TIPO_MOV[m.tipo] || TIPO_MOV.AJUSTE),
  }))
  s.historial.forEach(h => lista.push({
    fecha: h.fecha,
    titulo: { BLOQUEO: 'Lote bloqueado', DESBLOQUEO: 'Lote desbloqueado', RETIRO: 'Lote retirado' }[h.tipo] || h.tipo,
    detalle: h.motivo, usuario: h.usuario_nombre,
    icono: h.tipo === 'DESBLOQUEO' ? LockOpen : h.tipo === 'RETIRO' ? PackageX : Lock,
    tono: h.tipo === 'DESBLOQUEO' ? 'bg-emerald-100/80 text-emerald-600' : 'bg-amber-100/80 text-amber-600',
  }))
  s.conteos.forEach(c => lista.push({
    fecha: c.fecha_conteo,
    titulo: `Conteo físico ${estadoConteo(c.estado).label.toLowerCase()}`,
    detalle: `Sistema ${c.cantidad_sistema}, contado ${c.cantidad_contada} (${c.diferencia > 0 ? '+' : ''}${c.diferencia}). ${c.motivo}`,
    usuario: c.contado_por_nombre, icono: ClipboardCheck, tono: 'bg-slate-200/80 text-slate-600',
  }))
  return lista.sort((a, b) => new Date(b.fecha) - new Date(a.fecha))
})

// ---- Acciones sobre el lote ----
const accion = ref(null)
const motivo = ref('')
const errorAccion = ref('')
const enviando = ref(false)
const TEXTOS = {
  bloquear: { titulo: 'Bloquear lote', desc: 'No podrá consumirse manualmente ni será elegido por FEFO al consumir kits. Queda en el historial.' },
  desbloquear: { titulo: 'Desbloquear lote', desc: 'El lote vuelve a estar disponible para consumo.' },
  retirar: { titulo: 'Retirar lote', desc: 'Se descontará todo el saldo como merma (vencimiento o pérdida).' },
}
const tituloAccion = computed(() => accion.value ? `${TEXTOS[accion.value].titulo} ${seleccion.value?.numero_lote}` : '')
const descripcionAccion = computed(() => accion.value ? TEXTOS[accion.value].desc : '')
const abrirAccion = (a) => { accion.value = a; motivo.value = ''; errorAccion.value = '' }
const confirmarAccion = async () => {
  if (enviando.value) return
  enviando.value = true
  try {
    await api.post(`lotes/${seleccion.value.id}/${accion.value}/`, { motivo: motivo.value })
    toast.success(`${TEXTOS[accion.value].titulo}: listo.`)
    accion.value = null
    await abrirLote(seleccion.value.id)
  } catch (err) {
    errorAccion.value = err.response?.data?.error || 'No se pudo completar la acción.'
  } finally {
    enviando.value = false
  }
}

// ---- Conteo ----
const conteoAbierto = ref(false)
const formConteo = ref({ cantidad: '', motivo: '' })
const errorConteo = ref('')
const difConteo = computed(() => (Number(formConteo.value.cantidad) || 0) - (seleccion.value?.saldo.actual || 0))
const abrirConteo = () => { formConteo.value = { cantidad: '', motivo: '' }; errorConteo.value = ''; conteoAbierto.value = true }
const guardarConteo = async () => {
  if (enviando.value) return
  enviando.value = true
  errorConteo.value = ''
  try {
    await api.post('conteos/', { lote: seleccion.value.id, cantidad_contada: formConteo.value.cantidad, motivo: formConteo.value.motivo })
    toast.success('Conteo registrado. Queda pendiente de aprobación.')
    conteoAbierto.value = false
    await Promise.all([abrirLote(seleccion.value.id), cargarConteos()])
  } catch (err) {
    errorConteo.value = err.response?.data?.error || 'No se pudo registrar el conteo.'
  } finally {
    enviando.value = false
  }
}

const filtrosConteo = [{ id: 'PENDIENTE', label: 'Pendientes' }, { id: '', label: 'Todos' }]
const filtroConteo = ref('PENDIENTE')
const conteos = ref([])
const pendientes = ref(0)
const cargandoConteos = ref(false)
const revisando = ref(null)
const cargarConteos = async () => {
  cargandoConteos.value = true
  try {
    const [lista, pend] = await Promise.all([
      api.get('conteos/', { params: filtroConteo.value ? { estado: filtroConteo.value } : {} }),
      api.get('conteos/', { params: { estado: 'PENDIENTE' } }),
    ])
    conteos.value = lista.data.results || lista.data
    pendientes.value = (pend.data.results || pend.data).length
  } finally {
    cargandoConteos.value = false
  }
}
const revisar = async (c, aprobar) => {
  revisando.value = c.id
  try {
    await api.post(`conteos/${c.id}/${aprobar ? 'aprobar' : 'rechazar'}/`, {})
    toast.success(aprobar ? `Conteo aprobado: ajuste de ${c.diferencia > 0 ? '+' : ''}${c.diferencia} u.` : 'Conteo rechazado; el stock no cambió.')
    await cargarConteos()
  } catch (err) {
    toast.error(err.response?.data?.error || 'No se pudo revisar el conteo.')
  } finally {
    revisando.value = null
  }
}

const ESTADO_CONTEO = {
  PENDIENTE: { label: 'Pendiente', badge: 'badge-warning' },
  APROBADO: { label: 'Aprobado', badge: 'badge-success' },
  RECHAZADO: { label: 'Rechazado', badge: 'badge-neutral' },
}
const estadoConteo = (e) => ESTADO_CONTEO[e] || ESTADO_CONTEO.PENDIENTE

const fecha = (f) => (f ? String(f).slice(0, 10).split('-').reverse().join('/') : '—')
const fechaHora = (f) => (f ? new Date(f).toLocaleString('es-CL', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—')

watch(pestana, (p) => { if (p === 'conteos') cargarConteos() })

onMounted(() => {
  cargarConteos()
  if (route.query.id) abrirLote(route.query.id)
  else if (q.value) buscar()
})
</script>
