<template>
  <div class="p-5 md:p-7 space-y-5 w-full max-w-[1500px] mx-auto">
    <header class="flex flex-col md:flex-row md:items-end justify-between gap-4 pt-1">
      <div>
        <h1 class="page-title">Alertas de inventario</h1>
        <p class="page-subtitle">Revisa cada alerta y actúa: reponer, retirar o bloquear</p>
      </div>
      <button type="button" class="chip hover:bg-white/90 transition-colors cursor-pointer" :disabled="cargando" @click="cargar">
        <RefreshCw class="w-3.5 h-3.5" :class="cargando ? 'animate-spin' : ''" /> Actualizar
      </button>
    </header>

    <!-- Pestañas -->
    <nav class="flex flex-wrap gap-2" role="tablist">
      <button
        v-for="t in pestanas"
        :key="t.id"
        type="button"
        role="tab"
        :aria-selected="tipo === t.id"
        class="inline-flex items-center gap-2 px-4 py-2 rounded-full text-sm font-semibold transition-all duration-300 cursor-pointer"
        :class="tipo === t.id ? 'glass-brand' : 'chip hover:bg-white/90'"
        @click="cambiarTipo(t.id)"
      >
        <component :is="t.icono" class="w-4 h-4" />
        {{ t.etiqueta }}
        <span class="px-1.5 rounded-full text-[11px] font-bold tabular-nums" :class="tipo === t.id ? 'bg-white/25' : t.tono">{{ t.total }}</span>
      </button>
    </nav>

    <!-- ===================== CRÍTICOS ===================== -->
    <section v-if="tipo === 'criticos'" class="card overflow-hidden">
      <div v-if="cargando && !criticos.length" class="p-5 space-y-2"><div v-for="n in 4" :key="n" class="skeleton h-16"></div></div>
      <EmptyState v-else-if="!criticos.length" titulo="Sin insumos críticos" descripcion="Todos los insumos están sobre su stock mínimo." :icono="CheckCircle2" />
      <ul v-else class="divide-y divide-slate-200/50">
        <li v-for="c in criticos" :key="c.id" class="p-5 grid grid-cols-1 lg:grid-cols-[1.4fr_1fr_1.3fr_auto] gap-4 lg:items-center hover:bg-white/40 transition-colors">
          <!-- Insumo -->
          <div class="min-w-0">
            <p class="font-semibold text-slate-900 truncate">{{ c.nombre }}</p>
            <p class="text-[11px] text-slate-500 truncate">{{ c.categoria_nombre || 'Sin categoría' }} · {{ c.proveedor_nombre || 'Sin proveedor habitual' }}</p>
          </div>
          <!-- Stock vs mínimo -->
          <div>
            <div class="flex items-baseline gap-1.5 text-sm">
              <span class="text-xl font-bold tabular-nums" :class="c.stock_total === 0 ? 'text-rose-600' : 'text-amber-600'">{{ c.stock_total }}</span>
              <span class="text-slate-500">/ mín. {{ c.stock_minimo }} {{ c.unidad_medida }}</span>
            </div>
            <p class="text-xs font-semibold text-rose-600">Faltan {{ c.faltante }} para el mínimo</p>
          </div>
          <!-- Pedidos pendientes -->
          <div>
            <template v-if="c.pedido_pendiente > 0">
              <p class="text-xs font-semibold" :class="c.cubierto_por_pedidos ? 'text-emerald-700' : 'text-amber-700'">
                <component :is="c.cubierto_por_pedidos ? CheckCircle2 : AlertTriangle" class="inline w-3.5 h-3.5 -mt-0.5" />
                {{ c.pedido_pendiente }} u. ya pedidas · {{ c.cubierto_por_pedidos ? 'cubre el mínimo' : 'no alcanza el mínimo' }}
              </p>
              <div class="mt-1.5 flex flex-wrap gap-1.5">
                <router-link
                  v-for="o in c.ordenes_pendientes"
                  :key="o.orden_id"
                  :to="{ path: '/ordenes-compra', query: { orden: o.orden_id } }"
                  class="badge-info hover:brightness-95"
                >
                  OC-{{ o.orden_id }} · {{ estadoOrden(o.estado) }} · {{ o.pendiente }} u.
                </router-link>
              </div>
            </template>
            <p v-else class="text-xs font-semibold text-rose-600">
              <XCircle class="inline w-3.5 h-3.5 -mt-0.5" /> Sin pedidos pendientes
            </p>
          </div>
          <!-- Acción -->
          <div class="flex lg:justify-end">
            <button
              type="button"
              class="btn-sm"
              :class="c.cubierto_por_pedidos ? 'btn-secondary' : 'btn-primary'"
              @click="sugerirCompra(c)"
            >
              <ShoppingCart class="w-3.5 h-3.5" />
              {{ c.cubierto_por_pedidos ? 'Pedir igual' : `Sugerir compra (${c.cantidad_sugerida})` }}
            </button>
          </div>
        </li>
      </ul>
    </section>

    <!-- ===================== LOTES (vencidos / por vencer) ===================== -->
    <section v-else class="card overflow-hidden">
      <div v-if="cargando && !lotes.length" class="p-5 space-y-2"><div v-for="n in 4" :key="n" class="skeleton h-14"></div></div>
      <EmptyState
        v-else-if="!lotes.length"
        :titulo="tipo === 'vencidos' ? 'Sin lotes vencidos con stock' : 'Sin lotes por vencer'"
        descripcion="No hay acciones pendientes en esta lista."
        :icono="CheckCircle2"
      />
      <div v-else class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <thead class="bg-white/45 border-b border-white/80 text-slate-500 font-semibold uppercase text-[11px] tracking-wider">
            <tr>
              <th class="px-5 py-3">Lote</th>
              <th class="px-5 py-3">Insumo</th>
              <th class="px-5 py-3 text-right">Saldo</th>
              <th class="px-5 py-3">Vencimiento</th>
              <th class="px-5 py-3 text-right">Acciones</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-200/50">
            <tr v-for="l in lotes" :key="l.id" class="hover:bg-white/55 transition-colors">
              <td class="px-5 py-3 font-bold text-slate-900 tabular-nums">{{ l.numero_lote }}</td>
              <td class="px-5 py-3">
                <p class="font-semibold text-slate-800">{{ l.producto_nombre }}</p>
                <p class="text-[11px] text-slate-500">{{ l.categoria_nombre || '—' }}</p>
              </td>
              <td class="px-5 py-3 text-right font-semibold tabular-nums">{{ l.cantidad_actual }} {{ l.unidad_medida || 'u.' }}</td>
              <td class="px-5 py-3">
                <span class="badge" :class="l.dias_restantes < 0 ? 'bg-rose-50/80 text-rose-700 border-rose-200/80' : l.dias_restantes <= 7 ? 'bg-rose-50/80 text-rose-700 border-rose-200/80' : 'bg-amber-50/80 text-amber-700 border-amber-200/80'">
                  {{ l.dias_restantes < 0 ? `Vencido hace ${Math.abs(l.dias_restantes)} días` : `${l.dias_restantes} días` }}
                </span>
                <p class="text-[11px] text-slate-500 mt-0.5 tabular-nums">{{ fecha(l.fecha_vencimiento) }}</p>
              </td>
              <td class="px-5 py-3">
                <div class="flex justify-end gap-1.5">
                  <router-link :to="{ path: '/lotes', query: { id: l.id } }" class="btn-secondary btn-sm" title="Ver trazabilidad">
                    <ScanSearch class="w-3.5 h-3.5" /> Trazar
                  </router-link>
                  <span v-if="l.bloqueado" class="badge-warning"><Lock class="w-3 h-3" /> Bloqueado</span>
                  <button v-else-if="tipo !== 'vencidos'" type="button" class="btn-secondary btn-sm" @click="abrirAccion('bloquear', l)">
                    <Lock class="w-3.5 h-3.5 text-amber-600" /> Bloquear
                  </button>
                  <button type="button" class="btn-danger btn-sm" @click="abrirAccion('retirar', l)">
                    <PackageX class="w-3.5 h-3.5" /> Retirar
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- Modal motivo (retiro / bloqueo) -->
    <BaseModal
      :visible="!!accion"
      :titulo="accion?.tipo === 'retirar' ? `Retirar lote ${accion?.lote.numero_lote}` : `Bloquear lote ${accion?.lote.numero_lote}`"
      :subtitulo="accion?.tipo === 'retirar'
        ? `Se descontarán ${accion?.lote.cantidad_actual} u. del inventario como merma.`
        : 'El lote no podrá consumirse ni se usará en la selección automática FEFO.'"
      tamano="sm"
      @cerrar="accion = null"
    >
      <form id="form-accion-lote" class="space-y-3" @submit.prevent="confirmarAccion">
        <label class="label" for="motivo-accion">Motivo *</label>
        <textarea id="motivo-accion" v-model="motivo" rows="3" class="input" required minlength="5"
                  :placeholder="accion?.tipo === 'retirar' ? 'Ej: Vencido, enviado a destrucción' : 'Ej: Cuarentena por envase dañado'"></textarea>
        <p v-if="errorAccion" class="error-text">{{ errorAccion }}</p>
      </form>
      <template #footer>
        <div class="flex justify-end gap-2">
          <button type="button" class="btn-secondary" @click="accion = null">Cancelar</button>
          <button type="submit" form="form-accion-lote" :disabled="enviando"
                  :class="accion?.tipo === 'retirar' ? 'btn-danger' : 'btn-primary'">
            {{ enviando ? 'Guardando…' : accion?.tipo === 'retirar' ? 'Registrar retiro' : 'Bloquear lote' }}
          </button>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  RefreshCw, AlertCircle, Clock, AlertTriangle, CheckCircle2, XCircle, ShoppingCart,
  ScanSearch, Lock, PackageX,
} from 'lucide-vue-next'
import api from '@/api/axios'
import { useInventoryStore } from '@/stores/inventoryStore'
import { useToast } from '@/composables/useToast'
import { useConfirm } from '@/composables/useConfirm'
import BaseModal from '@/components/ui/BaseModal.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

const route = useRoute()
const router = useRouter()
const store = useInventoryStore()
const toast = useToast()
const { confirmar } = useConfirm()

const TIPOS = ['criticos', 'vencidos', 'por_vencer']
const tipo = ref(TIPOS.includes(route.query.tipo) ? route.query.tipo : 'criticos')
const criticos = ref([])
const cargando = ref(false)

const pestanas = computed(() => [
  { id: 'criticos', etiqueta: 'Insumos críticos', icono: AlertCircle, total: criticos.value.length, tono: 'bg-rose-100 text-rose-700' },
  { id: 'vencidos', etiqueta: 'Lotes vencidos', icono: AlertTriangle, total: store.resumenAlertas.detalle_vencidos.length, tono: 'bg-rose-100 text-rose-700' },
  { id: 'por_vencer', etiqueta: 'Por vencer (30 días)', icono: Clock, total: store.resumenAlertas.detalle_por_vencer.length, tono: 'bg-amber-100 text-amber-700' },
])

const lotes = computed(() =>
  tipo.value === 'vencidos' ? store.resumenAlertas.detalle_vencidos : store.resumenAlertas.detalle_por_vencer,
)

const cambiarTipo = (t) => router.replace({ query: { ...route.query, tipo: t } })
watch(() => route.query.tipo, (t) => { if (TIPOS.includes(t)) tipo.value = t })

const cargar = async () => {
  cargando.value = true
  try {
    const [r] = await Promise.all([api.get('alertas/criticos/'), store.fetchResumenAlertas()])
    criticos.value = r.data
  } catch (err) {
    toast.error('No se pudieron cargar las alertas.')
  } finally {
    cargando.value = false
  }
}

const ESTADOS = { borrador: 'borrador', enviada: 'enviada', parcial: 'parcial' }
const estadoOrden = (e) => ESTADOS[e] || e
const fecha = (f) => (f ? f.split('-').reverse().join('/') : '—')

// Antes de sugerir otra compra se muestra lo que ya está pedido
const sugerirCompra = async (c) => {
  if (c.pedido_pendiente > 0) {
    const ok = await confirmar({
      titulo: c.cubierto_por_pedidos ? 'Ya hay pedidos que cubren este insumo' : 'Ya hay pedidos pendientes',
      mensaje: `${c.nombre}: ${c.pedido_pendiente} u. pendientes en ${c.ordenes_pendientes.map(o => `OC-${o.orden_id}`).join(', ')}. ¿Crear otra orden de todos modos?`,
      textoConfirmar: 'Crear otra orden',
    })
    if (!ok) return
  }
  router.push({
    path: '/ordenes-compra',
    query: { nueva: 1, producto: c.id, cantidad: Math.max(c.cantidad_sugerida, c.faltante, 1), proveedor: c.proveedor_id || undefined },
  })
}

// ---- Retiro / bloqueo de lotes ----
const accion = ref(null)
const motivo = ref('')
const errorAccion = ref('')
const enviando = ref(false)

const abrirAccion = (t, lote) => {
  accion.value = { tipo: t, lote }
  motivo.value = t === 'retirar' && lote.dias_restantes < 0 ? 'Lote vencido, retirado para destrucción' : ''
  errorAccion.value = ''
}

const confirmarAccion = async () => {
  if (enviando.value) return
  enviando.value = true
  errorAccion.value = ''
  const { tipo: t, lote } = accion.value
  try {
    await api.post(`lotes/${lote.id}/${t}/`, { motivo: motivo.value })
    toast.success(t === 'retirar' ? `Lote ${lote.numero_lote} retirado del inventario.` : `Lote ${lote.numero_lote} bloqueado.`)
    accion.value = null
    await cargar()
  } catch (err) {
    errorAccion.value = err.response?.data?.error || 'No se pudo registrar la acción.'
  } finally {
    enviando.value = false
  }
}

onMounted(cargar)
</script>
