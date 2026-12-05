import { useCallback, useEffect, useMemo, useState } from 'react'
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
import { layoutFromEvents, NODE_HEIGHT, NODE_WIDTH } from '../../lib/layout'
import { AGENT_LABELS, STATUS_LABELS } from '../../lib/agentStyles'
import { TraceNode, type TraceFlowNode } from './TraceNode'

const nodeTypes = { trace: TraceNode }

interface TraceCanvasProps {
  events: TraceEvent[]
  selectedId: string | null
  onSelect: (id: string) => void
  /** Habilita el seguimiento opcional durante el análisis y la reproducción. */
  follow?: boolean
  active?: boolean
}

const MIN_FIT_ZOOM = 0.86

function TraceCanvasInner({ events, selectedId, onSelect, follow = false, active = true }: TraceCanvasProps) {
  const { fitView, getViewport, setCenter } = useReactFlow()
  const [autoFollow, setAutoFollow] = useState(false)
  const [locateId, setLocateId] = useState<string | null>(null)
  const [directoryAgent, setDirectoryAgent] = useState<Agent | ''>('')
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

  const lastId = events.at(-1)?.id
  const lastAgent = events.at(-1)?.agent
  const latestNode = nodes.find((node) => node.id === lastId) ?? nodes.find((node) => node.id === 'group:' + lastAgent)
  const latestX = latestNode?.position.x
  const latestY = latestNode?.position.y

  useEffect(() => {
    if (!active || !autoFollow || !follow || latestX == null || latestY == null) return
    void setCenter(latestX + NODE_WIDTH / 2, latestY + 37, { zoom: getViewport().zoom })
  }, [active, autoFollow, follow, latestX, latestY, getViewport, setCenter])

  const target = nodes.find((node) => node.id === locateId)
  useEffect(() => {
    if (!active || !target) return
    const frame = requestAnimationFrame(() => {
      void setCenter(target.position.x + NODE_WIDTH / 2, target.position.y + NODE_HEIGHT / 2, { zoom: getViewport().zoom })
      setLocateId(null)
    })
    return () => cancelAnimationFrame(frame)
  }, [active, target, setCenter, getViewport])

  const selectedAgent = events.find((event) => event.id === selectedId)?.agent
  const visibleSelection = selectedAgent && !expanded.has(selectedAgent) ? 'group:' + selectedAgent : selectedId
  function locateSelection() {
    if (!selectedAgent || !selectedId) return
    setAutoFollow(false)
    setExpanded((previous) => new Set([...previous, selectedAgent]))
    setLocateId(selectedId)
  }
  const visibleEdges = edges.map((edge) => {
    const focused = visibleSelection && [edge.source, edge.target].includes(visibleSelection)
    return { ...edge, style: { stroke: focused ? '#28606d' : '#8fa6ad', strokeWidth: focused ? 2 : 1, opacity: selectedId && !focused ? 0.3 : 1 } }
  })
  const directoryEvents = directoryAgent ? events.filter((event) => event.agent === directoryAgent) : events

  return (<>
    {events.length > 0 && <div className="graph-tools nodrag nopan">
      {follow && <label><input type="checkbox" checked={autoFollow} onChange={(event) => setAutoFollow(event.target.checked)} /> Seguir actividad</label>}
      <details>
        <summary>Índice de operaciones ({events.length})</summary>
        <label>Agente <select value={directoryAgent} onChange={(event) => setDirectoryAgent(event.target.value as Agent | '')}>
          <option value="">Todos los agentes</option>
          {(Object.entries(AGENT_LABELS) as [Agent, string][]).filter(([agent]) => events.some((event) => event.agent === agent)).map(([agent, label]) => <option key={agent} value={agent}>{label}</option>)}
        </select></label>
        <ul>{directoryEvents.map((event) => <li key={event.id}>
          <button type="button" aria-pressed={selectedId === event.id} onClick={() => onSelect(event.id)}>
            {event.title}<small>{AGENT_LABELS[event.agent]} · {STATUS_LABELS[event.status]}</small>
          </button>
        </li>)}</ul>
      </details>
      {selectedAgent && <button type="button" className="action-button" onClick={locateSelection}>Localizar operación</button>}
    </div>}
    <div className="trace-viewport">
      <ReactFlow
        nodes={styledNodes}
        edges={visibleEdges}
        nodeTypes={nodeTypes}
        onNodeClick={handleNodeClick}
        onNodeDragStart={() => setAutoFollow(false)}
        onMoveStart={(event) => { if (event) setAutoFollow(false) }}
        nodesConnectable={false}
        edgesReconnectable={false}
        elevateEdgesOnSelect={false}
        minZoom={MIN_FIT_ZOOM}
        maxZoom={1.65}
        defaultEdgeOptions={{ type: 'smoothstep' }}
        ariaLabelConfig={{
          'controls.ariaLabel': 'Controles del grafo',
          'controls.zoomIn.ariaLabel': 'Ampliar grafo',
          'controls.zoomOut.ariaLabel': 'Alejar grafo',
          'controls.fitView.ariaLabel': 'Encuadrar grafo',
          'minimap.ariaLabel': 'Minimapa del grafo',
        }}
      >
        <Background gap={20} color="#cad9dc" />
        <Controls showInteractive={false} onFitView={() => {
          setAutoFollow(false)
          void fitView({ minZoom: MIN_FIT_ZOOM, maxZoom: 1, duration: 0 })
        }} fitViewOptions={{ minZoom: MIN_FIT_ZOOM, maxZoom: 1, duration: 0 }} />
        <MiniMap pannable zoomable />
      </ReactFlow>
    </div>
  </>)
}

export function TraceCanvas(props: TraceCanvasProps) {
  return <ReactFlowProvider><TraceCanvasInner {...props} /></ReactFlowProvider>
}
