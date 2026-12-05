import { useEffect, useState } from 'react'
import type { ConsultaEndPayload, TraceEvent } from '../types'

export type StreamStatus = 'idle' | 'streaming' | 'done' | 'error'

export interface TraceStreamRequest {
  /** Ruta /api/... (el proxy de Vite la reenvía al backend). Siempre GET: un stream SSE ya creado. */
  url: string
}

interface TraceStreamState {
  events: TraceEvent[]
  status: StreamStatus
  error: string | null
  /** Payload del evento `end` ({"id","semaforo"}), si llegó. */
  end: ConsultaEndPayload | null
}

/**
 * Hook que encapsula la FUENTE del stream de razonamiento (SSE: GET /api/consulta/{id}/stream
 * en vivo, o GET /api/trace/demo en modo mock).
 *
 * Eventos soportados (contrato backend):
 *  - `trace`: TraceEvent JSON. Puede llegar más de una vez con el MISMO id (upsert:
 *    corriendo -> ok/advertencia/critico/error), nunca se duplica en la lista.
 *  - `end`: {"id","semaforo"} — fin normal del análisis.
 *  - `error`: {"message"} — error del backend durante el análisis (se muestra, no tumba el árbol ya recibido).
 *
 * Parsea manualmente el stream `text/event-stream` (en vez de EventSource) para poder
 * cancelarlo limpiamente con AbortController.
 */
export function useTraceStream(request: TraceStreamRequest | null): TraceStreamState {
  const [events, setEvents] = useState<TraceEvent[]>([])
  const [status, setStatus] = useState<StreamStatus>('idle')
  const [error, setError] = useState<string | null>(null)
  const [end, setEnd] = useState<ConsultaEndPayload | null>(null)

  useEffect(() => {
    if (!request) {
      setStatus('idle')
      setEvents([])
      setError(null)
      setEnd(null)
      return
    }

    const controller = new AbortController()
    const req = request
    setEvents([])
    setError(null)
    setEnd(null)
    setStatus('streaming')

    async function run() {
      let sawError = false
      let endPayload: ConsultaEndPayload | null = null

      try {
        const res = await fetch(req.url, { signal: controller.signal })
        if (!res.ok || !res.body) {
          throw new Error(`El backend respondió HTTP ${res.status}`)
        }

        const reader = res.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''

        while (true) {
          const { value, done } = await reader.read()
          if (done) break
          // sse-starlette separa eventos con \r\n\r\n: se normaliza antes de cortar por \n\n
          buffer = (buffer + decoder.decode(value, { stream: true })).replace(/\r\n?/g, '\n')

          const chunks = buffer.split('\n\n')
          buffer = chunks.pop() ?? ''

          for (const chunk of chunks) {
            const { eventName, data } = parseSseChunk(chunk)
            if (eventName === 'trace' && data) {
              try {
                const parsed = JSON.parse(data) as TraceEvent
                // Upsert por id: los nodos pueden llegar más de una vez (corriendo -> ok).
                setEvents((prev) => {
                  const idx = prev.findIndex((e) => e.id === parsed.id)
                  if (idx === -1) return [...prev, parsed]
                  const next = [...prev]
                  next[idx] = parsed
                  return next
                })
              } catch {
                // Línea corrupta: se ignora, no debe tumbar la demo.
              }
            } else if (eventName === 'end') {
              try {
                endPayload = data ? (JSON.parse(data) as ConsultaEndPayload) : {}
              } catch {
                endPayload = {}
              }
            } else if (eventName === 'error') {
              sawError = true
              try {
                const parsedErr = data ? (JSON.parse(data) as { message?: string }) : {}
                setError(parsedErr.message ?? 'El backend reportó un error durante el análisis.')
              } catch {
                setError('El backend reportó un error durante el análisis.')
              }
            }
          }
        }

        setEnd(endPayload)
        setStatus(sawError ? 'error' : 'done')
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return
        setError(err instanceof Error ? err.message : 'Error de conexión con el backend')
        setStatus('error')
      }
    }

    void run()
    return () => controller.abort()
  }, [request])

  return { events, status, error, end }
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
