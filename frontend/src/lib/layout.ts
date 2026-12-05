import type { Edge } from '@xyflow/react'
import type { Agent, TraceEvent } from '../types'
import type { TraceFlowNode } from '../components/consultor/TraceNode'

export const NODE_WIDTH = 176
export const NODE_HEIGHT = 100
const GROUP_HEIGHT = 60
const agentOrder: Agent[] = ['orquestador', 'normativo', 'suelos', 'presupuesto', 'verificador', 'scraper', 'kb']

export function layoutFromEvents(events: TraceEvent[], expanded: ReadonlySet<Agent>, toggle: (agent: Agent) => void) {
  const nodes: TraceFlowNode[] = []
  const visibleByEvent = new Map<string, string>()
  const groupId = (agent: Agent) => `group:${agent}`

  let column = 0
  for (const agent of agentOrder) {
    const group = events.filter((event) => event.agent === agent)
    if (!group.length) continue
    const x = column * (NODE_WIDTH + 24)
    column += 1
    const isExpanded = expanded.has(agent)
    nodes.push({
      id: groupId(agent), type: 'trace', position: { x, y: 0 },
      style: { width: NODE_WIDTH, height: GROUP_HEIGHT }, draggable: false, focusable: false,
      data: { agent, count: group.length, expanded: isExpanded, toggle: () => toggle(agent) },
    })
    group.forEach((event, index) => {
      visibleByEvent.set(event.id, isExpanded ? event.id : groupId(agent))
      if (isExpanded) {
        nodes.push({
          id: event.id, type: 'trace', position: { x, y: GROUP_HEIGHT + 24 + index * (NODE_HEIGHT + 16) },
          style: { width: NODE_WIDTH, height: NODE_HEIGHT }, draggable: false,
          ariaLabel: event.title, data: { event },
        })
      }
    })
  }

  const edges = new Map<string, Edge>()
  for (const event of events) {
    const source = event.parent_id && visibleByEvent.get(event.parent_id)
    const target = visibleByEvent.get(event.id)
    if (!source || !target || source === target) continue
    const id = `${source}->${target}`
    edges.set(id, { id, source, target, style: { stroke: '#aab6c6' } })
  }
  return { nodes, edges: [...edges.values()] }
}
