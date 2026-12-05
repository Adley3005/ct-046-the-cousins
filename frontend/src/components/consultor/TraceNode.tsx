import { Handle, Position, type Node, type NodeProps } from '@xyflow/react'
import { BookOpen, Calculator, ChevronDown, ChevronRight, Database, Layers, Network, Newspaper, ShieldCheck } from 'lucide-react'
import type { Agent, TraceEvent } from '../../types'
import { AGENT_LABELS, STATUS_BORDER, STATUS_LABELS } from '../../lib/agentStyles'

type Operation = { event: TraceEvent }
type Group = { agent: Agent; count: number; expanded: boolean; toggle: () => void }
export type TraceFlowNode = Node<Operation | Group, 'trace'>

const agentIcons = {
  orquestador: Network, normativo: BookOpen, suelos: Layers, presupuesto: Calculator,
  verificador: ShieldCheck, scraper: Newspaper, kb: Database,
}

export function TraceNode({ data, selected }: NodeProps<TraceFlowNode>) {
  const agent = 'event' in data ? data.event.agent : data.agent
  const Icon = agentIcons[agent]
  const agentLabel = AGENT_LABELS[agent]
  return (
    <div className={`trace-node h-full w-full rounded-lg border bg-white text-slate-900 ${selected ? 'border-blue-700 ring-1 ring-blue-700' : 'border-slate-300'}`}>
      <Handle type="target" position={Position.Left} className="!bg-slate-400" />
      {'event' in data ? (
        <div className="px-3 py-2">
          <div className="mb-1 flex items-center gap-2 text-xs font-semibold text-slate-600"><Icon size={14} aria-hidden="true" /> {agentLabel}</div>
          <p className="line-clamp-3 break-words text-sm font-semibold leading-5" title={data.event.title}>{data.event.title}</p>
          <p className="mt-1 flex items-center gap-2 text-xs text-slate-600">
            <span className="size-1.5 rounded-full" style={{ background: STATUS_BORDER[data.event.status] }} />
            {data.event.kind === 'veredicto' ? 'Resultado de la evaluación' : STATUS_LABELS[data.event.status]}
          </p>
        </div>
      ) : (
        <button type="button" className="agent-node nodrag nopan flex h-full w-full items-center gap-2 p-3 text-left" aria-expanded={data.expanded}
          onClick={(event) => { event.stopPropagation(); data.toggle() }}>
          <Icon size={18} className="shrink-0 text-blue-700" aria-hidden="true" />
          <span className="flex-1">
            <span className="block text-sm font-semibold">{agentLabel}</span>
            <span className="text-xs text-slate-500">{data.count} {data.count === 1 ? 'operación' : 'operaciones'}</span>
          </span>
          {data.expanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
        </button>
      )}
      <Handle type="source" position={Position.Right} className="!bg-slate-400" />
    </div>
  )
}
