<template>
  <div class="min-h-screen flex items-center justify-center p-4">
    <div class="glass-strong p-8 rounded-[32px] w-full max-w-md animate-slide-up">
      <div class="text-center mb-5">
        <div class="inline-flex items-center justify-center w-12 h-12 rounded-2xl glass-brand mb-3 animate-float">
          <svg xmlns="http://www.w3.org/2000/svg" class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 7a2 2 0 012 2m4 0a6 6 0 01-7.743 5.743L11 17H9v2H7v2H4a1 1 0 01-1-1v-2.586a1 1 0 01.293-.707l5.964-5.964A6 6 0 1121 9z" />
          </svg>
        </div>
        <h1 class="text-xl font-bold text-slate-900 tracking-tight">Recuperar contraseña</h1>
        <p class="text-xs text-slate-500 mt-1">Paso {{ paso }} de 3 · {{ tituloPaso }}</p>
      </div>

      <!-- Indicador de pasos -->
      <div class="flex items-center justify-center gap-2 mb-6">
        <span
          v-for="n in 3"
          :key="n"
          class="flex items-center justify-center w-7 h-7 rounded-full text-[11px] font-bold transition-all duration-500"
          :class="n <= paso ? 'glass-brand scale-110' : 'bg-white/70 text-slate-400 ring-1 ring-slate-200/70'"
        >{{ n }}</span>
      </div>

      <!-- PASO 1: Correo -->
      <Transition name="paso" mode="out-in">
      <form v-if="paso === 1" key="p1" @submit.prevent="enviarCodigo" class="space-y-4">
        <p class="text-xs text-slate-500 text-center">
          Ingresa el correo asociado a tu cuenta para recibir un código de verificación.
        </p>
        <div>
          <label class="label">Correo electrónico</label>
          <input
            v-model="email"
            type="email"
            required
            placeholder="nombre@clinica.cl"
            class="input"
          />
        </div>

        <p v-if="authStore.recoveryError" class="bg-rose-50/80 border border-rose-200/80 text-rose-700 text-xs p-3 rounded-2xl text-center animate-slide-up">
          {{ authStore.recoveryError }}
        </p>

        <button type="submit" :disabled="authStore.recoveryLoading" class="btn-primary w-full">
          {{ authStore.recoveryLoading ? 'Enviando...' : 'Enviar código de recuperación' }}
        </button>

        <div class="text-center pt-2">
          <router-link to="/login" class="text-xs text-slate-500 hover:text-slate-700 underline">
            ← Volver al inicio de sesión
          </router-link>
        </div>
      </form>

      <!-- PASO 2: OTP -->
      <form v-else-if="paso === 2" key="p2" @submit.prevent="verificarCodigo" class="space-y-4">
        <p class="text-xs text-slate-500 text-center">
          Enviamos un código de 6 dígitos a
          <span class="font-semibold text-slate-700">{{ email }}</span>
        </p>

        <div>
          <label class="label">Código de verificación</label>
          <input
            v-model="otp"
            type="text"
            inputmode="numeric"
            maxlength="6"
            pattern="[0-9]{6}"
            required
            placeholder="000000"
            class="input py-3 text-center text-2xl font-mono tracking-[0.5em]"
          />
        </div>

        <p v-if="authStore.recoveryError" class="bg-rose-50/80 border border-rose-200/80 text-rose-700 text-xs p-3 rounded-2xl text-center animate-slide-up">
          {{ authStore.recoveryError }}
        </p>

        <button type="submit" :disabled="authStore.recoveryLoading || otp.length !== 6" class="btn-primary w-full">
          {{ authStore.recoveryLoading ? 'Verificando...' : 'Verificar código' }}
        </button>

        <div class="flex items-center justify-between text-xs pt-2">
          <button type="button" @click="paso = 1" class="text-slate-500 hover:text-slate-700 underline">
            ← Cambiar correo
          </button>
          <button type="button" @click="enviarCodigo" class="text-sky-700 hover:text-sky-900 underline">
            Reenviar código
          </button>
        </div>
      </form>

      <!-- PASO 3: Nueva contraseña -->
      <form v-else key="p3" @submit.prevent="restablecer" class="space-y-4">
        <p class="text-xs text-slate-500 text-center">
          Define una nueva contraseña segura (mínimo 8 caracteres).
        </p>

        <div>
          <label class="label">Nueva contraseña</label>
          <input
            v-model="password"
            type="password"
            required
            minlength="8"
            placeholder="••••••••"
            class="input"
          />
        </div>

        <div>
          <label class="label">Confirmar nueva contraseña</label>
          <input
            v-model="passwordConfirm"
            type="password"
            required
            minlength="8"
            placeholder="••••••••"
            class="input"
          />
        </div>

        <p v-if="validacionLocal" class="bg-amber-50 border border-amber-200 text-amber-700 text-xs p-3 rounded-lg text-center">
          {{ validacionLocal }}
        </p>
        <p v-if="authStore.recoveryError" class="bg-rose-50/80 border border-rose-200/80 text-rose-700 text-xs p-3 rounded-2xl text-center animate-slide-up">
          {{ authStore.recoveryError }}
        </p>

        <button type="submit" :disabled="authStore.recoveryLoading" class="btn-primary w-full">
          {{ authStore.recoveryLoading ? 'Actualizando...' : 'Actualizar contraseña' }}
        </button>
      </form>
      </Transition>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/authStore'
import { useToast } from '@/composables/useToast'

const router = useRouter()
const authStore = useAuthStore()
const toast = useToast()

const paso = ref(1)
const email = ref('')
const otp = ref('')
const password = ref('')
const passwordConfirm = ref('')
const resetToken = ref('')
const validacionLocal = ref('')

const TITULOS = ['Confirma tu correo', 'Verifica el código', 'Define tu nueva contraseña']
const tituloPaso = computed(() => TITULOS[paso.value - 1] || '')

watch(paso, () => {
  validacionLocal.value = ''
  authStore.recoveryError = null
})

async function enviarCodigo() {
  validacionLocal.value = ''
  const mensaje = await authStore.solicitarRecuperacion(email.value.trim())
  if (mensaje) {
    toast.info(mensaje)
    otp.value = ''
    paso.value = 2
  }
}

async function verificarCodigo() {
  validacionLocal.value = ''
  const token = await authStore.verificarRecuperacion(email.value.trim(), otp.value.trim())
  if (token) {
    resetToken.value = token
    toast.success('Código verificado correctamente.')
    paso.value = 3
  }
}

async function restablecer() {
  validacionLocal.value = ''
  if (password.value !== passwordConfirm.value) {
    validacionLocal.value = 'Las contraseñas no coinciden.'
    return
  }
  if (password.value.length < 8) {
    validacionLocal.value = 'La contraseña debe tener al menos 8 caracteres.'
    return
  }
  const mensaje = await authStore.restablecerPassword({
    resetToken: resetToken.value,
    password: password.value,
    passwordConfirm: passwordConfirm.value,
  })
  if (mensaje) {
    toast.success(mensaje)
    setTimeout(() => router.push('/login'), 800)
  }
}
</script>
