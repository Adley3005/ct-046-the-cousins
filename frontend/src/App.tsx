import { useState, type ReactNode } from 'react'
import { ConsultorPage } from './pages/ConsultorPage'
import { ObservatorioPage } from './pages/ObservatorioPage'
import { TraceHistoryProvider } from './lib/traceHistoryContext'

type Tab = 'consultor' | 'observatorio'

function App() {
  const [tab, setTab] = useState<Tab>('consultor')

  return (
    <TraceHistoryProvider>
      <div className="flex h-screen flex-col bg-slate-100 text-slate-900">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-300 bg-white px-6 py-3">
          <div>
            <h1 className="text-xl font-bold leading-tight">Consultor Preventivo de Autoconstrucción</h1>
            <p className="text-base text-slate-500">
              ConstruThon 2026 — orientación sísmica preventiva, no reemplaza a un ingeniero civil colegiado.
            </p>
          </div>
          <nav className="flex gap-2 text-lg font-semibold">
            <TabButton active={tab === 'consultor'} onClick={() => setTab('consultor')}>
              1. Consultor
            </TabButton>
            <TabButton active={tab === 'observatorio'} onClick={() => setTab('observatorio')}>
              2. Observatorio
            </TabButton>
          </nav>
        </header>
        <div className="flex-1 overflow-hidden">
          {tab === 'consultor' ? <ConsultorPage /> : <ObservatorioPage />}
        </div>
      </div>
    </TraceHistoryProvider>
  )
}

function TabButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-lg px-4 py-2 transition ${
        active ? 'bg-slate-900 text-white' : 'bg-slate-200 text-slate-700 hover:bg-slate-300'
      }`}
    >
      {children}
    </button>
  )
}

export default App
