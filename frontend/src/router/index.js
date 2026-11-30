import { createRouter, createWebHistory } from 'vue-router'
import DashboardView from '@/views/DashboardView.vue'
import InsumosView from '@/views/InsumosView.vue'
import MovimientosView from '@/views/MovimientosView.vue'
import AuditoriaView from '@/views/AuditoriaView.vue'
import OrdenesCompraView from '@/views/OrdenesCompraView.vue'
import ReportesView from '@/views/ReportesView.vue'
import ProveedoresView from '@/views/ProveedoresView.vue'
import KitsView from '@/views/KitsView.vue'
import LoginView from '@/views/LoginView.vue'
import CuentaView from '@/views/CuentaView.vue'
import RecuperarPasswordView from '@/views/RecuperarPasswordView.vue'
import AlertasView from '@/views/AlertasView.vue'
import LotesView from '@/views/LotesView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { requiresAuth: false }
    },
    {
      path: '/recuperar',
      name: 'recuperar',
      component: RecuperarPasswordView,
      meta: { requiresAuth: false }
    },
    {
      path: '/',
      name: 'dashboard',
      component: DashboardView,
      meta: { requiresAuth: true, roles: ['ADMINISTRADOR', 'BODEGA', 'DENTISTA', 'ASISTENTE'] }
    },
    {
      path: '/insumos',
      name: 'insumos',
      component: InsumosView,
      meta: { requiresAuth: true, roles: ['ADMINISTRADOR', 'BODEGA'] }
    },
    {
      path: '/movimientos',
      name: 'movimientos',
      component: MovimientosView,
      meta: { requiresAuth: true, roles: ['ADMINISTRADOR', 'BODEGA'] }
    },
    {
      path: '/auditoria',
      name: 'auditoria',
      component: AuditoriaView,
      // Solo administradores (el backend también lo exige)
      meta: { requiresAuth: true, roles: ['ADMINISTRADOR'] }
    },
    {
      path: '/alertas',
      name: 'alertas',
      component: AlertasView,
      meta: { requiresAuth: true, roles: ['ADMINISTRADOR', 'BODEGA'] }
    },
    {
      path: '/lotes',
      name: 'lotes',
      component: LotesView,
      meta: { requiresAuth: true, roles: ['ADMINISTRADOR', 'BODEGA'] }
    },
    {
      path: '/cuenta',
      name: 'cuenta',
      component: CuentaView,
      meta: { requiresAuth: true, roles: ['ADMINISTRADOR', 'BODEGA', 'DENTISTA', 'ASISTENTE'] }
    },
    {
      path: '/proveedores',
      name: 'proveedores',
      component: ProveedoresView,
      meta: { requiresAuth: true, roles: ['ADMINISTRADOR', 'BODEGA'] }
    },
    {
      path: '/kits',
      name: 'kits',
      component: KitsView,
      meta: { requiresAuth: true, roles: ['ADMINISTRADOR', 'BODEGA'] }
    },
    {
      path: '/ordenes-compra',
      name: 'ordenes-compra',
      component: OrdenesCompraView,
      meta: { requiresAuth: true, roles: ['ADMINISTRADOR', 'BODEGA'] }
    },
    {
      path: '/bi',
      name: 'bi',
      component: ReportesView,
      meta: { requiresAuth: true, roles: ['ADMINISTRADOR', 'BODEGA'] }
    },
    {
      path: '/reportes',
      redirect: '/bi'
    }
  ]
})

// Navigation Guard: Proteger rutas según autenticación y roles RBAC
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('access_token')
  const userInfo = JSON.parse(localStorage.getItem('user_info') || 'null')
  const isAuth = !!token
  const userRole = userInfo?.rol || 'ASISTENTE'

  if (to.meta.requiresAuth && !isAuth) {
    next('/login')
  } else if (to.path === '/login' && isAuth) {
    next('/')
  } else if (to.meta.roles && !to.meta.roles.includes(userRole)) {
    // Si no tiene el rol necesario, redirigir al Dashboard principal
    next('/')
  } else {
    next()
  }
})

export default router
