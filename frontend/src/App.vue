<template>
  <div class="flex h-screen overflow-hidden bg-slate-50 text-slate-900 antialiased">
    <!-- El ancho del sidebar se define en el layout, no dentro del componente -->
    <div v-if="$route.path !== '/login'" class="w-64 shrink-0">
      <Sidebar />
    </div>

    <!-- Único contenedor con scroll vertical de toda la aplicación -->
    <main class="flex-1 min-w-0 overflow-y-auto bg-slate-50">
      <router-view />
    </main>

    <ToastContainer />
    <ConfirmDialog />
  </div>
</template>

<script setup>
import Sidebar from '@/components/Sidebar.vue'
import ToastContainer from '@/components/ui/ToastContainer.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
</script>
