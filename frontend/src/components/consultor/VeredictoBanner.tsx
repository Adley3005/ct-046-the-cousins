import type { TraceEvent } from '../../types'
import { semaforoColor } from '../../lib/agentStyles'

interface VeredictoBannerProps {
  event: TraceEvent
}

/** Semáforo final grande derivado del nodo `veredicto`. */
export function VeredictoBanner({ event }: VeredictoBannerProps) {
  const { color, label } = semaforoColor(event.status)

  return (
    <div className="flex items-center gap-4 rounded-xl border-2 p-4" style={{ borderColor: color, background: `${color}14` }}>
      <span className="inline-block h-10 w-10 flex-shrink-0 rounded-full border-4 border-white shadow" style={{ background: color }} />
      <div>
        <p className="text-sm font-bold uppercase tracking-wide" style={{ color }}>
          Semáforo {label}
        </p>
        <p className="text-xl font-bold leading-snug text-slate-900">{event.title}</p>
        {event.detail && <p className="mt-1 text-lg text-slate-700">{event.detail}</p>}
        <p className="mt-2 text-base font-semibold text-slate-600">
          Orientación preventiva. La decisión es tuya. Consulta a un ingeniero civil colegiado (CIP).
        </p>
      </div>
    </div>
  )
}
