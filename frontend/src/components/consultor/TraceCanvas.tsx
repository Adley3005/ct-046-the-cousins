import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type NodeMouseHandler,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import type { Agent, TraceEvent } from '../../types'
import { NODE_HEIGHT, NODE_WIDTH, layoutFromEvents } from '../../lib/layout'
import { TraceNode, type TraceFlowNode } from './TraceNode'

const nodeTypes = { trace: TraceNode }

interface TraceCanvasProps {
  events: TraceEvent[]
  selectedId: string | null
  onSelect: (id: string) => void
  /** true mientras llegan eventos: la cámara sigue al último nodo con zoom legible. */
  follow?: boolean
}

const FOLLOW_ZOOM = 0.8
const MIN_FIT_ZOOM = 0.72

/** En vivo: centra la cámara en el nodo más reciente. Al terminar: encuadra sin alejarse demasiado. */
function CameraOnChange({ nodes, follow, event }: { nodes: TraceFlowNode[]; follow: boolean; event?: TraceEvent }) {
  const { fitView, setCenter } = useReactFlow()
  // La cámara solo se mueve cuando llega un nodo nuevo o cambia el modo (no en cada re-layout por alturas medidas),
  // si no, la vista se desplaza sin parar y no se puede hacer clic en los nodos.
  const latest = useRef(nodes)
  useEffect(() => { latest.current = nodes }, [nodes])
  const hasNodes = nodes.length > 0
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      const current = latest.current
      const last = current.find((node) => node.id === event?.id) ?? current.find((node) => node.id === 'group:' + event?.agent)
      if (follow && last) {
        void setCenter(last.position.x + NODE_WIDTH / 2, last.position.y + ('event' in last.data ? NODE_HEIGHT / 2 : 30), { zoom: FOLLOW_ZOOM, duration: 350 })
      } else {
        void fitView({ padding: 0.08, duration: 350, minZoom: MIN_FIT_ZOOM, maxZoom: 1 })
      }
    })
    return () => cancelAnimationFrame(frame)
  }, [hasNodes, event?.id, event?.agent, follow, fitView, setCenter])
  return null
}

function TraceCanvasInner({ events, selectedId, onSelect, follow = false }: TraceCanvasProps) {
  const [expanded, setExpanded] = useState<ReadonlySet<Agent>>(() => new Set())
  const toggle = useCallback((agent: Agent) => {
    setExpanded((previous) => {
      const next = new Set(previous)
      if (next.has(agent)) next.delete(agent)
      else next.add(agent)
      return next
    })
  }, [])
  const { nodes, edges } = useMemo(() => layoutFromEvents(events, expanded, toggle), [events, expanded, toggle])

  const styledNodes: TraceFlowNode[] = useMemo(
    () => nodes.map((n) => ({ ...n, selected: n.id === selectedId })),
    [nodes, selectedId],
  )

  const handleNodeClick: NodeMouseHandler<TraceFlowNode> = (_evt, node) => {
    if ('event' in node.data) onSelect(node.id)
  }

  return (
    <ReactFlow
      nodes={styledNodes}
      edges={edges}
      nodeTypes={nodeTypes}
      onNodeClick={handleNodeClick}
      nodesConnectable={false}
      edgesReconnectable={false}
      minZoom={0.15}
      maxZoom={1.5}
      defaultEdgeOptions={{ type: 'smoothstep' }}
    >
      <CameraOnChange nodes={styledNodes} follow={follow} event={events.at(-1)} />
      <Background />
      <Controls showInteractive={false} fitViewOptions={{ minZoom: MIN_FIT_ZOOM }} />
      <MiniMap pannable zoomable />
    </ReactFlow>
  )
}

/** Flujo de análisis con operaciones agrupadas por agente. */
export function TraceCanvas(props: TraceCanvasProps) {
  return (
    <ReactFlowProvider>
      <TraceCanvasInner {...props} />
    </ReactFlowProvider>
  )
}
