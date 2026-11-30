import { defineStore } from 'pinia'
import api from '@/api/axios'

export const useInventoryStore = defineStore('inventory', {
  state: () => ({
    productos: [],
    categorias: [],
    proveedores: [],
    movimientos: [],
    ordenesCompra: [],
    kits: [], // NUEVO ESTADO: Lista de Kits Quirúrgicos
    resumenAlertas: {
      stock_critico: 0,
      por_vencer: 0,
      vencidos: 0,
      total_alertas: 0,
      detalle_stock_critico: [],
      detalle_por_vencer: [],
      detalle_vencidos: [],
    },
    // Nuevos estados para el módulo BI
    reporteFinanciero: { capital_inmovilizado: 0, perdida_mermas: 0, total_lotes_activos: 0 },
    reporteRotacion: [],
    alertasVencimientos: [],
    // BI
    dolar: { valor: 0, fecha: null, fuente: null, cacheado: false },
    evolucionBI: {
      etiquetas: [],
      consumos: { cantidades: [], valores: [] },
      mermas: { cantidades: [], valores: [] },
      entradas: { cantidades: [], valores: [] },
      inventario_por_categoria: [],
    },
    loading: false,
    error: null
  }),

  actions: {
    // Helper: normaliza mensajes de error del backend a un string legible
    extraerMensajeError(err, fallback = 'Ocurrió un error inesperado') {
      const data = err?.response?.data
      if (!data) return fallback
      if (typeof data === 'string') return data
      if (data.error) return data.error
      if (data.detail) return data.detail
      if (typeof data === 'object') {
        const partes = Object.entries(data).map(([campo, val]) => {
          const texto = Array.isArray(val) ? val.join(', ') : val
          return `${campo}: ${texto}`
        })
        if (partes.length) return partes.join(' | ')
      }
      return fallback
    },

    async fetchProductos() {
      this.loading = true
      try {
        const response = await api.get('productos/')
        this.productos = response.data.results || response.data
      } catch (err) {
        this.error = 'Error al cargar productos'
        console.error(err)
      } finally {
        this.loading = false
      }
    },

    async fetchCategorias() {
      try {
        const response = await api.get('categorias/')
        this.categorias = response.data.results || response.data
      } catch (err) {
        console.error('Error al cargar categorias:', err)
      }
    },

    async fetchProveedores() {
      try {
        const response = await api.get('proveedores/')
        this.proveedores = response.data.results || response.data
      } catch (err) {
        console.error('Error al cargar proveedores:', err)
      }
    },

    async crearProveedor(payloadProveedor) {
      this.loading = true
      try {
        const response = await api.post('proveedores/', payloadProveedor)
        await this.fetchProveedores()
        return response.data
      } catch (err) {
        let msg = 'Error al crear el proveedor'
        if (err.response?.data) {
          if (typeof err.response.data === 'object') {
            msg = Object.entries(err.response.data)
              .map(([key, val]) => `${key}: ${Array.isArray(val) ? val.join(', ') : val}`)
              .join(' | ')
          } else {
            msg = err.response.data
          }
        }
        console.error('Error en crearProveedor:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    async actualizarProveedor(id, payloadProveedor) {
      this.loading = true
      try {
        const response = await api.patch(`proveedores/${id}/`, payloadProveedor)
        await this.fetchProveedores()
        return response.data
      } catch (err) {
        let msg = 'Error al actualizar el proveedor'
        if (err.response?.data) {
          if (typeof err.response.data === 'object') {
            msg = Object.entries(err.response.data)
              .map(([key, val]) => `${key}: ${Array.isArray(val) ? val.join(', ') : val}`)
              .join(' | ')
          } else {
            msg = err.response.data
          }
        }
        console.error('Error en actualizarProveedor:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    async eliminarProveedor(id) {
      this.loading = true
      try {
        await api.delete(`proveedores/${id}/`)
        await this.fetchProveedores()
      } catch (err) {
        const msg = err.response?.data?.error || 'Error al eliminar el proveedor. Puede tener productos u órdenes asociadas.'
        console.error('Error en eliminarProveedor:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    // NUEVA ACCIÓN: Obtener lista de Kits
    async fetchKits() {
      try {
        const response = await api.get('kits/') // Asegúrate de tener este endpoint configurado en Django
        this.kits = response.data.results || response.data
      } catch (err) {
        console.error('Error al cargar kits:', err)
      }
    },

    // ACCIÓN: Crear Kit
    async crearKit(payloadKit) {
      this.loading = true
      try {
        const response = await api.post('kits/', payloadKit)
        await this.fetchKits()
        return response.data
      } catch (err) {
        const msg = this.extraerMensajeError(err, 'Error al crear el kit')
        console.error('Error en crearKit:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    // ACCIÓN: Actualizar Kit
    async actualizarKit(id, payloadKit) {
      this.loading = true
      try {
        const response = await api.patch(`kits/${id}/`, payloadKit)
        await this.fetchKits()
        return response.data
      } catch (err) {
        const msg = this.extraerMensajeError(err, 'Error al actualizar el kit')
        console.error('Error en actualizarKit:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    // ACCIÓN: Desactivar Kit (Soft-Delete)
    async desactivarKit(id) {
      this.loading = true
      try {
        const response = await api.patch(`kits/${id}/`, { activo: false })
        await this.fetchKits()
        return response.data
      } catch (err) {
        const msg = this.extraerMensajeError(err, 'Error al desactivar el kit')
        console.error('Error en desactivarKit:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    // ACCIÓN: Agregar insumo a un Kit
    async agregarInsumoKit(idKit, payloadInsumo) {
      this.loading = true
      try {
        const response = await api.post(`kits/${idKit}/insumos/`, payloadInsumo)
        await this.fetchKits()
        return response.data
      } catch (err) {
        const msg = this.extraerMensajeError(err, 'Error al agregar el insumo al kit')
        console.error('Error en agregarInsumoKit:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    // ACCIÓN: Actualizar insumo de un Kit
    async actualizarInsumoKit(idKit, idInsumo, payloadInsumo) {
      this.loading = true
      try {
        const response = await api.patch(`kits/${idKit}/insumos/${idInsumo}/`, payloadInsumo)
        await this.fetchKits()
        return response.data
      } catch (err) {
        const msg = this.extraerMensajeError(err, 'Error al actualizar el insumo del kit')
        console.error('Error en actualizarInsumoKit:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    // ACCIÓN: Eliminar insumo de un Kit
    async eliminarInsumoKit(idKit, idInsumo) {
      this.loading = true
      try {
        await api.delete(`kits/${idKit}/insumos/${idInsumo}/`)
        await this.fetchKits()
      } catch (err) {
        const msg = this.extraerMensajeError(err, 'Error al eliminar el insumo del kit')
        console.error('Error en eliminarInsumoKit:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    async crearProducto(payloadProducto) {
      this.loading = true
      try {
        const response = await api.post('productos/', payloadProducto)
        await this.fetchProductos()
        await this.fetchResumenAlertas()
        return response.data
      } catch (err) {
        let msg = 'Error al crear el producto'
        if (err.response?.data) {
          if (typeof err.response.data === 'object') {
            msg = Object.entries(err.response.data)
              .map(([key, val]) => `${key}: ${Array.isArray(val) ? val.join(', ') : val}`)
              .join(' | ')
          } else {
            msg = err.response.data
          }
        }
        console.error('Error en crearProducto:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },
    
    // NUEVA ACCIÓN: Actualizar Producto
    async actualizarProducto(id, payloadProducto) {
      this.loading = true
      try {
        const response = await api.patch(`productos/${id}/`, payloadProducto)
        await this.fetchProductos()
        await this.fetchResumenAlertas()
        return response.data
      } catch (err) {
        let msg = 'Error al actualizar el producto'
        if (err.response?.data) {
           if (typeof err.response.data === 'object') {
            msg = Object.entries(err.response.data)
              .map(([key, val]) => `${key}: ${Array.isArray(val) ? val.join(', ') : val}`)
              .join(' | ')
          } else {
            msg = err.response.data
          }
        }
        console.error('Error en actualizarProducto:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    // NUEVA ACCIÓN: Desactivar Producto (Soft-Delete)
    async desactivarProducto(id) {
      this.loading = true
      try {
        const response = await api.patch(`productos/${id}/`, { activo: false })
        await this.fetchProductos()
        await this.fetchResumenAlertas()
        return response.data
      } catch (err) {
         let msg = 'Error al desactivar el producto'
         if(err.response?.data?.error) {
             msg = err.response.data.error
         }
        console.error('Error en desactivarProducto:', err)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    async crearLote(payloadLote) {
      this.loading = true
      try {
        const cantInicial = Number(payloadLote.cantidad_inicial) || 0
        const data = {
          ...payloadLote,
          cantidad_inicial: cantInicial,
          cantidad_actual: cantInicial,
          agotado: cantInicial <= 0
        }
        const response = await api.post('lotes/', data)
        await this.fetchProductos()
        await this.fetchResumenAlertas()
        return response.data
      } catch (err) {
        let msg = 'Error al crear el lote'
        if (err.response?.data) {
          if (typeof err.response.data === 'object') {
            msg = Object.entries(err.response.data)
              .map(([key, val]) => `${key}: ${Array.isArray(val) ? val.join(', ') : val}`)
              .join(' | ')
          } else {
            msg = err.response.data
          }
        }
        console.error('Error en crearLote:', err.response?.data)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    async fetchResumenAlertas() {
      try {
        const response = await api.get('alertas/resumen/')
        this.resumenAlertas = {
          stock_critico: 0,
          por_vencer: 0,
          vencidos: 0,
          total_alertas: 0,
          detalle_stock_critico: [],
          detalle_por_vencer: [],
          detalle_vencidos: [],
          ...response.data,
        }
      } catch (err) {
        console.error('Error al cargar alertas:', err)
      }
    },

    async fetchMovimientos() {
      this.loading = true
      try {
        const response = await api.get('movimientos/')
        this.movimientos = response.data.results || response.data
      } catch (err) {
        this.error = 'Error al cargar el historial de movimientos'
        console.error(err)
      } finally {
        this.loading = false
      }
    },

    async fetchOrdenesCompra() {
      this.loading = true
      try {
        const response = await api.get('ordenes-compra/')
        this.ordenesCompra = response.data.results || response.data
      } catch (err) {
        this.error = 'Error al cargar las órdenes de compra'
        console.error(err)
      } finally {
        this.loading = false
      }
    },

    async generarSugerenciasCompra() {
      this.loading = true
      try {
        const response = await api.post('ordenes-compra/generar-sugerencias/')
        await this.fetchOrdenesCompra()
        return response.data
      } catch (err) {
        const msg = err.response?.data?.error || 'Error al generar sugerencias de compra'
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    async crearOrdenManual(payload) {
      try {
        const response = await api.post('ordenes-compra/crear-manual/', payload)
        await this.fetchOrdenesCompra()
        return response.data
      } catch (err) {
        throw new Error(this.extraerMensajeError(err, 'Error al crear la orden de compra'))
      }
    },

    async cambiarEstadoOrden(idOrden, nuevoEstado) {
      try {
        const response = await api.post(`ordenes-compra/${idOrden}/cambiar_estado/`, { estado: nuevoEstado })
        await this.fetchOrdenesCompra()
        await this.fetchProductos()
        await this.fetchResumenAlertas()
        return response.data
      } catch (err) {
        const msg = err.response?.data?.error || 'Error al actualizar estado de la orden'
        throw new Error(msg)
      }
    },

    async registrarMovimiento(datosMovimiento) {
      try {
        const response = await api.post('movimientos/', datosMovimiento)
        await this.fetchMovimientos()
        await this.fetchProductos()
        await this.fetchResumenAlertas()
        return response.data
      } catch (err) {
        const msg = err.response?.data?.error || 'Error al registrar movimiento'
        throw new Error(msg)
      }
    },

    async cargarDashboard() {
      this.loading = true
      this.error = null
      try {
        await this.fetchResumenAlertas()
      } catch (err) {
        this.error = 'Error al cargar datos del dashboard'
      } finally {
        this.loading = false
      }
    },

    // ACCIÓN BI: Trae todo lo necesario para la vista de Reportes
    async fetchReportesBI() {
      this.loading = true
      this.error = null
      try {
        // Ejecutamos las peticiones en paralelo para mayor velocidad
        const [resFinanciero, resRotacion, resVencimientos] = await Promise.all([
          api.get('reportes/financiero/'),
          api.get('reportes/rotacion/'),
          api.get('alertas/vencimientos/')
        ])
        
        this.reporteFinanciero = resFinanciero.data
        this.reporteRotacion = resRotacion.data.results || resRotacion.data
        this.alertasVencimientos = resVencimientos.data.results || resVencimientos.data
      } catch (err) {
        this.error = 'Error al cargar los reportes analíticos'
        console.error(err)
      } finally {
        this.loading = false
      }
    },

    async fetchDolar() {
      try {
        const response = await api.get('bi/dolar/')
        this.dolar = response.data
      } catch (err) {
        console.error('Error al cargar cotización del dólar:', err)
      }
    },

    async fetchEvolucionBI() {
      try {
        const response = await api.get('bi/evolucion/')
        this.evolucionBI = response.data
      } catch (err) {
        console.error('Error al cargar evolución BI:', err)
      }
    },

    async exportarExcel() {
      try {
        const response = await api.get('carga-masiva/exportar-inventario/', {
          responseType: 'blob' // Fundamental para recibir archivos binarios
        })
        
        // Crear un enlace temporal para forzar la descarga
        const url = window.URL.createObjectURL(new Blob([response.data]))
        const a = document.createElement('a')
        a.href = url
        a.download = 'inventario_clinica_maro.xlsx'
        document.body.appendChild(a)
        a.click()
        a.remove()
        window.URL.revokeObjectURL(url)
      } catch (err) {
        console.error('Error al exportar inventario:', err)
        throw new Error('Error al generar el archivo Excel de inventario.')
      }
    },
    
    // ACCIÓN: Importar Inventario desde Excel
    async importarExcel(file) {
      this.loading = true
      try {
        const formData = new FormData()
        formData.append('file', file)
        
        const response = await api.post('carga-masiva/importar-excel/', formData, {
          headers: {
            'Content-Type': 'multipart/form-data'
          }
        })
        
        // Recargar datos tras una importación exitosa
        await this.fetchProductos()
        await this.fetchResumenAlertas()
        
        return response.data
      } catch (err) {
        const msg = err.response?.data?.error || 'Error al importar el archivo Excel.'
        console.error('Error en importarExcel:', msg)
        throw new Error(msg)
      } finally {
        this.loading = false
      }
    },

    // ACCIÓN: Consumir Kit mediante algoritmo FEFO
    async consumirKit(idKit, motivo = null) {
      try {
        const payload = motivo ? { motivo_perdida: motivo } : {}
        const response = await api.post(`kits/${idKit}/consumir/`, payload)
        await this.fetchMovimientos()
        await this.fetchProductos()
        await this.fetchResumenAlertas()
        return response.data
      } catch (err) {
        const msg = this.extraerMensajeError(err, 'Error al consumir el kit.')
        throw new Error(msg)
      }
    }
  }
})
