/** Formatea un monto en soles con separador de miles por espacio: "S/ 230 000". */
export function formatSoles(value: number): string {
  return `S/ ${value.toLocaleString('en-US', { maximumFractionDigits: 2 }).replace(/,/g, ' ')}`
}

/** Rango de soles: "S/ 230 000 – 290 000". */
export function formatSolesRange(min: number, max: number): string {
  return `S/ ${Math.round(min).toLocaleString('en-US').replace(/,/g, ' ')} – ${Math.round(max)
    .toLocaleString('en-US')
    .replace(/,/g, ' ')}`
}

/** Milisegundos -> texto legible ("1.8 s" o "320 ms"). */
export function formatMs(ms: number): string {
  if (ms >= 1000) return `${(ms / 1000).toFixed(1)} s`
  return `${Math.round(ms)} ms`
}

export function formatUsd(value: number): string {
  return `US$ ${value.toFixed(4)}`
}

export function formatPct(value: number): string {
  // Acepta tanto 0-1 como 0-100.
  const pct = value <= 1 ? value * 100 : value
  return `${Math.round(pct)}%`
}
