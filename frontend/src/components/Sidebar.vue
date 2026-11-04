<template>
  <aside class="flex flex-col h-screen bg-slate-950 border-r border-slate-800/80 text-slate-300">
    <!-- Brand Header -->
    <div class="flex items-center gap-3 px-5 py-5 border-b border-slate-800/80">
      <div class="flex items-center justify-center w-10 h-10 rounded-xl bg-gradient-to-br from-sky-500/20 to-brand-600/10 border border-sky-500/25 text-sky-400 shrink-0">
        <Activity class="w-5 h-5" />
      </div>
      <div class="min-w-0">
        <h2 class="font-bold text-white tracking-wide text-sm truncate">Clínica Maró</h2>
        <p class="text-xs text-slate-500 truncate">Gestión de Inventario</p>
      </div>
    </div>

    <!-- Navegación principal (única zona con scroll interno) -->
    <nav class="flex-1 overflow-y-auto py-6 px-4 space-y-1.5">
      <router-link
        v-for="item in navItems"
        :key="item.to"
        :to="item.to"
        class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-200"
        :class="
          $route.path === item.to
            ? 'bg-sky-600 text-white shadow-sm shadow-sky-900/40'
            : 'text-slate-400 hover:bg-slate-900/80 hover:text-slate-100'
        "
      >
        <component :is="item.icon" class="w-4 h-4 shrink-0" />
        <span class="truncate">{{ item.label }}</span>
      </router-link>
    </nav>

    <!-- Footer persistente: mt-auto lo ancla siempre al fondo del viewport -->
    <div class="mt-auto border-t border-slate-800/80 p-4 bg-slate-950/60 space-y-3">
      <div v-if="authStore.isAuthenticated" class="space-y-2">
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2.5 min-w-0">
            <div class="flex items-center justify-center w-8 h-8 rounded-full bg-slate-800 border border-slate-700 text-[11px] font-bold text-sky-300 shrink-0">
              {{ iniciales }}
            </div>
            <div class="min-w-0">
              <p class="text-xs font-semibold text-slate-100 truncate">{{ authStore.userName }}</p>
              <span class="inline-block mt-0.5 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wide bg-sky-500/10 text-sky-300 border border-sky-500/30 rounded">
                {{ authStore.userRole }}
              </span>
            </div>
          </div>
          <button
            @click="authStore.logout()"
            title="Cerrar Sesión"
            class="p-1.5 text-slate-400 hover:text-rose-400 hover:bg-slate-900 rounded-lg transition-colors cursor-pointer shrink-0"
          >
            <LogOut class="w-4 h-4" />
          </button>
        </div>
        <router-link
          to="/cuenta"
          class="flex items-center gap-2 px-2 py-1.5 text-xs text-slate-400 hover:text-slate-100 hover:bg-slate-900 rounded-lg transition-colors"
        >
          <User class="w-3.5 h-3.5" />
          Mi Cuenta
        </router-link>
      </div>

      <div class="text-[11px] text-slate-500 space-y-0.5">
        <p class="font-medium text-slate-400">Sistema Clínico v1.0</p>
        <p>Inacap - Proyecto Integrado</p>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { 
  Activity, 
  LayoutDashboard, 
  Package, 
  ArrowLeftRight, 
  ShoppingCart, 
  FileBarChart,
  Truck,
  Boxes,
  LogOut,
  User
} from 'lucide-vue-next'
import { computed } from 'vue'
import { useAuthStore } from '@/stores/authStore'

const authStore = useAuthStore()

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
const navItems = [
  { to: '/',               label: 'Dashboard',          icon: LayoutDashboard },
  { to: '/insumos',        label: 'Insumos y Lotes',    icon: Package },
  { to: '/auditoria',      label: 'Auditoría',          icon: ArrowLeftRight },
  { to: '/kits',           label: 'Kits Quirúrgicos',   icon: Boxes },
  { to: '/proveedores',    label: 'Proveedores',        icon: Truck },
  { to: '/ordenes-compra', label: 'Órdenes de Compra',  icon: ShoppingCart },
  { to: '/bi',             label: 'BI',                 icon: FileBarChart },
]
</script>
