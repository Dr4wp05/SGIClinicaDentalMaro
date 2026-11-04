<template>
  <div class="p-8 space-y-6 bg-slate-50 min-h-screen w-full max-w-4xl">
    <div>
      <h1 class="page-title">Mi Cuenta</h1>
      <p class="page-subtitle">Administra tus datos personales y credenciales de acceso</p>
    </div>

    <!-- Datos personales -->
    <div class="panel space-y-4">
      <h2 class="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-3">Datos Personales</h2>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label class="label">Nombre</label>
          <input v-model="perfil.first_name" type="text" class="input" />
        </div>
        <div>
          <label class="label">Apellido</label>
          <input v-model="perfil.last_name" type="text" class="input" />
        </div>
        <div>
          <label class="label">Email</label>
          <input v-model="perfil.email" type="email" class="input" />
        </div>
        <div>
          <label class="label">Teléfono</label>
          <input v-model="perfil.telefono" type="text" class="input" />
        </div>
        <div>
          <label class="label">Usuario</label>
          <input :value="perfil.username" type="text" disabled class="input bg-slate-100 text-slate-500" />
        </div>
        <div>
          <label class="label">Rol</label>
          <input :value="perfil.rol" type="text" disabled class="input bg-slate-100 text-slate-500" />
        </div>
      </div>

      <div class="flex justify-end pt-2">
        <button
          @click="guardarPerfil"
          :disabled="guardandoPerfil"
          class="btn-primary disabled:opacity-50"
        >
          {{ guardandoPerfil ? 'Guardando...' : 'Guardar cambios' }}
        </button>
      </div>
    </div>

    <!-- Cambio de contraseña -->
    <div class="panel space-y-4">
      <h2 class="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-3">Cambiar Contraseña</h2>

      <div class="space-y-3 max-w-md">
        <div>
          <label class="label">Contraseña actual</label>
          <input v-model="pass.actual" type="password" class="input" />
        </div>
        <div>
          <label class="label">Nueva contraseña</label>
          <input v-model="pass.nueva" type="password" class="input" />
        </div>
        <div>
          <label class="label">Confirmar nueva contraseña</label>
          <input v-model="pass.confirmar" type="password" class="input" />
        </div>
      </div>

      <p v-if="errorPass" class="text-xs text-rose-600 font-medium">{{ errorPass }}</p>

      <div class="flex justify-end pt-2">
        <button
          @click="cambiarPassword"
          :disabled="guardandoPass"
          class="btn-primary disabled:opacity-50"
        >
          {{ guardandoPass ? 'Actualizando...' : 'Cambiar contraseña' }}
        </button>
      </div>
    </div>

    <!-- Cerrar sesión -->
    <div class="panel flex items-center justify-between">
      <div>
        <h2 class="text-sm font-semibold text-slate-800">Cerrar sesión</h2>
        <p class="text-xs text-slate-500">Finaliza tu sesión en este dispositivo.</p>
      </div>
      <button
        @click="authStore.logout()"
        class="btn-danger"
      >
        Cerrar sesión
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useAuthStore } from '@/stores/authStore'
import { useToast } from '@/composables/useToast'
import api from '@/api/axios'

const authStore = useAuthStore()
const toast = useToast()

const perfil = ref({
  username: '',
  first_name: '',
  last_name: '',
  email: '',
  telefono: '',
  rol: '',
})

const pass = ref({ actual: '', nueva: '', confirmar: '' })
const errorPass = ref('')
const guardandoPerfil = ref(false)
const guardandoPass = ref(false)

const cargarPerfil = async () => {
  try {
    const { data } = await api.get('auth/perfil/')
    perfil.value = {
      username: data.username,
      first_name: data.first_name || '',
      last_name: data.last_name || '',
      email: data.email || '',
      telefono: data.telefono || '',
      rol: data.rol || '',
    }
  } catch (err) {
    console.error(err)
    toast.error('No se pudo cargar el perfil.')
  }
}

const guardarPerfil = async () => {
  guardandoPerfil.value = true
  try {
    await api.patch('auth/perfil/', {
      first_name: perfil.value.first_name,
      last_name: perfil.value.last_name,
      email: perfil.value.email,
      telefono: perfil.value.telefono,
    })
    toast.success('Datos actualizados correctamente.')
    // Refrescar info del usuario en el store
    const { data } = await api.get('usuario-actual/')
    authStore.user = data
    localStorage.setItem('user_info', JSON.stringify(data))
  } catch (err) {
    toast.error(err.response?.data?.error || 'No se pudo actualizar el perfil.')
  } finally {
    guardandoPerfil.value = false
  }
}

const cambiarPassword = async () => {
  errorPass.value = ''
  if (pass.value.nueva !== pass.value.confirmar) {
    errorPass.value = 'Las contraseñas nuevas no coinciden.'
    return
  }
  if (pass.value.nueva.length < 8) {
    errorPass.value = 'La nueva contraseña debe tener al menos 8 caracteres.'
    return
  }
  guardandoPass.value = true
  try {
    await api.post('auth/cambiar-password/', {
      password_actual: pass.value.actual,
      password_nueva: pass.value.nueva,
    })
    toast.success('Contraseña actualizada correctamente.')
    pass.value = { actual: '', nueva: '', confirmar: '' }
  } catch (err) {
    errorPass.value = err.response?.data?.error || 'No se pudo cambiar la contraseña.'
  } finally {
    guardandoPass.value = false
  }
}

onMounted(cargarPerfil)
</script>
