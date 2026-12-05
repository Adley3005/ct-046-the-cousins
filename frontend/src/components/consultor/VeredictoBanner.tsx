import { ClipboardCheck, ShieldAlert } from 'lucide-react'
import type { TraceEvent } from '../../types'

export function VeredictoBanner({ event, showDetails }: { event: TraceEvent; showDetails: boolean }) {
  const complete = event.status === 'ok'
  const Icon = complete ? ClipboardCheck : ShieldAlert
  const title = event.title.replace(/^(verde|amarillo|ámbar|rojo)\s*[:.–-]\s*/i, '')
  const detail = showDetails ? event.detail?.split('Orientación preventiva.')[0].trim() : null

  return (
    <section aria-label="Resultado de la evaluación" className="surface decision-banner" data-status={event.status}>
      <span className="decision-icon"><Icon size={23} aria-hidden="true" /></span>
      <div>
        <h2>Orientación preventiva</h2>
        <p className="decision-title">{title ? title[0].toLocaleUpperCase('es-PE') + title.slice(1) : 'Revisa las acciones antes de construir'}</p>
        <p className="text-slate-600">{complete ? 'Revisa las condiciones y verificaciones pendientes antes de construir.' : 'Atiende las observaciones antes de tomar decisiones de obra.'}</p>
        {detail && <p className="mt-2 text-slate-600">{detail}</p>}
      </div>
    </section>
  )
}
