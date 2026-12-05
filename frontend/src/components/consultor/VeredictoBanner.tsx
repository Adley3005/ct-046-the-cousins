import type { TraceEvent } from '../../types'
import { semaforoColor } from '../../lib/agentStyles'

export function VeredictoBanner({ event, showDetails }: { event: TraceEvent; showDetails: boolean }) {
  const { color, label } = semaforoColor(event.status)

  const detail = showDetails ? event.detail?.split('Orientación preventiva.')[0].trim() : null

  return (
    <section aria-label="Resultado de la evaluación" className="surface border-l-4 p-5" style={{ borderLeftColor: color }}>
      <div className="mb-2 flex flex-wrap items-center gap-2 text-sm font-semibold">
        <h2>Resultado de la evaluación</h2>
        <span className="rounded-md bg-slate-100 px-2 py-1">Preliminar</span>
        <span className="flex items-center gap-2 rounded-md bg-slate-100 px-2 py-1">
          <span className="size-2 rounded-full" style={{ background: color }} /> Estado preventivo: {label.toLowerCase()}
        </span>
      </div>
      <p className="text-xl font-semibold">{event.title}</p>
      {detail && <p className="mt-2 max-w-3xl text-slate-600">{detail}</p>}
    </section>
  )
}
