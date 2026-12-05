import { useState } from 'react'
import { Activity, ClipboardList, DraftingCompass, Info } from 'lucide-react'
import { ConsultorPage } from './pages/ConsultorPage'
import { ObservatorioPage } from './pages/ObservatorioPage'
import { ErrorBoundary } from './components/ErrorBoundary'
import { TraceHistoryProvider } from './lib/traceHistoryContext'

function App() {
  const [tab, setTab] = useState<'consultor' | 'observatorio'>('consultor')

  return (
    <TraceHistoryProvider>
      <a className="skip-link" href="#contenido">Saltar al contenido</a>
      <header className="app-header">
        <div className="app-header-inner">
          <div className="app-brand">
            <span className="brand-icon"><DraftingCompass size={21} aria-hidden="true" /></span>
            <span>Consultor Preventivo <small>de Autoconstrucción</small></span>
          </div>
          <nav aria-label="Navegación principal">
            <button type="button" aria-current={tab === 'consultor' ? 'page' : undefined} onClick={() => setTab('consultor')}>
              <ClipboardList size={16} aria-hidden="true" /> Consultor
            </button>
            <button type="button" aria-current={tab === 'observatorio' ? 'page' : undefined} onClick={() => setTab('observatorio')}>
              <Activity size={16} aria-hidden="true" /> Observatorio
            </button>
          </nav>
        </div>
      </header>
      <main id="contenido" className="workspace" tabIndex={-1}>
        <div hidden={tab !== 'consultor'}><ErrorBoundary area="el Consultor"><ConsultorPage /></ErrorBoundary></div>
        <div hidden={tab !== 'observatorio'}><ErrorBoundary area="el Observatorio"><ObservatorioPage /></ErrorBoundary></div>
        <footer className="professional-note">
          <Info size={16} aria-hidden="true" />
          <p>Orientación preventiva. No sustituye la evaluación de un ingeniero civil colegiado (CIP), el estudio de mecánica de suelos ni la licencia de edificación.</p>
        </footer>
      </main>
    </TraceHistoryProvider>
  )
}

export default App
