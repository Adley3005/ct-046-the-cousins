import { ArrowRight, FlaskConical, MapPin } from 'lucide-react'
import { useState } from 'react'
import { DistrictMap } from './DistrictMap'
import type { ConsultaInput } from '../../types'
import { LIMA_DISTRICTS } from '../../lib/districts'

const exampleDistrict = LIMA_DISTRICTS.find((district) => district.id === 'la-molina')!
const systems = [
  ['albanileria_confinada', 'Albañilería confinada'],
  ['concreto_armado', 'Concreto armado (fuera de alcance)'],
  ['adobe_quincha', 'Adobe / quincha (fuera de alcance)'],
]

export function ConsultaForm({ onSubmit, onExample, disabled }: {
  onSubmit: (input: ConsultaInput) => void
  onExample: (input: ConsultaInput) => void
  disabled?: boolean
}) {
  const [districtId, setDistrictId] = useState('')
  const [area, setArea] = useState('120')
  const [floors, setFloors] = useState('2')
  const [budget, setBudget] = useState('')
  const district = LIMA_DISTRICTS.find((option) => option.id === districtId)

  function useExample() {
    setDistrictId(exampleDistrict.id)
    setArea('120')
    setFloors('3')
    setBudget('250000')
    onExample({
      distrito: exampleDistrict.label, lat: exampleDistrict.lat, lon: exampleDistrict.lon,
      areaM2: 120, pisos: 3, sistema: systems[0][0], presupuestoSoles: 250000,
    })
  }

  return (
    <div className="config-grid">
      <form className="surface project-sheet" autoComplete="off" onSubmit={(event) => {
        event.preventDefault()
        if (!district || disabled) return
        onSubmit({
          distrito: district.label, lat: district.lat, lon: district.lon, areaM2: Number(area),
          pisos: Number(floors), sistema: systems[0][0], presupuestoSoles: budget === '' ? null : Number(budget),
        })
      }}>
        <h2 className="sheet-title">Datos del proyecto</h2>
        <fieldset className="project-fields" disabled={disabled}>
          <label>Distrito
            <select required name="distrito" value={districtId} onChange={(event) => setDistrictId(event.target.value)}>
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
          <label>Sistema constructivo
            <select name="sistema" defaultValue={systems[0][0]}>
              {systems.map(([id, label], index) => <option key={id} value={id} disabled={index > 0}>{label}</option>)}
            </select>
          </label>
          <label>Presupuesto disponible (S/) <span className="field-hint">Opcional</span>
            <input type="number" name="presupuesto_soles" min={0} step="any" inputMode="decimal" placeholder="Ej. 180 000…" value={budget} onChange={(event) => setBudget(event.target.value)} />
          </label>
        </fieldset>
        <div className="project-actions">
          <button type="submit" className="action-button primary" disabled={disabled}>Analizar proyecto <ArrowRight size={17} aria-hidden="true" /></button>
          <button type="button" className="action-button" disabled={disabled} onClick={useExample}><FlaskConical size={16} aria-hidden="true" /> Ver caso de ejemplo</button>
        </div>
      </form>
      <section className="surface location-sheet" aria-labelledby="coverage-title">
        <header className="sheet-title"><MapPin size={19} aria-hidden="true" /><h2 id="coverage-title">Mapa de cobertura</h2></header>
        <DistrictMap selected={district ?? null} onSelect={setDistrictId} />
        <p className="coverage-note">La consulta cubre {LIMA_DISTRICTS.length} distritos de Lima. Los distritos en gris están fuera de cobertura.</p>
      </section>
    </div>
  )
}
