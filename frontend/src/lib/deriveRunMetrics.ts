import type { TraceEvent } from '../types'

export interface RunMetrics {
  totalCostUsd: number
  avgLatencyByAgent: { agent: string; avgMs: number; count: number }[]
  claimsWithEvidencePct: number | null
  conflictsDetected: number
}

/**
 * Deriva métricas de viabilidad (criterio D) a partir de la última traza completa:
 * costo total, latencia media por agente, % de afirmaciones con evidencia y conflictos.
 * Es un complemento en vivo al contrato /api/metrics (que cubre KB/noticias).
 */
export function deriveRunMetrics(events: TraceEvent[]): RunMetrics | null {
  if (events.length === 0) return null

  let totalCostUsd = 0
  const byAgent = new Map<string, { total: number; count: number }>()
  let claimKinds = 0
  let claimsWithEvidence = 0
  let conflicts = 0

  for (const e of events) {
    if (e.metrics?.cost_usd) totalCostUsd += e.metrics.cost_usd
    if (e.metrics?.latency_ms != null) {
      const cur = byAgent.get(e.agent) ?? { total: 0, count: 0 }
      cur.total += e.metrics.latency_ms
      cur.count += 1
      byAgent.set(e.agent, cur)
    }
    if (e.kind === 'evidencia' || e.kind === 'razonamiento') {
      claimKinds += 1
      if (e.evidence && e.evidence.length > 0) claimsWithEvidence += 1
    }
    if (e.kind === 'conflicto') conflicts += 1
  }

  const avgLatencyByAgent = Array.from(byAgent.entries()).map(([agent, v]) => ({
    agent,
    avgMs: Math.round(v.total / v.count),
    count: v.count,
  }))

  return {
    totalCostUsd,
    avgLatencyByAgent,
    claimsWithEvidencePct: claimKinds ? Math.round((claimsWithEvidence / claimKinds) * 100) : null,
    conflictsDetected: conflicts,
  }
}
