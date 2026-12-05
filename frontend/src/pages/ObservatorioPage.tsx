import { useState } from 'react'
import { SectionTabs } from '../components/SectionTabs'
import { NewsFeed } from '../components/observatorio/NewsFeed'
import { MetricsCards } from '../components/observatorio/MetricsCards'
import { KbSearch } from '../components/observatorio/KbSearch'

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
        <div className="surface p-4 sm:p-6">
          <div hidden={active !== 'Actualidad'}><NewsFeed /></div>
          <div hidden={active !== 'Base normativa'} className="space-y-6">
            <KbSearch />
            <MetricsCards section="normas" />
          </div>
          <div hidden={active !== 'Actividad del sistema'}><MetricsCards section="actividad" /></div>
        </div>
      </SectionTabs>
    </>
  )
}
