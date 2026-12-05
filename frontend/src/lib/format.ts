/**
 * Formateos numéricos. Todos aceptan null/undefined/NaN y devuelven SIN_DATO en vez de lanzar:
 * la API devuelve null en los promedios cuando aún no hay consultas (GET /api/metrics con n = 0).
 */
export const SIN_DATO = '—'

type Num = number | null | undefined

function esNumero(value: Num): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

/** Formatea un monto en soles con separador de miles por espacio: "S/ 230 000". */
export function formatSoles(value: Num): string {
  if (!esNumero(value)) return SIN_DATO
  return `S/ ${value.toLocaleString('en-US', { maximumFractionDigits: 2 }).replace(/,/g, ' ')}`
}

/** Rango de soles: "S/ 230 000 – 290 000". */
export function formatSolesRange(min: Num, max: Num): string {
  if (!esNumero(min) || !esNumero(max)) return SIN_DATO
  return `S/ ${Math.round(min).toLocaleString('en-US').replace(/,/g, ' ')} – ${Math.round(max)
    .toLocaleString('en-US')
    .replace(/,/g, ' ')}`
}

/** Milisegundos -> texto legible ("1.8 s" o "320 ms"). */
export function formatMs(ms: Num): string {
  if (!esNumero(ms)) return SIN_DATO
  if (ms >= 1000) return `${(ms / 1000).toFixed(1)} s`
  return `${Math.round(ms)} ms`
}

export function formatUsd(value: Num): string {
  if (!esNumero(value)) return SIN_DATO
  return `US$ ${value.toFixed(4)}`
}

export function formatPct(value: Num): string {
  if (!esNumero(value)) return SIN_DATO
  // Acepta tanto 0-1 como 0-100.
  const pct = value <= 1 ? value * 100 : value
  return `${Math.round(pct)}%`
}
