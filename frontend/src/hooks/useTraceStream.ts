import { useEffect, useState } from 'react'
import type { TraceEvent } from '../types'

export type StreamStatus = 'idle' | 'streaming' | 'done' | 'error'

export interface TraceStreamRequest {
  /** Ruta /api/... (el proxy de Vite la reenvía al backend). */
  url: string
  method?: 'GET' | 'POST'
  /** Cuerpo JSON (Fase 2: POST /api/consulta con los datos del formulario). */
  body?: unknown
}

interface TraceStreamState {
  events: TraceEvent[]
  status: StreamStatus
  error: string | null
}

/**
 * Hook que encapsula la FUENTE del stream de razonamiento (SSE).
 *
 * Hoy: se usa con GET /api/trace/demo?delay=0.8 (reproduce mock/trace-demo.jsonl desde el backend).
 * Fase 2 (TODO): cambiar a POST /api/consulta con el body del formulario guiado;
 * basta con pasar `{ url: '/api/consulta', method: 'POST', body: consultaInput }`
 * a este mismo hook, no hay que tocar el resto de la UI.
 *
 * Parsea manualmente el stream `text/event-stream` (en vez de EventSource) para poder
 * soportar tanto GET como POST con el mismo código.
 */
export function useTraceStream(request: TraceStreamRequest | null): TraceStreamState {
  const [events, setEvents] = useState<TraceEvent[]>([])
  const [status, setStatus] = useState<StreamStatus>('idle')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!request) {
      setStatus('idle')
      setEvents([])
      setError(null)
      return
    }

    const controller = new AbortController()
    const req = request
    setEvents([])
    setError(null)
    setStatus('streaming')

    async function run() {
      try {
        const res = await fetch(req.url, {
          method: req.method ?? 'GET',
          headers: req.body ? { 'Content-Type': 'application/json' } : undefined,
          body: req.body ? JSON.stringify(req.body) : undefined,
          signal: controller.signal,
        })
        if (!res.ok || !res.body) {
          throw new Error(`El backend respondió HTTP ${res.status}`)
        }

        const reader = res.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''
        let ended = false

        while (true) {
          const { value, done } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })

          const chunks = buffer.split('\n\n')
          buffer = chunks.pop() ?? ''

          for (const chunk of chunks) {
            const { eventName, data } = parseSseChunk(chunk)
            if (eventName === 'trace' && data) {
              try {
                const parsed = JSON.parse(data) as TraceEvent
                setEvents((prev) => [...prev, parsed])
              } catch {
                // Línea corrupta: se ignora, no debe tumbar la demo.
              }
            } else if (eventName === 'end') {
              ended = true
            }
          }
        }

        setStatus(ended ? 'done' : 'done')
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return
        setError(err instanceof Error ? err.message : 'Error de conexión con el backend')
        setStatus('error')
      }
    }

    void run()
    return () => controller.abort()
  }, [request])

  return { events, status, error }
}

function parseSseChunk(chunk: string): { eventName: string; data: string } {
  let eventName = 'message'
  const dataLines: string[] = []
  for (const line of chunk.split('\n')) {
    if (line.startsWith('event:')) eventName = line.slice('event:'.length).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice('data:'.length).trim())
  }
  return { eventName, data: dataLines.join('\n') }
}
