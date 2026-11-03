import { defineStore } from 'pinia'
import api from '@/api/axios'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('access_token') || null,
    refreshToken: localStorage.getItem('refresh_token') || null,
    user: JSON.parse(localStorage.getItem('user_info') || 'null'),
    loading: false,
    error: null,
    // Estado MFA
    otpRequired: false,
    pendingUsername: null,
    pendingEmailMasked: '',
    otpCooldown: 0,
  }),

  getters: {
    isAuthenticated: (state) => !!state.token,
    userRole: (state) => state.user?.rol || 'ASISTENTE',
    userName: (state) => state.user ? `${state.user.first_name || state.user.username}` : 'Usuario'
  },

  actions: {
    async login(username, password) {
      this.loading = true
      this.error = null
      try {
        const response = await api.post('token/', { username, password })

        // El backend ahora responde con otp_required en lugar de tokens
        if (response.data.otp_required) {
          this.otpRequired = true
          this.pendingUsername = response.data.username
          this.pendingEmailMasked = response.data.email_masked || ''
          this.iniciarCooldown()
          return 'otp_required'
        }

        // Fallback por si el backend aún devuelve tokens directos
        if (response.data.access) {
          this._guardarSesion(response.data)
          return true
        }

        this.error = 'Respuesta inesperada del servidor.'
        return false
      } catch (err) {
        this.error = err.response?.data?.detail || 'Credenciales inválidas o usuario inactivo.'
        return false
      } finally {
        this.loading = false
      }
    },

    async verifyOtp(codigo) {
      this.loading = true
      this.error = null
      try {
        const response = await api.post('token/verify-otp/', {
          username: this.pendingUsername,
          otp: codigo,
        })
        this._guardarSesion(response.data)
        this.otpRequired = false
        this.pendingUsername = null
        this.pendingEmailMasked = ''
        return true
      } catch (err) {
        this.error = err.response?.data?.error || 'Código inválido o expirado.'
        return false
      } finally {
        this.loading = false
      }
    },

    async resendOtp() {
      if (this.otpCooldown > 0) return false
      this.loading = true
      this.error = null
      try {
        // Reutilizamos el endpoint de login con credenciales vacías no sirve;
        // en su lugar, el usuario debe volver a ingresar. Pero como ya validamos
        // credenciales antes, exponemos un endpoint dedicado sería ideal.
        // Por simplicidad, forzamos re-login.
        this.error = 'Por seguridad, vuelve a ingresar tus credenciales para reenviar el código.'
        return false
      } finally {
        this.loading = false
      }
    },

    iniciarCooldown() {
      this.otpCooldown = 30
      const interval = setInterval(() => {
        this.otpCooldown -= 1
        if (this.otpCooldown <= 0) clearInterval(interval)
      }, 1000)
    },

    cancelarOtp() {
      this.otpRequired = false
      this.pendingUsername = null
      this.pendingEmailMasked = ''
      this.error = null
    },

    _guardarSesion(data) {
      this.token = data.access
      this.refreshToken = data.refresh
      this.user = data.user
      localStorage.setItem('access_token', this.token)
      localStorage.setItem('refresh_token', this.refreshToken)
      localStorage.setItem('user_info', JSON.stringify(this.user))
    },

    logout() {
      this.token = null
      this.refreshToken = null
      this.user = null
      this.otpRequired = false
      this.pendingUsername = null
      this.pendingEmailMasked = ''
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      localStorage.removeItem('user_info')
      window.location.href = '/login'
    }
  }
})
