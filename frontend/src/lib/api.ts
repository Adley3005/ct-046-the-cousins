import type { ConsultaCreadaResponse, ConsultaInput, ConsultaRequestBody, InformeResponse } from '../types'

/** Helper mínimo de fetch JSON, usado por los hooks de datos (Apartado 2). */
export async function fetchJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, { signal })
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} al pedir ${url}`)
  }
  return (await res.json()) as T
}

/** POST JSON genérico (para el contrato en vivo: POST /api/consulta, etc.). */
export async function postJson<T>(url: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  if (!res.ok) {
    let message = `HTTP ${res.status} al pedir ${url}`
    try {
      const data = (await res.json()) as { message?: string; detail?: string }
      message = data.message ?? data.detail ?? message
    } catch {
      // cuerpo no-JSON: se usa el mensaje genérico anterior
    }
    throw new Error(message)
  }
  return (await res.json()) as T
}

/** Convierte el formulario guiado (camelCase, UI) al cuerpo exacto esperado por POST /api/consulta. */
export function toConsultaRequestBody(input: ConsultaInput): ConsultaRequestBody {
  return {
    distrito: input.distrito,
    lat: input.lat ?? null,
    lon: input.lon ?? null,
    area_m2: input.areaM2,
    pisos: input.pisos,
    sistema: input.sistema,
    presupuesto_soles: input.presupuestoSoles ?? null,
  }
}

/** POST /api/consulta — crea la consulta en el backend en vivo y devuelve su id. */
export async function postConsulta(input: ConsultaInput, signal?: AbortSignal): Promise<ConsultaCreadaResponse> {
  return postJson<ConsultaCreadaResponse>('/api/consulta', toConsultaRequestBody(input), signal)
}

/** GET /api/consulta/{id}/informe — informe final (resumen, acciones, verificación, presupuesto, métricas). */
export async function getInforme(id: string, signal?: AbortSignal): Promise<InformeResponse> {
  return fetchJson<InformeResponse>(`/api/consulta/${encodeURIComponent(id)}/informe`, signal)
}

/** Ruta del stream SSE en vivo de una consulta ya creada. */
export function consultaStreamUrl(id: string): string {
  return `/api/consulta/${encodeURIComponent(id)}/stream`
}

/** Enlace "Ver texto en la KB" para una evidencia con chunk_id. Se abre en pestaña nueva. */
export function kbChunkUrl(chunkId: string): string {
  return `/api/kb/chunk/${encodeURIComponent(chunkId)}`
}
