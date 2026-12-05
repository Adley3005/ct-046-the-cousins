import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { ConsultaForm } from '../components/consultor/ConsultaForm'
import { TraceCanvas } from '../components/consultor/TraceCanvas'
import { EvidencePanel } from '../components/consultor/EvidencePanel'
import { ReplayControls } from '../components/consultor/ReplayControls'
import { VeredictoBanner } from '../components/consultor/VeredictoBanner'
import { InformePanel } from '../components/consultor/InformePanel'
import { useTraceStream, type TraceStreamRequest } from '../hooks/useTraceStream'
import { useReplay } from '../hooks/useReplay'
import { useTraceHistory } from '../lib/traceHistoryContext'
import { exportTraceReport } from '../lib/exportReport'
import { consultaStreamUrl, getInforme, postConsulta } from '../lib/api'
import type { ConsultaInput, InformeResponse } from '../types'

type Mode = 'live' | 'demo'

export function ConsultorPage() {
  const [mode, setMode] = useState<Mode>('live')
  const [lastInput, setLastInput] = useState<ConsultaInput | null>(null)
  const [posting, setPosting] = useState(false)
  const [postError, setPostError] = useState<string | null>(null)
  const [consultaId, setConsultaId] = useState<string | null>(null)
  const [streamRequest, setStreamRequest] = useState<TraceStreamRequest | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [informe, setInforme] = useState<InformeResponse | null>(null)
  const [informeLoading, setInformeLoading] = useState(false)
  const [informeError, setInformeError] = useState<string | null>(null)

  const { events, status, error } = useTraceStream(streamRequest)
  const replay = useReplay(events.length)
  const { setLastRun } = useTraceHistory()

  useEffect(() => {
    if (status === 'done' && events.length > 0) setLastRun(events)
  }, [status, events, setLastRun])

  // Al terminar el stream de una consulta en vivo, pedir el informe final.
  useEffect(() => {
    if (status !== 'done' || mode !== 'live' || !consultaId) return
    let cancelled = false
    const controller = new AbortController()
    setInformeLoading(true)
    setInformeError(null)
    getInforme(consultaId, controller.signal)
      .then((data) => {
        if (!cancelled) setInforme(data)
      })
      .catch((err: unknown) => {
        if (cancelled || (err instanceof DOMException && err.name === 'AbortError')) return
        setInformeError(err instanceof Error ? err.message : 'No se pudo obtener el informe final.')
      })
      .finally(() => {
        if (!cancelled) setInformeLoading(false)
      })
    return () => {
      cancelled = true
      controller.abort()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, mode, consultaId])

  const displayEvents = useMemo(() => events.slice(0, replay.index), [events, replay.index])

  const selectedEvent = useMemo(() => events.find((e) => e.id === selectedId) ?? null, [events, selectedId])

  const veredicto = useMemo(() => [...displayEvents].reverse().find((e) => e.kind === 'veredicto') ?? null, [displayEvents])

  const runConsulta = useCallback(
    async (input: ConsultaInput, modeOverride?: Mode) => {
      const effectiveMode = modeOverride ?? mode
      setLastInput(input)
      setSelectedId(null)
      setInforme(null)
      setInformeError(null)
      setPostError(null)
      setConsultaId(null)

      if (effectiveMode === 'demo') {
        setStreamRequest({ url: '/api/trace/demo?delay=0.8' })
        return
      }

      setPosting(true)
      try {
        const { id } = await postConsulta(input)
        setConsultaId(id)
        setStreamRequest({ url: consultaStreamUrl(id) })
      } catch (err) {
        setPostError(
          err instanceof Error
            ? `No se pudo conectar con el backend en vivo: ${err.message}`
            : 'No se pudo conectar con el backend en vivo.',
        )
        setStreamRequest(null)
      } finally {
        setPosting(false)
      }
    },
    [mode],
  )

  const handleAnalizar = useCallback((input: ConsultaInput) => void runConsulta(input), [runConsulta])

  const handleUseDemoInstead = useCallback(() => {
    setMode('demo')
    if (lastInput) void runConsulta(lastInput, 'demo')
  }, [lastInput, runConsulta])

  const busy = posting || status === 'streaming'
  const showInforme = mode === 'live' && consultaId !== null && status !== 'idle'

  return (
    <div className="flex h-full flex-col">
      <div className="grid min-h-0 flex-1 auto-rows-max grid-cols-1 gap-4 overflow-y-auto p-4 lg:auto-rows-fr lg:grid-cols-[320px_1fr_380px] lg:overflow-hidden">
        <section className="overflow-y-auto rounded-xl border border-slate-200 bg-white p-4" aria-label="Formulario guiado">
          <ModeToggle mode={mode} onChange={setMode} disabled={busy} />
          <ConsultaForm onSubmit={handleAnalizar} disabled={busy} />
        </section>

        <section className="flex min-h-0 flex-col gap-3 overflow-y-auto" aria-label="Árbol de razonamiento en vivo">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2">
            <StatusPill mode={mode} posting={posting} status={status} error={error} postError={postError} />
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

          {postError && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border-2 border-red-300 bg-red-50 p-3">
              <p className="text-base font-semibold text-red-800">{postError}</p>
              <button
                type="button"
                onClick={handleUseDemoInstead}
                className="rounded-lg bg-red-700 px-3 py-1.5 text-base font-bold text-white hover:bg-red-800"
              >
                Usar demo (mock) en su lugar
              </button>
            </div>
          )}

          <div className="h-[72vh] min-h-[480px] shrink-0 overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
            {events.length === 0 ? (
              <EmptyState status={status} error={error} />
            ) : (
              <TraceCanvas events={displayEvents} selectedId={selectedId} onSelect={setSelectedId} follow={status === 'streaming' || replay.playing} />
            )}
          </div>

          {veredicto && <VeredictoBanner event={veredicto} />}

          {showInforme && <InformePanel informe={informe} loading={informeLoading} error={informeError} />}
        </section>

        <section className="overflow-y-auto rounded-xl border border-slate-200 bg-white p-4" aria-label="Panel de evidencia">
          <EvidencePanel event={selectedEvent} />
        </section>
      </div>

      <footer className="border-t border-slate-300 bg-slate-900 px-4 py-3 text-center text-lg font-semibold text-white">
        Orientación preventiva. No reemplaza a un ingeniero civil colegiado (CIP) ni al estudio de mecánica de suelos ni a la licencia de edificación. La decisión final es tuya.
      </footer>
    </div>
  )
}

function ModeToggle({ mode, onChange, disabled }: { mode: Mode; onChange: (m: Mode) => void; disabled?: boolean }) {
  return (
    <div className="mb-4 flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 p-1.5">
      <ToggleButton active={mode === 'live'} disabled={disabled} onClick={() => onChange('live')}>
        🟢 Datos en vivo
      </ToggleButton>
      <ToggleButton active={mode === 'demo'} disabled={disabled} onClick={() => onChange('demo')}>
        🎬 Demo (mock)
      </ToggleButton>
    </div>
  )
}

function ToggleButton({
  active,
  disabled,
  onClick,
  children,
}: {
  active: boolean
  disabled?: boolean
  onClick: () => void
  children: ReactNode
}) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      className={`flex-1 rounded-lg px-3 py-2 text-base font-bold transition disabled:cursor-not-allowed disabled:opacity-60 ${
        active ? 'bg-slate-900 text-white shadow' : 'bg-transparent text-slate-500 hover:bg-slate-200'
      }`}
    >
      {children}
    </button>
  )
}

function StatusPill({
  mode,
  posting,
  status,
  error,
  postError,
}: {
  mode: Mode
  posting: boolean
  status: string
  error: string | null
  postError: string | null
}) {
  if (postError) {
    return <span className="text-base font-semibold text-red-700">No se pudo iniciar la consulta en vivo.</span>
  }
  if (posting) {
    return (
      <span className="flex items-center gap-2 text-base font-semibold text-blue-700">
        <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-blue-600" /> Enviando la consulta al backend…
      </span>
    )
  }
  if (status === 'idle') {
    return (
      <span className="text-base font-semibold text-slate-500">
        Completa el formulario y pulsa «Analizar» ({mode === 'live' ? 'datos en vivo' : 'demo'}).
      </span>
    )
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
