<template>
  <div class="relative flex h-screen overflow-hidden text-slate-900 antialiased">
    <!-- Fondo luminoso con manchas de color en movimiento lento -->
    <div class="app-backdrop" aria-hidden="true">
      <span class="blob blob-1"></span>
      <span class="blob blob-2"></span>
      <span class="blob blob-3"></span>
      <span class="grain"></span>
    </div>

    <!-- Sidebar flotante: solo en rutas autenticadas -->
    <Transition name="sidebar">
      <div
        v-if="mostrarSidebar"
        class="relative z-10 shrink-0 p-3 pr-0 transition-[width] duration-500"
        :style="{ width: colapsado ? '92px' : '272px', transitionTimingFunction: 'var(--ease-out-expo)' }"
      >
        <Sidebar :colapsado="colapsado" @toggle="toggleColapsado" />
      </div>
    </Transition>

    <!-- Único contenedor con scroll vertical de toda la aplicación -->
    <main ref="mainRef" class="view-shell relative z-10 flex-1 min-w-0 overflow-y-auto overflow-x-hidden">
      <!-- Sin transición de salida: el módulo nuevo reemplaza al anterior de inmediato
           y sus bloques entran escalonados (evita el parpadeo de pantalla vacía). -->
      <router-view v-slot="{ Component, route: r }">
        <component :is="Component" :key="r.path" />
      </router-view>
    </main>

    <!-- En login / recuperación el botón de tema flota arriba a la derecha -->
    <div v-if="!mostrarSidebar" class="fixed top-4 right-4 z-30">
      <ThemeToggle compacto />
    </div>

    <ToastContainer />
    <ConfirmDialog />
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Sidebar from '@/components/Sidebar.vue'
import ToastContainer from '@/components/ui/ToastContainer.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import ThemeToggle from '@/components/ui/ThemeToggle.vue'

const route = useRoute()
const router = useRouter()
const mainRef = ref(null)

// Las pantallas públicas (login, recuperar contraseña) no muestran el sidebar
const mostrarSidebar = computed(() => route.meta.requiresAuth === true)

const colapsado = ref(localStorage.getItem('sidebar_colapsado') === '1')
const toggleColapsado = () => {
  colapsado.value = !colapsado.value
  localStorage.setItem('sidebar_colapsado', colapsado.value ? '1' : '0')
}

// Al cambiar de módulo, el nuevo arranca desde arriba
router.afterEach((to, from) => {
  if (to.path !== from.path) mainRef.value?.scrollTo({ top: 0 })
})
</script>

<style>
.sidebar-enter-active {
  transition: transform 0.6s var(--ease-out-expo), opacity 0.4s ease;
}
.sidebar-leave-active {
  transition: transform 0.25s ease-in, opacity 0.2s ease-in;
}
.sidebar-enter-from,
.sidebar-leave-to {
  transform: translateX(-24px);
  opacity: 0;
}
</style>
