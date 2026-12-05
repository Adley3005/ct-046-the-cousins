import type { Edge } from '@xyflow/react'
import type { TraceEvent } from '../types'
import type { TraceFlowNode } from '../components/consultor/TraceNode'

export const NODE_WIDTH = 300
// Alto típico (para centrar la cámara). El nodo no tiene alto fijo: el texto nunca se corta; el layout reserva
// el espacio con estimateHeight() según su contenido.
export const NODE_HEIGHT = 215
const CHARS_PER_LINE = 24 // título text-lg en 268 px útiles

/** Alto estimado (holgado) del nodo según su contenido: título, avisos, confianza, métricas. */
export function estimateHeight(e: TraceEvent): number {
  let h = 24 + 34 + 34 // padding + fila de agente/modelo + fila de estado
  if (e.model) h += 22 // la etiqueta del modelo puede pasar a otra línea
  if (e.status === 'error' || e.kind === 'conflicto' || e.kind === 'alerta' || e.kind === 'veredicto') h += 26
  h += Math.max(1, Math.ceil(e.title.length / CHARS_PER_LINE)) * 26
  if (typeof e.confidence === 'number') h += 44
  if (e.metrics || (e.evidence && e.evidence.length > 0)) h += 30
  return h + 12
}
const GAP_X = 60
const GAP_Y = 70
const STACK_GAP = 26
const INDENT = 40

/**
 * Layout tipo "árbol de carpetas" pensado para proyector: cada rama es una columna y los hijos que son
 * hojas se apilan hacia abajo (con conector lateral) en vez de extenderse a lo ancho. Así un árbol de
 * ~45 nodos queda en ~6 columnas legibles en lugar de una fila de 30 nodos.
 */
export function layoutFromEvents(events: TraceEvent[]): { nodes: TraceFlowNode[]; edges: Edge[] } {
  const byId = new Map(events.map((e) => [e.id, e]))
  const h = (id: string) => estimateHeight(byId.get(id) as TraceEvent)
  const ids = new Set(events.map((e) => e.id))
  const children = new Map<string, string[]>()
  const roots: string[] = []
  for (const e of events) {
    if (e.parent_id && ids.has(e.parent_id)) {
      children.set(e.parent_id, [...(children.get(e.parent_id) ?? []), e.id])
    } else {
      roots.push(e.id)
    }
  }
  const isLeaf = (id: string) => !(children.get(id)?.length)
  const pos = new Map<string, { x: number; y: number }>()
  const stacked = new Set<string>()

  const stack = (kids: string[], x: number, y: number) => {
    let cy = y
    for (const k of kids) {
      pos.set(k, { x: x + INDENT, y: cy })
      stacked.add(k)
      cy += h(k) + STACK_GAP
    }
  }

  /** Coloca el subárbol con esquina superior izquierda en (x, y); devuelve el ancho usado. */
  const place = (id: string, x: number, y: number): number => {
    const kids = children.get(id) ?? []
    const childY = y + h(id) + GAP_Y
    if (!kids.length) {
      pos.set(id, { x, y })
      return NODE_WIDTH
    }
    if (kids.every(isLeaf)) {
      pos.set(id, { x, y })
      stack(kids, x, y + h(id) + STACK_GAP)
      return NODE_WIDTH + INDENT
    }
    let cx = x
    const leafKids = kids.filter(isLeaf)
    if (leafKids.length) {
      stack(leafKids, cx, childY)
      cx += NODE_WIDTH + INDENT + GAP_X
    }
    for (const k of kids.filter((k) => !isLeaf(k))) {
      cx += place(k, cx, childY) + GAP_X
    }
    const total = cx - x - GAP_X
    pos.set(id, { x: x + Math.max(0, (total - NODE_WIDTH) / 2), y })
    return Math.max(total, NODE_WIDTH)
  }

  let x = 0
  for (const r of roots) x += place(r, x, 0) + GAP_X

  const nodes: TraceFlowNode[] = events.map((e) => ({
    id: e.id,
    type: 'trace',
    position: pos.get(e.id) ?? { x: 0, y: 0 },
    data: { event: e },
  }))

  const edges: Edge[] = events
    .filter((e) => e.parent_id && ids.has(e.parent_id))
    .map((e) => ({
      id: `${e.parent_id}->${e.id}`,
      source: e.parent_id as string,
      target: e.id,
      ...(stacked.has(e.id) ? { sourceHandle: 'stack', targetHandle: 'stack-in' } : {}),
      animated: e.status === 'corriendo',
      style:
        e.kind === 'conflicto'
          ? { stroke: '#dc2626', strokeWidth: 3 }
          : { stroke: '#94a3b8', strokeWidth: 2 },
    }))

  return { nodes, edges }
}
