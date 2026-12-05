import { NewsFeed } from '../components/observatorio/NewsFeed'
import { MetricsCards } from '../components/observatorio/MetricsCards'
import { KbSearch } from '../components/observatorio/KbSearch'

/** Apartado 2 — Observatorio: noticias/normas en vivo, métricas del sistema y buscador de KB. */
export function ObservatorioPage() {
  return (
    <div className="h-full overflow-y-auto p-4">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1.1fr_0.9fr]">
        <section className="rounded-xl border border-slate-200 bg-white p-4">
          <NewsFeed />
        </section>
        <section className="flex flex-col gap-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <MetricsCards />
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <KbSearch />
          </div>
        </section>
      </div>
    </div>
  )
}
