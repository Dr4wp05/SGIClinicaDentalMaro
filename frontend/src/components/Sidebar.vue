<template>
  <aside
    class="glass-strong relative flex flex-col h-full rounded-[28px] overflow-hidden text-slate-600"
    :class="colapsado ? 'items-center' : ''"
  >
    <!-- Marca -->
    <div class="flex items-center gap-3 w-full px-4 pt-4 pb-3" :class="colapsado ? 'justify-center px-0' : ''">
      <div class="relative flex items-center justify-center w-10 h-10 rounded-2xl glass-brand shrink-0">
        <Activity class="w-5 h-5" />
      </div>
      <Transition name="label">
        <div v-if="!colapsado" class="min-w-0 flex-1">
          <h2 class="font-bold text-slate-900 text-sm leading-tight truncate">Clínica Maró</h2>
          <p class="text-[11px] text-slate-500 truncate">Gestión de Inventario</p>
        </div>
      </Transition>
    </div>

    <!-- Cambio de tema: interruptor Claro / Oscuro (botón redondo si el menú está colapsado) -->
    <div class="w-full px-3 pb-2" :class="colapsado ? 'flex justify-center' : ''">
      <ThemeToggle :compacto="colapsado" />
    </div>

    <!-- Navegación -->
    <nav ref="navRef" class="relative flex-1 w-full overflow-y-auto overflow-x-hidden px-3 pb-3">
      <!-- Indicador activo: una sola pastilla que se desliza entre opciones -->
      <span
        class="nav-indicator absolute left-3 right-3 rounded-2xl bg-white pointer-events-none"
        :style="indicador"
      ></span>

      <template v-for="seccion in seccionesVisibles" :key="seccion.titulo">
        <p
          class="mt-4 mb-1.5 text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400 transition-opacity duration-300"
          :class="colapsado ? 'text-center px-0 opacity-0 h-2 overflow-hidden' : 'px-3'"
        >
          {{ seccion.titulo }}
        </p>
        <router-link
          v-for="item in seccion.items"
          :key="item.to"
          :to="item.to"
          :data-path="item.to"
          :title="colapsado ? item.label : undefined"
          class="nav-link group relative z-[1] flex items-center gap-3 h-11 rounded-2xl text-sm font-medium"
          :class="[
            colapsado ? 'justify-center px-0' : 'px-3',
            esActivo(item.to) ? 'text-slate-900 font-semibold' : 'text-slate-500 hover:text-slate-900 hover:bg-white/45',
          ]"
        >
          <component
            :is="item.icon"
            class="w-[18px] h-[18px] shrink-0 transition-transform duration-300 group-hover:scale-110"
            :class="esActivo(item.to) ? 'text-brand-600' : ''"
          />
          <span v-if="!colapsado" class="truncate flex-1">{{ item.label }}</span>
          <span
            v-if="item.badge && item.badge() > 0"
            class="inline-flex items-center justify-center min-w-5 h-5 px-1.5 rounded-full bg-rose-500 text-white text-[10px] font-bold animate-pulse-ring"
            :class="colapsado ? 'absolute top-1 right-2 min-w-4 h-4 px-1' : ''"
          >
            {{ item.badge() }}
          </span>
        </router-link>
      </template>
    </nav>

    <!-- Pie: colapsar + cuenta -->
    <div class="w-full p-3 space-y-2 border-t border-white/70">
      <button
        type="button"
        @click="$emit('toggle')"
        class="flex items-center gap-3 w-full h-10 rounded-2xl text-xs font-semibold text-slate-500 hover:text-slate-900 hover:bg-white/50 transition-colors cursor-pointer"
        :class="colapsado ? 'justify-center' : 'px-3'"
        :title="colapsado ? 'Expandir menú' : 'Colapsar menú'"
      >
        <PanelLeftOpen v-if="colapsado" class="w-[18px] h-[18px]" />
        <PanelLeftClose v-else class="w-[18px] h-[18px]" />
        <span v-if="!colapsado">Colapsar menú</span>
      </button>

      <div
        v-if="authStore.isAuthenticated"
        class="flex items-center gap-2.5 rounded-2xl bg-white/55 border border-white/80 p-2"
        :class="colapsado ? 'flex-col' : ''"
      >
        <router-link
          to="/cuenta"
          title="Mi cuenta"
          class="flex items-center justify-center w-9 h-9 rounded-full glass-brand text-[11px] font-bold shrink-0 transition-transform duration-300 hover:scale-105"
        >
          {{ iniciales }}
        </router-link>
        <router-link v-if="!colapsado" to="/cuenta" class="min-w-0 flex-1 group">
          <p class="text-xs font-semibold text-slate-900 truncate group-hover:text-brand-700 transition-colors">
            {{ authStore.userName }}
          </p>
          <p class="text-[10px] font-semibold uppercase tracking-wide text-brand-600 truncate">
            {{ authStore.userRole }}
          </p>
        </router-link>
        <button
          @click="authStore.logout()"
          title="Cerrar sesión"
          class="p-2 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-xl transition-colors cursor-pointer shrink-0"
        >
          <LogOut class="w-4 h-4" />
        </button>
      </div>
    </div>
  </aside>
</template>

<script setup>
import {
  Activity,
  LayoutDashboard,
  Package,
  ShieldCheck,
  ShoppingCart,
  FileBarChart,
  Truck,
  Boxes,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  BellRing,
  ScanSearch,
} from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/authStore'
import { useInventoryStore } from '@/stores/inventoryStore'
import ThemeToggle from '@/components/ui/ThemeToggle.vue'

const props = defineProps({
  colapsado: { type: Boolean, default: false },
})
defineEmits(['toggle'])

const authStore = useAuthStore()
const inventory = useInventoryStore()
const route = useRoute()
const router = useRouter()
const navRef = ref(null)

const iniciales = computed(() => {
  const nombre = (authStore.userName || '').trim()
  if (!nombre) return 'US'
  return nombre
    .split(/\s+/)
    .slice(0, 2)
    .map(parte => parte.charAt(0).toUpperCase())
    .join('')
})

// Navegación declarativa: una sola fuente de verdad para rutas, etiquetas e iconos.
const secciones = [
  {
    titulo: 'Principal',
    items: [
      { to: '/',   label: 'Dashboard', icon: LayoutDashboard },
      { to: '/bi', label: 'Panel BI',  icon: FileBarChart },
    ],
  },
  {
    titulo: 'Inventario',
    items: [
      { to: '/alertas',   label: 'Alertas',          icon: BellRing, badge: () => (inventory.resumenAlertas.stock_critico || 0) + (inventory.resumenAlertas.vencidos || 0) },
      { to: '/insumos',   label: 'Insumos y Lotes',  icon: Package },
      { to: '/lotes',     label: 'Trazabilidad y conteo', icon: ScanSearch },
      { to: '/kits',      label: 'Kits Quirúrgicos', icon: Boxes },
      { to: '/auditoria', label: 'Auditoría',        icon: ShieldCheck },
    ],
  },
  {
    titulo: 'Abastecimiento',
    items: [
      { to: '/proveedores',    label: 'Proveedores',       icon: Truck },
      { to: '/ordenes-compra', label: 'Órdenes de Compra', icon: ShoppingCart },
    ],
  },
]

// Solo se muestran los módulos permitidos para el rol (según meta.roles del router)
const rolesPorRuta = Object.fromEntries(router.getRoutes().map(r => [r.path, r.meta?.roles]))
const seccionesVisibles = computed(() =>
  secciones
    .map(s => ({
      ...s,
      items: s.items.filter(i => {
        const roles = rolesPorRuta[i.to]
        return !roles || roles.includes(authStore.userRole)
      }),
    }))
    .filter(s => s.items.length > 0),
)

const esActivo = (to) => (to === '/' ? route.path === '/' : route.path.startsWith(to))

// ---- Indicador deslizante ----
const indicador = reactive({ top: '0px', height: '0px', opacity: 0 })

const moverIndicador = async () => {
  await nextTick()
  const nav = navRef.value
  if (!nav) return
  const activo = [...nav.querySelectorAll('.nav-link')].find(el => esActivo(el.dataset.path))
  if (!activo) {
    indicador.opacity = 0
    return
  }
  indicador.top = `${activo.offsetTop}px`
  indicador.height = `${activo.offsetHeight}px`
  indicador.opacity = 1
}

watch(() => route.path, moverIndicador)
// Al colapsar/expandir, se espera a que termine la animación de ancho
watch(() => props.colapsado, () => {
  moverIndicador()
  setTimeout(moverIndicador, 520)
})
watch(seccionesVisibles, moverIndicador)

onMounted(() => {
  moverIndicador()
  window.addEventListener('resize', moverIndicador)
})
onBeforeUnmount(() => window.removeEventListener('resize', moverIndicador))
</script>

<style scoped>
.nav-indicator {
  box-shadow:
    0 1px 0 rgba(255, 255, 255, 1) inset,
    0 6px 18px -8px rgba(12, 74, 110, 0.35);
  transition:
    top 0.55s var(--ease-spring),
    height 0.3s var(--ease-out-expo),
    opacity 0.3s ease;
}
.nav-link {
  transition: color 0.2s ease, background-color 0.2s ease;
}
.label-enter-active { transition: opacity 0.35s ease 0.15s, transform 0.45s var(--ease-out-expo) 0.15s; }
.label-leave-active { transition: opacity 0.12s ease; position: absolute; }
.label-enter-from { opacity: 0; transform: translateX(-6px); }
.label-leave-to { opacity: 0; }
</style>
