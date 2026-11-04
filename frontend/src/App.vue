<template>
  <div class="flex min-h-screen bg-slate-50">
    <Sidebar v-if="$route.path !== '/login'" />
    <main class="flex-1 overflow-y-auto bg-slate-50">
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
