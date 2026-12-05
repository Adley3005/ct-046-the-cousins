import { useState } from 'react'
import { SectionTabs } from '../components/SectionTabs'
import { NewsFeed } from '../components/observatorio/NewsFeed'
import { MetricsCards } from '../components/observatorio/MetricsCards'
import { KbSearch } from '../components/observatorio/KbSearch'
import { ErrorBoundary } from '../components/ErrorBoundary'

const tabs = ['Actualidad', 'Base normativa', 'Actividad del sistema'] as const

export function ObservatorioPage() {
  const [active, setActive] = useState<(typeof tabs)[number]>('Actualidad')

  return (
    <>
      <header className="mb-6">
        <h1 className="page-heading">Observatorio</h1>
        <p className="mt-2 text-slate-500">Actualidad, normativa y actividad de las consultas preventivas.</p>
      </header>
      <SectionTabs label="Observatorio" tabs={tabs} active={active} onChange={setActive}>
        <div className="observatory-panel">
          <div className="surface p-4 sm:p-6" hidden={active !== 'Actualidad'}><ErrorBoundary area="las noticias"><NewsFeed /></ErrorBoundary></div>
          <div hidden={active !== 'Base normativa'} className="library-layout">
            <section className="surface p-4 sm:p-6"><ErrorBoundary area="el buscador de normas"><KbSearch /></ErrorBoundary></section>
            <section className="surface p-4 sm:p-6"><ErrorBoundary area="el catálogo de normas"><MetricsCards section="normas" /></ErrorBoundary></section>
          </div>
          <div className="surface p-4 sm:p-6" hidden={active !== 'Actividad del sistema'}><ErrorBoundary area="las métricas"><MetricsCards section="actividad" /></ErrorBoundary></div>
        </div>
      </SectionTabs>
    </>
  )
}
