<template>
  <div class="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-50 via-slate-100 to-brand-50 p-4">
    <div class="bg-white p-8 rounded-2xl shadow-xl w-full max-w-md border border-slate-200/80">
      <div class="text-center mb-6">
        <div class="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-brand-50 text-brand-600 mb-3">
          <svg xmlns="http://www.w3.org/2000/svg" class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
          </svg>
        </div>
        <h1 class="text-xl font-bold text-slate-900 tracking-tight">Clínica Dental MARÓ</h1>
        <p class="text-xs text-slate-500 mt-1">Sistema de Gestión de Inventario y Abastecimiento</p>
      </div>

      <!-- PASO 1: Credenciales -->
      <form v-if="!authStore.otpRequired" @submit.prevent="handleLogin" class="space-y-4">
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1">Nombre de Usuario</label>
          <input 
            v-model="username" 
            type="text" 
            required 
            placeholder="Ej: admin_maro"
            class="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1">Contraseña</label>
          <input 
            v-model="password" 
            type="password" 
            required 
            placeholder="••••••••"
            class="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div v-if="authStore.error" class="bg-red-50 border border-red-200 text-red-600 text-xs p-3 rounded-lg text-center">
          {{ authStore.error }}
        </div>

        <button 
          type="submit" 
          :disabled="authStore.loading"
          class="w-full bg-gradient-to-b from-brand-500 to-brand-600 hover:from-brand-600 hover:to-brand-700 text-white font-medium py-2.5 rounded-lg text-sm transition-all shadow-sm hover:shadow-md disabled:opacity-50"
        >
          {{ authStore.loading ? 'Iniciando sesión...' : 'Ingresar al Sistema' }}
        </button>

        <div class="text-center pt-2">
          <router-link to="/recuperar" class="text-xs text-blue-600 hover:text-blue-800 underline">
            ¿Olvidaste tu contraseña?
          </router-link>
        </div>
      </form>

      <!-- PASO 2: Verificación OTP -->
      <form v-else @submit.prevent="handleVerifyOtp" class="space-y-4">
        <div class="text-center mb-2">
          <div class="inline-flex items-center justify-center w-12 h-12 rounded-full bg-blue-100 text-blue-600 mb-2">
            <svg xmlns="http://www.w3.org/2000/svg" class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
            </svg>
          </div>
          <h2 class="text-lg font-bold text-slate-800">Verificación en dos pasos</h2>
          <p class="text-xs text-slate-500 mt-1">
            Ingresa el código de 6 dígitos enviado a
            <span class="font-semibold text-slate-700">{{ authStore.pendingEmailMasked || 'tu correo' }}</span>
          </p>
        </div>

        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1">Código OTP</label>
          <input 
            v-model="otpCode" 
            type="text" 
            inputmode="numeric"
            maxlength="6"
            pattern="[0-9]{6}"
            required 
            placeholder="000000"
            class="w-full border border-slate-300 rounded-lg px-3 py-3 text-center text-2xl font-mono tracking-[0.5em] focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div v-if="authStore.error" class="bg-red-50 border border-red-200 text-red-600 text-xs p-3 rounded-lg text-center">
          {{ authStore.error }}
        </div>

        <button 
          type="submit" 
          :disabled="authStore.loading || otpCode.length !== 6"
          class="w-full bg-gradient-to-b from-brand-500 to-brand-600 hover:from-brand-600 hover:to-brand-700 text-white font-medium py-2.5 rounded-lg text-sm transition-all shadow-sm hover:shadow-md disabled:opacity-50"
        >
          {{ authStore.loading ? 'Verificando...' : 'Verificar código' }}
        </button>

        <div class="flex items-center justify-between text-xs pt-2">
          <button 
            type="button"
            @click="volver"
            class="text-slate-500 hover:text-slate-700 underline"
          >
            ← Volver
          </button>
          <button 
            type="button"
            @click="reenviar"
            :disabled="authStore.otpCooldown > 0"
            class="text-blue-600 hover:text-blue-800 underline disabled:text-slate-400 disabled:no-underline"
          >
            {{ authStore.otpCooldown > 0 ? `Reenviar en ${authStore.otpCooldown}s` : 'Reenviar código' }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/authStore'

const username = ref('')
const password = ref('')
const otpCode = ref('')
const authStore = useAuthStore()
const router = useRouter()

const handleLogin = async () => {
  const resultado = await authStore.login(username.value, password.value)
  if (resultado === true) {
    router.push('/')
  }
  // Si resultado === 'otp_required', el template cambia automáticamente al paso 2
}

const handleVerifyOtp = async () => {
  const exito = await authStore.verifyOtp(otpCode.value)
  if (exito) {
    router.push('/')
  }
}

const volver = () => {
  otpCode.value = ''
  authStore.cancelarOtp()
}

const reenviar = async () => {
  // Por seguridad, forzamos re-login para reenviar
  volver()
}
</script>
