import { useState } from 'react'
import { Activity, ClipboardList, DraftingCompass, Info } from 'lucide-react'
import { ConsultorPage } from './pages/ConsultorPage'
import { ObservatorioPage } from './pages/ObservatorioPage'
import { TraceHistoryProvider } from './lib/traceHistoryContext'

function App() {
  const [tab, setTabState] = useState<'consultor' | 'observatorio'>('consultor')
  // Al cambiar de sección se vuelve arriba: en el teléfono la barra inferior queda lejos del contenido nuevo
  const setTab = (next: typeof tab) => { setTabState(next); window.scrollTo({ top: 0 }) }

  return (
    <TraceHistoryProvider>
      <a className="skip-link" href="#contenido">Saltar al contenido</a>
      <header className="app-header">
        <div className="app-header-inner">
          <div className="app-brand">
            <span className="brand-icon"><DraftingCompass size={21} aria-hidden="true" /></span>
            <span>Consultor Preventivo <small>de Autoconstrucción · Lima</small></span>
          </div>
          <nav className="app-nav" aria-label="Navegación principal">
            <button type="button" aria-current={tab === 'consultor' ? 'page' : undefined} onClick={() => setTab('consultor')}>
              <ClipboardList size={17} aria-hidden="true" /> Consultor
            </button>
            <button type="button" aria-current={tab === 'observatorio' ? 'page' : undefined} onClick={() => setTab('observatorio')}>
              <Activity size={17} aria-hidden="true" /> Observatorio
            </button>
          </nav>
        </div>
      </header>
      <main id="contenido" className="workspace" tabIndex={-1}>
        <div hidden={tab !== 'consultor'}><ConsultorPage /></div>
        <div hidden={tab !== 'observatorio'}><ObservatorioPage /></div>
        <footer className="professional-note">
          <Info size={16} aria-hidden="true" />
          <p>Orientación preventiva. No sustituye la evaluación de un ingeniero civil colegiado (CIP)<span className="note-extra">, el estudio de mecánica de suelos ni la licencia de edificación</span>.</p>
        </footer>
      </main>
    </TraceHistoryProvider>
  )
}

export default App
