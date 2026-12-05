import { useCallback, useEffect, useMemo, useState } from 'react'
import { ConsultaForm } from '../components/consultor/ConsultaForm'
import { TraceCanvas } from '../components/consultor/TraceCanvas'
import { EvidencePanel } from '../components/consultor/EvidencePanel'
import { ReplayControls } from '../components/consultor/ReplayControls'
import { VeredictoBanner } from '../components/consultor/VeredictoBanner'
import { useTraceStream, type TraceStreamRequest } from '../hooks/useTraceStream'
import { useReplay } from '../hooks/useReplay'
import { useTraceHistory } from '../lib/traceHistoryContext'
import { exportTraceReport } from '../lib/exportReport'
import type { ConsultaInput } from '../types'

export function ConsultorPage() {
  const [request, setRequest] = useState<TraceStreamRequest | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const { events, status, error } = useTraceStream(request)
  const replay = useReplay(events.length)
  const { setLastRun } = useTraceHistory()

  useEffect(() => {
    if (status === 'done' && events.length > 0) setLastRun(events)
  }, [status, events, setLastRun])

  const displayEvents = useMemo(() => events.slice(0, replay.index), [events, replay.index])

  const selectedEvent = useMemo(() => events.find((e) => e.id === selectedId) ?? null, [events, selectedId])

  const veredicto = useMemo(() => [...displayEvents].reverse().find((e) => e.kind === 'veredicto') ?? null, [displayEvents])

  const handleAnalizar = useCallback((_input: ConsultaInput) => {
    setSelectedId(null)
    // TODO (Fase 2): cuando el backend tenga POST /api/consulta, cambiar a:
    // setRequest({ url: '/api/consulta', method: 'POST', body: _input })
    setRequest({ url: '/api/trace/demo?delay=0.8', method: 'GET' })
  }, [])

  return (
    <div className="flex h-full flex-col">
      <div className="grid flex-1 grid-cols-1 gap-4 overflow-hidden p-4 lg:grid-cols-[320px_1fr_380px]">
        <section className="overflow-y-auto rounded-xl border border-slate-200 bg-white p-4" aria-label="Formulario guiado">
          <ConsultaForm onSubmit={handleAnalizar} disabled={status === 'streaming'} />
        </section>

        <section className="flex min-h-0 flex-col gap-3" aria-label="Árbol de razonamiento en vivo">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2">
            <StatusPill status={status} error={error} />
            <div className="flex items-center gap-3">
              {status === 'done' && events.length > 0 && <ReplayControls replay={replay} total={events.length} />}
              {status === 'done' && events.length > 0 && (
                <button
                  type="button"
                  onClick={() => exportTraceReport(events)}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-base font-semibold text-slate-700 hover:bg-slate-100"
                >
                  Exportar informe PDF
                </button>
              )}
            </div>
          </div>

          <div className="min-h-[420px] flex-1 overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
            {events.length === 0 ? (
              <EmptyState status={status} error={error} />
            ) : (
              <TraceCanvas events={displayEvents} selectedId={selectedId} onSelect={setSelectedId} />
            )}
          </div>

          {veredicto && <VeredictoBanner event={veredicto} />}
        </section>

        <section className="overflow-y-auto rounded-xl border border-slate-200 bg-white p-4" aria-label="Panel de evidencia">
          <EvidencePanel event={selectedEvent} />
        </section>
      </div>

      <footer className="border-t border-slate-300 bg-slate-900 px-4 py-3 text-center text-lg font-semibold text-white">
        La decisión final es tuya. Consulta a un ingeniero civil colegiado.
      </footer>
    </div>
  )
}

function StatusPill({ status, error }: { status: string; error: string | null }) {
  if (status === 'idle') {
    return <span className="text-base font-semibold text-slate-500">Completa el formulario y pulsa «Analizar».</span>
  }
  if (status === 'streaming') {
    return (
      <span className="flex items-center gap-2 text-base font-semibold text-blue-700">
        <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-blue-600" /> Los agentes están razonando…
      </span>
    )
  }
  if (status === 'error') {
    return <span className="text-base font-semibold text-red-700">Error: {error ?? 'no se pudo conectar con el backend.'}</span>
  }
  return <span className="text-base font-semibold text-emerald-700">Análisis completo.</span>
}

function EmptyState({ status, error }: { status: string; error: string | null }) {
  if (status === 'error') {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 p-6 text-center text-red-700">
        <span className="text-4xl">⚠️</span>
        <p className="text-lg font-semibold">No se pudo cargar la traza de razonamiento.</p>
        <p className="text-base">{error}</p>
      </div>
    )
  }
  return (
    <div className="flex h-full flex-col items-center justify-center gap-2 p-6 text-center text-slate-500">
      <span className="text-4xl">🌳</span>
      <p className="text-lg font-medium">El árbol de razonamiento aparecerá aquí en vivo.</p>
      <p className="text-base">Completa el formulario de la izquierda y pulsa «Analizar».</p>
    </div>
  )
}
