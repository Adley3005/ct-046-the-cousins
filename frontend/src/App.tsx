import { Activity, ClipboardList, DraftingCompass, Info, ListChecks, Scale } from 'lucide-react'
import { ConsultorPage } from './pages/ConsultorPage'
import { CompararPage } from './pages/CompararPage'
import { GuiaPage } from './pages/GuiaPage'
import { ObservatorioPage } from './pages/ObservatorioPage'
import { ErrorBoundary } from './components/ErrorBoundary'
import { TraceHistoryProvider } from './lib/traceHistoryContext'
import { NavegacionProvider, useNavegacion, type Seccion } from './lib/navegacion'

const SECCIONES: { id: Seccion; etiqueta: string; Icono: typeof Activity }[] = [
  { id: 'consultor', etiqueta: 'Consultor', Icono: ClipboardList },
  { id: 'comparar', etiqueta: 'Comparar', Icono: Scale },
  { id: 'guia', etiqueta: 'Trámites', Icono: ListChecks },
  { id: 'observatorio', etiqueta: 'Observatorio', Icono: Activity },
]

function Shell() {
  const { seccion, ir } = useNavegacion()
  return (
    <>
      <a className="skip-link" href="#contenido">Saltar al contenido</a>
      <header className="app-header">
        <div className="app-header-inner">
          <div className="app-brand">
            <span className="brand-icon"><DraftingCompass size={21} aria-hidden="true" /></span>
            <span>Consultor Preventivo <small>de Autoconstrucción · Lima</small></span>
          </div>
          <nav className="app-nav" aria-label="Navegación principal">
            {SECCIONES.map(({ id, etiqueta, Icono }) => (
              <button key={id} type="button" aria-current={seccion === id ? 'page' : undefined} onClick={() => ir(id)}>
                <Icono size={17} aria-hidden="true" /> {etiqueta}
              </button>
            ))}
          </nav>
        </div>
      </header>
      {/* Las secciones quedan montadas (ocultas) para no perder lo que la persona llenó al cambiar de pestaña */}
      <main id="contenido" className="workspace" tabIndex={-1}>
        <div hidden={seccion !== 'consultor'}><ErrorBoundary area="el Consultor"><ConsultorPage /></ErrorBoundary></div>
        <div hidden={seccion !== 'comparar'}><ErrorBoundary area="Comparar"><CompararPage /></ErrorBoundary></div>
        <div hidden={seccion !== 'guia'}><ErrorBoundary area="la guía de trámites"><GuiaPage /></ErrorBoundary></div>
        <div hidden={seccion !== 'observatorio'}><ErrorBoundary area="el Observatorio"><ObservatorioPage /></ErrorBoundary></div>
        <footer className="professional-note">
          <Info size={16} aria-hidden="true" />
          <p>Orientación preventiva. No sustituye la evaluación de un ingeniero civil colegiado (CIP)<span className="note-extra">, el estudio de mecánica de suelos ni la licencia de edificación</span>.</p>
        </footer>
      </main>
    </>
  )
}

function App() {
  return (
    <TraceHistoryProvider>
      <NavegacionProvider>
        <Shell />
      </NavegacionProvider>
    </TraceHistoryProvider>
  )
}

export default App
