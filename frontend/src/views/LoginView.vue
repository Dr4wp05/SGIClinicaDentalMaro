<template>
  <div class="min-h-screen flex items-center justify-center p-4">
    <div class="glass-strong p-8 md:p-10 rounded-[32px] w-full max-w-md animate-slide-up">
      <div class="text-center mb-7">
        <div class="inline-flex items-center justify-center w-14 h-14 rounded-2xl glass-brand mb-4 animate-float">
          <svg xmlns="http://www.w3.org/2000/svg" class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
          </svg>
        </div>
        <h1 class="text-2xl font-bold text-slate-900 tracking-tight">Clínica Dental Maró</h1>
        <p class="text-xs text-slate-500 mt-1">Sistema de Gestión de Inventario y Abastecimiento</p>
      </div>

      <!-- PASO 1: Credenciales -->
      <Transition name="paso" mode="out-in">
      <form v-if="!authStore.otpRequired" key="cred" @submit.prevent="handleLogin" class="space-y-4">
        <div>
          <label class="label">Nombre de Usuario</label>
          <input 
            v-model="username" 
            type="text" 
            required 
            placeholder="Ej: admin_maro"
            class="input"
          />
        </div>

        <div>
          <label class="label">Contraseña</label>
          <input 
            v-model="password" 
            type="password" 
            required 
            placeholder="••••••••"
            class="input"
          />
        </div>

        <div v-if="authStore.error" class="bg-rose-50/80 border border-rose-200/80 text-rose-700 text-xs p-3 rounded-2xl text-center animate-slide-up">
          {{ authStore.error }}
        </div>

        <button 
          type="submit" 
          :disabled="authStore.loading"
          class="btn-primary w-full !py-3"
        >
          {{ authStore.loading ? 'Iniciando sesión...' : 'Ingresar al Sistema' }}
        </button>

        <div class="text-center pt-2">
          <router-link to="/recuperar" class="text-xs text-sky-700 hover:text-sky-900 underline">
            ¿Olvidaste tu contraseña?
          </router-link>
        </div>
      </form>

      <!-- PASO 2: Verificación OTP -->
      <form v-else key="otp" @submit.prevent="handleVerifyOtp" class="space-y-4">
        <div class="text-center mb-2">
          <div class="inline-flex items-center justify-center w-12 h-12 rounded-2xl bg-sky-100/80 text-sky-600 mb-2">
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
          <label class="label">Código OTP</label>
          <input 
            v-model="otpCode" 
            type="text" 
            inputmode="numeric"
            maxlength="6"
            pattern="[0-9]{6}"
            required 
            placeholder="000000"
            class="input py-3 text-center text-2xl font-mono tracking-[0.5em]"
          />
        </div>

        <div v-if="authStore.error" class="bg-rose-50/80 border border-rose-200/80 text-rose-700 text-xs p-3 rounded-2xl text-center animate-slide-up">
          {{ authStore.error }}
        </div>

        <button 
          type="submit" 
          :disabled="authStore.loading || otpCode.length !== 6"
          class="btn-primary w-full !py-3"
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
            class="text-sky-700 hover:text-sky-900 underline disabled:text-slate-400 disabled:no-underline"
          >
            {{ authStore.otpCooldown > 0 ? `Reenviar en ${authStore.otpCooldown}s` : 'Reenviar código' }}
          </button>
        </div>
      </form>
      </Transition>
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
