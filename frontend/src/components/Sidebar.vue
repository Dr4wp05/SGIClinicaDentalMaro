<template>
  <aside class="w-64 bg-ink-900 min-h-screen text-slate-300 flex flex-col justify-between border-r border-ink-800/80">
    <!-- Zona superior: marca + navegación (scrollable si es necesario) -->
    <div class="flex-1 flex flex-col min-h-0">
      <!-- Brand Header -->
      <div class="flex items-center gap-3 px-5 pt-5 pb-4">
        <div class="p-2 bg-brand-500/10 rounded-xl border border-brand-500/20 text-brand-400">
          <Activity class="w-6 h-6" />
        </div>
        <div>
          <h2 class="font-bold text-white tracking-wide text-sm">Clínica Maró</h2>
          <p class="text-xs text-slate-500">Gestión de Inventario</p>
        </div>
      </div>

      <!-- Navigation Links -->
      <nav class="flex-1 overflow-y-auto px-3 pb-4 space-y-1">
        <router-link
          to="/"
          class="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors"
          :class="$route.path === '/' ? 'bg-brand-600 text-white shadow-sm' : 'text-slate-400 hover:bg-ink-800 hover:text-slate-100'"
        >
          <LayoutDashboard class="w-4 h-4" />
          Dashboard
        </router-link>

        <router-link
          to="/insumos"
          class="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors"
          :class="$route.path === '/insumos' ? 'bg-brand-600 text-white shadow-sm' : 'text-slate-400 hover:bg-ink-800 hover:text-slate-100'"
        >
          <Package class="w-4 h-4" />
          Insumos y Lotes
        </router-link>

        <router-link
          to="/auditoria"
          class="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors"
          :class="$route.path === '/auditoria' ? 'bg-brand-600 text-white shadow-sm' : 'text-slate-400 hover:bg-ink-800 hover:text-slate-100'"
        >
          <ArrowLeftRight class="w-4 h-4" />
          Auditoría
        </router-link>

        <router-link
          to="/kits"
          class="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors"
          :class="$route.path === '/kits' ? 'bg-brand-600 text-white shadow-sm' : 'text-slate-400 hover:bg-ink-800 hover:text-slate-100'"
        >
          <Boxes class="w-4 h-4" />
          Kits Quirúrgicos
        </router-link>

        <router-link
          to="/proveedores"
          class="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors"
          :class="$route.path === '/proveedores' ? 'bg-brand-600 text-white shadow-sm' : 'text-slate-400 hover:bg-ink-800 hover:text-slate-100'"
        >
          <Truck class="w-4 h-4" />
          Proveedores
        </router-link>

        <router-link
          to="/ordenes-compra"
          class="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors"
          :class="$route.path === '/ordenes-compra' ? 'bg-brand-600 text-white shadow-sm' : 'text-slate-400 hover:bg-ink-800 hover:text-slate-100'"
        >
          <ShoppingCart class="w-4 h-4" />
          Órdenes de Compra
        </router-link>

        <router-link
          to="/bi"
          class="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors"
          :class="$route.path === '/bi' ? 'bg-brand-600 text-white shadow-sm' : 'text-slate-400 hover:bg-ink-800 hover:text-slate-100'"
        >
          <FileBarChart class="w-4 h-4" />
          BI
        </router-link>
      </nav>
    </div>

    <!-- Footer persistente: usuario + versión (siempre visible al fondo) -->
    <div class="flex-shrink-0 border-t border-slate-800/60 px-4 py-4 space-y-3">
      <div v-if="authStore.isAuthenticated" class="space-y-2">
        <div class="flex items-center justify-between gap-2">
          <div class="min-w-0">
            <p class="text-xs font-semibold text-slate-100 truncate">{{ authStore.userName }}</p>
            <span class="inline-block mt-1 px-1.5 py-0.5 text-[9px] font-semibold bg-brand-500/10 text-brand-300 border border-brand-500/30 rounded">
              {{ authStore.userRole }}
            </span>
          </div>
          <button
            @click="authStore.logout()"
            title="Cerrar Sesión"
            class="p-1.5 text-slate-400 hover:text-rose-400 hover:bg-ink-800 rounded-lg transition-colors cursor-pointer flex-shrink-0"
          >
            <LogOut class="w-4 h-4" />
          </button>
        </div>
        <router-link
          to="/cuenta"
          class="flex items-center gap-2 px-2 py-1.5 text-xs text-slate-400 hover:text-slate-100 hover:bg-ink-800 rounded-lg transition-colors"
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
import { useAuthStore } from '@/stores/authStore'

const authStore = useAuthStore()
</script>
