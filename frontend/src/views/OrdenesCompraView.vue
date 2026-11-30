<template>
  <div>
    <!-- VISTA NORMAL DE LA APLICACIÓN (Se oculta al imprimir) -->
    <div class="p-5 md:p-7 space-y-5 w-full max-w-[1500px] mx-auto print:hidden">
      <!-- Header -->
      <header class="flex flex-col md:flex-row md:items-end justify-between gap-4 pt-1">
        <div>
          <h1 class="page-title">Órdenes de Compra</h1>
          <p class="page-subtitle">Gestión de abastecimiento y pedidos a proveedores</p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <button v-if="puedeGestionar" @click="generarSugerencias" :disabled="generando" class="btn-secondary">
            <Sparkles class="w-4 h-4 text-sky-600" :class="generando ? 'animate-spin' : ''" />
            {{ generando ? 'Analizando stock…' : 'Sugerencia automática' }}
          </button>
          <button v-if="puedeGestionar" @click="abrirNuevaOrden()" class="btn-primary">
            <Plus class="w-4 h-4" />
            Nueva orden manual
          </button>
        </div>
      </header>

      <!-- Resumen por estado (también funciona como filtro) -->
      <section class="grid grid-cols-2 lg:grid-cols-5 gap-3 stagger">
        <button
          v-for="e in resumenEstados"
          :key="e.valor"
          type="button"
          @click="filtroEstado = e.valor"
          class="card card-lift p-4 text-left cursor-pointer"
          :class="filtroEstado === e.valor ? '!ring-2 !ring-sky-400/70' : ''"
        >
          <div class="flex items-center justify-between">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{{ e.etiqueta }}</span>
            <span class="w-2 h-2 rounded-full" :class="e.punto"></span>
          </div>
          <p class="mt-2 text-2xl font-bold text-slate-900 tabular-nums">{{ e.total }}</p>
        </button>
      </section>

      <!-- Tabla de Órdenes -->
      <div class="card overflow-hidden">
        <div v-if="store.loading && !store.ordenesCompra.length" class="p-5 space-y-2">
          <div v-for="n in 5" :key="n" class="skeleton h-12"></div>
        </div>
        <div v-else class="overflow-x-auto">
          <table class="w-full text-left text-sm text-slate-600">
            <thead class="bg-white/45 border-b border-white/80 text-slate-500 font-semibold uppercase text-[11px] tracking-wider">
              <tr>
                <th class="px-5 py-3.5">N° Orden</th>
                <th class="px-5 py-3.5">Proveedor</th>
                <th class="px-5 py-3.5">Estado</th>
                <th class="px-5 py-3.5 text-center">Ítems</th>
                <th class="px-5 py-3.5 text-right">Total estimado</th>
                <th class="px-5 py-3.5">Creación</th>
                <th class="px-5 py-3.5">Recepción</th>
                <th class="px-5 py-3.5 text-right">Acciones</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-200/50">
              <tr
                v-for="o in ordenesFiltradas"
                :key="o.id"
                :id="`oc-${o.id}`"
                class="hover:bg-white/55 transition-colors"
                :class="o.id === recienCreada ? 'row-flash' : ''"
              >
                <td class="px-5 py-3.5 font-bold text-slate-900 tabular-nums">#OC-{{ o.id }}</td>
                <td class="px-5 py-3.5">
                  <p class="font-semibold text-slate-800">{{ o.proveedor_nombre || 'Proveedor General' }}</p>
                  <p class="text-[11px] text-slate-500">por {{ o.creado_por_nombre || 'sistema' }}</p>
                </td>
                <td class="px-5 py-3.5">
                  <span class="badge capitalize" :class="estadoInfo(o.estado).badge">
                    <span class="w-1.5 h-1.5 rounded-full" :class="estadoInfo(o.estado).punto"></span>
                    {{ estadoInfo(o.estado).etiqueta }}
                  </span>
                  <span v-if="o.requiere_completar" class="badge-warning ml-1" title="Borrador sin líneas válidas">Sin líneas</span>
                  <span v-if="o.requiere_revision" class="badge-danger ml-1" title="Orden histórica sin detalle registrado: revisar manualmente">
                    <AlertTriangle class="w-3 h-3" /> Revisar
                  </span>
                  <p v-if="o.estado === 'parcial'" class="mt-1 text-[11px] font-semibold text-amber-700">{{ o.unidades_pendientes }} u. por recibir</p>
                </td>
                <td class="px-5 py-3.5 text-center font-semibold text-slate-700 tabular-nums">{{ o.lineas_validas }}</td>
                <td class="px-5 py-3.5 text-right font-semibold text-slate-800 tabular-nums">{{ clp(o.total_estimado) }}</td>
                <td class="px-5 py-3.5 text-xs text-slate-500 tabular-nums">{{ formatearFecha(o.fecha_creacion) }}</td>
                <td class="px-5 py-3.5 text-xs text-slate-500 tabular-nums">{{ formatearFecha(o.fecha_recepcion) }}</td>
                <td class="px-5 py-3.5">
                  <div class="flex items-center justify-end gap-1.5">
                    <button @click="imprimirOrden(o)" class="btn-secondary btn-sm" title="Exportar documento PDF">
                      <Printer class="w-3.5 h-3.5" /> PDF
                    </button>
                    <template v-if="puedeGestionar">
                      <button
                        v-if="o.requiere_completar"
                        @click="abrirEdicion(o)"
                        class="btn-sm btn !bg-amber-500/15 !text-amber-800 ring-1 ring-amber-500/40 hover:!bg-amber-500/25"
                      >
                        <ListPlus class="w-3.5 h-3.5" /> Completar orden
                      </button>
                      <template v-else-if="o.estado === 'borrador'">
                        <button @click="abrirEdicion(o)" class="btn-ghost btn-sm !px-2" title="Editar líneas">
                          <Pencil class="w-3.5 h-3.5" />
                        </button>
                        <button
                          @click="cambiarEstado(o, 'enviada')"
                          class="btn-sm btn !bg-sky-500/10 !text-sky-700 ring-1 ring-sky-500/30 hover:!bg-sky-500/20"
                        >
                          <Send class="w-3.5 h-3.5" /> Enviar
                        </button>
                      </template>
                      <button
                        v-if="o.estado === 'enviada' || o.estado === 'parcial'"
                        @click="abrirRecepcion(o)"
                        class="btn-sm btn !bg-emerald-500/10 !text-emerald-700 ring-1 ring-emerald-500/30 hover:!bg-emerald-500/20"
                      >
                        <PackageCheck class="w-3.5 h-3.5" /> {{ o.estado === 'parcial' ? 'Recibir saldo' : 'Recibir' }}
                      </button>
                    </template>
                    <button
                      v-if="puedeGestionar && o.estado !== 'recibida' && o.estado !== 'cancelada'"
                      @click="cambiarEstado(o, 'cancelada')"
                      class="btn-sm btn !px-2 !text-rose-600 hover:!bg-rose-500/10"
                      title="Cancelar orden"
                    >
                      <XCircle class="w-4 h-4" />
                    </button>
                  </div>
                </td>
              </tr>
              <tr v-if="ordenesFiltradas.length === 0">
                <td colspan="8">
                  <EmptyState
                    titulo="Sin órdenes"
                    :descripcion="filtroEstado ? 'No hay órdenes en este estado.' : 'Crea una orden manual o genera una sugerencia automática.'"
                    :icono="ShoppingCart"
                  />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- PANEL FLOTANTE: NUEVA ORDEN MANUAL -->
    <BaseModal
      :visible="modalAbierto"
      :titulo="ordenEditando ? `Completar orden #OC-${ordenEditando.id}` : 'Nueva orden de compra'"
      :subtitulo="ordenEditando ? 'Define las líneas del borrador; luego podrás enviarla.' : 'Se crea en estado borrador; podrás enviarla al proveedor cuando esté lista.'"
      tamano="xl"
      @cerrar="cerrarModal"
    >
      <form id="form-oc" class="space-y-5" @submit.prevent="crearOrden">
        <!-- Proveedor -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
          <div class="md:col-span-2">
            <label class="label">Proveedor *</label>
            <select v-model="form.proveedor" class="input" required :disabled="!!ordenEditando">
              <option :value="null" disabled>Selecciona un proveedor…</option>
              <option v-for="p in store.proveedores" :key="p.id" :value="p.id">{{ p.nombre_fantasia }}</option>
            </select>
          </div>
          <label
            class="flex items-center gap-2.5 h-[42px] px-3 rounded-2xl bg-white/50 border border-white/80 text-xs font-semibold text-slate-600 cursor-pointer select-none"
            :class="!form.proveedor ? 'opacity-50 pointer-events-none' : ''"
          >
            <input v-model="soloDelProveedor" type="checkbox" class="accent-sky-600 w-4 h-4" />
            Solo insumos de este proveedor
          </label>
        </div>

        <!-- Atajo: críticos -->
        <Transition name="fade">
          <div
            v-if="form.proveedor && criticosProveedor.length"
            class="flex flex-wrap items-center justify-between gap-3 rounded-2xl px-4 py-3 bg-amber-50/70 border border-amber-200/70"
          >
            <p class="text-xs text-amber-800">
              <AlertTriangle class="inline w-3.5 h-3.5 -mt-0.5 mr-1" />
              Este proveedor abastece <strong>{{ criticosProveedor.length }}</strong> insumo(s) bajo el stock mínimo.
            </p>
            <button type="button" class="btn-secondary btn-sm" @click="agregarCriticos">
              <Zap class="w-3.5 h-3.5 text-amber-500" /> Agregar críticos
            </button>
          </div>
        </Transition>

        <!-- Ítems -->
        <div class="rounded-2xl border border-white/80 bg-white/40 overflow-hidden">
          <div class="hidden md:grid grid-cols-[1fr_110px_140px_130px_40px] gap-3 px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 border-b border-white/80">
            <span>Insumo</span><span>Cantidad</span><span>Costo unitario</span><span class="text-right">Subtotal</span><span></span>
          </div>

          <TransitionGroup name="list" tag="div" class="divide-y divide-slate-200/50">
            <div
              v-for="(item, i) in form.items"
              :key="item.uid"
              class="grid grid-cols-1 md:grid-cols-[1fr_110px_140px_130px_40px] gap-3 px-4 py-3 items-start"
            >
              <div class="min-w-0">
                <select v-model="item.producto" class="input" required @change="alElegirProducto(item)">
                  <option :value="null" disabled>Selecciona un insumo…</option>
                  <option
                    v-for="p in productosDisponibles(item)"
                    :key="p.id"
                    :value="p.id"
                  >
                    {{ p.nombre }}{{ p.marca ? ` · ${p.marca}` : '' }}
                  </option>
                </select>
                <p v-if="infoProducto(item.producto)" class="mt-1 text-[11px] text-slate-500">
                  Stock actual
                  <span class="font-semibold" :class="infoProducto(item.producto).critico ? 'text-rose-600' : 'text-slate-700'">
                    {{ infoProducto(item.producto).stock }}
                  </span>
                  / mínimo {{ infoProducto(item.producto).minimo }} · {{ infoProducto(item.producto).unidad }}
                </p>
              </div>
              <input v-model.number="item.cantidad" type="number" min="1" step="1" class="input" placeholder="0" required />
              <div class="relative">
                <span class="absolute left-3 top-1/2 -translate-y-1/2 text-sm text-slate-400">$</span>
                <input v-model.number="item.costo_unitario" type="number" min="0" step="1" class="input pl-7" placeholder="0" />
              </div>
              <p class="md:text-right text-sm font-bold text-slate-800 tabular-nums md:pt-2.5">
                {{ clp((Number(item.cantidad) || 0) * (Number(item.costo_unitario) || 0)) }}
              </p>
              <button
                type="button"
                class="btn-ghost btn-sm !px-2 !text-slate-400 hover:!text-rose-600 md:mt-1"
                :disabled="form.items.length === 1"
                title="Quitar ítem"
                @click="quitarItem(i)"
              >
                <Trash2 class="w-4 h-4" />
              </button>
            </div>
          </TransitionGroup>

          <div class="flex items-center justify-between gap-3 px-4 py-3 border-t border-white/80 bg-white/30">
            <button type="button" class="btn-ghost btn-sm !text-sky-700" @click="agregarItem()">
              <Plus class="w-3.5 h-3.5" /> Agregar insumo
            </button>
            <p class="text-sm text-slate-500">
              {{ form.items.length }} ítem(s) · Total estimado
              <span class="ml-1 text-lg font-bold text-slate-900 tabular-nums">{{ clp(totalFormulario) }}</span>
            </p>
          </div>
        </div>

        <Transition name="fade">
          <p v-if="errorForm" class="flex items-start gap-2 text-sm text-rose-700 bg-rose-50/80 border border-rose-200/80 p-3 rounded-2xl">
            <AlertCircle class="w-4 h-4 mt-0.5 shrink-0" /> {{ errorForm }}
          </p>
        </Transition>
      </form>

      <template #footer>
        <div class="flex justify-end gap-2">
          <button type="button" class="btn-secondary" @click="cerrarModal">Cancelar</button>
          <button type="submit" form="form-oc" class="btn-primary" :disabled="guardando">
            <Loader2 v-if="guardando" class="w-4 h-4 animate-spin" />
            <Check v-else class="w-4 h-4" />
            {{ guardando ? 'Guardando…' : ordenEditando ? 'Guardar líneas' : 'Crear orden' }}
          </button>
        </div>
      </template>
    </BaseModal>

    <!-- PANEL FLOTANTE: RECEPCIÓN POR LÍNEA -->
    <BaseModal
      :visible="!!recepcion"
      :titulo="`Recibir orden #OC-${recepcion?.orden.id || ''}`"
      subtitulo="Registra lo que llegó. Lo no recibido queda pendiente para una próxima recepción."
      tamano="xl"
      @cerrar="cerrarRecepcion"
    >
      <form v-if="recepcion" id="form-recepcion" class="space-y-4" @submit.prevent="confirmarRecepcion">
        <div class="rounded-2xl border border-white/80 bg-white/40 overflow-hidden">
          <div class="hidden lg:grid grid-cols-[1.4fr_90px_110px_1fr_150px_120px] gap-3 px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 border-b border-white/80">
            <span>Insumo</span><span class="text-right">Pendiente</span><span>Llegan</span><span>N° lote</span><span>Vencimiento</span><span>Costo unit.</span>
          </div>
          <div class="divide-y divide-slate-200/50">
            <div
              v-for="l in recepcion.lineas"
              :key="l.detalle"
              class="grid grid-cols-1 lg:grid-cols-[1.4fr_90px_110px_1fr_150px_120px] gap-3 px-4 py-3 items-center"
              :class="!l.cantidad ? 'opacity-60' : ''"
            >
              <div class="min-w-0">
                <p class="text-sm font-semibold text-slate-900 truncate">{{ l.producto_nombre }}</p>
                <p class="text-[11px] text-slate-500">Pedido {{ l.cantidad_pedida }} · recibido {{ l.recibido }}</p>
              </div>
              <p class="lg:text-right text-sm font-bold tabular-nums" :class="l.pendiente ? 'text-amber-700' : 'text-emerald-700'">{{ l.pendiente }}</p>
              <input v-model.number="l.cantidad" type="number" min="0" :max="l.pendiente" step="1" class="input" :aria-label="`Cantidad recibida de ${l.producto_nombre}`" />
              <input v-model="l.numero_lote" type="text" class="input" placeholder="Lote del proveedor" :required="l.cantidad > 0" :aria-label="`Número de lote de ${l.producto_nombre}`" />
              <input v-model="l.fecha_vencimiento" type="date" class="input" :min="manana" :required="l.cantidad > 0" :aria-label="`Vencimiento de ${l.producto_nombre}`" />
              <div class="relative">
                <span class="absolute left-3 top-1/2 -translate-y-1/2 text-sm text-slate-400">$</span>
                <input v-model.number="l.costo_unitario" type="number" min="0" step="1" class="input pl-7" :aria-label="`Costo unitario de ${l.producto_nombre}`" />
              </div>
            </div>
          </div>
        </div>
        <div class="flex flex-wrap items-center justify-between gap-3 text-sm">
          <p class="text-slate-600">
            Entran <strong class="text-slate-900 tabular-nums">{{ resumenRecepcion.entran }}</strong> u. ·
            quedarán <strong class="tabular-nums" :class="resumenRecepcion.quedan ? 'text-amber-700' : 'text-emerald-700'">{{ resumenRecepcion.quedan }}</strong> u. pendientes
          </p>
          <input v-model="recepcion.observacion" type="text" class="input md:max-w-sm" placeholder="Observación (opcional, ej. guía de despacho)" />
        </div>
        <Transition name="fade">
          <p v-if="errorRecepcion" class="flex items-start gap-2 text-sm text-rose-700 bg-rose-50/80 border border-rose-200/80 p-3 rounded-2xl">
            <AlertCircle class="w-4 h-4 mt-0.5 shrink-0" /> {{ errorRecepcion }}
          </p>
        </Transition>
      </form>
      <template #footer>
        <div class="flex justify-end gap-2">
          <button type="button" class="btn-secondary" @click="cerrarRecepcion">Cancelar</button>
          <button type="submit" form="form-recepcion" class="btn-success" :disabled="recibiendo || !resumenRecepcion.entran">
            <Loader2 v-if="recibiendo" class="w-4 h-4 animate-spin" />
            <PackageCheck v-else class="w-4 h-4" />
            {{ recibiendo ? 'Registrando…' : 'Registrar recepción' }}
          </button>
        </div>
      </template>
    </BaseModal>

    <!-- PLANTILLA DE IMPRESIÓN / PDF (Oculta en pantalla, visible al imprimir) -->
    <div v-if="ordenParaImprimir" class="hidden print:block bg-white p-8 font-sans text-slate-800 max-w-[210mm] mx-auto absolute top-0 left-0 w-full min-h-screen">
      <!-- Membrete -->
      <div class="flex justify-between items-start border-b-2 border-slate-800 pb-6 mb-8">
        <div>
          <h1 class="text-3xl font-extrabold tracking-tight text-slate-900 uppercase">Clínica Dental Maró</h1>
          <p class="text-sm text-slate-600 mt-1">Avenida Pablo Neruda 1790, Temuco, Chile</p>
          <p class="text-sm text-slate-600">contacto@maroclinica.cl | Administración de Abastecimiento</p>
        </div>
        <div class="text-right">
          <h2 class="text-2xl font-bold text-sky-700 uppercase">Orden de Compra</h2>
          <p class="text-lg font-bold mt-1 text-slate-700 tabular-nums">N° OC-{{ ordenParaImprimir.id }}</p>
          <p class="text-sm mt-2"><span class="font-semibold">Fecha de Emisión:</span> {{ formatearFecha(ordenParaImprimir.fecha_creacion) }}</p>
          <p class="text-sm"><span class="font-semibold">Estado de la Orden:</span> <span class="capitalize">{{ ordenParaImprimir.estado }}</span></p>
        </div>
      </div>

      <!-- Datos del Proveedor -->
      <div class="mb-8">
        <h3 class="text-base font-bold border-b border-slate-300 mb-3 pb-1 text-slate-700">Destinatario / Proveedor</h3>
        <p class="text-sm"><span class="font-semibold">Razón Social / Fantasía:</span> {{ ordenParaImprimir.proveedor_nombre || 'Proveedor General' }}</p>
        <p class="text-sm"><span class="font-semibold">Emitido por:</span> {{ ordenParaImprimir.creado_por_nombre || 'Sistema de Inventario' }}</p>
      </div>

      <!-- Tabla de Insumos Requeridos -->
      <div class="mb-12">
        <h3 class="text-base font-bold border-b border-slate-300 mb-3 pb-1 text-slate-700">Detalle de Insumos Solicitados</h3>
        <table class="w-full text-left text-sm border-collapse border border-slate-300">
          <thead>
            <tr class="bg-slate-100">
              <th class="py-2 px-3 border border-slate-300 font-bold w-12 text-center">Nº</th>
              <th class="py-2 px-3 border border-slate-300 font-bold">Descripción del Producto</th>
              <th class="py-2 px-3 border border-slate-300 font-bold text-center w-24">Cantidad</th>
              <th class="py-2 px-3 border border-slate-300 font-bold text-right w-32">Costo Unit.</th>
              <th class="py-2 px-3 border border-slate-300 font-bold text-right w-32">Subtotal</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(d, index) in ordenParaImprimir.detalles" :key="d.id">
              <td class="py-2 px-3 border border-slate-300 text-center text-slate-500 tabular-nums">{{ index + 1 }}</td>
              <td class="py-2 px-3 border border-slate-300 font-medium">{{ d.producto_nombre }}<span v-if="d.cantidad_recibida" class="text-xs text-slate-500"> (recibido {{ d.cantidad_recibida }})</span></td>
              <td class="py-2 px-3 border border-slate-300 text-center font-bold tabular-nums">{{ d.cantidad }}</td>
              <td class="py-2 px-3 border border-slate-300 text-right tabular-nums">{{ clp(d.costo_unitario) }}</td>
              <td class="py-2 px-3 border border-slate-300 text-right font-semibold tabular-nums">{{ clp(d.cantidad * Number(d.costo_unitario || 0)) }}</td>
            </tr>
            <tr v-if="!ordenParaImprimir.detalles || ordenParaImprimir.detalles.length === 0">
              <td colspan="5" class="py-4 text-center text-slate-500 border border-slate-300">
                No hay desglose de insumos en esta orden.
              </td>
            </tr>
          </tbody>
          <tfoot v-if="ordenParaImprimir.detalles?.length">
            <tr class="bg-slate-100">
              <td colspan="4" class="py-2 px-3 border border-slate-300 text-right font-bold">TOTAL ESTIMADO</td>
              <td class="py-2 px-3 border border-slate-300 text-right font-extrabold tabular-nums">{{ clp(ordenParaImprimir.total_estimado) }}</td>
            </tr>
          </tfoot>
        </table>
      </div>

      <!-- Firmas -->
      <div class="mt-24 flex justify-between px-16">
        <div class="text-center border-t border-slate-400 w-56 pt-2">
          <p class="text-xs font-bold text-slate-800">Firma Autorizada</p>
          <p class="text-xs text-slate-500">Clínica Dental Maró</p>
        </div>
        <div class="text-center border-t border-slate-400 w-56 pt-2">
          <p class="text-xs font-bold text-slate-800">Recepción Conforme</p>
          <p class="text-xs text-slate-500">Firma y Timbre Proveedor</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Sparkles, Printer, Plus, Send, PackageCheck, XCircle, ShoppingCart, Trash2,
  AlertTriangle, AlertCircle, Zap, Check, Loader2, ListPlus, Pencil,
} from 'lucide-vue-next'
import api from '@/api/axios'
import { useAuthStore } from '@/stores/authStore'
import { useInventoryStore } from '@/stores/inventoryStore'
import { useToast } from '@/composables/useToast'
import { useConfirm } from '@/composables/useConfirm'
import BaseModal from '@/components/ui/BaseModal.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

const store = useInventoryStore()
const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const puedeGestionar = computed(() => ['ADMINISTRADOR', 'BODEGA'].includes(authStore.userRole))
const { confirmar } = useConfirm()

const generando = ref(false)
const ordenParaImprimir = ref(null)
const filtroEstado = ref('')
const recienCreada = ref(null)

// ---- Estados ----
const ESTADOS = {
  borrador:  { etiqueta: 'Borrador',  badge: 'badge-neutral', punto: 'bg-slate-400' },
  enviada:   { etiqueta: 'Enviada',   badge: 'badge-info',    punto: 'bg-sky-500' },
  parcial:   { etiqueta: 'Parcial',   badge: 'badge-warning', punto: 'bg-amber-500' },
  recibida:  { etiqueta: 'Recibida',  badge: 'badge-success', punto: 'bg-emerald-500' },
  cancelada: { etiqueta: 'Cancelada', badge: 'badge-danger',  punto: 'bg-rose-500' },
}
const estadoInfo = (e) => ESTADOS[e] || ESTADOS.borrador

const resumenEstados = computed(() => {
  const cuenta = (e) => store.ordenesCompra.filter(o => o.estado === e).length
  return [
    { valor: '', etiqueta: 'Todas', total: store.ordenesCompra.length, punto: 'bg-sky-400' },
    ...Object.entries(ESTADOS).map(([valor, info]) => ({ valor, etiqueta: info.etiqueta, total: cuenta(valor), punto: info.punto })),
  ]
})

const ordenesFiltradas = computed(() =>
  filtroEstado.value ? store.ordenesCompra.filter(o => o.estado === filtroEstado.value) : store.ordenesCompra,
)

const clp = (v) => `$${Math.round(Number(v) || 0).toLocaleString('es-CL')}`

// ---- Acciones de órdenes ----
const generarSugerencias = async () => {
  generando.value = true
  try {
    const nuevas = await store.generarSugerenciasCompra()
    toast.success(`Se generaron ${nuevas?.length || 0} orden(es) sugerida(s) por stock crítico.`)
  } catch (err) {
    toast.error(err.message)
  } finally {
    generando.value = false
  }
}

const TEXTOS_ESTADO = {
  enviada:   { titulo: '¿Marcar la orden como enviada?', mensaje: 'Se notificará al proveedor por correo.', variante: 'primary', ok: 'Orden marcada como enviada.' },
  cancelada: { titulo: '¿Cancelar esta orden?', mensaje: 'Esta acción no se puede deshacer.', variante: 'danger', ok: 'Orden cancelada.' },
}

const cambiarEstado = async (orden, estado) => {
  const t = TEXTOS_ESTADO[estado]
  const ok = await confirmar({ titulo: `${t.titulo} (#OC-${orden.id})`, mensaje: t.mensaje, variante: t.variante, textoConfirmar: 'Confirmar' })
  if (!ok) return
  try {
    await store.cambiarEstadoOrden(orden.id, estado)
    toast.success(t.ok)
    destacar(orden.id)
  } catch (err) {
    toast.error(err.message)
  }
}

// Imprime siempre en tema claro, aunque la app esté en modo oscuro
const imprimirOrden = async (orden) => {
  ordenParaImprimir.value = orden
  await nextTick()
  const html = document.documentElement
  const estabaOscuro = html.classList.contains('dark')
  if (estabaOscuro) html.classList.remove('dark')
  window.print()
  if (estabaOscuro) html.classList.add('dark')
}

const formatearFecha = (strFecha) => {
  if (!strFecha) return '—'
  return new Date(strFecha).toLocaleString('es-CL', { day: '2-digit', month: '2-digit', year: 'numeric' })
}

// ---- Orden manual ----
const modalAbierto = ref(false)
const guardando = ref(false)
const errorForm = ref('')
const soloDelProveedor = ref(true)
let uid = 0
const nuevoItem = (extra = {}) => ({ uid: ++uid, producto: null, cantidad: 1, costo_unitario: 0, ...extra })
const form = ref({ proveedor: null, items: [nuevoItem()] })

const productosActivos = computed(() => store.productos.filter(p => p.activo !== false))

const infoProducto = (id) => {
  const p = productosActivos.value.find(x => x.id === id)
  if (!p) return null
  return {
    stock: p.stock_total ?? 0,
    minimo: p.stock_minimo,
    unidad: p.unidad_medida,
    critico: (p.stock_total ?? 0) <= p.stock_minimo,
  }
}

// Opciones del selector: filtra por proveedor (si se pide) y evita repetir insumos ya elegidos
const productosDisponibles = (item) => {
  const usados = new Set(form.value.items.filter(i => i !== item).map(i => i.producto))
  return productosActivos.value.filter(p => {
    if (usados.has(p.id)) return false
    if (soloDelProveedor.value && form.value.proveedor && hayProductosDelProveedor.value) {
      return p.proveedor_habitual === form.value.proveedor
    }
    return true
  })
}
const hayProductosDelProveedor = computed(() =>
  productosActivos.value.some(p => p.proveedor_habitual === form.value.proveedor),
)

// Último costo conocido del insumo (lote más reciente con costo)
const ultimoCosto = (p) => {
  const lotes = [...(p.lotes || [])].filter(l => Number(l.costo_unitario) > 0)
  lotes.sort((a, b) => (b.fecha_compra || '').localeCompare(a.fecha_compra || '') || b.id - a.id)
  return lotes.length ? Math.round(Number(lotes[0].costo_unitario)) : 0
}
const cantidadSugerida = (p) => Math.max(p.stock_minimo * 2 - (p.stock_total ?? 0), p.stock_minimo, 1)

const alElegirProducto = (item) => {
  const p = productosActivos.value.find(x => x.id === item.producto)
  if (!p) return
  if (!item.costo_unitario) item.costo_unitario = ultimoCosto(p)
  if (!item.cantidad || item.cantidad === 1) item.cantidad = (p.stock_total ?? 0) <= p.stock_minimo ? cantidadSugerida(p) : 1
}

const criticosProveedor = computed(() =>
  productosActivos.value.filter(p =>
    p.proveedor_habitual === form.value.proveedor &&
    (p.stock_total ?? 0) <= p.stock_minimo &&
    !form.value.items.some(i => i.producto === p.id),
  ),
)

const agregarCriticos = () => {
  // Reemplaza filas vacías y agrega los críticos con cantidad y costo sugeridos
  form.value.items = form.value.items.filter(i => i.producto)
  criticosProveedor.value.forEach(p => {
    form.value.items.push(nuevoItem({ producto: p.id, cantidad: cantidadSugerida(p), costo_unitario: ultimoCosto(p) }))
  })
  if (!form.value.items.length) form.value.items.push(nuevoItem())
}

const agregarItem = () => form.value.items.push(nuevoItem())
const quitarItem = (i) => form.value.items.splice(i, 1)

const totalFormulario = computed(() =>
  form.value.items.reduce((a, i) => a + (Number(i.cantidad) || 0) * (Number(i.costo_unitario) || 0), 0),
)

const ordenEditando = ref(null)

const abrirNuevaOrden = async (prefill = null) => {
  ordenEditando.value = null
  form.value = { proveedor: prefill?.proveedor ?? null, items: [nuevoItem(prefill?.item || {})] }
  errorForm.value = ''
  soloDelProveedor.value = !prefill
  modalAbierto.value = true
  // Catálogos necesarios para el formulario
  const pendientes = []
  if (!store.proveedores.length) pendientes.push(store.fetchProveedores())
  if (!store.productos.length) pendientes.push(store.fetchProductos())
  await Promise.all(pendientes)
}

// "Completar orden" / editar líneas de un borrador
const abrirEdicion = async (orden) => {
  await abrirNuevaOrden()
  ordenEditando.value = orden
  soloDelProveedor.value = false
  form.value.proveedor = orden.proveedor
  const lineas = (orden.detalles || []).map(d => nuevoItem({ producto: d.producto, cantidad: d.cantidad, costo_unitario: Math.round(Number(d.costo_unitario) || 0) }))
  form.value.items = lineas.length ? lineas : [nuevoItem()]
}

const cerrarModal = () => {
  if (!guardando.value) modalAbierto.value = false
}

const crearOrden = async () => {
  errorForm.value = ''
  const items = form.value.items.filter(i => i.producto)
  if (!form.value.proveedor) return (errorForm.value = 'Selecciona un proveedor.')
  if (!items.length) return (errorForm.value = 'Agrega al menos un insumo.')
  if (items.some(i => !(Number(i.cantidad) > 0))) return (errorForm.value = 'Todas las cantidades deben ser mayores a 0.')

  guardando.value = true
  try {
    const payload = items.map(i => ({ producto: i.producto, cantidad: Number(i.cantidad), costo_unitario: Number(i.costo_unitario) || 0 }))
    let orden
    if (ordenEditando.value) {
      orden = (await api.post(`ordenes-compra/${ordenEditando.value.id}/lineas/`, { items: payload })).data
      await store.fetchOrdenesCompra()
      toast.success(`Orden #OC-${orden.id} completada: ya puedes enviarla.`)
    } else {
      orden = await store.crearOrdenManual({ proveedor: form.value.proveedor, items: payload })
      toast.success(`Orden #OC-${orden.id} creada en borrador.`)
    }
    modalAbierto.value = false
    filtroEstado.value = ''
    destacar(orden.id)
  } catch (err) {
    errorForm.value = err.response?.data?.error || err.message
  } finally {
    guardando.value = false
  }
}

const destacar = async (id) => {
  recienCreada.value = id
  await nextTick()
  document.getElementById(`oc-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  setTimeout(() => (recienCreada.value = null), 2500)
}

// ---- Recepción parcial por línea ----
const recepcion = ref(null)
const recibiendo = ref(false)
const errorRecepcion = ref('')
const manana = (() => { const d = new Date(); d.setDate(d.getDate() + 1); return d.toISOString().slice(0, 10) })()
const nuevaClave = () => (crypto.randomUUID ? crypto.randomUUID().replace(/-/g, '') : `${Date.now()}${Math.random().toString(16).slice(2)}`)

const abrirRecepcion = (orden) => {
  errorRecepcion.value = ''
  recepcion.value = {
    orden,
    // Una clave por apertura del panel: doble clic o reintento no duplican la recepción
    clave: nuevaClave(),
    observacion: '',
    lineas: (orden.detalles || []).filter(d => d.pendiente > 0).map(d => ({
      detalle: d.id, producto_nombre: d.producto_nombre, cantidad_pedida: d.cantidad, recibido: d.cantidad_recibida,
      pendiente: d.pendiente, cantidad: d.pendiente, numero_lote: '', fecha_vencimiento: '',
      costo_unitario: Math.round(Number(d.costo_unitario) || 0),
    })),
  }
}
const cerrarRecepcion = () => { if (!recibiendo.value) recepcion.value = null }

const resumenRecepcion = computed(() => {
  const ls = recepcion.value?.lineas || []
  const entran = ls.reduce((a, l) => a + (Number(l.cantidad) || 0), 0)
  return { entran, quedan: ls.reduce((a, l) => a + l.pendiente, 0) - entran }
})

const confirmarRecepcion = async () => {
  if (recibiendo.value) return // protege del doble clic en el cliente; el servidor también es idempotente
  errorRecepcion.value = ''
  const lineas = recepcion.value.lineas.filter(l => Number(l.cantidad) > 0)
  const excedida = lineas.find(l => l.cantidad > l.pendiente)
  if (excedida) return (errorRecepcion.value = `${excedida.producto_nombre}: solo quedan ${excedida.pendiente} por recibir.`)
  recibiendo.value = true
  try {
    const { data } = await api.post(`ordenes-compra/${recepcion.value.orden.id}/recibir/`, {
      clave: recepcion.value.clave,
      observacion: recepcion.value.observacion,
      lineas: lineas.map(l => ({ detalle: l.detalle, cantidad: Number(l.cantidad), numero_lote: l.numero_lote, fecha_vencimiento: l.fecha_vencimiento, costo_unitario: l.costo_unitario })),
    })
    recepcion.value = null
    await Promise.all([store.fetchOrdenesCompra(), store.fetchResumenAlertas()])
    if (data.recepcion_duplicada) toast.info('Esta recepción ya estaba registrada; no se duplicó el stock.')
    else toast.success(data.estado === 'recibida'
      ? `OC-${data.id} recibida completa.`
      : `Recepción parcial registrada: quedan ${data.unidades_pendientes} u. por recibir.`)
    destacar(data.id)
  } catch (err) {
    errorRecepcion.value = err.response?.data?.error || 'No se pudo registrar la recepción.'
  } finally {
    recibiendo.value = false
  }
}

// ---- Llegada desde otras pantallas (?orden=ID, ?nueva=1&producto=&cantidad=) ----
const atenderQuery = async () => {
  const q = route.query
  if (q.nueva && puedeGestionar.value) {
    await abrirNuevaOrden({
      proveedor: q.proveedor ? Number(q.proveedor) : null,
      item: { producto: Number(q.producto) || null, cantidad: Number(q.cantidad) || 1 },
    })
    const p = store.productos.find(x => x.id === Number(q.producto))
    if (p && form.value.items[0]) form.value.items[0].costo_unitario = ultimoCosto(p)
    router.replace({ query: {} })
  } else if (q.orden) {
    filtroEstado.value = ''
    destacar(Number(q.orden))
  }
}

onMounted(async () => {
  await store.fetchOrdenesCompra()
  atenderQuery()
})
</script>

<style>
/* Destello suave sobre la fila de la orden recién creada */
.view-shell tbody tr.row-flash {
  animation: row-flash 2.4s var(--ease-out-expo);
}
@keyframes row-flash {
  0%, 30% { background-color: rgba(14, 165, 233, 0.18); }
  100% { background-color: transparent; }
}

/*
  Reglas CSS globales específicas para la impresión.
  Aseguran que los márgenes del navegador se eliminen
  y se use formato A4 estándar.
*/
@media print {
  @page {
    margin: 0;
    size: A4;
  }
  body {
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }
}
</style>
