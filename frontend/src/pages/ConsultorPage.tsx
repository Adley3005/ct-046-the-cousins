import { Download, X, ArrowUpRight, ListChecks } from 'lucide-react'
import { SectionTabs } from '../components/SectionTabs'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ConsultaForm, type EjemploSlug } from '../components/consultor/ConsultaForm'
import { RunProgress } from '../components/consultor/RunProgress'
import { TraceCanvas } from '../components/consultor/TraceCanvas'
import { EvidencePanel } from '../components/consultor/EvidencePanel'
import { ReplayControls } from '../components/consultor/ReplayControls'
import { VeredictoBanner } from '../components/consultor/VeredictoBanner'
import { InformePanel } from '../components/consultor/InformePanel'
import { useTraceStream, type TraceStreamRequest } from '../hooks/useTraceStream'
import { useReplay } from '../hooks/useReplay'
import { useTraceHistory } from '../lib/traceHistoryContext'
import { exportTraceReport } from '../lib/exportReport'
import { useNavegacion } from '../lib/navegacion'
import { consultaStreamUrl, getInforme, postConsulta } from '../lib/api'
import type { ConsultaInput, InformeResponse } from '../types'

type Mode = 'live' | 'demo'
const resultTabs = ['Resumen', 'Flujo de análisis', 'Evidencias', 'Presupuesto'] as const
type ResultTab = (typeof resultTabs)[number]

export function ConsultorPage() {
  const { ir } = useNavegacion()
  const [runNumber, setRunNumber] = useState(0)
  const phaseHeading = useRef<HTMLHeadingElement>(null)
  const [editing, setEditing] = useState(true)
  const [resultTab, setResultTab] = useState<ResultTab>('Resumen')
  const [mode, setMode] = useState<Mode>('live')
  const [lastInput, setLastInput] = useState<ConsultaInput | null>(null)
  const [posting, setPosting] = useState(false)
  const [postError, setPostError] = useState<string | null>(null)
  const [consultaId, setConsultaId] = useState<string | null>(null)
  const [ejemplo, setEjemplo] = useState<EjemploSlug | null>(null)
  const [streamRequest, setStreamRequest] = useState<TraceStreamRequest | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [informe, setInforme] = useState<InformeResponse | null>(null)
  const [informeLoading, setInformeLoading] = useState(false)
  const [informeError, setInformeError] = useState<string | null>(null)

  const { events, status, error } = useTraceStream(streamRequest)
  const replay = useReplay(events.length)
  const { setLastRun } = useTraceHistory()

  useEffect(() => {
    if (status === 'done' && mode === 'live' && !ejemplo && events.length > 0) setLastRun(events)
  }, [status, mode, ejemplo, events, setLastRun])

  useEffect(() => {
    if (runNumber > 0) phaseHeading.current?.focus({ preventScroll: true })
  }, [editing, runNumber])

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
    async (input: ConsultaInput, modeOverride?: Mode, ejemploSlug?: EjemploSlug) => {
      const effectiveMode = ejemploSlug ? 'live' : modeOverride ?? mode
      setEjemplo(ejemploSlug ?? null)
      setEditing(false)
      setMode(effectiveMode)
      setRunNumber((number) => number + 1)
      setStreamRequest(null)
      setInformeLoading(false)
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
      if (ejemploSlug) {  // traza guardada: no llama a la IA ni consume cupo
        setConsultaId(`ejemplo-${ejemploSlug}`)
        setStreamRequest({ url: consultaStreamUrl(`ejemplo-${ejemploSlug}`) })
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

  const handleUseDemoInstead = () => {
    if (lastInput) void runConsulta(lastInput, 'demo')
  }

  const handleExample = (slug: EjemploSlug, input: ConsultaInput) => void runConsulta(input, 'live', slug)
  const inspectorTitle = useRef<HTMLHeadingElement>(null)
  const inspectorTrigger = useRef<HTMLElement | null>(null)
  function inspect(id: string) {
    if (!selectedId || !inspectorTitle.current?.closest('aside')?.contains(document.activeElement)) {
      inspectorTrigger.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    }
    setSelectedId(id)
    requestAnimationFrame(() => inspectorTitle.current?.focus())
  }
  function closeInspector() {
    setSelectedId(null)
    inspectorTrigger.current?.focus()
  }
  const selectedOrigin = selectedEvent && events.find((event) => event.id === selectedEvent.parent_id)
  const demoAction = events.find((event) => event.human_decision_needed && event.kind !== 'veredicto')
  const busy = posting || status === 'streaming'
  const finished = !editing && status === 'done' && !posting
  const alert = postError || error
  const analysis = (
    <section aria-label="Flujo de análisis" className="trace-layout" hidden={finished && resultTab !== 'Flujo de análisis'}>
      <div className="trace-stage surface overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-4 py-3">
          <h2 className="text-lg font-semibold">Flujo de análisis</h2>
          {finished && <ReplayControls replay={replay} total={events.length} />}
        </div>
        <div className="trace-body">
          <TraceCanvas key={runNumber} active={!finished || resultTab === 'Flujo de análisis'} events={displayEvents} selectedId={selectedId} onSelect={inspect} follow={busy || replay.playing} />
          {displayEvents.length === 0 && (
            <p className="pointer-events-none absolute inset-x-0 bottom-0 grid h-full place-items-center px-4 text-slate-500">
              {busy ? 'Esperando los primeros pasos del análisis…' : 'Aún no hay operaciones en este punto.'}
            </p>
          )}
        </div>
      </div>
      {selectedEvent && (
        <aside aria-label="Inspector de operaciones" className="trace-inspector surface p-4" onKeyDown={(event) => { if (event.key === 'Escape') closeInspector() }}>
          <div className="mb-4 flex items-center justify-between gap-2 border-b border-slate-200 pb-3">
            <h2 ref={inspectorTitle} tabIndex={-1} className="font-semibold">Detalle de la operación</h2>
            <button type="button" className="action-button" aria-label="Cerrar inspector" onClick={closeInspector}>
              <X size={16} />
            </button>
          </div>
          <EvidencePanel event={selectedEvent} />
          {selectedOrigin && <button className="action-button mt-4" type="button" onClick={() => inspect(selectedOrigin.id)}>Ver operación de origen <ArrowUpRight size={15} aria-hidden="true" /></button>}
        </aside>
      )}
    </section>
  )

  return (
    <>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 ref={phaseHeading} tabIndex={-1} className="page-heading">{editing ? 'Configura tu proyecto' : finished ? 'Resultados de la consulta' : 'Análisis del proyecto'}</h1>
          {editing ? (
            <>
              <p className="lead-for"><strong>Para familias de Lima que van a construir o ampliar su casa de albañilería.</strong><span className="lead-extra"> Elige tu distrito, área y pisos, y pulsa «Analizar proyecto».</span> Verás qué riesgo tiene el terreno, qué exige la norma y cuánto cuesta hacerlo bien, antes de gastar.</p>
            </>
          ) : lastInput && (
            <p className="mt-2 text-slate-500">
              {mode === 'demo' ? 'Caso simulado · La Molina · 120 m² · 3 pisos' : `${ejemplo ? 'Ejemplo guardado · ' : ''}${lastInput.distrito} · ${lastInput.areaM2} m² · ${lastInput.pisos} pisos`}
            </p>
          )}
          {!editing && ejemplo && (
            <p className="mode-note saved-note" role="note">Estás viendo la traza guardada de una consulta real hecha el 5 de diciembre de 2026. Ahora no se llamó a la IA ni a GEOCATMIN: los datos, citas y costos son de esa fecha.</p>
          )}
        </div>
        {!editing && !busy && (
          <div className="flex flex-wrap gap-2">
            <button type="button" className="action-button" onClick={() => setEditing(true)}>Editar consulta</button>
            {finished && lastInput && (
              <button type="button" className="action-button primary" onClick={() => ir('guia', {
                distrito: lastInput.distrito, area_m2: lastInput.areaM2, pisos: lastInput.pisos,
                requiere_ems: typeof informe?.suelos?.requiere_EMS === 'boolean' ? informe.suelos.requiere_EMS : undefined,
              })}>
                <ListChecks size={16} aria-hidden="true" /> Trámites para tu caso
              </button>
            )}
            {finished && events.length > 0 && (
              <button type="button" className="action-button" onClick={() => exportTraceReport(events)}>
                <Download size={16} aria-hidden="true" /> Exportar informe PDF
              </button>
            )}
          </div>
        )}
      </header>

      <section hidden={!editing} aria-label="Configuración del proyecto">
        <div className="config-toolbar">
        <ol className="steps" aria-label="Pasos">
          <li>Tu proyecto <span>distrito, área y pisos</span></li>
          <li>Tu lote <span>punto exacto, opcional</span></li>
          <li>Analizar <span>20 a 80 segundos</span></li>
        </ol>
        <fieldset className="mode-picker">
          <legend>Modo de consulta</legend>
          {(['live', 'demo'] as const).map((option) => (
            <label key={option}>
              <input type="radio" name="consulta-mode" checked={mode === option} onChange={() => setMode(option)} />
              {option === 'live' ? 'Datos en vivo' : 'Simulación'}
            </label>
          ))}
        </fieldset>
        </div>
        {mode === 'demo' && <p className="mode-note">La simulación utiliza un caso fijo de La Molina. Los datos del formulario se conservan para una consulta en vivo.</p>}
        <ConsultaForm onSubmit={handleAnalizar} onExample={handleExample} disabled={busy} />
      </section>

      {!editing && (
        <>
          <p role="status" className="run-status">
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
          {!finished && <RunProgress events={events} interrupted={Boolean(alert)} onSelect={inspect} />}
          {finished && (
            <div className="mb-4 space-y-3">
              {veredicto && <VeredictoBanner event={veredicto} showDetails={mode === 'demo' || Boolean(informeError)} />}
              {mode === 'live' && <InformePanel section="acciones" informe={informe} loading={informeLoading} error={informeError} />}
              {mode === 'demo' && demoAction && <section className="surface priority-actions p-5">
                <h2>Primera acción del caso simulado</h2>
                <p className="font-semibold">Encarga un estudio de mecánica de suelos antes de construir.</p>
                {demoAction.detail && <p>{demoAction.detail}</p>}
              </section>}
            </div>
          )}
          <SectionTabs label="Resultados" tabs={resultTabs} active={resultTab} onChange={setResultTab} enabled={finished}>
                {(finished || !alert || events.length > 0) && analysis}
                {finished && resultTab === 'Resumen' && (mode === 'live'
                  ? <InformePanel section="resumen" informe={informe} />
                  : <p className="surface p-4">La simulación utiliza un caso fijo de La Molina. Puedes revisar sus operaciones, fuentes y estimaciones en las pestañas del resultado.</p>)}
                {finished && resultTab === 'Evidencias' && (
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
                {finished && resultTab === 'Presupuesto' && (informe
                  ? <InformePanel section="presupuesto" informe={informe} />
                  : mode === 'demo'
                    ? <div className="surface space-y-4 p-4">{events.filter((event) => event.agent === 'presupuesto').map((event) => <EvidencePanel key={event.id} event={event} />)}</div>
                    : <p className="surface p-4 text-slate-500">El presupuesto se muestra cuando está disponible el informe.</p>)}
          </SectionTabs>
        </>
      )}
    </>
  )
}
