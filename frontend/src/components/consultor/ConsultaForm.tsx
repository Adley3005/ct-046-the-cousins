import { ArrowRight, FlaskConical, MapPin } from 'lucide-react'
import { useState } from 'react'
import { DistrictMap } from './DistrictMap'
import { LotePicker, type Punto } from './LotePicker'
import { CapasControl } from './CapasControl'
import { useCapasMeta, usePuntosSencico, type CapaId } from '../../lib/capas'
import type { ConsultaInput } from '../../types'
import { LIMA_DISTRICTS } from '../../lib/districts'
import { ubicarDistrito } from '../../lib/ubicarDistrito'

/** Consultas reales guardadas (mock/ejemplos): se reproducen sin llamar a la IA. */
export const EJEMPLOS = [
  { slug: 'san-isidro', etiqueta: 'San Isidro', districtId: 'san-isidro', area: 120, pisos: 2, presupuesto: 250000 },
  { slug: 'la-molina', etiqueta: 'La Molina', districtId: 'la-molina', area: 120, pisos: 3, presupuesto: 180000 },
  { slug: 'chosica', etiqueta: 'Chosica', districtId: 'lurigancho-chosica', area: 100, pisos: 3, presupuesto: 180000 },
] as const
export type EjemploSlug = (typeof EJEMPLOS)[number]['slug']
const systems = [
  ['albanileria_confinada', 'Albañilería confinada'],
  ['concreto_armado', 'Concreto armado (fuera de alcance)'],
  ['adobe_quincha', 'Adobe / quincha (fuera de alcance)'],
]

export function ConsultaForm({ onSubmit, onExample, disabled }: {
  onSubmit: (input: ConsultaInput) => void
  onExample: (slug: EjemploSlug, input: ConsultaInput) => void
  disabled?: boolean
}) {
  const [districtId, setDistrictId] = useState('')
  const [area, setArea] = useState('120')
  const [floors, setFloors] = useState('2')
  const [budget, setBudget] = useState('')
  const [punto, setPunto] = useState<Punto | null>(null)
  const [capasActivas, setCapasActivas] = useState<CapaId[]>([])
  const capasMeta = useCapasMeta()
  const puntosSencico = usePuntosSencico(capasActivas.includes('suelo_medido') || capasActivas.includes('periodo'))
  const capas = { activas: capasActivas, meta: capasMeta, puntos: puntosSencico }
  const district = LIMA_DISTRICTS.find((option) => option.id === districtId)

  function elegirDistrito(id: string) {
    if (id !== districtId) setPunto(null)  // un punto de otro distrito ya no vale
    setDistrictId(id)
  }

  /** Cualquier punto nuevo (GPS, coordenadas, clic en el mapa, dirección) fija también su distrito.
   *  Devuelve un aviso si el punto no se puede usar; en ese caso no cambia nada. */
  function marcarPunto(nuevo: Punto | null): string | null {
    if (!nuevo) { setPunto(null); return null }
    const lugar = ubicarDistrito(nuevo.lat, nuevo.lon)
    if (!lugar) return 'Ese punto está fuera de la provincia de Lima. Por ahora el consultor solo cubre Lima.'
    if (!lugar.option) return `Ese punto está en ${lugar.nombre}, que aún no está en la cobertura del consultor.`
    setDistrictId(lugar.option.id)
    setPunto(nuevo)
    return null
  }

  function cargarEjemplo(ejemplo: (typeof EJEMPLOS)[number]) {
    const d = LIMA_DISTRICTS.find((option) => option.id === ejemplo.districtId)!
    elegirDistrito(d.id)
    setArea(String(ejemplo.area))
    setFloors(String(ejemplo.pisos))
    setBudget(String(ejemplo.presupuesto))
    onExample(ejemplo.slug, {
      distrito: d.label, lat: d.lat, lon: d.lon,
      areaM2: ejemplo.area, pisos: ejemplo.pisos, sistema: systems[0][0], presupuestoSoles: ejemplo.presupuesto,
    })
  }

  return (
    <div className="config-grid">
      <form className="surface project-sheet" autoComplete="off" onSubmit={(event) => {
        event.preventDefault()
        if (!district || disabled) return
        onSubmit({
          // Solo el punto marcado es «el lote». Sin punto, el backend usa el centro del distrito y lo avisa.
          distrito: district.label, lat: punto?.lat, lon: punto?.lon, areaM2: Number(area),
          pisos: Number(floors), sistema: systems[0][0], presupuestoSoles: budget === '' ? null : Number(budget),
        })
      }}>
        <h2 className="sheet-title">Datos del proyecto</h2>
        <fieldset className="project-fields" disabled={disabled}>
          <label>Distrito
            <select required name="distrito" value={districtId} onChange={(event) => elegirDistrito(event.target.value)}>
              <option value="">Selecciona un distrito…</option>
              {LIMA_DISTRICTS.map((option) => <option key={option.id} value={option.id}>{option.label}</option>)}
            </select>
          </label>
          <div className="field-pair">
            <label>Área del lote (m²)
              <input required type="number" name="area_m2" min={30} max={2000} value={area} onChange={(event) => setArea(event.target.value)} />
            </label>
            <label>Número de pisos
              <select name="pisos" value={floors} onChange={(event) => setFloors(event.target.value)}>
                {[1, 2, 3, 4, 5].map((number) => <option key={number}>{number}</option>)}
              </select>
            </label>
          </div>
          <div className="field-pair">
            <label>Sistema constructivo
            <select name="sistema" defaultValue={systems[0][0]}>
              {systems.map(([id, label], index) => <option key={id} value={id} disabled={index > 0}>{label}</option>)}
            </select>
            </label>
            <label>Presupuesto disponible (S/) <span className="field-hint">Opcional</span>
            <input type="number" name="presupuesto_soles" min={0} step="any" inputMode="decimal" placeholder="Ej. 180 000…" value={budget} onChange={(event) => setBudget(event.target.value)} />
            </label>
          </div>
        </fieldset>
        <div className="project-actions">
          <button type="submit" className="action-button primary" disabled={disabled}>Analizar proyecto <ArrowRight size={17} aria-hidden="true" /></button>
        </div>
        <div className="example-actions" role="group" aria-labelledby="ejemplos-titulo">
          <p id="ejemplos-titulo"><FlaskConical size={15} aria-hidden="true" /> Ver ejemplo guardado <span className="field-hint">(consulta real ya hecha, sin usar IA)</span></p>
          {EJEMPLOS.map((ejemplo) => (
            <button key={ejemplo.slug} type="button" className="action-button" disabled={disabled} onClick={() => cargarEjemplo(ejemplo)}>
              {ejemplo.etiqueta} · {ejemplo.pisos} pisos
            </button>
          ))}
        </div>
      </form>
      <section className="surface location-sheet" aria-labelledby="coverage-title">
        <header className="sheet-title"><MapPin size={19} aria-hidden="true" /><h2 id="coverage-title">Ubicación del lote</h2></header>
        <DistrictMap selected={district ?? null} punto={punto} onSelect={elegirDistrito} capas={capas} />
        <CapasControl capas={capasMeta?.capas ?? []} activas={capasActivas} onCambiar={setCapasActivas} />
        <p className="coverage-note">La consulta cubre {LIMA_DISTRICTS.length} distritos de Lima. Los distritos en gris están fuera de cobertura.</p>
        <LotePicker district={district ?? null} punto={punto} onPunto={marcarPunto} capas={capas} />
      </section>
    </div>
  )
}
