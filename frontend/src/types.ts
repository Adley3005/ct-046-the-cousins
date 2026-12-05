// Tipos derivados de schemas/trace-event.schema.json y del contrato de backend
// (ver README raíz del proyecto / CLAUDE.md / PLAN.md).

export type Agent =
  | 'orquestador'
  | 'normativo'
  | 'suelos'
  | 'presupuesto'
  | 'verificador'
  | 'scraper'
  | 'kb'

export type Model = 'haiku' | 'sonnet' | 'opus'

export type Kind =
  | 'pregunta'
  | 'plan'
  | 'herramienta'
  | 'evidencia'
  | 'razonamiento'
  | 'alerta'
  | 'conflicto'
  | 'veredicto'

export type Status = 'pendiente' | 'corriendo' | 'ok' | 'advertencia' | 'critico' | 'error'

export interface Evidence {
  source: string
  locator: string
  url?: string
  quote?: string
  retrieved_at?: string
}

export interface TraceMetrics {
  latency_ms?: number
  tokens_in?: number
  tokens_out?: number
  cost_usd?: number
}

/** Un evento = un nodo del árbol. parent_id = arista (null = raíz). */
export interface TraceEvent {
  id: string
  parent_id: string | null
  agent: Agent
  model?: Model
  kind: Kind
  title: string
  detail?: string
  status: Status
  confidence?: number
  evidence?: Evidence[]
  human_decision_needed?: boolean
  metrics?: TraceMetrics
  ts: string
}

// ---------------------------------------------------------------------------
// Apartado 1 — formulario guiado
// ---------------------------------------------------------------------------

export interface ConsultaInput {
  distrito: string
  lat?: number
  lon?: number
  areaM2: number
  pisos: number
  sistema: string
  presupuestoSoles: number
}

// ---------------------------------------------------------------------------
// Apartado 2 — Observatorio (contrato de backend, en construcción por otros agentes)
// ---------------------------------------------------------------------------

export interface NewsItem {
  id: string
  title: string
  summary: string
  url: string
  source: string
  published_at: string
  retrieved_at: string
  tags: string[]
}

export interface NewsResponse {
  items: NewsItem[]
  updated_at: string
}

export interface KbSearchResult {
  chunk_id: string
  norma: string
  articulo: string
  titulo: string
  texto: string
  snippet: string
  url: string
  version: string
  retrieved_at: string
}

export interface KbSearchResponse {
  results: KbSearchResult[]
}

export interface MetricsNorma {
  norma: string
  version: string
  n_chunks: number
  url: string
}

export interface MetricsResponse {
  n_normas: number
  n_chunks: number
  ultima_actualizacion: string
  normas: MetricsNorma[]
  n_noticias: number
}
