import { useEffect, useMemo, useRef } from 'react'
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
import type { TraceEvent } from '../../types'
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
const MIN_FIT_ZOOM = 0.45 // legible en proyector; el resto del árbol se recorre arrastrando

/** En vivo: centra la cámara en el nodo más reciente. Al terminar: encuadra sin alejarse demasiado. */
function CameraOnChange({ nodes, follow }: { nodes: TraceFlowNode[]; follow: boolean }) {
  const { fitView, setCenter } = useReactFlow()
  // La cámara solo se mueve cuando llega un nodo nuevo o cambia el modo (no en cada re-layout por alturas medidas),
  // si no, la vista se desplaza sin parar y no se puede hacer clic en los nodos.
  const latest = useRef(nodes)
  latest.current = nodes
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      const current = latest.current
      const last = current[current.length - 1]
      if (follow && last) {
        void setCenter(last.position.x + NODE_WIDTH / 2, last.position.y + NODE_HEIGHT / 2, { zoom: FOLLOW_ZOOM, duration: 350 })
      } else {
        void fitView({ padding: 0.08, duration: 350, minZoom: MIN_FIT_ZOOM, maxZoom: 1 })
      }
    })
    return () => cancelAnimationFrame(frame)
  }, [nodes.length, follow, fitView, setCenter])
  return null
}

function TraceCanvasInner({ events, selectedId, onSelect, follow = false }: TraceCanvasProps) {
  const { nodes, edges } = useMemo(() => layoutFromEvents(events), [events])

  const styledNodes: TraceFlowNode[] = useMemo(
    () => nodes.map((n) => ({ ...n, selected: n.id === selectedId })),
    [nodes, selectedId],
  )

  const handleNodeClick: NodeMouseHandler<TraceFlowNode> = (_evt, node) => {
    onSelect(node.id)
  }

  return (
    <ReactFlow
      nodes={styledNodes}
      edges={edges}
      nodeTypes={nodeTypes}
      onNodeClick={handleNodeClick}
      minZoom={0.15}
      maxZoom={1.5}
      defaultEdgeOptions={{ type: 'smoothstep' }}
    >
      <CameraOnChange nodes={styledNodes} follow={follow} />
      <Background />
      <Controls showInteractive={false} />
      <MiniMap pannable zoomable />
    </ReactFlow>
  )
}

/** Lienzo del árbol de razonamiento en vivo. Un TraceEvent = un nodo; parent_id = una arista. */
export function TraceCanvas(props: TraceCanvasProps) {
  return (
    <ReactFlowProvider>
      <TraceCanvasInner {...props} />
    </ReactFlowProvider>
  )
}
