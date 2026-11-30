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
    // Estado del flujo de recuperación de contraseña
    recoveryError: null,
    recoveryLoading: false,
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

        // El backend responde con mfa_required (otp_required se mantiene por compatibilidad)
        if (response.data.mfa_required || response.data.otp_required) {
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

    // -----------------------------------------------------------------
    // Recuperación de contraseña (wizard de 3 pasos)
    // -----------------------------------------------------------------
    _textoError(err, fallback) {
      const data = err?.response?.data
      if (!data) return fallback
      const bruto = data.error || data.detail || data.non_field_errors
      if (Array.isArray(bruto)) return bruto.join(' ')
      return bruto || fallback
    },

    async solicitarRecuperacion(email) {
      this.recoveryLoading = true
      this.recoveryError = null
      try {
        const { data } = await api.post('auth/recuperar/solicitar/', { email })
        return data.message || 'Si el correo está registrado, recibirás un código en breve.'
      } catch (err) {
        this.recoveryError = this._textoError(err, 'No se pudo enviar el código. Intenta nuevamente.')
        return null
      } finally {
        this.recoveryLoading = false
      }
    },

    async verificarRecuperacion(email, otp) {
      this.recoveryLoading = true
      this.recoveryError = null
      try {
        const { data } = await api.post('auth/recuperar/verificar/', { email, otp })
        return data.reset_token || null
      } catch (err) {
        this.recoveryError = this._textoError(err, 'Código inválido o expirado.')
        return null
      } finally {
        this.recoveryLoading = false
      }
    },

    async restablecerPassword({ resetToken, password, passwordConfirm }) {
      this.recoveryLoading = true
      this.recoveryError = null
      try {
        const { data } = await api.post('auth/recuperar/restablecer/', {
          reset_token: resetToken,
          password,
          password_confirm: passwordConfirm,
        })
        return data.message || 'Contraseña actualizada correctamente.'
      } catch (err) {
        this.recoveryError = this._textoError(err, 'No se pudo actualizar la contraseña.')
        return null
      } finally {
        this.recoveryLoading = false
      }
    },

    _guardarSesion(data) {
      this.token = data.access
      this.refreshToken = data.refresh
      this.user = data.user
      localStorage.setItem('access_token', this.token)
      localStorage.setItem('refresh_token', this.refreshToken)
      localStorage.setItem('user_info', JSON.stringify(this.user))
    },

    async logout() {
      // Dejamos constancia del cierre de sesión en la bitácora de auditoría
      // ANTES de descartar los tokens locales. Si el token ya expiró o la
      // petición falla, igualmente limpiamos la sesión en el cliente.
      try {
        if (this.token) {
          await api.post('auth/logout/')
        }
      } catch (err) {
        console.warn('No se pudo registrar el cierre de sesión en auditoría:', err)
      }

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
