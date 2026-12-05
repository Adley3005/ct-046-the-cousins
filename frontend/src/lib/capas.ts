/** Capas del mapa (GET /api/capas): imágenes de INGEMMET y puntos de SENCICO, compartidas por los dos mapas. */
import { useEffect, useState } from 'react'
import { fetchJson } from './api'

export type CapaId = 'susceptibilidad' | 'peligros' | 'suelo_medido' | 'periodo'

export interface CapaMeta {
  id: CapaId
  tipo: 'imagen' | 'puntos'
  nombre: string
  descripcion: string
  fuente: string
  url: string
  retrieved_at: string
  imagen?: string
  leyenda: { etiqueta: string; imagen?: string; perfil?: string; rango?: [number, number] }[]
}

export interface CapasResponse {
  /** [oeste, sur, este, norte] en grados: la caja que cubre cada imagen. */
  bbox: [number, number, number, number]
  capas: CapaMeta[]
}

export interface PuntoSencico {
  tipo: string
  lat: number
  lon: number
  vs30_m_s?: number
  perfil?: string
  periodo_s?: number
  distrito: string | null
  fuente: string | null
}

// Del suelo firme (verde) al blando (rojo), en el orden de la Tabla N° 3 de la E.030
export const COLOR_PERFIL: Record<string, string> = { S0: '#166534', S1: '#65a30d', S2: '#ca8a04', S3: '#ea580c', S4: '#b91c1c' }
const PERIODOS: [number, string][] = [[0.2, '#bae6fd'], [0.4, '#38bdf8'], [0.6, '#0369a1'], [Infinity, '#1e1b4b']]
export const colorPeriodo = (t: number) => PERIODOS.find(([max]) => t < max)![1]
export const COLORES_PERIODO = PERIODOS.map(([, c]) => c)

/** Color de un punto según la capa activa; null si el punto no pertenece a esa capa. */
export function colorPunto(p: PuntoSencico, capa: CapaId): string | null {
  if (capa === 'suelo_medido') return p.perfil ? COLOR_PERFIL[p.perfil] : null
  if (capa === 'periodo') return p.periodo_s ? colorPeriodo(p.periodo_s) : null
  return null
}

export function tituloPunto(p: PuntoSencico): string {
  const dato = p.vs30_m_s ? `Vs30 ${p.vs30_m_s} m/s → ${p.perfil}` : `periodo ${p.periodo_s} s`
  return `${p.tipo} · ${dato} · ${p.distrito ?? ''} · ${p.fuente ?? 'SENCICO'}`
}

export const urlImagenCapa = (id: CapaId) => `/api/capas/${id}.png`

let metaCache: Promise<CapasResponse> | null = null
let puntosCache: Promise<PuntoSencico[]> | null = null

/** Metadatos de las capas (una sola petición por sesión). */
export function useCapasMeta(): CapasResponse | null {
  const [data, setData] = useState<CapasResponse | null>(null)
  useEffect(() => {
    metaCache ??= fetchJson<CapasResponse>('/api/capas')
    metaCache.then(setData).catch(() => { metaCache = null })
  }, [])
  return data
}

/** Ensayos de SENCICO en Lima; solo se piden cuando alguna capa de puntos está activa. */
export function usePuntosSencico(activo: boolean): PuntoSencico[] {
  const [puntos, setPuntos] = useState<PuntoSencico[]>([])
  useEffect(() => {
    if (!activo) return
    puntosCache ??= fetchJson<{ ensayos: PuntoSencico[] }>('/api/capas/sencico.json').then((r) => r.ensayos)
    puntosCache.then(setPuntos).catch(() => { puntosCache = null })
  }, [activo])
  return puntos
}
