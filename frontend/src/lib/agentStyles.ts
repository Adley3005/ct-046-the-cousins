import type { Agent, Model, Status } from '../types'

/** Color por agente (fondo suave + color de borde/acento), para el lienzo y las leyendas. */
export const AGENT_COLORS: Record<Agent, { bg: string; border: string }> = {
  orquestador: { bg: '#ede9fe', border: '#7c3aed' },
  normativo: { bg: '#dbeafe', border: '#2563eb' },
  suelos: { bg: '#fef3c7', border: '#b45309' },
  presupuesto: { bg: '#dcfce7', border: '#15803d' },
  verificador: { bg: '#fae8ff', border: '#a21caf' },
  scraper: { bg: '#e2e8f0', border: '#475569' },
  kb: { bg: '#e2e8f0', border: '#475569' },
}

export const AGENT_LABELS: Record<Agent, string> = {
  orquestador: 'Orquestador',
  normativo: 'Normativo',
  suelos: 'Suelos',
  presupuesto: 'Presupuesto',
  verificador: 'Verificador',
  scraper: 'Scraper',
  kb: 'Base de conocimiento',
}

export const MODEL_LABELS: Record<Model, string> = {
  rapido: 'IA rápida · gpt-oss-20b',
  medio: 'IA media · gpt-oss-120b',
  fuerte: 'IA fuerte · gpt-oss-120b',
  haiku: 'Haiku',
  sonnet: 'Sonnet',
  opus: 'Opus',
}

/** Color de borde por estado (verde/ámbar/rojo/azul si está corriendo). */
export const STATUS_BORDER: Record<Status, string> = {
  pendiente: '#94a3b8',
  corriendo: '#2563eb',
  ok: '#16a34a',
  advertencia: '#d97706',
  critico: '#dc2626',
  error: '#dc2626',
}

export const STATUS_LABELS: Record<Status, string> = {
  pendiente: 'Pendiente',
  corriendo: 'Analizando…',
  ok: 'Correcto',
  advertencia: 'Advertencia',
  critico: 'Crítico',
  error: 'Error',
}

/** Semáforo final: ok -> verde, advertencia -> ámbar, crítico/error -> rojo. */
export function semaforoColor(status: Status): { color: string; label: string } {
  if (status === 'ok') return { color: '#16a34a', label: 'VERDE' }
  if (status === 'advertencia') return { color: '#d97706', label: 'ÁMBAR' }
  return { color: '#dc2626', label: 'ROJO' }
}
