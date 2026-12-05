import { Layers } from 'lucide-react'
import type { Dispatch, SetStateAction } from 'react'
import { COLOR_PERFIL, COLORES_PERIODO, type CapaId, type CapaMeta } from '../../lib/capas'

/** Interruptores de capas y su leyenda, con la fuente de cada una (para que la persona pueda verificarla). */
export function CapasControl({ capas, activas, onCambiar }: {
  capas: CapaMeta[]
  activas: CapaId[]
  onCambiar: Dispatch<SetStateAction<CapaId[]>>
}) {
  if (!capas.length) return null
  // Actualización funcional: dos clics seguidos no se pisan
  const alternar = (id: CapaId) => onCambiar((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  const visibles = capas.filter((c) => activas.includes(c.id))
  return (
    <div className="capas">
      <p className="capas-titulo"><Layers size={15} aria-hidden="true" /> Capas del mapa</p>
      <div className="capas-chips" role="group" aria-label="Capas del mapa">
        {capas.map((c) => (
          <button key={c.id} type="button" className="capa-chip" aria-pressed={activas.includes(c.id)} title={c.descripcion}
            onClick={() => alternar(c.id)}>
            {c.nombre}
          </button>
        ))}
      </div>
      {visibles.map((c) => (
        <div key={c.id} className="capa-leyenda">
          <p className="capa-leyenda-titulo">{c.nombre}</p>
          <p className="field-hint">{c.descripcion}</p>
          <ul>
            {c.leyenda.map((l, i) => (
              <li key={l.etiqueta}>
                {l.imagen ? <img src={l.imagen} alt="" width={16} height={16} />
                  : <span className="capa-punto" style={{ background: l.perfil ? COLOR_PERFIL[l.perfil] : COLORES_PERIODO[i] }} />}
                {l.etiqueta}
              </li>
            ))}
          </ul>
          <p className="field-hint">Fuente: <a href={c.url} target="_blank" rel="noopener noreferrer">{c.fuente}</a>
            {c.retrieved_at && <> · consultado el {new Date(c.retrieved_at).toLocaleDateString('es-PE')}</>}</p>
        </div>
      ))}
      {visibles.length > 0 && (
        <p className="field-hint">Son mapas regionales y ensayos cercanos: muestran el entorno, no el suelo exacto de tu lote.</p>
      )}
    </div>
  )
}
