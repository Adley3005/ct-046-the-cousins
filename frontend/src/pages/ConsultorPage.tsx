import { Download, X } from 'lucide-react'
import { SectionTabs } from '../components/SectionTabs'
import { useCallback, useEffect, useMemo, useState } from 'react'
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
const resultTabs = ['Resumen', 'Flujo de análisis', 'Evidencias', 'Presupuesto'] as const
type ResultTab = (typeof resultTabs)[number]

export function ConsultorPage() {
  const [editing, setEditing] = useState(true)
  const [resultTab, setResultTab] = useState<ResultTab>('Resumen')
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
    if (status === 'done' && mode === 'live' && events.length > 0) setLastRun(events)
  }, [status, mode, events, setLastRun])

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

  const selectedEvent = useMemo(() => displayEvents.find((e) => e.id === selectedId) ?? null, [displayEvents, selectedId])

  const veredicto = useMemo(() => [...events].reverse().find((e) => e.kind === 'veredicto') ?? null, [events])

  const runConsulta = useCallback(
    async (input: ConsultaInput, modeOverride?: Mode) => {
      const effectiveMode = modeOverride ?? mode
      setEditing(false)
      setResultTab('Resumen')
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
  const finished = !editing && status === 'done' && !posting
  const alert = postError || error
  const analysis = (
    <section aria-label="Flujo de análisis" className="trace-layout">
      <div className="trace-stage surface overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-4 py-3">
          <h2 className="text-lg font-semibold">Flujo de análisis</h2>
          {finished && <ReplayControls replay={replay} total={events.length} />}
        </div>
        <div className="relative h-[min(60vh,580px)] min-h-80 bg-slate-50">
          <TraceCanvas events={displayEvents} selectedId={selectedId} onSelect={setSelectedId} follow={busy || replay.playing} />
          {displayEvents.length === 0 && (
            <p className="pointer-events-none absolute inset-0 grid place-items-center px-4 text-slate-500">
              {busy ? 'Esperando los primeros pasos del análisis…' : 'Aún no hay operaciones en este punto.'}
            </p>
          )}
        </div>
      </div>
      {selectedEvent && (
        <aside aria-label="Inspector de operaciones" className="trace-inspector surface p-4">
          <div className="mb-4 flex items-center justify-between gap-2 border-b border-slate-200 pb-3">
            <h2 className="font-semibold">Detalle de la operación</h2>
            <button type="button" className="action-button" aria-label="Cerrar inspector" onClick={() => setSelectedId(null)}>
              <X size={16} />
            </button>
          </div>
          <EvidencePanel event={selectedEvent} />
        </aside>
      )}
    </section>
  )

  return (
    <>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="page-heading">{editing ? 'Consulta preventiva' : finished ? 'Resultados de la consulta' : 'Análisis del proyecto'}</h1>
          {editing ? (
            <p className="mt-2 text-slate-500">Indica dónde y cómo planeas construir.</p>
          ) : lastInput && (
            <p className="mt-2 text-slate-500">
              {mode === 'demo' ? 'Caso simulado' : `${lastInput.distrito} · ${lastInput.areaM2} m² · ${lastInput.pisos} pisos`}
            </p>
          )}
        </div>
        {!editing && !busy && (
          <div className="flex flex-wrap gap-2">
            <button type="button" className="action-button" onClick={() => setEditing(true)}>Editar consulta</button>
            {finished && events.length > 0 && (
              <button type="button" className="action-button" onClick={() => exportTraceReport(events)}>
                <Download size={16} aria-hidden="true" /> Exportar informe PDF
              </button>
            )}
          </div>
        )}
      </header>

      <section hidden={!editing} className="config-panel surface p-4 sm:p-6" aria-label="Formulario guiado">
        <fieldset className="mb-4 flex flex-wrap items-center gap-2 border-b border-slate-200 pb-4">
          <legend className="mb-2 font-semibold">Modo de consulta</legend>
          {(['live', 'demo'] as const).map((option) => (
            <label key={option} className="flex cursor-pointer items-center gap-2 rounded-md border border-slate-200 px-3 py-2 has-checked:border-blue-700 has-checked:bg-blue-50">
              <input type="radio" name="consulta-mode" className="accent-blue-700" checked={mode === option} onChange={() => setMode(option)} />
              {option === 'live' ? 'Datos en vivo' : 'Simulación'}
            </label>
          ))}
        </fieldset>
        <ConsultaForm onSubmit={handleAnalizar} disabled={busy} />
      </section>

      {!editing && (
        <>
          <p role="status" className="mb-4 text-sm font-semibold text-slate-600">
            {finished ? 'Análisis completado' : alert ? 'Análisis interrumpido' : posting ? 'Enviando consulta…' : `Análisis en curso · ${events.length} operaciones registradas`}
          </p>
          {alert && (
            <div role="alert" className="mb-4 rounded-lg border border-red-200 bg-red-50 p-4 text-red-800">
              <p>{alert}</p>
              {mode === 'live' && (
                <button type="button" className="action-button mt-3" onClick={handleUseDemoInstead}>Usar simulación</button>
              )}
            </div>
          )}
          {finished ? (
            <div className="space-y-5">
              {veredicto && <VeredictoBanner event={veredicto} showDetails={mode === 'demo' || Boolean(informeError)} />}
              {mode === 'live' && <InformePanel section="acciones" informe={informe} loading={informeLoading} error={informeError} />}
              <SectionTabs label="Resultados" tabs={resultTabs} active={resultTab} onChange={setResultTab}>
                {resultTab === 'Flujo de análisis' && analysis}
                {resultTab === 'Resumen' && (mode === 'live'
                  ? <InformePanel section="resumen" informe={informe} />
                  : <p className="surface p-4">Explora las operaciones y sus fuentes en el flujo de análisis de esta simulación.</p>)}
                {resultTab === 'Evidencias' && (
                  <div className="space-y-4">
                    {informe && <InformePanel section="evidencias" informe={informe} />}
                    <div className="surface divide-y divide-slate-200">
                      {events.filter((event) => event.evidence?.length).map((event) => (
                        <details key={event.id} className="p-4">
                          <summary className="cursor-pointer font-semibold">{event.title} · {event.evidence?.length} fuentes</summary>
                          <div className="mt-4"><EvidencePanel event={event} /></div>
                        </details>
                      ))}
                      {!events.some((event) => event.evidence?.length) && <p className="p-4 text-slate-500">La consulta no registró fuentes.</p>}
                    </div>
                  </div>
                )}
                {resultTab === 'Presupuesto' && (informe
                  ? <InformePanel section="presupuesto" informe={informe} />
                  : mode === 'demo'
                    ? <div className="surface space-y-4 p-4">{events.filter((event) => event.agent === 'presupuesto').map((event) => <EvidencePanel key={event.id} event={event} />)}</div>
                    : <p className="surface p-4 text-slate-500">El presupuesto se muestra cuando está disponible el informe.</p>)}
              </SectionTabs>
            </div>
          ) : (!alert || events.length > 0) && analysis}
        </>
      )}
    </>
  )
}
