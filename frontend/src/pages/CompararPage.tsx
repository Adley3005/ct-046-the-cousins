import { ArrowRight, ExternalLink, ListChecks, Scale } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { postJson } from '../lib/api'
import { LIMA_DISTRICTS } from '../lib/districts'
import { useNavegacion } from '../lib/navegacion'
import { ubicarDistrito } from '../lib/ubicarDistrito'
import { parsearCoordenadas } from '../components/consultor/LotePicker'
import type { Evidence } from '../types'

interface Escenario {
  distritoId: string
  coords: string
  area: string
  pisos: string
  presupuesto: string
}

interface PresupuestoEscenario {
  nombre: string
  min_soles: number
  max_soles: number
  comparacion?: { estado: 'dentro' | 'debajo' | 'encima'; diferencia_soles?: number }
}

interface Evaluacion {
  entrada: { distrito: string; area_m2: number; pisos: number; presupuesto_soles: number | null }
  punto_exacto: boolean
  semaforo: 'verde' | 'amarillo' | 'rojo'
  razones: string[]
  terreno: { riesgo: string | null; susceptibilidad: string | null; peligros: string[]; n_peligros: number; error: string | null }
  suelo: { perfil: string | null; fuente: 'SENCICO' | 'distrito' | null; confianza: number | null; ensayos_cercanos: number; periodo_s: number | null }
  ems: { requerido: boolean; texto: string }
  presupuesto: { area_techada_m2: [number, number]; escenarios: PresupuestoEscenario[] }
  evidencias: { titulo: string; evidence: Evidence[] }[]
}

interface CompararResponse { escenarios: [Evaluacion, Evaluacion]; aviso: string }

const PRESETS: { etiqueta: string; a: Escenario; b: Escenario }[] = [
  {
    etiqueta: 'Mismo lote: ¿2 o 3 pisos?',
    a: { distritoId: 'la-molina', coords: '-12.08, -76.95', area: '120', pisos: '2', presupuesto: '180000' },
    b: { distritoId: 'la-molina', coords: '-12.08, -76.95', area: '120', pisos: '3', presupuesto: '180000' },
  },
  {
    etiqueta: 'Dos terrenos: San Isidro o Chosica',
    a: { distritoId: 'san-isidro', coords: '-12.097, -77.035', area: '100', pisos: '3', presupuesto: '200000' },
    b: { distritoId: 'lurigancho-chosica', coords: '-11.94, -76.69', area: '100', pisos: '3', presupuesto: '200000' },
  },
]
const VACIO: Escenario = { distritoId: '', coords: '', area: '120', pisos: '2', presupuesto: '' }

const soles = (n: number) => `S/ ${Math.round(n).toLocaleString('es-PE')}`
const rango = (e?: PresupuestoEscenario) => (e ? `${soles(e.min_soles)} – ${soles(e.max_soles)}` : '—')
const esc = (x: Evaluacion, nombre: string) => x.presupuesto.escenarios.find((e) => e.nombre === nombre)
const SEMAFORO = { verde: 'Verde', amarillo: 'Amarillo', rojo: 'Rojo' }

function frenteAPresupuesto(x: Evaluacion): string {
  const c = esc(x, 'Preventivo recomendado')?.comparacion
  if (!c || x.entrada.presupuesto_soles == null) return 'Sin presupuesto indicado'
  if (c.estado === 'dentro') return 'Alcanza para el rango preventivo'
  return c.estado === 'debajo' ? `Faltan al menos ${soles(c.diferencia_soles ?? 0)}` : `Sobran ${soles(c.diferencia_soles ?? 0)} sobre el máximo`
}

/** Filas de la tabla: [concepto, valor de un escenario]. Se marca la fila cuando A y B difieren. */
const FILAS: [string, (x: Evaluacion) => string][] = [
  ['Ubicación', (x) => `${x.entrada.distrito} · ${x.punto_exacto ? 'punto exacto' : 'centro del distrito'}`],
  ['Proyecto', (x) => `${x.entrada.area_m2} m² de lote · ${x.entrada.pisos} piso${x.entrada.pisos > 1 ? 's' : ''}`],
  ['Semáforo preliminar', (x) => SEMAFORO[x.semaforo]],
  ['Riesgo del terreno', (x) => x.terreno.riesgo ?? 'No se pudo evaluar'],
  ['Susceptibilidad a movimientos en masa', (x) => x.terreno.susceptibilidad ?? 'Sin dato'],
  ['Peligros geológicos registrados cerca', (x) => (x.terreno.n_peligros ? `${x.terreno.n_peligros}: ${x.terreno.peligros.join(', ')}` : 'Ninguno')],
  ['Suelo probable', (x) => (x.suelo.perfil
    ? `${x.suelo.perfil} · ${x.suelo.fuente === 'SENCICO' ? `${x.suelo.ensayos_cercanos} ensayo(s) de SENCICO a < 1 km` : 'estimación por distrito'}`
    : 'Sin dato')],
  ['Periodo del suelo medido cerca', (x) => (x.suelo.periodo_s ? `${x.suelo.periodo_s} s` : 'Sin ensayo a < 500 m')],
  ['Estudio de Mecánica de Suelos', (x) => (x.ems.requerido ? 'Recomendado antes de diseñar' : 'Buena práctica')],
  ['Área techada estimada', (x) => `${x.presupuesto.area_techada_m2[0].toFixed(0)} – ${x.presupuesto.area_techada_m2[1].toFixed(0)} m²`],
  ['Mínimo legal', (x) => rango(esc(x, 'Mínimo legal'))],
  ['Preventivo recomendado', (x) => rango(esc(x, 'Preventivo recomendado'))],
  ['Tu presupuesto', frenteAPresupuesto],
]

/** Frases fijas que resumen qué cambia de A a B (sin IA). */
function diferencias(a: Evaluacion, b: Evaluacion): string[] {
  const out: string[] = []
  if (a.semaforo !== b.semaforo) out.push(`El semáforo pasa de ${SEMAFORO[a.semaforo].toLowerCase()} (A) a ${SEMAFORO[b.semaforo].toLowerCase()} (B).`)
  if (a.terreno.riesgo !== b.terreno.riesgo) out.push(`El riesgo del terreno es ${a.terreno.riesgo ?? 'desconocido'} en A y ${b.terreno.riesgo ?? 'desconocido'} en B.`)
  if (a.suelo.perfil !== b.suelo.perfil) out.push(`El suelo probable es ${a.suelo.perfil} en A y ${b.suelo.perfil} en B (los perfiles S3 y S4 son blandos).`)
  if (a.ems.requerido !== b.ems.requerido) out.push(`El estudio de suelos es recomendado en ${a.ems.requerido ? 'A' : 'B'} y solo buena práctica en ${a.ems.requerido ? 'B' : 'A'}.`)
  const pa = esc(a, 'Preventivo recomendado'), pb = esc(b, 'Preventivo recomendado')
  if (pa && pb && (pa.min_soles !== pb.min_soles || pa.max_soles !== pb.max_soles)) {
    const [d1, d2] = [pb.min_soles - pa.min_soles, pb.max_soles - pa.max_soles]
    const mas = d1 + d2 > 0
    out.push(`Construir con prevención cuesta en B entre ${soles(Math.abs(mas ? d1 : d2))} y ${soles(Math.abs(mas ? d2 : d1))} ${mas ? 'más' : 'menos'} que en A.`)
  }
  if (a.terreno.riesgo === b.terreno.riesgo && a.suelo.perfil === b.suelo.perfil && a.entrada.distrito === b.entrada.distrito) {
    out.push('El terreno es el mismo: la diferencia está en el tamaño de la obra.')
  }
  return out.length ? out : ['Con estos datos, los dos escenarios dan el mismo resultado.']
}

function EscenarioForm({ etiqueta, valor, onChange }: { etiqueta: 'A' | 'B'; valor: Escenario; onChange: (e: Escenario) => void }) {
  const [aviso, setAviso] = useState<string | null>(null)
  const set = (k: keyof Escenario) => (ev: { target: { value: string } }) => onChange({ ...valor, [k]: ev.target.value })
  // Igual que en el consultor: coordenadas pegadas → su distrito se elige solo
  function alSalirDeCoords() {
    if (!valor.coords.trim()) return setAviso(null)
    const p = parsearCoordenadas(valor.coords)
    if (!p) return setAviso('Escribe latitud y longitud, por ejemplo: -12.0800, -76.9500')
    const lugar = ubicarDistrito(p.lat, p.lon)
    if (!lugar?.option) return setAviso(lugar ? `Ese punto está en ${lugar.nombre}, fuera de la cobertura.` : 'Ese punto está fuera de Lima.')
    setAviso(null)
    onChange({ ...valor, distritoId: lugar.option.id })
  }
  return (
    <fieldset className="surface escenario">
      <legend className="escenario-titulo"><span className="escenario-letra">{etiqueta}</span> Escenario {etiqueta}</legend>
      <div className="project-fields">
        <label>Distrito
          <select required name={`distrito_${etiqueta}`} value={valor.distritoId} onChange={set('distritoId')}>
            <option value="">Selecciona un distrito…</option>
            {LIMA_DISTRICTS.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}
          </select>
        </label>
        <label>Coordenadas del lote <span className="field-hint">Opcional, más preciso</span>
          <input type="text" inputMode="decimal" placeholder="-12.0800, -76.9500" value={valor.coords} onChange={set('coords')} onBlur={alSalirDeCoords} />
        </label>
        {aviso && <p className="field-hint" role="status">{aviso}</p>}
        <div className="field-pair">
          <label>Área del lote (m²)
            <input required type="number" min={30} max={2000} value={valor.area} onChange={set('area')} />
          </label>
          <label>Pisos
            <select value={valor.pisos} onChange={set('pisos')}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select>
          </label>
        </div>
        <label>Presupuesto (S/) <span className="field-hint">Opcional</span>
          <input type="number" min={0} step="any" inputMode="decimal" placeholder="Ej. 180 000" value={valor.presupuesto} onChange={set('presupuesto')} />
        </label>
      </div>
    </fieldset>
  )
}

function cuerpo(e: Escenario) {
  const d = LIMA_DISTRICTS.find((x) => x.id === e.distritoId)!
  const p = parsearCoordenadas(e.coords)
  return { distrito: d.label, lat: p?.lat ?? null, lon: p?.lon ?? null, area_m2: Number(e.area), pisos: Number(e.pisos),
           sistema: 'albanileria_confinada', presupuesto_soles: e.presupuesto === '' ? null : Number(e.presupuesto) }
}

export function CompararPage() {
  const { ir } = useNavegacion()
  const [a, setA] = useState<Escenario>(PRESETS[0].a)
  const [b, setB] = useState<Escenario>(PRESETS[0].b)
  const [resultado, setResultado] = useState<CompararResponse | null>(null)
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function comparar(ev: FormEvent) {
    ev.preventDefault()
    if (!a.distritoId || !b.distritoId) return setError('Elige el distrito de los dos escenarios.')
    setCargando(true); setError(null)
    try {
      setResultado(await postJson<CompararResponse>('/api/comparar', { escenarios: [cuerpo(a), cuerpo(b)] }))
      requestAnimationFrame(() => document.getElementById('comparacion')?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo comparar.')
    } finally {
      setCargando(false)
    }
  }

  const [ra, rb] = resultado?.escenarios ?? []
  return (
    <>
      <header className="mb-6">
        <h1 className="page-heading">Compara dos escenarios</h1>
        <p className="lead-for">Pon lado a lado dos terrenos, o el mismo terreno con más o menos pisos, y mira qué cambia en el riesgo, el suelo y el costo de construir con prevención. <strong>Responde en segundos y no usa IA.</strong></p>
      </header>

      <div className="presets" role="group" aria-label="Ejemplos para comparar">
        {PRESETS.map((p) => (
          <button key={p.etiqueta} type="button" className="action-button" onClick={() => { setA(p.a); setB(p.b); setResultado(null) }}>{p.etiqueta}</button>
        ))}
        <button type="button" className="action-button" onClick={() => { setA(VACIO); setB(VACIO); setResultado(null) }}>Empezar vacío</button>
      </div>

      <form onSubmit={comparar} className="comparar-form">
        <div className="escenarios">
          <EscenarioForm etiqueta="A" valor={a} onChange={setA} />
          <EscenarioForm etiqueta="B" valor={b} onChange={setB} />
        </div>
        <div className="project-actions">
          <button type="submit" className="action-button primary" disabled={cargando}>
            <Scale size={17} aria-hidden="true" /> {cargando ? 'Comparando…' : 'Comparar escenarios'}
          </button>
        </div>
        {error && <p role="alert" className="comparar-error">{error}</p>}
      </form>

      {ra && rb && (
        <section id="comparacion" className="comparacion" aria-label="Resultado de la comparación">
          <div className="surface report-section">
            <h2 className="sheet-title">Qué cambia</h2>
            <ul className="cambios">{diferencias(ra, rb).map((d) => <li key={d}>{d}</li>)}</ul>
          </div>

          <div className="surface tabla-wrap">
            <table className="tabla-comparar">
              <thead>
                <tr><th scope="col">Concepto</th><th scope="col"><span className="escenario-letra">A</span></th><th scope="col"><span className="escenario-letra">B</span></th></tr>
              </thead>
              <tbody>
                {FILAS.map(([concepto, valor]) => {
                  const [va, vb] = [valor(ra), valor(rb)]
                  return (
                    <tr key={concepto} className={va !== vb ? 'difiere' : undefined}>
                      <th scope="row">{concepto}</th>
                      <td>{concepto === 'Semáforo preliminar' ? <span className={`chip-semaforo ${ra.semaforo}`}>{va}</span> : va}</td>
                      <td>{concepto === 'Semáforo preliminar' ? <span className={`chip-semaforo ${rb.semaforo}`}>{vb}</span> : vb}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            <p className="field-hint tabla-nota">Las filas resaltadas son las que cambian entre A y B.</p>
          </div>

          <details className="surface report-section">
            <summary className="font-semibold">Fuentes de cada escenario</summary>
            {[ra, rb].map((x, i) => (
              <div key={i} className="fuentes-escenario">
                <h3><span className="escenario-letra">{i ? 'B' : 'A'}</span> {x.entrada.distrito}</h3>
                <ul>
                  {x.evidencias.flatMap((n) => n.evidence.map((e, j) => (
                    <li key={`${n.titulo}-${j}`}>
                      <strong>{e.source}</strong> · {e.locator}{e.quote && <> · «{e.quote}»</>}
                      {e.url && <> · <a href={e.url} target="_blank" rel="noopener noreferrer">ver <ExternalLink size={12} aria-hidden="true" className="inline" /></a></>}
                    </li>
                  )))}
                </ul>
              </div>
            ))}
          </details>

          <p className="saved-note" role="note">{resultado!.aviso}</p>
          <div className="flex flex-wrap gap-2">
            {[ra, rb].map((x, i) => (
              <button key={i} type="button" className="action-button" onClick={() => ir('guia', { distrito: x.entrada.distrito, area_m2: x.entrada.area_m2, pisos: x.entrada.pisos, requiere_ems: x.ems.requerido })}>
                <ListChecks size={16} aria-hidden="true" /> Trámites para el escenario {i ? 'B' : 'A'} <ArrowRight size={15} aria-hidden="true" />
              </button>
            ))}
          </div>
        </section>
      )}
    </>
  )
}
