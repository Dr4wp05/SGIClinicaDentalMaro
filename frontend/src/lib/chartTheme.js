import {
  Chart as ChartJS, Title, Tooltip, Legend, Filler,
  LineElement, BarElement, ArcElement, PointElement,
  CategoryScale, LinearScale,
} from 'chart.js'

ChartJS.register(
  Title, Tooltip, Legend, Filler,
  LineElement, BarElement, ArcElement, PointElement,
  CategoryScale, LinearScale,
)

// Tema global de Chart.js alineado al sistema "glass" de la clínica
const d = ChartJS.defaults
d.font.family = "'Plus Jakarta Sans', 'Inter', system-ui, sans-serif"
d.font.size = 12
d.color = '#64748b'
d.borderColor = 'rgba(148, 163, 184, 0.18)'

// Animación de entrada y de actualización: los datos "crecen" al cargar o recargar
d.animation.duration = 1200
d.animation.easing = 'easeOutQuart'
d.transitions.active.animation.duration = 250

d.plugins.legend.labels.usePointStyle = true
d.plugins.legend.labels.pointStyle = 'circle'
d.plugins.legend.labels.boxWidth = 8
d.plugins.legend.labels.boxHeight = 8
d.plugins.legend.labels.padding = 16
d.plugins.legend.labels.font = { weight: '600', size: 12 }

d.plugins.tooltip.backgroundColor = 'rgba(15, 23, 42, 0.88)'
d.plugins.tooltip.titleColor = '#fff'
d.plugins.tooltip.bodyColor = '#e2e8f0'
d.plugins.tooltip.padding = 12
d.plugins.tooltip.cornerRadius = 12
d.plugins.tooltip.boxPadding = 6
d.plugins.tooltip.usePointStyle = true
d.plugins.tooltip.titleFont = { weight: '700' }

d.elements.line.borderWidth = 2.5
d.elements.point.radius = 0
d.elements.point.hoverRadius = 6
d.elements.point.hoverBorderWidth = 3
d.elements.point.hoverBorderColor = '#fff'
d.elements.bar.borderRadius = 8
d.elements.bar.borderSkipped = false
d.elements.arc.borderWidth = 3
d.elements.arc.borderColor = 'rgba(255, 255, 255, 0.9)'
d.elements.arc.hoverOffset = 10

export const PALETA = ['#0ea5e9', '#10b981', '#f59e0b', '#8b5cf6', '#f43f5e', '#14b8a6', '#f97316', '#6366f1']

/** Relleno degradado vertical para áreas de gráficos de línea. */
export const degradado = (hex, alpha = 0.32) => (ctx) => {
  const { chart } = ctx
  const area = chart.chartArea
  if (!area) return `${hex}22`
  const g = chart.ctx.createLinearGradient(0, area.top, 0, area.bottom)
  g.addColorStop(0, hexA(hex, alpha))
  g.addColorStop(1, hexA(hex, 0))
  return g
}

const hexA = (hex, a) => {
  const n = parseInt(hex.slice(1), 16)
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`
}

export const formatoCLP = (v) => `$${Number(v || 0).toLocaleString('es-CL')}`

export default ChartJS
