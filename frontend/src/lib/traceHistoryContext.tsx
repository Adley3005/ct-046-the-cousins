import { createContext, useContext, useState, type ReactNode } from 'react'
import type { TraceEvent } from '../types'

interface TraceHistoryValue {
  /** Eventos de la última consulta completada (para las métricas en vivo del Apartado 2). */
  lastRun: TraceEvent[]
  setLastRun: (events: TraceEvent[]) => void
}

const TraceHistoryContext = createContext<TraceHistoryValue | null>(null)

export function TraceHistoryProvider({ children }: { children: ReactNode }) {
  const [lastRun, setLastRun] = useState<TraceEvent[]>([])
  return <TraceHistoryContext.Provider value={{ lastRun, setLastRun }}>{children}</TraceHistoryContext.Provider>
}

export function useTraceHistory(): TraceHistoryValue {
  const ctx = useContext(TraceHistoryContext)
  if (!ctx) throw new Error('useTraceHistory debe usarse dentro de <TraceHistoryProvider>')
  return ctx
}
