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

export type Model = 'rapido' | 'medio' | 'fuerte' | 'haiku' | 'sonnet' | 'opus'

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
  /** ID del fragmento de la KB (GET /api/kb/chunk/{chunk_id}); vacío si la evidencia es de un servicio externo. */
  chunk_id?: string
  /** true = la quote aparece literal en el chunk (verificador determinista); null = no evaluado. */
  verified?: boolean | null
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

/** Ensayo geofísico de SENCICO cerca del lote (GET /api/suelos/ensayos). */
export interface EnsayoSuelo {
  id: string
  tipo: 'Microtremor' | 'MASW' | 'MAM' | 'Perforación'
  lat: number
  lon: number
  distancia_m: number
  vs30_m_s: number | null
  periodo_s: number | null
  /** Perfil de la E.030 2026 (Tabla N° 3) según su Vs30; solo MASW/MAM. */
  perfil?: string | null
  distrito: string | null
  fuente: string | null
}

export interface EnsayosCercanosResponse {
  ensayos: EnsayoSuelo[]
  perfil: string | null
  radio_vs_m: number
  radio_periodo_m: number
  fuente: string
  url: string
  retrieved_at: string
}

export interface ConsultaInput {
  distrito: string
  lat?: number
  lon?: number
  areaM2: number
  pisos: number
  sistema: string
  presupuestoSoles: number | null
}

/** Cuerpo exacto esperado por POST /api/consulta (ver CLAUDE.md / contrato del backend). */
export interface ConsultaRequestBody {
  distrito: string
  lat: number | null
  lon: number | null
  area_m2: number
  pisos: number
  sistema: string
  presupuesto_soles: number | null
}

export interface ConsultaCreadaResponse {
  id: string
}

/** Payload del evento SSE `end` del stream /api/consulta/{id}/stream. */
export interface ConsultaEndPayload {
  id?: string
  semaforo?: 'verde' | 'amarillo' | 'rojo'
  ok?: boolean
}

// ---------------------------------------------------------------------------
// Informe final — GET /api/consulta/{id}/informe
// ---------------------------------------------------------------------------

export interface InformeAccion {
  prioridad: number
  accion: string
  por_que: string
}

export interface InformeHallazgo {
  severidad: string
  nodo_id: string
  problema: string
  correccion_sugerida: string
  /** Sobre-afirmación: frase marcada y redacción segura (plantilla fija del backend) */
  frase?: string
  redaccion_segura?: string
}

export interface InformeVerificacion {
  aprobado: boolean
  hallazgos: InformeHallazgo[]
  pct_evidencia_verificada: number
}

export interface InformePresupuestoEscenario {
  nombre: string
  min_soles: number
  max_soles: number
  supuestos: string[]
  comparacion?:
    | { estado: 'dentro' }
    | { estado: 'debajo' | 'encima'; diferencia_soles: number }
}

export interface InformePresupuesto {
  escenarios: InformePresupuestoEscenario[]
  indice_inei: Record<string, unknown> | null
}

export interface InformeAgenteMetrics {
  latency_ms?: number
  cost_usd?: number
  tokens_in?: number
  tokens_out?: number
}

export interface InformeMetrics {
  total_ms: number
  cost_usd: number
  tokens_in: number
  tokens_out: number
  por_agente: Record<string, InformeAgenteMetrics>
}

export interface InformeResponse {
  id: string
  input: Record<string, unknown>
  semaforo: 'verde' | 'amarillo' | 'rojo'
  resumen: string
  acciones: InformeAccion[]
  que_no_sabemos: string[]
  verificacion: InformeVerificacion
  presupuesto: InformePresupuesto
  suelos: Record<string, unknown>
  metrics: InformeMetrics
  aviso: string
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
  /** "noticia" | "norma" (normas legales oficiales) | "sismo" (catálogo del IGP). Ausente: noticia. */
  type?: 'noticia' | 'norma' | 'sismo'
  /** Quién publica: "estado" | "medio_estatal" | "medio_privado" | "monitoreo" (dato instrumental). */
  origen?: string
  /** Solo sismos (catálogo IGP). */
  magnitud?: number
  intensidad?: string | null
  /** Departamento en minúsculas sin tildes ("piura", "san martin"), "lima" o "nacional". */
  region?: string
  relevance?: number
  /** Términos de backend/scraper/criterios.py que hicieron entrar el ítem, por categoría. */
  criterios?: Record<string, string[]>
  /** Solo normas: técnica (RNE/E.0xx) y aún no cargada en la base de normas. */
  requiere_ingesta_kb?: boolean
  ya_en_kb?: boolean
}

export interface NewsResponse {
  items: NewsItem[]
  updated_at: string | null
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

/** Con n = 0 el backend devuelve null en los promedios: tipado explícito para que el compilador lo exija. */
export interface MetricsConsultas {
  n: number
  latencia_media_ms: number | null
  costo_medio_usd: number | null
  latencia_por_agente: Record<string, number> | null
  pct_evidencia_verificada: number | null
  conflictos_detectados: number | null
}

export interface MetricsResponse {
  n_normas: number
  n_chunks: number
  ultima_actualizacion: string
  normas: MetricsNorma[]
  n_noticias: number
  n_noticias_hoy?: number
  consultas?: MetricsConsultas
}
