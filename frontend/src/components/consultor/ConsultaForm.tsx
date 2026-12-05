import { useMemo, useState } from 'react'
import type { ConsultaInput } from '../../types'
import { LIMA_DISTRICTS } from '../../lib/districts'

interface ConsultaFormProps {
  onSubmit: (input: ConsultaInput) => void
  disabled?: boolean
}

const STEPS = ['Ubicación', 'Lote y pisos', 'Sistema', 'Presupuesto'] as const

const SISTEMAS = [
  { id: 'albanileria_confinada', label: 'Albañilería confinada', enabled: true },
  { id: 'concreto_armado', label: 'Concreto armado', enabled: false },
  { id: 'adobe_quincha', label: 'Adobe / quincha', enabled: false },
]

/** Formulario guiado por pasos (NO es un chat): ubicación, lote, sistema y presupuesto. */
export function ConsultaForm({ onSubmit, disabled }: ConsultaFormProps) {
  const [step, setStep] = useState(0)
  const [districtId, setDistrictId] = useState<string | null>(null)
  const [areaM2, setAreaM2] = useState(120)
  const [pisos, setPisos] = useState(2)
  const [sistema, setSistema] = useState(SISTEMAS[0].id)
  const [presupuesto, setPresupuesto] = useState('')

  const district = useMemo(() => LIMA_DISTRICTS.find((d) => d.id === districtId) ?? null, [districtId])

  const monto = presupuesto === '' ? null : Number(presupuesto)
  const montoValido = monto === null || (Number.isFinite(monto) && monto >= 0)
  const canNext = (step !== 0 || district !== null) && (step !== 3 || montoValido)
  const isLast = step === STEPS.length - 1

  function handleNext() {
    if (isLast) {
      if (!district || !montoValido) return
      onSubmit({
        distrito: district.label,
        lat: district.lat,
        lon: district.lon,
        areaM2,
        pisos,
        sistema,
        presupuestoSoles: monto,
      })
      return
    }
    setStep((s) => Math.min(s + 1, STEPS.length - 1))
  }

  return (
    <div className="flex flex-col gap-4">
      <h2 className="text-xl font-bold text-slate-900">Consulta preventiva</h2>

      <ol className="flex flex-wrap gap-2 text-sm font-semibold">
        {STEPS.map((label, i) => (
          <li
            key={label}
            className={`rounded-full px-3 py-1 ${
              i === step ? 'bg-slate-900 text-white' : i < step ? 'bg-slate-300 text-slate-700' : 'bg-slate-100 text-slate-400'
            }`}
          >
            {i + 1}. {label}
          </li>
        ))}
      </ol>

      {step === 0 && (
        <div className="flex flex-col gap-2">
          <p className="text-base font-semibold text-slate-700">Elige el distrito (selector tipo mapa, aproximado):</p>
          <div className="relative h-64 w-full rounded-xl border-2 border-dashed border-slate-300 bg-sky-50">
            {LIMA_DISTRICTS.map((d) => (
              <button
                key={d.id}
                type="button"
                title={d.label}
                onClick={() => setDistrictId(d.id)}
                style={{ left: `${d.x}%`, top: `${d.y}%` }}
                className={`absolute -translate-x-1/2 -translate-y-1/2 rounded-full border-2 px-1.5 py-1 text-xs font-semibold leading-none shadow transition-transform hover:scale-110 ${
                  d.id === districtId
                    ? 'z-10 border-blue-700 bg-blue-600 text-white scale-125'
                    : 'border-slate-400 bg-white text-slate-700'
                }`}
              >
                ●
              </button>
            ))}
          </div>
          <p className="text-sm text-slate-500">Ubicación aproximada, solo para la demo.</p>
          <label className="text-base font-semibold text-slate-700">
            Distrito
            <select
              className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-lg"
              value={districtId ?? ''}
              onChange={(e) => setDistrictId(e.target.value || null)}
            >
              <option value="">Selecciona un distrito…</option>
              {LIMA_DISTRICTS.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.label}
                </option>
              ))}
            </select>
          </label>
          {district && (
            <p className="text-sm text-slate-500">
              Coordenadas aprox.: {district.lat.toFixed(4)}, {district.lon.toFixed(4)}
            </p>
          )}
        </div>
      )}

      {step === 1 && (
        <div className="flex flex-col gap-4">
          <label className="text-base font-semibold text-slate-700">
            Área del lote (m²)
            <input
              type="number"
              min={30}
              max={2000}
              value={areaM2}
              onChange={(e) => setAreaM2(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-lg"
            />
          </label>
          <label className="text-base font-semibold text-slate-700">
            Número de pisos: {pisos}
            <input
              type="range"
              min={1}
              max={5}
              step={1}
              value={pisos}
              onChange={(e) => setPisos(Number(e.target.value))}
              className="mt-1 w-full accent-slate-700"
            />
            <div className="flex justify-between text-sm text-slate-500">
              <span>1</span>
              <span>5</span>
            </div>
          </label>
        </div>
      )}

      {step === 2 && (
        <div className="flex flex-col gap-2">
          <p className="text-base font-semibold text-slate-700">Sistema constructivo</p>
          {SISTEMAS.map((s) => (
            <label
              key={s.id}
              className={`flex items-center gap-3 rounded-lg border p-3 text-lg ${
                s.enabled ? 'cursor-pointer border-slate-300' : 'cursor-not-allowed border-slate-200 text-slate-400'
              }`}
            >
              <input
                type="radio"
                name="sistema"
                disabled={!s.enabled}
                checked={sistema === s.id}
                onChange={() => setSistema(s.id)}
              />
              {s.label} {!s.enabled && <span className="text-sm">(próximamente)</span>}
            </label>
          ))}
        </div>
      )}

      {step === 3 && (
        <div className="flex flex-col gap-2">
          <label className="text-base font-semibold text-slate-700">
            Presupuesto disponible (S/, opcional)
            <input
              type="number"
              min={0}
              step="any"
              value={presupuesto}
              onChange={(e) => setPresupuesto(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-lg"
            />
          </label>
          {!montoValido && <p className="text-sm text-red-700">Ingresa un monto mayor o igual a cero.</p>}
          <div className="rounded-lg bg-slate-50 p-3 text-base text-slate-600">
            <p>
              <strong>Distrito:</strong> {district?.label ?? '—'}
            </p>
            <p>
              <strong>Lote:</strong> {areaM2} m² · {pisos} piso(s)
            </p>
            <p>
              <strong>Sistema:</strong> {SISTEMAS.find((s) => s.id === sistema)?.label}
            </p>
          </div>
        </div>
      )}

      <div className="mt-2 flex items-center justify-between gap-2">
        <button
          type="button"
          disabled={step === 0}
          onClick={() => setStep((s) => Math.max(0, s - 1))}
          className="rounded-lg border border-slate-300 px-4 py-2 text-base font-semibold text-slate-600 disabled:opacity-40"
        >
          Atrás
        </button>
        <button
          type="button"
          disabled={!canNext || disabled}
          onClick={handleNext}
          className="rounded-lg bg-blue-700 px-4 py-2 text-base font-bold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {isLast ? (disabled ? 'Analizando…' : 'Analizar') : 'Siguiente'}
        </button>
      </div>
    </div>
  )
}
