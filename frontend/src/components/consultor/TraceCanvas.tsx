import { useEffect, useMemo } from 'react'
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
import { layoutFromEvents } from '../../lib/layout'
import { TraceNode, type TraceFlowNode } from './TraceNode'

const nodeTypes = { trace: TraceNode }

interface TraceCanvasProps {
  events: TraceEvent[]
  selectedId: string | null
  onSelect: (id: string) => void
}

/** Ajusta la vista automáticamente cada vez que cambia el número de nodos (llegan en vivo por SSE). */
function FitViewOnChange({ nodeCount }: { nodeCount: number }) {
  const { fitView } = useReactFlow()
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      void fitView({ padding: 0.25, duration: 350 })
    })
    return () => cancelAnimationFrame(frame)
  }, [nodeCount, fitView])
  return null
}

function TraceCanvasInner({ events, selectedId, onSelect }: TraceCanvasProps) {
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
      fitView
      minZoom={0.15}
      maxZoom={1.5}
      proOptions={{ hideAttribution: true }}
      defaultEdgeOptions={{ type: 'smoothstep' }}
    >
      <FitViewOnChange nodeCount={nodes.length} />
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
