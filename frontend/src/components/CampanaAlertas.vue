<template>
  <div ref="raiz" class="relative">
    <button
      ref="boton"
      type="button"
      class="chip relative !px-2.5 hover:bg-white/90 transition-colors cursor-pointer"
      :aria-label="total ? `Alertas: ${total} pendientes` : 'Alertas: sin pendientes'"
      aria-haspopup="dialog"
      :aria-expanded="abierto"
      aria-controls="panel-campana"
      data-testid="campana"
      @click="alternar"
    >
      <BellRing v-if="total" class="w-4 h-4 text-rose-600 campana-icono" />
      <Bell v-else class="w-4 h-4" />
      <span
        v-if="total"
        class="absolute -top-1.5 -right-1.5 min-w-5 h-5 px-1 inline-flex items-center justify-center rounded-full bg-rose-500 text-white text-[10px] font-bold tabular-nums ring-2 ring-white/80"
        data-testid="campana-contador"
      >{{ total > 99 ? '99+' : total }}</span>
    </button>

    <Transition name="popover">
      <div
        v-if="abierto"
        id="panel-campana"
        ref="panel"
        role="dialog"
        aria-label="Alertas pendientes"
        class="campana-panel glass-strong !bg-white/95 fixed inset-x-3 top-20 z-40 sm:absolute sm:inset-x-auto sm:top-full sm:right-0 sm:mt-2 sm:w-[380px] rounded-3xl overflow-hidden"
        @keydown.esc.stop="cerrar(true)"
      >
        <header class="flex items-center justify-between px-5 pt-4 pb-3 border-b border-white/70">
          <div>
            <h2 class="text-sm font-bold text-slate-900">Alertas</h2>
            <p class="text-[11px] text-slate-500">{{ total ? `${total} pendientes` : 'Todo en orden' }}</p>
          </div>
          <button type="button" class="btn-icon !w-7 !h-7 !rounded-lg border-transparent hover:bg-white/60 text-slate-500" aria-label="Cerrar" @click="cerrar(true)">
            <X class="w-4 h-4" />
          </button>
        </header>

        <div v-if="!total" class="px-5 py-10 text-center" data-testid="campana-vacia">
          <CheckCircle2 class="w-8 h-8 mx-auto text-emerald-500" />
          <p class="mt-2 text-sm font-semibold text-slate-800">Sin alertas pendientes</p>
        </div>

        <div v-else class="max-h-[min(70vh,520px)] overflow-y-auto p-2">
          <section v-for="g in grupos" :key="g.tipo" :data-testid="`grupo-${g.tipo}`" class="mb-1 last:mb-0">
            <component
              :is="puedeGestionar ? 'router-link' : 'div'"
              :to="puedeGestionar ? { path: '/alertas', query: { tipo: g.tipo } } : undefined"
              class="grupo-enlace flex items-center gap-3 rounded-2xl px-3 py-2.5 transition-colors"
              :class="puedeGestionar ? 'hover:bg-white/60 focus-visible:bg-white/60' : ''"
              @click="cerrar(false)"
            >
              <span class="flex items-center justify-center w-8 h-8 rounded-xl shrink-0" :class="g.tono">
                <component :is="g.icono" class="w-4 h-4" />
              </span>
              <span class="flex-1 min-w-0">
                <span class="block text-sm font-semibold text-slate-900">{{ g.titulo }}</span>
                <span class="block text-[11px] text-slate-500 truncate">{{ g.resumen }}</span>
              </span>
              <span class="text-sm font-bold tabular-nums" :class="g.colorNumero">{{ g.items.length }}</span>
              <ChevronRight v-if="puedeGestionar" class="w-4 h-4 text-slate-400" />
            </component>
            <ul class="pl-14 pr-3 pb-1 space-y-0.5">
              <li v-for="it in g.items.slice(0, 3)" :key="it.id" class="text-[11px] text-slate-600 truncate">
                {{ it.texto }}
              </li>
              <li v-if="g.items.length > 3" class="text-[11px] font-semibold text-sky-700">y {{ g.items.length - 3 }} más…</li>
            </ul>
          </section>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { Bell, BellRing, X, CheckCircle2, ChevronRight, AlertTriangle, AlertCircle, Clock } from 'lucide-vue-next'
import { useInventoryStore } from '@/stores/inventoryStore'
import { useAuthStore } from '@/stores/authStore'

const store = useInventoryStore()
const authStore = useAuthStore()
const puedeGestionar = computed(() => ['ADMINISTRADOR', 'BODEGA'].includes(authStore.userRole))

const r = computed(() => store.resumenAlertas)
// Misma fuente y misma suma que el resumen del Dashboard
const total = computed(() => (r.value.stock_critico || 0) + (r.value.por_vencer || 0) + (r.value.vencidos || 0))

const fecha = (f) => (f ? f.split('-').reverse().join('/') : '')

// Orden pedido: vencidos con stock → críticos → próximos a vencer (grupos vacíos se omiten)
const grupos = computed(() => [
  {
    tipo: 'vencidos',
    titulo: 'Lotes vencidos con stock',
    resumen: 'Retirar o registrar merma',
    icono: AlertTriangle, tono: 'bg-rose-500 text-white', colorNumero: 'text-rose-600',
    items: r.value.detalle_vencidos.map(l => ({ id: l.id, texto: `${l.producto_nombre} · lote ${l.numero_lote} · venció ${fecha(l.fecha_vencimiento)}` })),
  },
  {
    tipo: 'criticos',
    titulo: 'Insumos con stock crítico',
    resumen: 'Bajo el stock mínimo',
    icono: AlertCircle, tono: 'bg-rose-100/80 text-rose-600', colorNumero: 'text-rose-600',
    items: r.value.detalle_stock_critico.map(p => ({ id: p.id, texto: `${p.nombre} · ${p.stock_total}/${p.stock_minimo}` })),
  },
  {
    tipo: 'por_vencer',
    titulo: 'Lotes próximos a vencer',
    resumen: 'Dentro de 30 días',
    icono: Clock, tono: 'bg-amber-100/80 text-amber-600', colorNumero: 'text-amber-600',
    items: r.value.detalle_por_vencer.map(l => ({ id: l.id, texto: `${l.producto_nombre} · ${l.dias_restantes} días` })),
  },
].filter(g => g.items.length))

// ---- Apertura, cierre y teclado ----
const abierto = ref(false)
const raiz = ref(null)
const boton = ref(null)
const panel = ref(null)

const cerrar = (devolverFoco) => {
  abierto.value = false
  if (devolverFoco) boton.value?.focus()
}
const alternar = async () => {
  abierto.value = !abierto.value
  if (abierto.value) {
    await nextTick()
    // Foco al primer grupo (o al botón cerrar si no hay alertas)
    panel.value?.querySelector('.grupo-enlace[href], button')?.focus()
  }
}
const alClicFuera = (e) => {
  if (abierto.value && raiz.value && !raiz.value.contains(e.target)) cerrar(false)
}
const alTecla = (e) => {
  if (e.key === 'Escape' && abierto.value) cerrar(true)
}
watch(abierto, (v) => {
  if (v) {
    document.addEventListener('pointerdown', alClicFuera)
    document.addEventListener('keydown', alTecla)
  } else {
    document.removeEventListener('pointerdown', alClicFuera)
    document.removeEventListener('keydown', alTecla)
  }
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', alClicFuera)
  document.removeEventListener('keydown', alTecla)
})
</script>

<style scoped>
/* Aparición del panel con <Transition> (no keyframes: evita el destello de Firefox) */
.popover-enter-active { transition: opacity 0.2s ease, transform 0.3s var(--ease-out-expo); }
.popover-leave-active { transition: opacity 0.12s ease-in, transform 0.12s ease-in; }
.popover-enter-from, .popover-leave-to { opacity: 0; transform: translateY(-6px) scale(0.98); }
.campana-panel { transform-origin: top right; }

/* Balanceo breve del ícono al montarse con alertas */
.campana-icono { transform-origin: top center; animation: campana 1.2s var(--ease-out-expo) 0.4s backwards; }
@keyframes campana {
  0% { transform: rotate(0); }
  20% { transform: rotate(14deg); }
  40% { transform: rotate(-10deg); }
  60% { transform: rotate(6deg); }
  80% { transform: rotate(-3deg); }
  100% { transform: rotate(0); }
}
@media (prefers-reduced-motion: reduce) {
  .campana-icono { animation: none; }
}
</style>
