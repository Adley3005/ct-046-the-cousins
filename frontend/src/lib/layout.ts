import dagre from '@dagrejs/dagre'
import type { Edge } from '@xyflow/react'
import type { TraceEvent } from '../types'
import type { TraceFlowNode } from '../components/consultor/TraceNode'

export const NODE_WIDTH = 300
// Alto estimado generoso: deja sitio a títulos largos (hasta 80 car. con salto de línea)
// más badges/métricas, evitando solapamientos entre filas del árbol.
export const NODE_HEIGHT = 190

/**
 * Convierte la lista de TraceEvents (plana) en nodos + aristas de React Flow,
 * con posiciones calculadas por dagre (top -> bottom). parent_id = arista.
 */
export function layoutFromEvents(events: TraceEvent[]): { nodes: TraceFlowNode[]; edges: Edge[] } {
  const g = new dagre.graphlib.Graph()
  g.setGraph({ rankdir: 'TB', nodesep: 70, ranksep: 110, marginx: 24, marginy: 24 })
  g.setDefaultEdgeLabel(() => ({}))

  const ids = new Set(events.map((e) => e.id))

  for (const e of events) {
    g.setNode(e.id, { width: NODE_WIDTH, height: NODE_HEIGHT })
  }
  for (const e of events) {
    if (e.parent_id && ids.has(e.parent_id)) {
      g.setEdge(e.parent_id, e.id)
    }
  }

  dagre.layout(g)

  const nodes: TraceFlowNode[] = events.map((e) => {
    const pos = g.node(e.id) as { x: number; y: number }
    return {
      id: e.id,
      type: 'trace',
      position: { x: pos.x - NODE_WIDTH / 2, y: pos.y - NODE_HEIGHT / 2 },
      data: { event: e },
    }
  })

  const edges: Edge[] = events
    .filter((e) => e.parent_id && ids.has(e.parent_id))
    .map((e) => ({
      id: `${e.parent_id}->${e.id}`,
      source: e.parent_id as string,
      target: e.id,
      animated: e.status === 'corriendo',
      style:
        e.kind === 'conflicto'
          ? { stroke: '#dc2626', strokeWidth: 3 }
          : { stroke: '#94a3b8', strokeWidth: 2 },
    }))

  return { nodes, edges }
}
