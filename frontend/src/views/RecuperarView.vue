<template>
  <div class="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-900 via-slate-800 to-teal-900 p-4">
    <div class="bg-white p-8 rounded-2xl shadow-2xl w-full max-w-md border border-slate-200">
      <div class="text-center mb-6">
        <div class="inline-flex items-center justify-center w-14 h-14 rounded-full bg-teal-100 text-teal-600 mb-3">
          <KeyRound class="w-7 h-7" />
        </div>
        <h1 class="text-xl font-bold text-slate-800">Recuperar Cuenta</h1>
        <p class="text-xs text-slate-500 mt-1">Restablece tu contraseña en 3 pasos</p>
      </div>

      <!-- Indicador de pasos -->
      <div class="flex items-center justify-center gap-2 mb-6">
        <div v-for="n in 3" :key="n" class="flex items-center">
          <div
            :class="paso >= n ? 'bg-teal-600 text-white' : 'bg-slate-200 text-slate-500'"
            class="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold"
          >
            {{ n }}
          </div>
          <div v-if="n < 3" :class="paso > n ? 'bg-teal-600' : 'bg-slate-200'" class="w-8 h-0.5"></div>
        </div>
      </div>

      <!-- PASO 1: Email -->
      <form v-if="paso === 1" @submit.prevent="solicitar" class="space-y-4">
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1">Correo electrónico</label>
          <input
            v-model="email"
            type="email"
            required
            placeholder="tu@correo.cl"
            class="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
        </div>
        <p v-if="error" class="bg-red-50 border border-red-200 text-red-600 text-xs p-3 rounded-lg text-center">{{ error }}</p>
        <button
          type="submit"
          :disabled="loading"
          class="w-full bg-teal-600 hover:bg-teal-700 text-white font-medium py-2.5 rounded-lg text-sm transition shadow-sm disabled:opacity-50"
        >
          {{ loading ? 'Enviando...' : 'Enviar código' }}
        </button>
        <router-link to="/login" class="block text-center text-xs text-slate-500 hover:text-slate-700 underline">
          ← Volver al login
        </router-link>
      </form>

      <!-- PASO 2: OTP -->
      <form v-else-if="paso === 2" @submit.prevent="verificar" class="space-y-4">
        <p class="text-xs text-slate-500 text-center">
          Ingresa el código de 6 dígitos enviado a <span class="font-semibold text-slate-700">{{ email }}</span>
        </p>
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1">Código OTP</label>
          <input
            v-model="otp"
            type="text"
            inputmode="numeric"
            maxlength="6"
            pattern="[0-9]{6}"
            required
            placeholder="000000"
            class="w-full border border-slate-300 rounded-lg px-3 py-3 text-center text-2xl font-mono tracking-[0.5em] focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
        </div>
        <p v-if="error" class="bg-red-50 border border-red-200 text-red-600 text-xs p-3 rounded-lg text-center">{{ error }}</p>
        <button
          type="submit"
          :disabled="loading || otp.length !== 6"
          class="w-full bg-teal-600 hover:bg-teal-700 text-white font-medium py-2.5 rounded-lg text-sm transition shadow-sm disabled:opacity-50"
        >
          {{ loading ? 'Verificando...' : 'Verificar código' }}
        </button>
        <button type="button" @click="paso = 1" class="block w-full text-center text-xs text-slate-500 hover:text-slate-700 underline">
          ← Cambiar correo
        </button>
      </form>

      <!-- PASO 3: Nueva contraseña -->
      <form v-else @submit.prevent="restablecer" class="space-y-4">
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1">Nueva contraseña</label>
          <input
            v-model="nueva"
            type="password"
            required
            minlength="8"
            class="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1">Confirmar contraseña</label>
          <input
            v-model="confirmar"
            type="password"
            required
            minlength="8"
            class="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
        </div>
        <p v-if="error" class="bg-red-50 border border-red-200 text-red-600 text-xs p-3 rounded-lg text-center">{{ error }}</p>
        <button
          type="submit"
          :disabled="loading"
          class="w-full bg-teal-600 hover:bg-teal-700 text-white font-medium py-2.5 rounded-lg text-sm transition shadow-sm disabled:opacity-50"
        >
          {{ loading ? 'Actualizando...' : 'Restablecer contraseña' }}
        </button>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { KeyRound } from 'lucide-vue-next'
import api from '@/api/axios'
import { useToast } from '@/composables/useToast'

const router = useRouter()
const toast = useToast()

const paso = ref(1)
const email = ref('')
const otp = ref('')
const nueva = ref('')
const confirmar = ref('')
const resetToken = ref('')
const loading = ref(false)
const error = ref('')

const solicitar = async () => {
  error.value = ''
  loading.value = true
  try {
    await api.post('auth/recuperar/solicitar/', { email: email.value })
    toast.success('Si el correo existe, recibirás un código.')
    paso.value = 2
  } catch (err) {
    error.value = err.response?.data?.error || 'No se pudo enviar el código.'
  } finally {
    loading.value = false
  }
}

const verificar = async () => {
  error.value = ''
  loading.value = true
  try {
    const { data } = await api.post('auth/recuperar/verificar/', {
      email: email.value,
      otp: otp.value,
    })
    resetToken.value = data.reset_token
    paso.value = 3
  } catch (err) {
    error.value = err.response?.data?.error || 'Código inválido o expirado.'
  } finally {
    loading.value = false
  }
}

const restablecer = async () => {
  error.value = ''
  if (nueva.value !== confirmar.value) {
    error.value = 'Las contraseñas no coinciden.'
    return
  }
  loading.value = true
  try {
    await api.post('auth/recuperar/restablecer/', {
      reset_token: resetToken.value,
      password_nueva: nueva.value,
    })
    toast.success('Contraseña restablecida. Inicia sesión.')
    router.push('/login')
  } catch (err) {
    error.value = err.response?.data?.error || 'No se pudo restablecer la contraseña.'
  } finally {
    loading.value = false
  }
}
</script>
